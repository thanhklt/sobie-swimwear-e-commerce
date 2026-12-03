"""Dữ liệu tổng hợp của module reporting."""

from pydantic import BaseModel, ConfigDict, Field


class TopSeller(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product_id: str = Field(pattern=r"^SP-[0-9]{4}$")
    quantity: int = Field(gt=0, strict=True)
