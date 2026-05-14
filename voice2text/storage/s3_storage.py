"""
AWS S3 storage adapter.

Inherits the compression + presigned-URL pattern from api-catatrack:
  - Audio is gzip-compressed before upload (ContentEncoding: gzip).
  - Presigned URLs expire in S3_PRESIGNED_URL_EXPIRATION seconds (default 3600).
  - Boto3 is configured with SigV4 (required for many regions).
"""
from __future__ import annotations

import gzip
from typing import Optional

import boto3
from botocore.config import Config as BotoConfig
from botocore.exceptions import ClientError

from ..config import (
    AWS_ACCESS_KEY_ID,
    AWS_REGION,
    AWS_SECRET_ACCESS_KEY,
    S3_BUCKET_NAME,
    S3_PRESIGNED_URL_EXPIRATION,
)
from .base import BaseStorage, StoredFile


class S3Storage(BaseStorage):
    """Stores audio files in an AWS S3 bucket."""

    def __init__(self) -> None:
        if not AWS_ACCESS_KEY_ID or not AWS_SECRET_ACCESS_KEY:
            raise EnvironmentError(
                "S3 storage requires AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY."
            )
        self._client = boto3.client(
            "s3",
            aws_access_key_id=AWS_ACCESS_KEY_ID,
            aws_secret_access_key=AWS_SECRET_ACCESS_KEY,
            region_name=AWS_REGION,
            config=BotoConfig(signature_version="s3v4"),
        )
        self._bucket = S3_BUCKET_NAME

    # ------------------------------------------------------------------
    def upload(
        self,
        data: bytes,
        key: str,
        content_type: str,
        compress: bool = True,
    ) -> StoredFile:
        body = data
        extra: dict = {"ContentType": content_type}

        if compress:
            body = gzip.compress(data)
            extra["ContentEncoding"] = "gzip"
            if not key.endswith(".gz"):
                key = key + ".gz"
            saving = 100 - len(body) * 100 // max(len(data), 1)
            print(
                f"[s3] Compressed {len(data)}B → {len(body)}B ({saving}% saved)"
            )

        self._client.put_object(
            Bucket=self._bucket,
            Key=key,
            Body=body,
            **extra,
        )
        url = f"https://{self._bucket}.s3.amazonaws.com/{key}"
        print(f"[s3] Uploaded: {url}")
        return StoredFile(key=key, url=url, size_bytes=len(body))

    # ------------------------------------------------------------------
    def delete(self, key: str) -> None:
        try:
            self._client.delete_object(Bucket=self._bucket, Key=key)
        except ClientError:
            pass

    # ------------------------------------------------------------------
    def presigned_url(self, key: str, expiration: int = S3_PRESIGNED_URL_EXPIRATION) -> Optional[str]:
        try:
            return self._client.generate_presigned_url(
                "get_object",
                Params={"Bucket": self._bucket, "Key": key},
                ExpiresIn=expiration,
            )
        except ClientError:
            return f"https://{self._bucket}.s3.amazonaws.com/{key}"
