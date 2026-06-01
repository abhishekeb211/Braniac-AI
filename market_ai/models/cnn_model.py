"""
CNN-1D model — 1D Convolutional Neural Network for time series.

Architecture: Conv1d(64) → ReLU → Conv1d(128) → ReLU → Conv1d(64) →
              GlobalAvgPool → Dropout → Dense(direction) + Dense(return)

Captures local temporal patterns (momentum shifts, volume spikes)
via sliding convolutional kernels of varying sizes.

Input: sequence of T=30 daily feature vectors per asset.
Requires: pip install torch (see requirements-dl.txt)
"""

from __future__ import annotations

import logging
from typing import Optional

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

# Attempt torch import at module load; gracefully disabled if torch is not installed.
try:
    import torch
    import torch.nn as nn
    from torch.utils.data import DataLoader, TensorDataset
    _TORCH_AVAILABLE = True
    logger.info("PyTorch available — CNN model enabled.")
except (ImportError, OSError) as _e:
    torch = None  # type: ignore[assignment]
    nn = None  # type: ignore[assignment]
    DataLoader = None  # type: ignore[assignment]
    TensorDataset = None  # type: ignore[assignment]
    _TORCH_AVAILABLE = False
    logger.warning("PyTorch not available — CNN model disabled. (%s) Install with: pip install torch", type(_e).__name__)

SEQUENCE_LENGTH = 30


if _TORCH_AVAILABLE:
    class _CNN1DNet(nn.Module):
        def __init__(self, input_dim: int, dropout: float = 0.25) -> None:
            super().__init__()
            self.conv_block = nn.Sequential(
                nn.Conv1d(input_dim, 64, kernel_size=3, padding=1),
                nn.BatchNorm1d(64),
                nn.ReLU(),
                nn.Conv1d(64, 128, kernel_size=5, padding=2),
                nn.BatchNorm1d(128),
                nn.ReLU(),
                nn.Conv1d(128, 64, kernel_size=3, padding=1),
                nn.BatchNorm1d(64),
                nn.ReLU(),
            )
            self.global_pool = nn.AdaptiveAvgPool1d(1)
            self.dropout = nn.Dropout(dropout)
            self.fc_direction = nn.Linear(64, 1)
            self.fc_return = nn.Linear(64, 1)
            self.sigmoid = nn.Sigmoid()

        def forward(self, x: "torch.Tensor") -> tuple["torch.Tensor", "torch.Tensor"]:
            # x: (batch, seq, features)
            x = x.permute(0, 2, 1)  # (batch, features, seq)
            x = self.conv_block(x)   # (batch, 64, seq)
            x = self.global_pool(x).squeeze(-1)  # (batch, 64)
            x = self.dropout(x)
            direction = self.sigmoid(self.fc_direction(x)).squeeze(-1)
            ret = self.fc_return(x).squeeze(-1)
            return direction, ret
else:
    class _CNN1DNet:  # pragma: no cover - placeholder for environments without torch
        pass


class CNNModel:
    """1D CNN directional + return prediction model."""

    MODEL_FAMILY = "cnn"

    def __init__(self, asset_type: str = "equity_us", sequence_length: int = SEQUENCE_LENGTH,
                 device: Optional[str] = None) -> None:
        if not _TORCH_AVAILABLE:
            raise ImportError("PyTorch is required for CNN. Install: pip install torch")
        self.asset_type = asset_type
        self.seq_len = sequence_length
        self.device = torch.device(device or ("cuda" if torch.cuda.is_available() else "cpu"))
        self.net: Optional[_CNN1DNet] = None
        self.feature_names: list[str] = []
        self.feature_mean: Optional[np.ndarray] = None
        self.feature_std: Optional[np.ndarray] = None

    def _prepare_sequences(self, X: np.ndarray, y_cls: np.ndarray, y_reg: np.ndarray):
        seqs, t_cls, t_reg = [], [], []
        for i in range(self.seq_len, len(X)):
            seqs.append(X[i - self.seq_len:i])
            t_cls.append(y_cls[i])
            t_reg.append(y_reg[i])
        return np.array(seqs, dtype=np.float32), np.array(t_cls, dtype=np.float32), np.array(t_reg, dtype=np.float32)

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

        self.net = _CNN1DNet(input_dim=len(feature_cols)).to(self.device)
        optimizer = torch.optim.Adam(self.net.parameters(), lr=learning_rate)
        bce, mse = nn.BCELoss(), nn.MSELoss()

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
                logger.info("CNN epoch %d/%d loss=%.4f", epoch + 1, epochs, total_loss)

        self.net.eval()
        with torch.no_grad():
            pred_dir, _ = self.net(torch.tensor(X_val).to(self.device))
            preds = (pred_dir.cpu().numpy() > 0.5).astype(int)
        from sklearn.metrics import accuracy_score, f1_score
        acc = accuracy_score(y_cls_val.astype(int), preds)
        f1 = f1_score(y_cls_val.astype(int), preds, average="binary", zero_division=0)
        logger.info("CNN val accuracy=%.4f f1=%.4f", acc, f1)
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
