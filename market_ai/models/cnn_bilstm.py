"""
CNN-BiLSTM model — Phase 6 deep learning model.

Architecture: Conv1d → BiLSTM → Attention → Dense
Input: sequence of T=60 daily feature vectors per asset.

One model instance per asset family (equity_us, equity_india, crypto, index).
Only use after LightGBM baseline has been validated.

Requires: pip install torch (see requirements-dl.txt)
"""

from __future__ import annotations

import logging
from typing import Optional

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

# Delay torch import to runtime; keeps module import safe in environments where torch crashes on import.
torch = None
nn = None
DataLoader = None
TensorDataset = None
_TORCH_AVAILABLE = False
logger.info("PyTorch runtime loading disabled by default for CNN-BiLSTM model.")

_NNModuleBase = nn.Module if _TORCH_AVAILABLE else object


SEQUENCE_LENGTH = 60   # days of history per input window


class _AttentionLayer(_NNModuleBase):
    def __init__(self, hidden_dim: int) -> None:
        super().__init__()
        self.attn = nn.Linear(hidden_dim * 2, 1)

    def forward(self, lstm_out: "torch.Tensor") -> "torch.Tensor":
        # lstm_out: (batch, seq, hidden*2)
        scores = self.attn(lstm_out).squeeze(-1)       # (batch, seq)
        weights = torch.softmax(scores, dim=-1)         # (batch, seq)
        context = (lstm_out * weights.unsqueeze(-1)).sum(dim=1)  # (batch, hidden*2)
        return context


class _CNNBiLSTMNet(_NNModuleBase):
    def __init__(self, input_dim: int, cnn_filters: int = 64, lstm_hidden: int = 128) -> None:
        super().__init__()
        self.conv1 = nn.Conv1d(input_dim, cnn_filters, kernel_size=3, padding=1)
        self.relu  = nn.ReLU()
        self.bilstm = nn.LSTM(
            input_size=cnn_filters,
            hidden_size=lstm_hidden,
            num_layers=2,
            batch_first=True,
            bidirectional=True,
            dropout=0.2,
        )
        self.attention = _AttentionLayer(lstm_hidden)
        self.dropout = nn.Dropout(0.3)
        self.fc_direction = nn.Linear(lstm_hidden * 2, 1)
        self.fc_return    = nn.Linear(lstm_hidden * 2, 1)
        self.sigmoid = nn.Sigmoid()

    def forward(self, x: "torch.Tensor") -> tuple["torch.Tensor", "torch.Tensor"]:
        # x: (batch, seq, features)
        x = x.permute(0, 2, 1)              # (batch, features, seq) for Conv1d
        x = self.relu(self.conv1(x))        # (batch, cnn_filters, seq)
        x = x.permute(0, 2, 1)              # (batch, seq, cnn_filters)
        lstm_out, _ = self.bilstm(x)        # (batch, seq, hidden*2)
        context = self.attention(lstm_out)  # (batch, hidden*2)
        context = self.dropout(context)
        direction = self.sigmoid(self.fc_direction(context)).squeeze(-1)
        ret = self.fc_return(context).squeeze(-1)
        return direction, ret


