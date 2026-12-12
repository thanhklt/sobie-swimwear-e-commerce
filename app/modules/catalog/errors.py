"""Lỗi nghiệp vụ catalog."""


class CatalogError(Exception):
    def __init__(self, message: str, status: int = 400, *, errors: dict[str, str] | None = None):
        super().__init__(message)
        self.message = message
        self.status = status
        self.errors = errors or {}
