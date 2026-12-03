"""Các lớp SQLModel ORM cho schema promotion (AGENTS.md Mục 3)."""

from .promotion import Promotion
from .subtypes import CodePromotion, OrderPromotion, ProductPromotion

__all__ = [
    "CodePromotion",
    "OrderPromotion",
    "ProductPromotion",
    "Promotion",
]
