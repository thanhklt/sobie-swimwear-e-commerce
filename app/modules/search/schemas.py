from dataclasses import dataclass

from pydantic import BaseModel, field_validator


class GlobalSearchQuery(BaseModel):
    q: str = ""

    @field_validator("q")
    @classmethod
    def normalize(cls, value: str) -> str:
        return "" if "\x00" in value else " ".join(value.split())[:100].rstrip()


@dataclass(frozen=True)
class SearchGroup:
    kind: str
    label: str
    route: str
    rows: list[dict]
    total: int
