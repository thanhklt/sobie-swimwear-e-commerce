"""Render mẫu email trước khi gửi qua SMTP."""

import re
from collections.abc import Mapping
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from app.modules.notification.services.smtp import send_message


_environment = Environment(
    loader=FileSystemLoader(Path(__file__).parents[1] / "templates" / "email"),
    autoescape=False,
    undefined=StrictUndefined,
    keep_trailing_newline=False,
)


def render_email(template: str, data: Mapping[str, object]) -> tuple[str, str]:
    if not re.fullmatch(r"[a-z0-9_]+", template):
        raise ValueError("Invalid email template name")
    subject = _environment.get_template(f"{template}.subject.txt").render(data).strip()
    if "\n" in subject or "\r" in subject:
        raise ValueError("Email subject must be a single line")
    body = _environment.get_template(f"{template}.body.txt").render(data)
    return subject, body


async def send(to: str, template: str, data: Mapping[str, object]) -> None:
    subject, body = render_email(template, data)
    await send_message(to, subject, body)
