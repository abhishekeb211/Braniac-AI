"""
Transformer Encoder model — pure self-attention for time series.

Architecture: Positional Encoding → TransformerEncoder(4 layers, 4 heads) →
              Global Average Pool → Dropout → Dense(direction) + Dense(return)

Uses sinusoidal positional encoding and multi-head self-attention
to capture long-range dependencies without recurrence overhead.

Input: sequence of T=60 daily feature vectors per asset.
Requires: pip install torch (see requirements-dl.txt)
"""

from __future__ import annotations

import logging
import math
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
    logger.info("PyTorch available — Transformer model enabled.")
except (ImportError, OSError) as _e:
    torch = None  # type: ignore[assignment]
    nn = None  # type: ignore[assignment]
    DataLoader = None  # type: ignore[assignment]
    TensorDataset = None  # type: ignore[assignment]
    _TORCH_AVAILABLE = False
    logger.warning("PyTorch not available — Transformer model disabled. (%s) Install with: pip install torch", type(_e).__name__)

SEQUENCE_LENGTH = 60


if _TORCH_AVAILABLE:
    class _PositionalEncoding(nn.Module):
        def __init__(self, d_model: int, max_len: int = 500, dropout: float = 0.1) -> None:
            super().__init__()
            self.dropout = nn.Dropout(dropout)
            pe = torch.zeros(max_len, d_model)
            position = torch.arange(0, max_len, dtype=torch.float).unsqueeze(1)
            div_term = torch.exp(torch.arange(0, d_model, 2).float() * (-math.log(10000.0) / d_model))
            pe[:, 0::2] = torch.sin(position * div_term)
            pe[:, 1::2] = torch.cos(position * div_term[:d_model // 2]) if d_model % 2 else torch.cos(position * div_term)
            pe = pe.unsqueeze(0)  # (1, max_len, d_model)
            self.register_buffer("pe", pe)

        def forward(self, x: "torch.Tensor") -> "torch.Tensor":
            x = x + self.pe[:, :x.size(1), :]
            return self.dropout(x)


    class _TransformerNet(nn.Module):
        def __init__(self, input_dim: int, d_model: int = 128, n_heads: int = 4,
                     n_layers: int = 4, dim_ff: int = 256, dropout: float = 0.2) -> None:
            super().__init__()
            self.input_proj = nn.Linear(input_dim, d_model)
            self.pos_enc = _PositionalEncoding(d_model, dropout=dropout)
            encoder_layer = nn.TransformerEncoderLayer(
                d_model=d_model, nhead=n_heads, dim_feedforward=dim_ff,
                dropout=dropout, batch_first=True, activation="gelu",
            )
            self.encoder = nn.TransformerEncoder(encoder_layer, num_layers=n_layers)
            self.layer_norm = nn.LayerNorm(d_model)
            self.dropout = nn.Dropout(dropout)
            self.fc_direction = nn.Linear(d_model, 1)
            self.fc_return = nn.Linear(d_model, 1)
            self.sigmoid = nn.Sigmoid()

        def forward(self, x: "torch.Tensor") -> tuple["torch.Tensor", "torch.Tensor"]:
            x = self.input_proj(x)         # (batch, seq, d_model)
            x = self.pos_enc(x)
            x = self.encoder(x)            # (batch, seq, d_model)
            x = self.layer_norm(x)
            context = x.mean(dim=1)        # global average pool: (batch, d_model)
            context = self.dropout(context)
            direction = self.sigmoid(self.fc_direction(context)).squeeze(-1)
            ret = self.fc_return(context).squeeze(-1)
            return direction, ret
else:
    class _PositionalEncoding:  # pragma: no cover - placeholder for environments without torch
        pass

    class _TransformerNet:  # pragma: no cover - placeholder for environments without torch
        pass


class TransformerModel:
    """Transformer Encoder directional + return prediction model."""

    MODEL_FAMILY = "transformer"

    def __init__(self, asset_type: str = "equity_us", sequence_length: int = SEQUENCE_LENGTH,
                 d_model: int = 128, n_heads: int = 4, n_layers: int = 4,
                 device: Optional[str] = None) -> None:
        if not _TORCH_AVAILABLE:
            raise ImportError("PyTorch is required for Transformer. Install: pip install torch")
        self.asset_type = asset_type
        self.seq_len = sequence_length
        self.d_model = d_model
        self.n_heads = n_heads
        self.n_layers = n_layers
        self.device = torch.device(device or ("cuda" if torch.cuda.is_available() else "cpu"))
        self.net: Optional[_TransformerNet] = None
        self.feature_names: list[str] = []
        self.feature_mean: Optional[np.ndarray] = None
        self.feature_std: Optional[np.ndarray] = None

    def _prepare_sequences(self, X, y_cls, y_reg):
        seqs, t_cls, t_reg = [], [], []
        for i in range(self.seq_len, len(X)):
            seqs.append(X[i - self.seq_len:i])
            t_cls.append(y_cls[i])
            t_reg.append(y_reg[i])
        return np.array(seqs, dtype=np.float32), np.array(t_cls, dtype=np.float32), np.array(t_reg, dtype=np.float32)

    def _get_feature_cols(self, df):
        exclude = {"open", "high", "low", "close", "volume", "_target_return", "_target_direction"}
        return [c for c in df.columns if c not in exclude]

    def train(self, feature_df: pd.DataFrame, epochs: int = 50, batch_size: int = 32,
              learning_rate: float = 5e-4, val_split: float = 0.15) -> dict:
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

        n_ts = int(len(X_seq) * (1 - val_split))
        X_train, X_val = X_seq[:n_ts], X_seq[n_ts:]
        y_cls_train, y_cls_val = y_cls_seq[:n_ts], y_cls_seq[n_ts:]
        y_reg_train = y_reg_seq[:n_ts]

        loader = DataLoader(
            TensorDataset(torch.tensor(X_train), torch.tensor(y_cls_train), torch.tensor(y_reg_train)),
            batch_size=batch_size, shuffle=False,
        )

        self.net = _TransformerNet(
            input_dim=len(feature_cols), d_model=self.d_model,
            n_heads=self.n_heads, n_layers=self.n_layers,
        ).to(self.device)
        optimizer = torch.optim.AdamW(self.net.parameters(), lr=learning_rate, weight_decay=1e-4)
        scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=epochs)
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
                torch.nn.utils.clip_grad_norm_(self.net.parameters(), max_norm=1.0)
                optimizer.step()
                total_loss += loss.item()
            scheduler.step()
            if epoch % 10 == 0:
                logger.info("Transformer epoch %d/%d loss=%.4f", epoch + 1, epochs, total_loss)

        self.net.eval()
        with torch.no_grad():
            pred_dir, _ = self.net(torch.tensor(X_val).to(self.device))
            preds = (pred_dir.cpu().numpy() > 0.5).astype(int)
        from sklearn.metrics import accuracy_score, f1_score
        acc = accuracy_score(y_cls_val.astype(int), preds)
        f1 = f1_score(y_cls_val.astype(int), preds, average="binary", zero_division=0)
        logger.info("Transformer val accuracy=%.4f f1=%.4f", acc, f1)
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
        return {
            "direction_prob": float(direction.cpu().item()),
            "predicted_return": float(ret.cpu().item()),
            "confidence": abs(float(direction.cpu().item()) - 0.5) * 2,
        }
