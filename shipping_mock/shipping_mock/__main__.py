"""Chạy Shipping Simulator: ``python -m shipping_mock``.

Cổng lấy từ ``SHIPPING_MOCK_PORT`` (mặc định 8001) nên không trùng cổng 8000 của Sobie.
"""

import uvicorn

from .main import Settings


def main() -> None:
    uvicorn.run("shipping_mock.main:app", host="127.0.0.1", port=Settings().shipping_mock_port)


if __name__ == "__main__":
    main()
