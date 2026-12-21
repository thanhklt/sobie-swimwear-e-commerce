"""UC-28 AC-11, AC-12. Kiểm tra tạo theo nhóm và kết thúc độc lập."""
from unittest.mock import AsyncMock
from urllib.parse import urlencode

from app.modules.promotion.repository import promotions as promotion_repository
from app.modules.promotion.routers import _portal
from app.modules.promotion.services import management
from app.main import app

_URLS = {
    "validate": "/api/v1/portal/promotion/promotions/validate",
    "create": "/portal/promotion/promotions/new",
}


def test_uc28_batch(pr25, monkeypatch):
    monkeypatch.setitem(app.dependency_overrides, _portal._employee_only, lambda: None)
    client = pr25.client()
    invalidate = AsyncMock()
    monkeypatch.setattr(management.catalog, "invalidate_product_list", invalidate)
    variants = [("M", 199_999, 3), ("L", 300_000, 1)]
    a = pr25.product(variants=variants, images=[(2, "/extra.jpg"), (1, "/cover.jpg")])
    b, c = pr25.product(variants=variants), pr25.product(variants=variants)
    campaign_key, campaign_id = pr25.sql("""
        INSERT INTO promotion.campaign (
            campaign_id, campaign_name, campaign_budget_amount, campaign_start_date, campaign_end_date
        )
        SELECT 'CD-' || suffix, 'Chiến dịch kiểm thử UC-28 Batch', 20000000,
               now() - interval '1 day', now() + interval '7 days'
        FROM generate_series(9999, 9000, -1) AS suffix
        WHERE NOT EXISTS (SELECT 1 FROM promotion.campaign WHERE campaign_id = 'CD-' || suffix)
        LIMIT 1 RETURNING campaign_key, campaign_id
    """)[0]

    def request(path, *ids, ajax=False):
        return client.post(
            _URLS.get(path, "/portal/promotion/promotions/" + path),
            headers={**pr25.origin, "Accept": "application/json" if ajax else "text/html", "Content-Type": "application/x-www-form-urlencoded"},
            content=urlencode({"campaign_id": campaign_id, "promotion_type": "PRODUCT", "product_batch": "1", "product_id": ids,
                               "discount_percentage": "15"}, doseq=True),
        )

    def saved():
        return pr25.sql("""
            SELECT promotion_key, promotion_id, promotion_status, product_promotion_product_key
            FROM promotion.promotion JOIN promotion.product_promotion USING (promotion_key)
            WHERE product_promotion_product_key IN ($1, $2, $3)
        """, a.key, b.key, c.key)

    try:
        html = client.get("/portal/promotion/promotions").text
        assert html.count('src="/cover.jpg"') == 1
        assert 'src="/extra.jpg"' not in html
        assert 'src="/static/images/products/placeholder.svg"' in html
        assert request("validate").status_code == 422
        assert request("validate", a.id, a.id).status_code == 422
        preview = request("validate", a.id, b.id).json()["products"]
        assert [p["product_id"] for p in preview] == [a.id, b.id]
        assert {p["discounted_price"] for p in preview[0]["size_prices"]} == {169999, 255000}
        assert {p["original_price"] - p["discounted_price"] for p in preview[0]["size_prices"]} == {30000, 45000}
        assert not saved()
        # AC-12: a failure after the first insert must roll back both programs.
        create = promotion_repository.create_a_promotion

        async def fail_second(db, data):
            if data["product_id"] == b.id:
                raise ValueError("Lỗi khi tạo chương trình thứ hai")
            return await create(db, data)

        with monkeypatch.context() as patch:
            patch.setattr(promotion_repository, "create_a_promotion", fail_second)
            assert "error=" in request("create", a.id, b.id).headers["location"]
        assert not saved()
        invalidate.assert_not_awaited()
        assert request("validate", c.id, a.id).status_code == 200
        assert "notice=" in request("create", a.id, b.id).headers["location"]
        created = saved()
        assert len({r["promotion_id"] for r in created}) == 2
        assert all(r["promotion_status"] == "ENABLED" for r in created)
        assert "error=" in request("create", c.id, a.id).headers["location"]
        for path in ("validate", "create"):
            conflict = request(path, c.id, a.id, b.id, ajax=True)
            assert conflict.status_code == 409
            assert set(conflict.json()["conflicts"]) == {a.id, b.id}
        assert len(saved()) == 2
        invalidate.assert_awaited_once()
        assert "data-blocked" in client.get("/portal/promotion/promotions?kind=CODE").text
        assert request(created[0]["promotion_id"] + "/end").status_code == 303
        assert sorted(r["promotion_status"] for r in saved()) == ["DISABLED", "ENABLED"]
        assert "notice=" in request("create", c.id, ajax=True).json()["redirect"]
    finally:
        for row in saved():
            pr25.sql("DELETE FROM promotion.promotion WHERE promotion_key=$1", row["promotion_key"])
        pr25.sql("DELETE FROM promotion.campaign WHERE campaign_key=$1", campaign_key)