class CNNBiLSTMModel:
    """CNN-BiLSTM directional + return prediction model."""

    MODEL_FAMILY = "cnn_bilstm"

    def __init__(
        self,
        asset_type: str = "equity_us",
        sequence_length: int = SEQUENCE_LENGTH,
        cnn_filters: int = 64,
        lstm_hidden: int = 128,
        device: Optional[str] = None,
    ) -> None:
        if not _TORCH_AVAILABLE:
            raise ImportError(
                "PyTorch is required for CNN-BiLSTM. "
                "Install it with: pip install torch (see requirements-dl.txt)"
            )
        self.asset_type = asset_type
        self.seq_len = sequence_length
        self.cnn_filters = cnn_filters
        self.lstm_hidden = lstm_hidden
        self.device = torch.device(device or ("cuda" if torch.cuda.is_available() else "cpu"))
        self.net: Optional[_CNNBiLSTMNet] = None
        self.feature_names: list[str] = []
        self.feature_mean: Optional[np.ndarray] = None
        self.feature_std: Optional[np.ndarray] = None

    def _prepare_sequences(
        self, X: np.ndarray, y_cls: np.ndarray, y_reg: np.ndarray
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Build sliding-window sequences of length seq_len."""
        seqs, targets_cls, targets_reg = [], [], []
        for i in range(self.seq_len, len(X)):
            seqs.append(X[i - self.seq_len : i])
            targets_cls.append(y_cls[i])
            targets_reg.append(y_reg[i])
        return np.array(seqs, dtype=np.float32), np.array(targets_cls, dtype=np.float32), np.array(targets_reg, dtype=np.float32)

    def _get_feature_cols(self, df: pd.DataFrame) -> list[str]:
        exclude = {"open", "high", "low", "close", "volume", "_target_return", "_target_direction"}
        return [c for c in df.columns if c not in exclude]

    def train(
        self,
        feature_df: pd.DataFrame,
        epochs: int = 50,
        batch_size: int = 32,
        learning_rate: float = 1e-3,
        val_split: float = 0.15,
    ) -> dict:
        """
        Train the CNN-BiLSTM model.

        Uses a time-based train/val split (no random shuffling).
        Walk-forward cross-validation should be run via the backtesting module.
        """
        df = feature_df.copy()
        df["_target_return"] = df["return_1d"].shift(-1)
        df["_target_direction"] = (df["_target_return"] > 0.001).astype(int)
        df = df.dropna(subset=["_target_return", "_target_direction"])

        feature_cols = self._get_feature_cols(df)
        self.feature_names = feature_cols

        X_raw = df[feature_cols].values.astype(np.float32)
        y_cls = df["_target_direction"].values.astype(np.float32)
        y_reg = df["_target_return"].values.astype(np.float32)

        # Normalise (fit on train only)
        n_train = int(len(X_raw) * (1 - val_split))
        self.feature_mean = X_raw[:n_train].mean(axis=0)
        self.feature_std  = X_raw[:n_train].std(axis=0) + 1e-8
        X_norm = (X_raw - self.feature_mean) / self.feature_std

        X_seq, y_cls_seq, y_reg_seq = self._prepare_sequences(X_norm, y_cls, y_reg)

        n_train_seq = int(len(X_seq) * (1 - val_split))
        X_train, X_val = X_seq[:n_train_seq], X_seq[n_train_seq:]
        y_cls_train, y_cls_val = y_cls_seq[:n_train_seq], y_cls_seq[n_train_seq:]
        y_reg_train, y_reg_val = y_reg_seq[:n_train_seq], y_reg_seq[n_train_seq:]

        train_ds = TensorDataset(
            torch.tensor(X_train), torch.tensor(y_cls_train), torch.tensor(y_reg_train)
        )
        loader = DataLoader(train_ds, batch_size=batch_size, shuffle=False)

        self.net = _CNNBiLSTMNet(
            input_dim=len(feature_cols),
            cnn_filters=self.cnn_filters,
            lstm_hidden=self.lstm_hidden,
        ).to(self.device)

        optimizer = torch.optim.Adam(self.net.parameters(), lr=learning_rate)
        bce = nn.BCELoss()
        mse = nn.MSELoss()

        for epoch in range(epochs):
            self.net.train()
            total_loss = 0.0
            for X_batch, y_cls_batch, y_reg_batch in loader:
                X_batch = X_batch.to(self.device)
                y_cls_batch = y_cls_batch.to(self.device)
                y_reg_batch = y_reg_batch.to(self.device)
                optimizer.zero_grad()
                pred_dir, pred_ret = self.net(X_batch)
                loss = bce(pred_dir, y_cls_batch) + 0.5 * mse(pred_ret, y_reg_batch)
                loss.backward()
                optimizer.step()
                total_loss += loss.item()
            if epoch % 10 == 0:
                logger.info("CNN-BiLSTM epoch %d/%d  loss=%.4f", epoch + 1, epochs, total_loss)

        # Validation accuracy
        self.net.eval()
        with torch.no_grad():
            X_val_t = torch.tensor(X_val).to(self.device)
            pred_dir, _ = self.net(X_val_t)
            preds = (pred_dir.cpu().numpy() > 0.5).astype(int)
        from sklearn.metrics import accuracy_score, f1_score
        acc = accuracy_score(y_cls_val.astype(int), preds)
        f1  = f1_score(y_cls_val.astype(int), preds, average="binary", zero_division=0)
        logger.info("CNN-BiLSTM val accuracy=%.4f f1=%.4f", acc, f1)
        return {"accuracy": acc, "f1": f1, "model_family": self.MODEL_FAMILY, "asset_type": self.asset_type}

    def predict(self, feature_row: pd.DataFrame) -> dict:
        """
        Predict for a single feature row.
        The model internally builds the sequence from the last seq_len rows.
        `feature_row` must contain at least seq_len rows.
        """
        if self.net is None or self.feature_mean is None:
            raise RuntimeError("Model not trained. Call .train() first.")
        X = feature_row[self.feature_names].values.astype(np.float32)
        X_norm = (X - self.feature_mean) / self.feature_std
        if len(X_norm) < self.seq_len:
            raise ValueError(f"Need at least {self.seq_len} rows for prediction, got {len(X_norm)}.")
        seq = X_norm[-self.seq_len:]
        tensor = torch.tensor(seq[np.newaxis, :, :]).to(self.device)
        self.net.eval()
        with torch.no_grad():
            direction, ret = self.net(tensor)
        direction_prob = float(direction.cpu().item())
        predicted_return = float(ret.cpu().item())
        confidence = abs(direction_prob - 0.5) * 2
        return {
            "direction_prob": direction_prob,
            "predicted_return": predicted_return,
            "confidence": confidence,
        }
