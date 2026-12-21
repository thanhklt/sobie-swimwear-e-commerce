"""Nghiệm thu Chiến dịch khuyến mãi (promotion.campaign) trên Portal, Giỏ hàng, Checkout và Hủy đơn (UC-28..31)."""

import re
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock
from urllib.parse import urlencode
from uuid import uuid4

from app.main import app
from app.modules.promotion.routers import _portal
from app.modules.promotion.services import campaigns as campaign_service


_SHIPPING = {
    "name": "Khách kiểm thử chiến dịch",
    "phone": "0912345678",
    "house_number": "12 Nguyễn Huệ",
    "ward": "Bến Nghé",
    "city": "TP.HCM",
}


def _quote_fields(html: str) -> dict[str, str]:
    fields = dict(
        re.findall(
            r'name="(quote_token|quoted_subtotal|quoted_discount|quoted_source)" value="([^"]*)"',
            html,
        )
    )
    assert len(fields) == 4 and fields["quote_token"], html
    return fields


# UC-28..30: Muốn tạo khuyến mãi bắt buộc tạo chiến dịch trước; 1 chiến dịch chứa đủ 3 loại KM
# và cho phép cùng 1 sản phẩm ở 2 chiến dịch không chồng lấn thời gian.
def test_campaign_lifecycle_three_promotion_types_overlap_and_stop(pr25, monkeypatch):
    monkeypatch.setitem(app.dependency_overrides, _portal._employee_only, lambda: None)
    inv_products = AsyncMock()
    inv_vouchers = AsyncMock()
    monkeypatch.setattr(campaign_service.catalog, "invalidate_product_list", inv_products)
    monkeypatch.setattr(campaign_service.catalog, "invalidate_home_vouchers", inv_vouchers)

    staff = pr25.client()
    product = pr25.product(variants=(("M", 200_000, 5),))
    today = datetime.now(UTC).astimezone().date()
    created_campaigns: list[str] = []

    try:
        # 1. Validate chiến dịch lỗi trước khi lưu
        bad_val = staff.post(
            "/api/v1/portal/promotion/campaigns/validate",
            headers=pr25.origin,
            data={
                "campaign_name": "",
                "budget_amount": "-500",
                "start_date": (today + timedelta(days=5)).isoformat(),
                "end_date": (today + timedelta(days=2)).isoformat(),
            },
        )
        assert bad_val.status_code == 422
        assert set(bad_val.json()["errors"]) == {"campaign_name", "budget_amount", "end_date"}

        good_val = staff.post(
            "/api/v1/portal/promotion/campaigns/validate",
            headers=pr25.origin,
            data={
                "campaign_name": "Chiến dịch Hè Sôi Động",
                "budget_amount": "5000000",
                "start_date": (today - timedelta(days=1)).isoformat(),
                "end_date": (today + timedelta(days=4)).isoformat(),
            },
        )
        assert good_val.status_code == 200
        assert good_val.json() == {"valid": True}

        # 2. Tạo 3 chiến dịch: C1 đang hiệu lực, C2 chồng lấn lịch với C1, C3 tương lai không chồng lấn
        def make_campaign(name: str, budget: int, start_offset: int, end_offset: int) -> str:
            res = staff.post(
                "/portal/promotion/campaigns/new",
                headers={**pr25.origin, "Accept": "application/json"},
                data={
                    "campaign_name": name,
                    "campaign_description": f"Mô tả {name}",
                    "budget_amount": str(budget),
                    "start_date": (today + timedelta(days=start_offset)).isoformat(),
                    "end_date": (today + timedelta(days=end_offset)).isoformat(),
                },
            )
            assert res.status_code == 200, res.text
            cid = res.json()["campaign_id"]
            assert cid.startswith("CD-")
            created_campaigns.append(cid)
            return cid

        c1_id = make_campaign("Chiến dịch Hè Đợt 1", 5_000_000, -1, 4)
        c2_overlap_id = make_campaign("Chiến dịch Trùng Lịch", 3_000_000, 2, 7)
        c3_future_id = make_campaign("Chiến dịch Thu Không Trùng", 4_000_000, 10, 15)

        # 3. Không truyền campaign_id -> bị từ chối khi tạo khuyến mãi
        no_camp = staff.post(
            "/api/v1/portal/promotion/promotions/validate",
            headers=pr25.origin,
            data={"promotion_type": "ORDER", "discount_percentage": "10", "threshold_price": "100000", "quantity": "5"},
        )
        assert no_camp.status_code == 422
        assert "campaign_id" in no_camp.json()["errors"]

        # 4. Trong chiến dịch C1, tạo đủ cả 3 loại: PRODUCT, ORDER, CODE
        res_prod = staff.post(
            "/portal/promotion/promotions/new",
            headers={**pr25.origin, "Accept": "application/json", "Content-Type": "application/x-www-form-urlencoded"},
            content=urlencode(
                {
                    "campaign_id": c1_id,
                    "promotion_type": "PRODUCT",
                    "product_batch": "1",
                    "product_id": [product.id],
                    "discount_percentage": "10",
                },
                doseq=True,
            ),
        )
        assert res_prod.status_code == 200, res_prod.text

        res_order = staff.post(
            "/portal/promotion/promotions/new",
            headers=pr25.origin,
            data={
                "campaign_id": c1_id,
                "promotion_type": "ORDER",
                "discount_percentage": "5",
                "threshold_price": "200000",
                "quantity": "20",
            },
        )
        assert res_order.status_code == 303

        voucher_code = f"CAMP-{uuid4().hex[:8].upper()}"
        res_code = staff.post(
            "/portal/promotion/promotions/new",
            headers=pr25.origin,
            data={
                "campaign_id": c1_id,
                "promotion_type": "CODE",
                "code": voucher_code,
                "discount_percentage": "15",
                "threshold_price": "100000",
                "quantity": "10",
            },
        )
        assert res_code.status_code == 303

        # Kiểm tra trang quản trị lọc theo chiến dịch C1 hiển thị đủ 3 chương trình kế thừa thời gian chiến dịch
        list_json = staff.get(
            f"/portal/promotion/promotions?campaign={c1_id}",
            headers={"Accept": "application/json"},
        ).json()
        assert {p["promotion_type"] for p in list_json["promotions"]} == {"PRODUCT", "ORDER", "CODE"}
        assert all(p["campaign_id"] == c1_id for p in list_json["promotions"])

        # 5. Cùng sản phẩm thêm vào C2 (chồng lấn thời gian với C1) -> 409 Conflict!
        overlap_res = staff.post(
            "/portal/promotion/promotions/new",
            headers={**pr25.origin, "Accept": "application/json", "Content-Type": "application/x-www-form-urlencoded"},
            content=urlencode(
                {
                    "campaign_id": c2_overlap_id,
                    "promotion_type": "PRODUCT",
                    "product_batch": "1",
                    "product_id": [product.id],
                    "discount_percentage": "20",
                },
                doseq=True,
            ),
        )
        assert overlap_res.status_code == 409
        assert product.id in overlap_res.json()["conflicts"]

        # 6. Cùng sản phẩm thêm vào C3 (KHÔNG chồng lấn thời gian với C1) -> 200 Thành công!
        non_overlap_res = staff.post(
            "/portal/promotion/promotions/new",
            headers={**pr25.origin, "Accept": "application/json", "Content-Type": "application/x-www-form-urlencoded"},
            content=urlencode(
                {
                    "campaign_id": c3_future_id,
                    "promotion_type": "PRODUCT",
                    "product_batch": "1",
                    "product_id": [product.id],
                    "discount_percentage": "25",
                },
                doseq=True,
            ),
        )
        assert non_overlap_res.status_code == 200, non_overlap_res.text
        c3_promos = staff.get(
            f"/portal/promotion/promotions?campaign={c3_future_id}",
            headers={"Accept": "application/json"},
        ).json()["promotions"]
        assert len(c3_promos) == 1 and c3_promos[0]["status"] == "Sắp diễn ra"

        # 7. Ngừng chiến dịch C1 -> tắt đồng thời chiến dịch C1 và cả 3 khuyến mãi con, xóa cache
        inv_products.reset_mock()
        inv_vouchers.reset_mock()
        stop_res = staff.post(f"/portal/promotion/campaigns/{c1_id}/end", headers=pr25.origin, data={})
        assert stop_res.status_code == 303
        inv_products.assert_awaited_once()
        inv_vouchers.assert_awaited_once()

        c1_after = staff.get(
            f"/portal/promotion/promotions?campaign={c1_id}",
            headers={"Accept": "application/json"},
        ).json()["promotions"]
        assert len(c1_after) == 3
        assert all(p["status"] == "Đã kết thúc" for p in c1_after)

        # Không thể thêm KM mới vào chiến dịch C1 đã ngừng
        after_stop = staff.post(
            "/api/v1/portal/promotion/promotions/validate",
            headers=pr25.origin,
            data={
                "campaign_id": c1_id,
                "promotion_type": "ORDER",
                "discount_percentage": "5",
                "threshold_price": "100000",
                "quantity": "5",
            },
        )
        assert after_stop.status_code == 422
        assert "campaign_id" in after_stop.json()["errors"]
    finally:
        if created_campaigns:
            pr25.sql(
                """
                DELETE FROM promotion.promotion
                WHERE promotion_campaign_key IN (
                    SELECT campaign_key FROM promotion.campaign WHERE campaign_id = ANY($1::text[])
                )
                """,
                created_campaigns,
            )
            pr25.sql("DELETE FROM promotion.campaign WHERE campaign_id = ANY($1::text[])", created_campaigns)


