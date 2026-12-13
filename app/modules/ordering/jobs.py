"""Tác vụ định kỳ của module ordering.

- UC-24: tự hủy đơn QR "Chưa xử lý", "Chưa thanh toán" quá 24 giờ kể từ lúc đặt;
  cộng lại tồn kho và hoàn lượt khuyến mãi trong cùng transaction.
"""


import asyncio
import logging

from .services import invoice_jobs


logger = logging.getLogger(__name__)
_INVOICE_POLL_SECONDS = 5


def start_invoice_job(session_factory) -> asyncio.Task[None]:
    async def run() -> None:
        while True:
            await asyncio.sleep(_INVOICE_POLL_SECONDS)
            try:
                async with session_factory() as db:
                    while await invoice_jobs.process_pending_invoice(db):
                        pass
            except Exception:
                logger.exception("Could not process pending invoice tasks")

    return asyncio.create_task(run(), name="issue-delivery-invoices")
