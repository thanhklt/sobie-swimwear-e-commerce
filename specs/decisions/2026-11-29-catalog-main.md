# Đồng bộ Catalog theo main — 29/11/2026

Developer chốt "tuân theo main" trong phiên Codex khi được hỏi chọn màu × size theo UC cũ hay size-only theo init/seed của main. Quyết định này cập nhật mô hình Catalog, không mở rộng nghiệp vụ sang module khác.

- Theo schema và seed tại main eaa1410: không có bảng catalog.color hoặc variant_color_key. Mỗi (variant_product_key, variant_size_key) là duy nhất; SKU theo <mã SP>-<SIZE>.
- UC-12 chỉ chọn/bỏ chọn size, vẫn giữ quy tắc biến thể ACTIVE, giá hợp lệ, khoảng giá, lỗi 404 và sản phẩm tạm ngừng kinh doanh.
- UC-15 chọn lô size, không tạo tích màu × size; trùng size được xử lý như tổ hợp đã có. Các kiểm tra transaction, trạng thái, tồn kho và khóa sau nhập vẫn giữ nguyên.
- UC-16 giá theo size là giá của một biến thể tương ứng, không còn đồng bộ giá qua nhiều màu. Ghi lô và giới hạn VND giữ nguyên.
- UC-17 còn bốn loại: danh mục, bộ sưu tập, giới tính, size. Quy tắc chuẩn hóa tên, chặn xóa/đổi tên, transaction và cache giữ nguyên cho các loại còn tồn tại.
- Các mô tả/fixture màu và SKU màu × size trong các UC cũ là mô tả lịch sử, được thay thế bởi quyết định này. Các điều kiện về tiền, thời gian, quyền và toàn vẹn dữ liệu không bị thay thế.
- Không tự động xóa hoặc gộp dữ liệu database màu × size cũ. Demo kiểm tra schema mới trên database riêng, database cũ được giữ lại.
