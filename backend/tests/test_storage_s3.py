import os
from urllib.parse import urlparse
from uuid import uuid4

import boto3
import pytest
from botocore.stub import Stubber

from app.infrastructure.config import Settings
from app.infrastructure.storage import S3DocumentStorage
from app.application.errors import ProcessingError


def test_s3_adapter_uses_private_bucket_and_immutable_original():
    client = boto3.client("s3", region_name="us-east-1", aws_access_key_id="test", aws_secret_access_key="test")
    settings = Settings(_env_file=None, s3_bucket="procureai-test")
    storage = S3DocumentStorage(settings, client=client)
    key = "a" * 32
    with Stubber(client) as stub:
        stub.add_client_error("head_bucket", service_error_code="404", http_status_code=404,
                              expected_params={"Bucket": "procureai-test"})
        stub.add_response("create_bucket", {}, {"Bucket": "procureai-test"})
        stub.add_response("put_object", {}, {"Bucket": "procureai-test", "Key": key, "Body": b"original",
                                             "ContentType": "text/plain", "IfNoneMatch": "*"})
        storage.put(key, b"original", "text/plain")
        stub.assert_no_pending_responses()


@pytest.mark.storage_integration
def test_minio_real_roundtrip():
    endpoint = os.environ.get("S3_TEST_ENDPOINT")
    if not endpoint:
        pytest.skip("MinIO opcional: definir S3_TEST_ENDPOINT para verificar un servicio real")
    assert urlparse(endpoint).hostname in ("127.0.0.1", "localhost"), "Solo se admite MinIO local de pruebas"
    settings = Settings(_env_file=None, s3_endpoint_url=endpoint, s3_bucket=f"procureai-test-{uuid4().hex}")
    storage = S3DocumentStorage(settings)
    key = uuid4().hex
    try:
        storage.put(key, b"original TXT", "text/plain")
        assert storage.get(key) == b"original TXT"
        with pytest.raises(ProcessingError):
            storage.put(key, b"overwrite", "text/plain")
        assert storage.get(key) == b"original TXT"
    finally:
        storage.delete(key)
        storage.client.delete_bucket(Bucket=settings.s3_bucket)
