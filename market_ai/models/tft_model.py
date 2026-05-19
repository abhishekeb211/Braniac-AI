"""
Temporal Fusion Transformer (TFT) model — attention-based deep learning.

Architecture: Variable Selection → GRN → LSTM Encoder → Multi-Head Attention → Dense
Input: sequence of T=60 daily feature vectors per asset.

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
logger.info("PyTorch runtime loading disabled by default for TFT model.")

_NNModuleBase = nn.Module if _TORCH_AVAILABLE else object

SEQUENCE_LENGTH = 60


class _GatedResidualNetwork(_NNModuleBase):
    """Gated Residual Network block."""
    def __init__(self, input_dim: int, hidden_dim: int, output_dim: int, dropout: float = 0.1) -> None:
        super().__init__()
        self.fc1 = nn.Linear(input_dim, hidden_dim)
        self.elu = nn.ELU()
        self.fc2 = nn.Linear(hidden_dim, output_dim)
        self.dropout = nn.Dropout(dropout)
        self.gate = nn.Linear(output_dim, output_dim)
        self.sigmoid = nn.Sigmoid()
        self.layer_norm = nn.LayerNorm(output_dim)
        self.skip = nn.Linear(input_dim, output_dim) if input_dim != output_dim else nn.Identity()

    def forward(self, x: "torch.Tensor") -> "torch.Tensor":
        residual = self.skip(x)
        h = self.elu(self.fc1(x))
        h = self.dropout(self.fc2(h))
        gate = self.sigmoid(self.gate(h))
        return self.layer_norm(residual + gate * h)


class _VariableSelectionNetwork(_NNModuleBase):
    """Variable Selection Network for feature importance."""
    def __init__(self, input_dim: int, hidden_dim: int, dropout: float = 0.1) -> None:
        super().__init__()
        self.grn = _GatedResidualNetwork(input_dim, hidden_dim, input_dim, dropout)
        self.softmax = nn.Softmax(dim=-1)

    def forward(self, x: "torch.Tensor") -> "torch.Tensor":
        weights = self.softmax(self.grn(x))
        return x * weights


class _TFTNet(_NNModuleBase):
    def __init__(self, input_dim: int, hidden_dim: int = 128, n_heads: int = 4, dropout: float = 0.2) -> None:
        super().__init__()
        self.vsn = _VariableSelectionNetwork(input_dim, hidden_dim, dropout)
        self.encoder = nn.LSTM(input_dim, hidden_dim, num_layers=2, batch_first=True, dropout=dropout)
        self.attention = nn.MultiheadAttention(hidden_dim, n_heads, dropout=dropout, batch_first=True)
        self.grn_post = _GatedResidualNetwork(hidden_dim, hidden_dim, hidden_dim, dropout)
        self.dropout = nn.Dropout(dropout)
        self.fc_direction = nn.Linear(hidden_dim, 1)
        self.fc_return = nn.Linear(hidden_dim, 1)
        self.sigmoid = nn.Sigmoid()

    def forward(self, x: "torch.Tensor") -> tuple["torch.Tensor", "torch.Tensor"]:
        x = self.vsn(x)  # (batch, seq, features)
        enc_out, _ = self.encoder(x)  # (batch, seq, hidden)
        attn_out, _ = self.attention(enc_out, enc_out, enc_out)  # (batch, seq, hidden)
        context = self.grn_post(attn_out[:, -1, :])  # last timestep
        context = self.dropout(context)
        direction = self.sigmoid(self.fc_direction(context)).squeeze(-1)
        ret = self.fc_return(context).squeeze(-1)
        return direction, ret


class TFTModel:
    """Temporal Fusion Transformer directional + return prediction model."""

    MODEL_FAMILY = "tft"

    def __init__(self, asset_type: str = "equity_us", sequence_length: int = SEQUENCE_LENGTH,
                 hidden_dim: int = 128, n_heads: int = 4, device: Optional[str] = None) -> None:
        if not _TORCH_AVAILABLE:
            raise ImportError("PyTorch is required for TFT. Install: pip install torch")
        self.asset_type = asset_type
        self.seq_len = sequence_length
        self.hidden_dim = hidden_dim
        self.n_heads = n_heads
        self.device = torch.device(device or ("cuda" if torch.cuda.is_available() else "cpu"))
        self.net: Optional[_TFTNet] = None
        self.feature_names: list[str] = []
        self.feature_mean: Optional[np.ndarray] = None
        self.feature_std: Optional[np.ndarray] = None

    def _prepare_sequences(self, X: np.ndarray, y_cls: np.ndarray, y_reg: np.ndarray):
        seqs, targets_cls, targets_reg = [], [], []
        for i in range(self.seq_len, len(X)):
            seqs.append(X[i - self.seq_len:i])
            targets_cls.append(y_cls[i])
            targets_reg.append(y_reg[i])
        return (np.array(seqs, dtype=np.float32),
                np.array(targets_cls, dtype=np.float32),
                np.array(targets_reg, dtype=np.float32))

    def _get_feature_cols(self, df: pd.DataFrame) -> list[str]:
        exclude = {"open", "high", "low", "close", "volume", "_target_return", "_target_direction"}
        return [c for c in df.columns if c not in exclude]

    def train(self, feature_df: pd.DataFrame, epochs: int = 50, batch_size: int = 32,
              learning_rate: float = 1e-3, val_split: float = 0.15) -> dict:
        df = feature_df.copy()
        df["_target_return"] = df["return_1d"].shift(-1)
        df["_target_direction"] = (df["_target_return"] > 0.001).astype(int)
        df = df.dropna(subset=["_target_return", "_target_direction"])

        feature_cols = self._get_feature_cols(df)
        self.feature_names = feature_cols
        X_raw = df[feature_cols].values.astype(np.float32)
        y_cls = df["_target_direction"].values.astype(np.float32)
        y_reg = df["_target_return"].values.astype(np.float32)

        n_train = int(len(X_raw) * (1 - val_split))
        self.feature_mean = X_raw[:n_train].mean(axis=0)
        self.feature_std = X_raw[:n_train].std(axis=0) + 1e-8
        X_norm = (X_raw - self.feature_mean) / self.feature_std
        X_seq, y_cls_seq, y_reg_seq = self._prepare_sequences(X_norm, y_cls, y_reg)

        n_train_seq = int(len(X_seq) * (1 - val_split))
        X_train, X_val = X_seq[:n_train_seq], X_seq[n_train_seq:]
        y_cls_train, y_cls_val = y_cls_seq[:n_train_seq], y_cls_seq[n_train_seq:]
        y_reg_train = y_reg_seq[:n_train_seq]

        train_ds = TensorDataset(torch.tensor(X_train), torch.tensor(y_cls_train), torch.tensor(y_reg_train))
        loader = DataLoader(train_ds, batch_size=batch_size, shuffle=False)

        self.net = _TFTNet(input_dim=len(feature_cols), hidden_dim=self.hidden_dim, n_heads=self.n_heads).to(self.device)
        optimizer = torch.optim.Adam(self.net.parameters(), lr=learning_rate)
        bce = nn.BCELoss()
        mse = nn.MSELoss()

        for epoch in range(epochs):
            self.net.train()
            total_loss = 0.0
            for X_b, y_cls_b, y_reg_b in loader:
                X_b, y_cls_b, y_reg_b = X_b.to(self.device), y_cls_b.to(self.device), y_reg_b.to(self.device)
                optimizer.zero_grad()
                pred_dir, pred_ret = self.net(X_b)
                loss = bce(pred_dir, y_cls_b) + 0.5 * mse(pred_ret, y_reg_b)
                loss.backward()
                optimizer.step()
                total_loss += loss.item()
            if epoch % 10 == 0:
                logger.info("TFT epoch %d/%d loss=%.4f", epoch + 1, epochs, total_loss)

        self.net.eval()
        with torch.no_grad():
            X_val_t = torch.tensor(X_val).to(self.device)
            pred_dir, _ = self.net(X_val_t)
            preds = (pred_dir.cpu().numpy() > 0.5).astype(int)
        from sklearn.metrics import accuracy_score, f1_score
        acc = accuracy_score(y_cls_val.astype(int), preds)
        f1 = f1_score(y_cls_val.astype(int), preds, average="binary", zero_division=0)
        logger.info("TFT val accuracy=%.4f f1=%.4f", acc, f1)
        return {"accuracy": acc, "f1": f1, "model_family": self.MODEL_FAMILY, "asset_type": self.asset_type}

    def predict(self, feature_row: pd.DataFrame) -> dict:
        if self.net is None or self.feature_mean is None:
            raise RuntimeError("Model not trained. Call .train() first.")
        X = feature_row[self.feature_names].values.astype(np.float32)
        X_norm = (X - self.feature_mean) / self.feature_std
        if len(X_norm) < self.seq_len:
            raise ValueError(f"Need at least {self.seq_len} rows, got {len(X_norm)}.")
        seq = X_norm[-self.seq_len:]
        tensor = torch.tensor(seq[np.newaxis, :, :]).to(self.device)
        self.net.eval()
        with torch.no_grad():
            direction, ret = self.net(tensor)
        direction_prob = float(direction.cpu().item())
        predicted_return = float(ret.cpu().item())
        confidence = abs(direction_prob - 0.5) * 2
        return {"direction_prob": direction_prob, "predicted_return": predicted_return, "confidence": confidence}
