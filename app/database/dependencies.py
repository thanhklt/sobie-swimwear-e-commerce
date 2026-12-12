"""Session factory dùng chung cho các router FastAPI."""

from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import async_sessionmaker
from sqlmodel.ext.asyncio.session import AsyncSession


def get_session_factory(request: Request) -> async_sessionmaker[AsyncSession]:
    return request.app.state.session_factory


SessionFactoryDep = Annotated[async_sessionmaker[AsyncSession], Depends(get_session_factory)]


def default_session() -> AsyncSession:
    """Mở session cho lời gọi ngoài request không có session sẵn."""
    from app.database.engine import session_factory

    return session_factory()
