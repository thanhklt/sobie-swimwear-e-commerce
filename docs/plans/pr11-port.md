# Plan tổng: chuyển phần đáng giữ của PR #11 sang main

> Lập 30/11/2026 theo yêu cầu dev ("lập plan sửa lại phần đáng giữ"). **Chưa duyệt.**
> PR #11 (`feature/ordering`) sẽ đóng, không merge. Mỗi UC dưới đây làm theo skill `thuc-thi-uc`: một UC một plan `docs/plans/UC-XX.md`, dev duyệt rồi mới giao Codex.
> Code viết mới trên `main` hiện tại (sau PR #29), **không cherry-pick** từ PR #11: kiến trúc đã khác (facade, `app/database/`, `inventory_service`, `promotion_service`), nên PR #11 chỉ dùng làm tham khảo logic.

## 1. Sửa lại kết luận review trước

Sau khi khảo sát kỹ main (30/11/2026), danh sách "đáng giữ" trong review trước cần chỉnh:

| Hạng mục trong PR #11 | Hiện trạng trên main | Kết luận |
|---|---|---|
| UC-22 Hủy đơn (khách / Nhân viên) | **Chưa có**: không có hàm hủy, không có nút "Hủy đơn". Đã có sẵn `promotion_service.refund_promotion` và `inventory_service.restore_failed_delivery_stock` để dùng lại. | **Giữ**: review trước bỏ sót mục này. |
| UC-23 Xác nhận đơn + danh sách đơn cho Nhân viên | **Chưa có**: không có trang `/admin/orders`. | **Giữ** |
| UC-24 Tự hủy đơn QR quá hạn | **Chưa có**: `ordering/jobs.py` chỉ có docstring; app chưa có bộ lập lịch. | **Giữ** |
| UC-26 Xuất hóa đơn khi giao thành công | **Đã có**: `ordering/service.py:update_shipping_status` gọi `repository.create_delivery_invoice` (`ON CONFLICT DO NOTHING`, đặt PAID cho COD). | **Bỏ**: review trước ghi nhầm là main chưa có. |
| UC-27 Xem hóa đơn | Chưa có giao diện (PR #11 có `/dev/.../invoice`). | Ngoài phạm vi đợt này `[GD]`, xem Q4. |
| UC-41 Sổ địa chỉ | Main **không có** spec UC-41. BR và UC-04 ghi "sổ nhiều địa chỉ là Out of Scope". | **Loại** (dev chốt 30/11/2026, xem D-A). Không port spec, bảng `identity.shipping_address`, migration `002`, code identity hay checkout chọn/thêm địa chỉ của PR #11. |
| `mark_order_paid_by_code` | Không có trên main; xem mục 2. | **Không port**: làm UC-25 đúng spec. |

## 2. `mark_order_paid_by_code` lấy ở đâu ra?

- **Nguồn gốc:** tự viết trong PR #11. Commit `73fa4a7` (24/11/2026, "feat(ordering): triển khai service/repo/test và UI /dev/ordering", có Cursor agent đồng tác giả) thêm hàm vào `app/modules/ordering/service.py`. Commit `f301cf4` sửa lại để chỉ nhận đơn QR PENDING + UNPAID còn hạn (UC-25 E3).
- **Mục đích:** docstring ghi "Service công khai cho payment (UC-25)". Đây là phần ordering sẽ dùng sau này khi module payment xử lý webhook SePay, nhưng PR #11 **không** làm UC-25 (module `payment` vẫn trống).
- **Nơi gọi duy nhất:** route không cần đăng nhập `POST /dev/ordering/staff/mark-paid` (`router.py:474-481`, một nút giả lập "Đánh dấu đã thanh toán") và 2 test UC-20. Không có webhook nào gọi.
- **Lệch spec:**
  1. UC-25 v4 (20/11/2026) đã **bỏ trang giả lập xác nhận chuyển khoản**; chỉ có webhook SePay tự đối soát, "không có người bấm xác nhận".
  2. Không khóa dòng đơn. UC-25 Main 5.1 và E4 bắt buộc khóa để tranh chấp với UC-24 chỉ một bên thắng. Đây chính là lỗi race "đơn đã hủy nhưng PAID" đã nêu trong review.
  3. Không kiểm tra `số tiền vào ≥ tổng thanh toán` và không lưu giao dịch `bank_transaction` (khớp / không khớp), không chống webhook trùng.
- **Đề xuất:** không port. Khi làm UC-25 (module payment), ordering mở một service công khai **có khóa dòng**, ví dụ `mark_qr_order_paid(db, order_code, amount) -> bool`, chạy trong transaction do payment mở (cùng transaction ghi `bank_transaction`). Đây là một plan riêng `docs/plans/UC-25.md` `[GD]`, xem Q3.

## 3. Thứ tự thực hiện đề xuất `[GD]`

1. **UC-23** Xác nhận đơn: tạo trang Nhân viên `/admin/orders` (danh sách, lọc, chi tiết) mà UC-22 cũng cần. Plan chi tiết: `docs/plans/UC-23.md`.
2. **UC-22** Hủy đơn: hàm lõi `_cancel_order` có khóa dòng đơn, chống hủy lặp (E6), hoàn tồn kho và hoàn lượt khuyến mãi trong một transaction; nút hủy cho khách ở `/api/v1/ordering/orders/{code}` và cho Nhân viên ở `/admin/orders/{code}`.
3. **UC-24** Tự hủy QR quá hạn: dùng lại hàm lõi của UC-22 với nguồn `SYSTEM`. Mỗi đơn một transaction, có ghi log (E2), và cần chốt cách lập lịch (D-B).
4. **UC-25** Webhook SePay (thay cho `mark_order_paid_by_code`): làm sau UC-24 để test được E4.

UC-41 đã loại (D-A).

## 4. Nguyên tắc chung cho mọi UC trong đợt này

- Khóa dòng đơn bằng ORM (`select(models.Order).where(...).with_for_update()`) trước mọi thao tác đổi trạng thái, rồi kiểm tra lại trạng thái trên chính đối tượng vừa khóa.
- Repository viết bằng ORM theo AGENTS.md §3 (D-C).
- Khóa tồn kho theo thứ tự `variant_key` đã sắp xếp để tránh deadlock (PR #29 đã làm cho luồng đặt hàng).
- Không có route `/dev/*` hay route Nhân viên nào thiếu `require_roles(Role.EMPLOYEE, …)`. Route POST kiểm tra cùng origin (`app.security.origin.has_allowed_origin`), giống `shipping/router.py`.
- Gọi module khác chỉ qua service công khai: `inventory_service`, `promotion_service`, `identity.facade`.
- Tiền dùng int VND hoặc `Decimal`; thời gian UTC.

## 5. Quyết định cần dev chốt (áp dụng cho cả đợt)

- **D-A ✅ Dev chốt 30/11/2026: loại UC-41.** Nguyên văn: "UC-41 đang bị sai, Mỗi khách chỉ có 1 địa chỉ gắn với account, khách có thể dùng địa chỉ này hoặc tự gõ thông tin người nhận". Như vậy main đang đúng: BR-GIAIDOAN1 (Out of Scope dòng 43, dòng 249), UC-04 (1b, "Mỗi khách chỉ có 1 địa chỉ nhận hàng") và UC-19 (nút "Sử dụng thông tin hồ sơ", AC-15/16). Không sửa `specs/`. Không port bất kỳ phần nào liên quan sổ địa chỉ từ PR #11: `UC-41-*.md`, các thay đổi BR/UC-04/UC-19/UC-20/data model, `identity.shipping_address`, `002_shipping_address.sql`, `tests/identity/test_uc41_*`, `tests/ordering/test_uc19_shipping_address_book.py`, các route `/dev/ordering/checkout/addresses*`.
- **D-B `[GD]` Lập lịch cho UC-24:** (a) vòng lặp `asyncio` khởi chạy trong `life_span` của `app/main.py`, chạy mỗi 5 phút, không thêm dependency (**đề xuất**); (b) thêm APScheduler, phải đổi `pyproject.toml` / `poetry.lock`; (c) chỉ viết hàm `run_auto_cancel_overdue_qr()` và chạy bằng lệnh hoặc cron ngoài app.
- **D-C ✅ Dev chốt 30/11/2026: "Không được, phải tuân theo AGENTS.md".** Code mới và mọi hàm repository mà UC đang làm gọi tới phải viết bằng ORM `sqlmodel` (`select`, `db.exec`, `.with_for_update()`), không dùng `sqlalchemy.text`. Lớp ORM đặt trong `app/modules/ordering/models/` (thay file `models.py` đang để trống). Tham số path/query dùng model trong `schemas.py`, theo AGENTS.md §3. Các hàm `text()` có sẵn mà UC không gọi tới thì giữ nguyên (phạm vi tối thiểu, AGENTS.md §5); danh sách này xem Q6.
- **D-D ✅ Dev chốt 30/11/2026: đồng ý.** Các AC về tranh chấp và rollback (UC-22 AC-7/AC-13, UC-23 AC-5/AC-8, UC-24 E1/E2) test trên PostgreSQL thật qua `UC01_TEST_DATABASE_URL` (fixture `tests/conftest.py`). Các AC còn lại viết theo kiểu mock như `tests/ordering/test_uc19_place_order_cod.py`.

## 6. Câu hỏi mở

- Q1 `[GD]` Thứ tự UC-23 → UC-22 → UC-24 → UC-25 như mục 3?
- Q2 `[GD]` D-B như trên (D-A, D-C, D-D đã chốt).
- Q6 `[GD]` `ordering/repository.py` còn khoảng 20 hàm dùng `text()` từ PR #29 (`create_customer_order`, `list_orders_for_account`, `shipping_order_for_update`…). Có lập một plan riêng để chuyển hết sang ORM không, hay chỉ chuyển dần những hàm mà từng UC chạm tới?
- Q3 `[GD]` Có đưa UC-25 (webhook SePay) vào đợt này để thay `mark_order_paid_by_code` không? Nếu chưa làm, đơn QR không bao giờ lên "Đã thanh toán", nên không xác nhận được (UC-23 AC-3/AC-4).
- Q4 `[GD]` UC-27 xem hóa đơn để ngoài đợt này?
- Q5 `[GD]` Bỏ toàn bộ giao diện `/dev/ordering`, `/dev/shopping` của PR #11, chỉ giữ ý tưởng logic?
