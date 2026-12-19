"""Module promotion — chiến dịch khuyến mãi và 3 loại khuyến mãi con: sản phẩm, hóa đơn, voucher (BR-004).

Use case: specs/use-cases/promotion/ (UC-28 → UC-31).
Bảng sở hữu: promotion.campaign, promotion.promotion, promotion.product_promotion,
promotion.order_promotion, promotion.code_promotion.

Phạm vi:
- Tạo Chiến dịch khuyến mãi (CD-<4 số>) kèm thời gian hiệu lực và hạn mức ngân sách VND;
  ngừng chiến dịch kết thúc ngay toàn bộ khuyến mãi con.
- Tạo (có popup xác nhận) và ngừng khuyến mãi con (KM-<4 số>) thuộc chiến dịch chưa kết thúc;
  khuyến mãi con kế thừa 100% thời gian và tuân thủ hạn mức ngân sách VND của chiến dịch.
- Theo sản phẩm: 1 khuyến mãi = 1 sản phẩm; 1 sản phẩm được nằm ở 2 chiến dịch không giao thời gian.
- Theo hóa đơn / voucher: có giá trị đơn tối thiểu và số lượt riêng.
- Chọn mức giảm có lợi hơn giữa hóa đơn và voucher (bằng nhau ưu tiên voucher);
  trừ và hoàn hạn mức ngân sách VND của chiến dịch khi tạo / hủy đơn.

Phụ thuộc module khác (chỉ qua facade):
- catalog: kiểm tra sản phẩm tồn tại và xóa cache sản phẩm / voucher trang chủ sau commit.
"""
