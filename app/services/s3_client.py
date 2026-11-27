import boto3
from botocore.exceptions import ClientError
from flask import current_app


def _get_client():
    return boto3.client(
        's3',
        region_name=current_app.config['S3_REGION'],
        aws_access_key_id=current_app.config['S3_ACCESS_KEY'],
        aws_secret_access_key=current_app.config['S3_SECRET_KEY'],
        endpoint_url=current_app.config.get('S3_ENDPOINT_URL'),
    )


def upload_file(file_obj, key: str, content_type: str = 'application/octet-stream') -> str:
    """
    Upload a file-like object to S3.
    Returns the public URL of the uploaded file.
    key should be a path like 'logos/42_1234567890.png'
    """
    client = _get_client()
    bucket = current_app.config['S3_BUCKET_NAME']

    client.upload_fileobj(
        file_obj,
        bucket,
        key,
        ExtraArgs={
            'ContentType': content_type,
            'ACL': 'public-read',
        }
    )

    endpoint = current_app.config.get('S3_ENDPOINT_URL')
    if endpoint:
        url = f'{endpoint.rstrip("/")}/{bucket}/{key}'
    else:
        region = current_app.config['S3_REGION']
        url = f'https://{bucket}.s3.{region}.amazonaws.com/{key}'

    return url


def delete_file(key: str) -> bool:
    """Delete a file from S3 by key. Returns True on success."""
    try:
        client = _get_client()
        client.delete_object(Bucket=current_app.config['S3_BUCKET_NAME'], Key=key)
        return True
    except ClientError:
        return False
