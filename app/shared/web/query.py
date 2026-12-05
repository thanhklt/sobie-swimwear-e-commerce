"""Chuẩn hóa tham số phân trang storefront."""

import re
from typing import Annotated

from pydantic import BeforeValidator


def storefront_page_number(value: object) -> int:
    if isinstance(value, str) and re.fullmatch(r"[0-9]+", value):
        try:
            value = int(value)
        except ValueError:
            return 1
    return max(value, 1) if type(value) is int else 1


StorefrontPageNumber = Annotated[int, BeforeValidator(storefront_page_number)]
