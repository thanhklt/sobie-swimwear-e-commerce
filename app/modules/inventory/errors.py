"""Ngoại lệ nghiệp vụ của inventory."""


class InventoryError(Exception):
    def __init__(self, message: str, *, status_code: int = 400, field_errors: dict[str, str] | None = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.field_errors = field_errors or {}
