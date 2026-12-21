"""Kiểm thử phục hồi phát hành hóa đơn COD (UC-26 AC-5–AC-7)."""

import asyncio
from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import text

from app.modules.ordering import jobs
from app.modules.ordering.services import invoice_jobs, shipping_status


def test_uc26_invoice_failure_keeps_cod_paid_and_worker_retries(pr25, monkeypatch):
    customer = pr25.customer()
    code = "".join(ch for ch in uuid4().hex.upper() if ch in "0123456789ABCDEF")[:8]
    key = pr25.sql(
        '''
        INSERT INTO ordering."order" (
            order_code, order_account_key, order_payment_key, order_customer_name,
            order_customer_phone_number, order_customer_house_number, order_customer_ward,
            order_customer_city, order_shipping_fee, order_total_price, order_status
        )
        SELECT $1, $2, payment_key, 'Khách COD', '0900000000', '1 Đường A',
            'Phường A', 'TP. HCM', 12000, 12000, 'SHIPPING'
        FROM ordering.payment WHERE payment_name = 'COD'
        RETURNING order_key
        ''',
        code, customer.key,
    )[0][0]

    async def fail_invoice_insert(db, order, snapshot):
        await db.exec(text("SELECT 1 / 0"))

    async def deliver():
        async with pr25.sessions() as db:
            return await shipping_status.update_shipping_status(db, code, "delivered")

    def history():
        return [tuple(row) for row in pr25.sql(
            '''
            SELECT order_status_history_from_value, order_status_history_to_value
            FROM ordering.order_status_history WHERE order_status_history_order_key = $1
            ''', key,
        )]

    async def retry_after_restart():
        monkeypatch.setattr(jobs, "_INVOICE_POLL_SECONDS", 0.01)
        workers = [jobs.start_invoice_job(pr25.sessions) for _ in range(2)]
        try:
            async with asyncio.timeout(5):
                async with pr25.sessions() as db:
                    while True:
                        async with db.begin():
                            result = await db.exec(
                                text("SELECT NOT EXISTS (SELECT 1 FROM ordering.invoice_job WHERE invoice_job_order_key = :key)"),
                                params={"key": key},
                            )
                            if result.scalar_one():
                                break
                        await asyncio.sleep(0.01)
        finally:
            for worker in workers:
                worker.cancel()
            await asyncio.gather(*workers, return_exceptions=True)

    try:
        with monkeypatch.context() as config:
            config.setattr(invoice_jobs.invoice_repository, "create_a_invoice", fail_invoice_insert)
            assert asyncio.run(deliver()) == "Giao thành công"

        assert tuple(pr25.sql(
            'SELECT order_status, order_payment_status FROM ordering."order" WHERE order_key = $1', key,
        )[0]) == ("DELIVERED", "PAID")
        assert history() == [("SHIPPING", "DELIVERED")]
        assert not pr25.sql("SELECT invoice_key FROM ordering.invoice WHERE invoice_order_key = $1", key)
        retry_at = pr25.sql(
            "SELECT invoice_job_retry_at FROM ordering.invoice_job WHERE invoice_job_order_key = $1", key,
        )[0][0]
        assert retry_at > datetime.now(UTC)

        pr25.sql(
            "UPDATE ordering.invoice_job SET invoice_job_retry_at = now() WHERE invoice_job_order_key = $1", key,
        )
        asyncio.run(retry_after_restart())
        invoices = pr25.sql(
            """SELECT invoice_key, invoice_snapshot_json->>'payment_status' AS payment_status
            FROM ordering.invoice WHERE invoice_order_key = $1""", key,
        )
        assert len(invoices) == 1 and invoices[0]["payment_status"] == "PAID"
        assert not pr25.sql("SELECT 1 FROM ordering.invoice_job WHERE invoice_job_order_key = $1", key)

        pr25.sql("INSERT INTO ordering.invoice_job (invoice_job_order_key) VALUES ($1)", key)
        asyncio.run(retry_after_restart())
        assert pr25.sql(
            "SELECT invoice_key FROM ordering.invoice WHERE invoice_order_key = $1", key,
        )[0][0] == invoices[0]["invoice_key"]
        assert history() == [("SHIPPING", "DELIVERED")]
    finally:
        pr25.sql("DELETE FROM ordering.invoice WHERE invoice_order_key = $1", key)
        pr25.sql('DELETE FROM ordering."order" WHERE order_key = $1', key)
