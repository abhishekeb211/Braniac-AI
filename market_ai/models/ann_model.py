"""
ANN (Artificial Neural Network) model — feedforward MLP.

Architecture: Input → BatchNorm → Dense(256) → ReLU → Dropout →
              Dense(128) → ReLU → Dropout → Dense(64) → ReLU →
              Dense(direction) + Dense(return)

Simplest deep learning baseline. Single-row input (no sequence).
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
    logger.info("PyTorch available — ANN model enabled.")
except (ImportError, OSError) as _e:
    torch = None  # type: ignore[assignment]
    nn = None  # type: ignore[assignment]
    DataLoader = None  # type: ignore[assignment]
    TensorDataset = None  # type: ignore[assignment]
    _TORCH_AVAILABLE = False
    logger.warning("PyTorch not available — ANN model disabled. (%s) Install with: pip install torch", type(_e).__name__)

DIRECTION_THRESHOLD = 0.001


if _TORCH_AVAILABLE:
    class _ANNNet(nn.Module):
        def __init__(self, input_dim: int, dropout: float = 0.3) -> None:
            super().__init__()
            self.net = nn.Sequential(
                nn.BatchNorm1d(input_dim),
                nn.Linear(input_dim, 256),
                nn.ReLU(),
                nn.Dropout(dropout),
                nn.Linear(256, 128),
                nn.ReLU(),
                nn.Dropout(dropout),
                nn.Linear(128, 64),
                nn.ReLU(),
                nn.Dropout(dropout * 0.5),
            )
            self.fc_direction = nn.Linear(64, 1)
            self.fc_return = nn.Linear(64, 1)
            self.sigmoid = nn.Sigmoid()

        def forward(self, x: "torch.Tensor") -> tuple["torch.Tensor", "torch.Tensor"]:
            h = self.net(x)
            direction = self.sigmoid(self.fc_direction(h)).squeeze(-1)
            ret = self.fc_return(h).squeeze(-1)
            return direction, ret
else:
    class _ANNNet:  # pragma: no cover - placeholder for environments without torch
        pass


class ANNModel:
    """Feedforward ANN (MLP) directional + return prediction model."""

    MODEL_FAMILY = "ann"

    def __init__(self, asset_type: str = "equity_us", dropout: float = 0.3,
                 device: Optional[str] = None) -> None:
        if not _TORCH_AVAILABLE:
            raise ImportError("PyTorch is required for ANN. Install: pip install torch")
        self.asset_type = asset_type
        self.dropout = dropout
        self.device = torch.device(device or ("cuda" if torch.cuda.is_available() else "cpu"))
        self.net: Optional[_ANNNet] = None
        self.feature_names: list[str] = []
        self.feature_mean: Optional[np.ndarray] = None
        self.feature_std: Optional[np.ndarray] = None

    def _get_feature_cols(self, df: pd.DataFrame) -> list[str]:
        exclude = {"open", "high", "low", "close", "volume", "_target_return", "_target_direction"}
        return [c for c in df.columns if c not in exclude]

    def train(self, feature_df: pd.DataFrame, epochs: int = 100, batch_size: int = 64,
              learning_rate: float = 1e-3, val_split: float = 0.15) -> dict:
        df = feature_df.copy()
        df["_target_return"] = df["return_1d"].shift(-1)
        df["_target_direction"] = (df["_target_return"] > DIRECTION_THRESHOLD).astype(int)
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

        X_train, X_val = X_norm[:n_train], X_norm[n_train:]
        y_cls_train, y_cls_val = y_cls[:n_train], y_cls[n_train:]
        y_reg_train = y_reg[:n_train]

        train_ds = TensorDataset(torch.tensor(X_train), torch.tensor(y_cls_train), torch.tensor(y_reg_train))
        loader = DataLoader(train_ds, batch_size=batch_size, shuffle=False)

        self.net = _ANNNet(input_dim=len(feature_cols), dropout=self.dropout).to(self.device)
        optimizer = torch.optim.Adam(self.net.parameters(), lr=learning_rate, weight_decay=1e-5)
        scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer, patience=10, factor=0.5)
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
            scheduler.step(total_loss)
            if epoch % 20 == 0:
                logger.info("ANN epoch %d/%d loss=%.4f", epoch + 1, epochs, total_loss)

        self.net.eval()
        with torch.no_grad():
            X_val_t = torch.tensor(X_val).to(self.device)
            pred_dir, _ = self.net(X_val_t)
            preds = (pred_dir.cpu().numpy() > 0.5).astype(int)
        from sklearn.metrics import accuracy_score, f1_score
        acc = accuracy_score(y_cls_val.astype(int), preds)
        f1 = f1_score(y_cls_val.astype(int), preds, average="binary", zero_division=0)
        logger.info("ANN val accuracy=%.4f f1=%.4f", acc, f1)
        return {"accuracy": acc, "f1": f1, "model_family": self.MODEL_FAMILY, "asset_type": self.asset_type}

    def predict(self, feature_row: pd.DataFrame) -> dict:
        if self.net is None or self.feature_mean is None:
            raise RuntimeError("Model not trained. Call .train() first.")
        X = feature_row[self.feature_names].values.astype(np.float32)
        X_norm = (X - self.feature_mean) / self.feature_std
        tensor = torch.tensor(X_norm).to(self.device)
        self.net.eval()
        with torch.no_grad():
            direction, ret = self.net(tensor)
        direction_prob = float(direction.cpu().item())
        predicted_return = float(ret.cpu().item())
        confidence = abs(direction_prob - 0.5) * 2
        return {"direction_prob": direction_prob, "predicted_return": predicted_return, "confidence": confidence}
