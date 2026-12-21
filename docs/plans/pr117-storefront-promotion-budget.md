# PR #117 — Hiển thị khuyến mãi theo ngân sách và tồn kho từng size

**Trạng thái** · Đã duyệt phương án A, điều kiện tồn kho và cách hiển thị khi size rẻ nhất hết hàng.

## Quy tắc đã chốt

Trên thẻ sản phẩm, hiển thị tag giảm giá nếu **ít nhất một biến thể có giá bán hợp lệ (> 0), còn tồn khả dụng (> 0) và đủ ngân sách để giảm cho một đơn vị**. Cả ba điều kiện phải đúng trên cùng một biến thể. Khuyến mãi và chiến dịch phải còn hiệu lực.

Trên trang chi tiết, xét riêng size được chọn. Nếu không đủ ngân sách, chỉ hiển thị giá gốc, bỏ giá gạch ngang, giá ưu đãi và tag giảm. Đổi size phải cập nhật đồng thời các thành phần này. Size hết hàng không được dùng để bật tag.

Ngân sách cần cho một đơn vị bằng giá gốc trừ giá sau giảm đã làm tròn theo quy tắc hiện hành. Dùng số nguyên VND hoặc Decimal với ROUND_HALF_UP. Ngân sách bằng đúng số tiền cần giảm là đủ. Hiển thị giá không giữ chỗ ngân sách. Giỏ hàng vẫn xét tổng số lượng và checkout kiểm tra lại trong transaction.

## Ví dụ nghiệm thu

Cùng một sản phẩm giảm 50%, ngân sách còn 10.000 ₫.

| Size | Giá gốc | Tồn khả dụng | Tiền cần giảm | Khi chọn size |
|---|---:|---:|---:|---|
| S | 20.000 ₫ | 1 | 10.000 ₫ | Hiển thị 10.000 ₫ và tag giảm |
| M | 30.000 ₫ | 2 | 15.000 ₫ | Chỉ hiển thị 30.000 ₫ |
| L | 40.000 ₫ | 3 | 20.000 ₫ | Chỉ hiển thị 40.000 ₫ |

Thẻ sản phẩm có tag nhờ S. Nếu S hết hàng, tag biến mất dù M và L còn hàng. Sản phẩm vẫn còn hàng. Nếu ngân sách tăng lên 15.000 ₫, tag xuất hiện lại nhờ M.

### Sản phẩm B hết hàng toàn bộ

Cùng ngân sách 10.000 ₫ và giảm 50%, sản phẩm B có size S giá 20.000 ₫, tồn 0 và size L giá 40.000 ₫, tồn 0. Dù đủ tiền giảm cho S, thẻ chỉ hiện “Hết hàng” và giá gốc 20.000 ₫. Không có tag giảm hay giá gạch ngang. Nhập lại một chiếc S thì thẻ hiện -50% và giá 10.000 ₫.

## Phạm vi và thứ tự triển khai

1. **Đặc tả** — Cập nhật AC liên quan trong [UC-09](../../specs/use-cases/catalog/UC-09-view-home-page.md), [UC-10](../../specs/use-cases/catalog/UC-10-browse-category.md), [UC-11](../../specs/use-cases/catalog/UC-11-search-products.md) và [UC-12](../../specs/use-cases/catalog/UC-12-view-product-detail.md). Tách điều kiện bật tag khỏi quy tắc giá thấp nhất, sắp xếp và nhãn hết hàng.
2. **Promotion** — Kiểm tra dữ liệu từ repository/promotions.py qua services/discounts.py đến facade.py. Tận dụng campaign_remaining_budget hiện có. Dùng chung phép tính của product_price cho từng giá biến thể, trả kết quả theo variant_key. Không lọc cả sản phẩm chỉ vì một size vượt hạn mức. Không truy vấn riêng từng size.
3. **Thẻ sản phẩm** — Trong catalog/services/_common.py, ghép giá và tồn theo cùng variant_key. Nếu dữ liệu danh sách chỉ có giá thấp nhất, bổ sung cặp khóa và giá biến thể qua repository của Catalog theo lô. Tính cờ hiển thị tag độc lập với giá đại diện. Áp dụng cho trang chủ, danh mục, tìm kiếm và các thẻ dùng chung.
4. **Chi tiết sản phẩm** — Trong catalog/services/product_detail.py, chuẩn bị giá và trạng thái ưu đãi cho từng size. Cập nhật template và xử lý chọn size để lần tải đầu, đổi size và đổi lại size đều dùng đúng dữ liệu. Không áp một tỷ lệ chung cho mọi size ở trình duyệt.
5. **Cache** — Rà soát các cache chứa giá, tag và tồn kho. Sau commit thành công, làm mất hiệu lực dữ liệu liên quan khi trừ hoặc hoàn ngân sách, kể cả khi số dư vẫn dương, và khi tồn khả dụng chuyển qua mốc 0. Bao phủ mọi sản phẩm cùng chia sẻ ngân sách, kể cả khi số tiền thay đổi do voucher hoặc giảm hóa đơn. Kiểm tra cả luồng ngừng chiến dịch. Không xóa cache trong transaction bị rollback.
6. **Tài liệu và kiểm thử** — Cập nhật sơ đồ trong docs/sequence/ cho từng endpoint thay đổi. Viết test theo AC đã duyệt, đặt kiểm tra kỹ thuật bổ sung trong .artifact/. Chạy kiểm tra cấu trúc và kiểm thử hồi quy giỏ hàng, đặt và hủy đơn.

## Điều kiện nghiệm thu bổ sung

- [ ] Giá 300.000 ₫, giảm 10%, còn 16.000 ₫ thì size này hiển thị 300.000 ₫, không hiện 270.000 ₫.
- [ ] Size giá 0 hoặc chưa có giá không bật tag. Nếu tất cả size hết hàng, ẩn tag và giữ nhãn hết hàng theo đặc tả.
- [ ] Chọn S → L → S trong ví dụ trên cập nhật đúng giá và tag, không giữ giá gạch ngang của size trước.
- [ ] Sau khi làm nóng cache, đặt đơn khiến ngân sách từ 10.000 ₫ xuống 9.999 ₫ thì lượt tải tiếp theo mất tag. Hủy đơn hoàn lại 1 ₫ thì tag trở lại nếu S còn hàng. Kiểm tra cả sản phẩm khác thuộc cùng chiến dịch.
- [ ] Bán hết S rồi nhập lại khi ngân sách vẫn đủ làm tag biến mất rồi xuất hiện lại. Không thay đổi thứ tự sắp xếp hoặc bộ lọc size.

## Quyết định đã duyệt

Nếu size rẻ nhất hết hàng và chỉ size khác đủ điều kiện, thẻ giữ giá gốc thấp nhất, không gạch giá và hiện “Giảm theo size”. Khi chưa chọn size, trang chi tiết giữ khoảng giá theo UC-12 AC-22 nếu mọi giá đều đủ ngân sách. Nếu chỉ một phần đủ, hiện khoảng giá gốc và nhãn “Giảm theo size” khi có size đủ điều kiện. Khi chọn size, chỉ áp giá giảm nếu đủ ngân sách.