# UC-19 / UC-22 / UC-31: Đặt hàng COD trừ đúng tổng VND giảm (SP + Voucher) vào hạn mức chiến dịch,
# chặn vượt hạn mức ở đơn kế tiếp và hoàn lại đúng hạn mức VND khi khách hủy đơn.
def test_campaign_budget_deducted_on_checkout_blocks_overbudget_and_refunded_on_cancel(pr25, monkeypatch):
    monkeypatch.setitem(app.dependency_overrides, _portal._employee_only, lambda: None)
    staff = pr25.client()
    account = pr25.customer()
    shopper = pr25.client(account)
    product = pr25.product(variants=(("M", 300_000, 5),))
    variant_key = product.sizes["M"]
    today = datetime.now(UTC).astimezone().date()
    campaign_id = None

    try:
        # Tạo chiến dịch hạn mức 100.000 VND
        camp_res = staff.post(
            "/portal/promotion/campaigns/new",
            headers={**pr25.origin, "Accept": "application/json"},
            data={
                "campaign_name": "Chiến dịch Hạn Mức 100k",
                "budget_amount": "100000",
                "start_date": (today - timedelta(days=1)).isoformat(),
                "end_date": (today + timedelta(days=5)).isoformat(),
            },
        )
        assert camp_res.status_code == 200
        campaign_id = camp_res.json()["campaign_id"]

        # Thêm KM sản phẩm giảm 10% (300.000 -> 270.000, giảm 30.000) và Voucher giảm 20% (270.000 * 20% = 54.000)
        # Tổng giảm từ chiến dịch trên 1 đơn = 30.000 + 54.000 = 84.000 VND (<= 100.000 VND)
        assert staff.post(
            "/portal/promotion/promotions/new",
            headers={**pr25.origin, "Accept": "application/json", "Content-Type": "application/x-www-form-urlencoded"},
            content=urlencode(
                {
                    "campaign_id": campaign_id,
                    "promotion_type": "PRODUCT",
                    "product_batch": "1",
                    "product_id": [product.id],
                    "discount_percentage": "10",
                },
                doseq=True,
            ),
        ).status_code == 200

        voucher_code = f"BUDGET-{uuid4().hex[:6].upper()}"
        assert staff.post(
            "/portal/promotion/promotions/new",
            headers=pr25.origin,
            data={
                "campaign_id": campaign_id,
                "promotion_type": "CODE",
                "code": voucher_code,
                "discount_percentage": "20",
                "threshold_price": "0",
                "quantity": "10",
            },
        ).status_code == 303

        # Đơn 1: Khách thêm 1 sản phẩm và áp voucher -> tạm tính 270.000, giảm voucher 54.000, trừ chiến dịch 84.000
        assert shopper.post(
            "/api/v1/storefront/shopping/cart/items",
            headers=pr25.origin,
            json={"variant_key": str(variant_key), "quantity": 1},
        ).status_code == 200

        page1 = shopper.get(f"/checkout?voucher={voucher_code}")
        assert page1.status_code == 200
        fields1 = _quote_fields(page1.text)
        assert fields1["quoted_subtotal"] == "270000"
        assert fields1["quoted_discount"] == "54000"
        assert fields1["quoted_source"] == "CODE"

        placed1 = shopper.post(
            "/checkout/cod",
            headers=pr25.origin,
            data={**_SHIPPING, "voucher_code": voucher_code, **fields1},
        )
        assert placed1.status_code == 303, placed1.text
        order_code = placed1.headers["location"].rstrip("/").split("/")[-2]

        used_after_order = int(
            pr25.sql("SELECT campaign_used_amount FROM promotion.campaign WHERE campaign_id = $1", campaign_id)[0][0]
        )
        assert used_after_order == 84_000

        # Đơn 2: Chiến dịch chỉ còn 16.000 VND (< 30.000 giảm SP và < 60.000 giảm voucher) -> không còn được áp dụng!
        assert shopper.post(
            "/api/v1/storefront/shopping/cart/items",
            headers=pr25.origin,
            json={"variant_key": str(variant_key), "quantity": 1},
        ).status_code == 200

        cart_after_exhaust = shopper.get("/api/v1/storefront/shopping/cart").json()
        assert cart_after_exhaust["items"][0]["unit_price"] == 300_000
        assert cart_after_exhaust["product_discount"] == 0

        preview_over = shopper.post(
            "/api/v1/storefront/ordering/discount-preview",
            headers=pr25.origin,
            data={"voucher_code": voucher_code},
        ).json()
        assert preview_over["selected_source"] != "CODE"
        assert "hạn mức" in (preview_over["discount_notice"] or "").lower()

        # Khách hủy Đơn 1 -> hoàn lại đầy đủ 84.000 VND về chiến dịch (campaign_used_amount = 0)
        cancelled = shopper.post(f"/account/orders/{order_code}/cancel", headers=pr25.origin)
        assert cancelled.status_code == 303

        used_after_cancel = int(
            pr25.sql("SELECT campaign_used_amount FROM promotion.campaign WHERE campaign_id = $1", campaign_id)[0][0]
        )
        assert used_after_cancel == 0

        # Sau khi hoàn hạn mức, giỏ hàng tự động nhận lại giá giảm sản phẩm 270.000 VND!
        cart_after_refund = shopper.get("/api/v1/storefront/shopping/cart").json()
        assert cart_after_refund["items"][0]["unit_price"] == 270_000
        assert cart_after_refund["product_discount"] == 30_000
    finally:
        pr25.sql('DELETE FROM ordering."order" WHERE order_account_key = $1', account.key)
        if campaign_id:
            pr25.sql(
                """
                DELETE FROM promotion.promotion
                WHERE promotion_campaign_key IN (
                    SELECT campaign_key FROM promotion.campaign WHERE campaign_id = $1
                )
                """,
                campaign_id,
            )
            pr25.sql("DELETE FROM promotion.campaign WHERE campaign_id = $1", campaign_id)
