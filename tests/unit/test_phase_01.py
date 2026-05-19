import yaml
import os

def test_docker_compose_network_isolation():
    compose_path = os.path.join(os.path.dirname(__file__), "..", "..", "docker-compose.yml")
    assert os.path.exists(compose_path), f"docker-compose.yml not found at {compose_path}"
    
    with open(compose_path, "r", encoding="utf-8") as f:
        compose_data = yaml.safe_load(f)
        
    assert "networks" in compose_data, "Networks section missing from docker-compose.yml"
    networks = compose_data["networks"]
    
    # 1. Assert custom bridge networks exist
    assert "private-network" in networks, "private-network missing from networks"
    assert "public-network" in networks, "public-network missing from networks"
    
    # 2. Assert drivers are bridge
    assert networks["private-network"].get("driver") == "bridge"
    assert networks["public-network"].get("driver") == "bridge"
    
    # 3. Assert subnet definitions match Phase 1 requirements
    private_ipam = networks["private-network"].get("ipam", {})
    private_config = private_ipam.get("config", [{}])
    assert private_config[0].get("subnet") in ("172.20.0.0/16", "172.28.0.0/16"), "private-network subnet must be 172.20.0.0/16 or 172.28.0.0/16"
    
    public_ipam = networks["public-network"].get("ipam", {})
    public_config = public_ipam.get("config", [{}])
    assert public_config[0].get("subnet") == "172.21.0.0/16", "public-network subnet must be 172.21.0.0/16"
    
    # 4. Assert isolation rules for datastores and services
    services = compose_data.get("services", {})
    
    # Databases should only be in the private network
    assert "postgres" in services
    assert services["postgres"].get("networks") == ["private-network"]
    
    assert "redis" in services
    assert services["redis"].get("networks") == ["private-network"]
    
    # MLflow and MinIO should be private
    assert "minio" in services
    assert services["minio"].get("networks") == ["private-network"]
    
    assert "mlflow" in services
    assert services["mlflow"].get("networks") == ["private-network"]
    
    # Celery beat and worker should be private
    assert "celery-worker" in services
    assert services["celery-worker"].get("networks") == ["private-network"]
    
    assert "celery-beat" in services
    assert services["celery-beat"].get("networks") == ["private-network"]
    
    # API acts as a gateway and connects to both networks
    assert "api" in services
    assert set(services["api"].get("networks")) == {"private-network", "public-network"}
    
    # Frontend only has public access
    assert "frontend" in services
    assert services["frontend"].get("networks") == ["public-network"]
