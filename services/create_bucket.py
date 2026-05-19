import boto3
from botocore.client import Config
from config.settings import get_settings

def create_bucket():
    settings = get_settings()
    # Resolve endpoint - inside container, settings.minio_endpoint is 'minio:9000'
    endpoint = "http://" + settings.minio_endpoint
    print(f"Connecting to MinIO at {endpoint}...")
    
    s3 = boto3.resource(
        's3',
        endpoint_url=endpoint,
        aws_access_key_id=settings.minio_access_key,
        aws_secret_access_key=settings.minio_secret_key,
        config=Config(signature_version='s3v4'),
        region_name='us-east-1'
    )
    
    bucket_name = settings.minio_bucket
    bucket = s3.Bucket(bucket_name)
    
    try:
        bucket.meta.client.head_bucket(Bucket=bucket_name)
        print(f"Bucket '{bucket_name}' already exists!")
    except Exception as e:
        print(f"Bucket '{bucket_name}' does not exist. Creating... Details: {e}")
        try:
            s3.create_bucket(Bucket=bucket_name)
            print(f"Bucket '{bucket_name}' created successfully!")
        except Exception as create_err:
            print(f"Failed to create bucket: {create_err}")

if __name__ == "__main__":
    create_bucket()
