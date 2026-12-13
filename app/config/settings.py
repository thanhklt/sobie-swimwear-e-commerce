"""Nạp và kiểm tra cấu hình từ biến môi trường (pydantic-settings).

Biến môi trường: xem .env.example.
Cấu hình cửa hàng hard-code (hotline, Zalo, người gửi, tài khoản nhận chuyển khoản,
ngưỡng tồn kho thấp) đặt ở đây hoặc trong module dùng nó, không sửa trên hệ thống (BR).
"""

from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Job update 10 phut lan
    TOP_SELLERS_JOB_ENABLED: bool
    
    # database settings
    DATABASE_URL: str

    # token settinsg
    SECRET_KEY: str

    SHIPPING_FEE: str
    SHIPPING_MOCK_TOKEN: str = Field(default="", repr=False)
    # Địa chỉ dịch vụ vận chuyển GHTK (ví dụ http://127.0.0.1:8001) để đẩy đơn bàn giao/hủy đơn.
    SHIPPING_CARRIER_BASE_URL: str = ""
    SEPAY_API_KEY: str
    # Bật khi có webhook SePay (UC-25).
    QR_PAYMENT_ENABLED: bool = False
    
    # Tài khoản nhận VietQR (UC-20) — demo an toàn [GD]
    VIETQR_BANK_ID: str = "970422"
    VIETQR_ACCOUNT_NO: str = "0123456789"
    VIETQR_ACCOUNT_NAME: str = "SOBIE SWIMWEAR"

    REDIS_URL: str = ""
    SMTP_HOST: str = ""
    SMTP_PORT: int = Field(default=587, ge=1, le=65535)
    SMTP_SECURITY: Literal["starttls", "ssl"] = "starttls"
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = Field(default="", repr=False)
    SMTP_FROM: str = ""
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = Field(default="", repr=False)
    GOOGLE_REDIRECT_URI: str = ""
    ALLOWED_ORIGINS: str = ""

    R2_BUCKET: str = ""
    R2_ENDPOINT: str = ""
    R2_ACCESS_KEY_ID: str = Field(default="", repr=False)
    R2_SECRET_ACCESS_KEY: str = Field(default="", repr=False)
    R2_PUBLIC_BASE_URL: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
    )


Config = Settings()
