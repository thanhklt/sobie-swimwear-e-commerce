"""Cửa công khai để gửi thông báo qua email."""

from collections.abc import Mapping

from app.modules.notification.services import email as email_service


async def send_email(to: str, template: str, data: Mapping[str, object]) -> None:
    await email_service.send(to, template, data)
