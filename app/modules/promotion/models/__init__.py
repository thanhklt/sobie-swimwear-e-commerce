"""Các lớp SQLModel ORM cho schema promotion (AGENTS.md Mục 3)."""

from .campaign import Campaign
from .promotion import Promotion
from .subtypes import CodePromotion, OrderPromotion, ProductPromotion

__all__ = [
    "Campaign",
    "CodePromotion",
    "OrderPromotion",
    "ProductPromotion",
    "Promotion",
]
