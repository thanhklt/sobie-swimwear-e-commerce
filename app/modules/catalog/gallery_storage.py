"""Kiểm tra ảnh sản phẩm và quản lý các object Gallery trên Cloudflare R2."""

import asyncio
import logging
import re
from collections.abc import Iterable
from dataclasses import dataclass
from functools import lru_cache
from os import SEEK_END
from urllib.parse import urlsplit
from uuid import uuid4

import boto3
from botocore.config import Config as S3Config
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import UploadFile
from PIL import Image

from app.config.settings import Config

from .schemas import CatalogError

_logger = logging.getLogger(__name__)
_MAX_IMAGE_BYTES = 5 * 1024 * 1024
_FORMATS = {"JPEG": ("jpg", "image/jpeg"), "PNG": ("png", "image/png"), "WEBP": ("webp", "image/webp")}
_OBJECT_KEY = re.compile(r"product-image/SP-[0-9]{4}/[0-9a-f]{32}\.(jpg|png|webp)")
_OWNER = "sobie-product-gallery"


@dataclass(frozen=True)
class GalleryImage:
    upload: UploadFile
    size: int
    extension: str
    content_type: str


def _inspect_image(upload: UploadFile) -> GalleryImage:
    label = f"Ảnh {upload.filename}"
    file = upload.file
    size = file.seek(0, SEEK_END)
    file.seek(0)
    if size > _MAX_IMAGE_BYTES:
        raise CatalogError(f"{label} vượt quá 5 MB.")
    try:
        with Image.open(file, formats=list(_FORMATS)) as image:
            extension, content_type = _FORMATS[image.format]
            image.load()
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        raise CatalogError(f"{label} không phải ảnh JPEG, PNG hoặc WebP hợp lệ.") from None
    file.seek(0)
    return GalleryImage(upload, size, extension, content_type)


async def validate_images(uploads: Iterable[UploadFile]) -> list[GalleryImage]:
    return [await asyncio.to_thread(_inspect_image, upload) for upload in uploads]


@lru_cache(maxsize=1)
def _r2_client():
    if not all((Config.R2_BUCKET, Config.R2_ENDPOINT, Config.R2_ACCESS_KEY_ID, Config.R2_SECRET_ACCESS_KEY)):
        raise CatalogError("Chưa cấu hình kho ảnh Cloudflare R2.", 503)
    return boto3.client(
        "s3",
        endpoint_url=Config.R2_ENDPOINT,
        aws_access_key_id=Config.R2_ACCESS_KEY_ID,
        aws_secret_access_key=Config.R2_SECRET_ACCESS_KEY,
        region_name="auto",
        config=S3Config(connect_timeout=3, read_timeout=10, retries={"total_max_attempts": 2, "mode": "standard"}),
    )


def _put_object(image: GalleryImage, key: str, write_id: str) -> None:
    _r2_client().put_object(
        Bucket=Config.R2_BUCKET,
        Key=key,
        Body=image.upload.file,
        ContentLength=image.size,
        ContentType=image.content_type,
        IfNoneMatch="*",
        Metadata={"owner": _OWNER, "write-id": write_id},
    )


async def upload_images(
    product_id: str, images: list[GalleryImage], attempted: dict[str, str],
) -> list[str]:
    if not images:
        return []
    base_url = Config.R2_PUBLIC_BASE_URL.rstrip("/")
    try:
        base = urlsplit(base_url)
    except ValueError:
        raise CatalogError("URL công khai của kho ảnh Cloudflare R2 không hợp lệ.", 503) from None
    if base.scheme != "https" or not base.hostname or base.username is not None or base.query or base.fragment:
        raise CatalogError("Chưa cấu hình URL công khai hợp lệ cho kho ảnh Cloudflare R2.", 503)

    urls = []
    for image in images:
        key = f"product-image/{product_id}/{uuid4().hex}.{image.extension}"
        url = f"{base_url}/{key}"
        if len(url) > 500:
            raise CatalogError("URL kho ảnh Cloudflare R2 vượt giới hạn lưu trữ.", 503)
        write_id = uuid4().hex
        attempted[url] = write_id
        upload = asyncio.create_task(asyncio.to_thread(_put_object, image, key, write_id))
        try:
            await asyncio.shield(upload)
        except asyncio.CancelledError:
            # Giữ tệp mở đến khi SDK dừng đọc trước khi FormData đóng.
            try:
                await upload
            except (BotoCoreError, ClientError, CatalogError):
                _logger.warning("Tải ảnh R2 bị gián đoạn tại %s", key)
            raise
        except (BotoCoreError, ClientError):
            _logger.warning("Không thể tải ảnh Gallery lên R2 tại %s", key)
            raise CatalogError(f"Không thể tải ảnh {image.upload.filename} lên R2, vui lòng thử lại.", 503) from None
        urls.append(url)
    return urls


def is_managed_url(url: str) -> bool:
    base = Config.R2_PUBLIC_BASE_URL.rstrip("/")
    return bool(base and url.startswith(base + "/") and _OBJECT_KEY.fullmatch(url.removeprefix(base + "/")))


def _delete_owned(url: str, write_id: str | None) -> None:
    key = url.removeprefix(Config.R2_PUBLIC_BASE_URL.rstrip("/") + "/")
    client = _r2_client()
    try:
        metadata = client.head_object(Bucket=Config.R2_BUCKET, Key=key).get("Metadata", {})
    except ClientError as exc:
        if exc.response["Error"]["Code"] in {"404", "NoSuchKey", "NotFound"}:
            return
        raise
    if metadata.get("owner") == _OWNER and (write_id is None or metadata.get("write-id") == write_id):
        client.delete_object(Bucket=Config.R2_BUCKET, Key=key)


async def delete_owned_image(url: str, write_id: str | None) -> None:
    if not is_managed_url(url):
        return
    try:
        await asyncio.to_thread(_delete_owned, url, write_id)
    except (BotoCoreError, ClientError, CatalogError):
        _logger.warning("Không thể dọn ảnh Gallery trên R2 tại %s", url)
