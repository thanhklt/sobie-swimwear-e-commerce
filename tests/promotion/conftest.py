"""Giữ app.state.session_factory ổn định khi chạy nhiều test dùng fixture pr25 trong cùng phiên pytest."""

import pytest


@pytest.fixture(autouse=True)
def _restore_app_state_session_factory():
    from app.database.engine import session_factory
    from app.main import app

    if not hasattr(app.state, "session_factory"):
        app.state.session_factory = session_factory
    yield
    if not hasattr(app.state, "session_factory"):
        app.state.session_factory = session_factory
