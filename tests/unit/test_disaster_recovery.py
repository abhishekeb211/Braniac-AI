import os
import pytest
from unittest.mock import MagicMock, patch
from datetime import datetime, timezone, timedelta
from cryptography.fernet import Fernet

from scripts.db_backup import derive_encryption_key, apply_retention_policy
from scripts.db_restore import derive_encryption_key as derive_restore_key

def test_key_derivation_and_symmetric_encryption():
    # Verify key derivation and encryption match consistently
    salt = os.urandom(16)
    
    with patch("config.settings.get_settings") as mock_settings:
        mock_sets = MagicMock()
        mock_sets.postgres_password = "super_secure_test_password"
        mock_settings.return_value = mock_sets
        
        backup_key = derive_encryption_key(salt)
        restore_key = derive_restore_key(salt)
        
        # Keys must match perfectly
        assert backup_key == restore_key
        
        # Symmetric check
        fernet_enc = Fernet(backup_key)
        fernet_dec = Fernet(restore_key)
        
        original_data = b"Research-grade market research platform backup"
        encrypted = fernet_enc.encrypt(original_data)
        decrypted = fernet_dec.decrypt(encrypted)
        
        assert decrypted == original_data


def test_backup_retention_policy():
    mock_s3 = MagicMock()
    
    # Mocking two files: one fresh, one stale (older than 30 days)
    now = datetime.now(timezone.utc)
    mock_s3.get_paginator.return_value.paginate.return_value = [
        {
            "Contents": [
                {
                    "Key": "backups/fresh_backup.sql.gz.enc",
                    "LastModified": now - timedelta(days=5)
                },
                {
                    "Key": "backups/stale_backup.sql.gz.enc",
                    "LastModified": now - timedelta(days=35)
                }
            ]
        }
    ]
    
    # Run policy
    apply_retention_policy(mock_s3)
    
    # Assert delete_object was called for the stale backup, but NOT for the fresh backup
    mock_s3.delete_object.assert_called_once_with(
        Bucket=mock_s3.delete_object.call_args[1].get("Bucket"),
        Key="backups/stale_backup.sql.gz.enc"
    )
