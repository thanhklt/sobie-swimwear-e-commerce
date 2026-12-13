"""Cấp mã tự nhiên cho nhà cung cấp và phiếu nhập."""

from sqlalchemy import Sequence
from sqlalchemy.exc import DBAPIError
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession


async def _allocate_code(db: AsyncSession, sequence: Sequence, prefix: str, error: str) -> str:
    try:
        number = (await db.exec(select(sequence.next_value()))).one()
    except DBAPIError as exc:
        if getattr(exc.orig, "sqlstate", None) == "2200H":
            raise ValueError(error) from exc
        raise
    return f"{prefix}-{number:04d}"
