"""Cửa công khai để gửi thông báo qua email."""

from collections.abc import Mapping
from functools import lru_cache

from app.modules.notification.services import email as email_service


@lru_cache(maxsize=1)
def _email_service() -> email_service.EmailService:
    return email_service.EmailService()


async def send_email(to: str, template: str, data: Mapping[str, object]) -> None:
    await _email_service().send(to, template, data)
