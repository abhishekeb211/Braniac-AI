import os

def verify_ssl_config() -> bool:
    """Verify local certificate pathways exist and contain valid SSL headers."""
    # Resolve standard certs location relative to project root
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    cert_path = os.path.join(base_dir, "services", "nginx", "certs", "localhost.crt")
    key_path = os.path.join(base_dir, "services", "nginx", "certs", "localhost.key")
    
    if not os.path.exists(cert_path) or not os.path.exists(key_path):
        return False
        
    try:
        with open(cert_path, "r", encoding="utf-8") as f:
            cert_content = f.read()
            if "-----BEGIN CERTIFICATE-----" not in cert_content:
                return False
                
        with open(key_path, "r", encoding="utf-8") as f:
            key_content = f.read()
            if "-----BEGIN PRIVATE KEY-----" not in key_content and "-----BEGIN RSA PRIVATE KEY-----" not in key_content:
                return False
                
        return True
    except Exception:
        return False
