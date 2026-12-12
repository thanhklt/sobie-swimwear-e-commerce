"""Model Pydantic dùng chung cho response, không mang nghiệp vụ."""

from pydantic import BaseModel


class ErrorMessage(BaseModel):
    """Body lỗi JSON chung: {"message": "..."}."""

    message: str
