# Sơ đồ activity — Luồng đặt hàng của khách hàng

- **Nguồn:** [BR-GIAIDOAN1](../business-requirements/BR-GIAIDOAN1.md) (BR-003, BR-004, BR-006).
- **Ngày lập:** 20/11/2026. Cập nhật luồng checkout ngày 27/11/2026 và phạm vi thanh toán ngày 09/12/2026.
- **Cập nhật 13/12/2026:** Dev quyết định thống nhất một nhãn cho mỗi trạng thái đơn và tách tab “Đang xử lý” thành “Đã xác nhận” và “Chờ lấy hàng”.

## 1. Đặt hàng và thanh toán COD ở giai đoạn 1

```mermaid
flowchart TD
    A([Mở checkout]) --> B{Có phiên khách hàng hợp lệ?}
    B -->|Chưa| C[Đăng nhập và gộp giỏ vãng lai]
    B -->|Có| D["Nhập hoặc tự điền thông tin nhận hàng"]
    C --> D
    D --> E["Xem tổng tiền và ưu đãi. COD được chọn, QR mờ với nhãn Sắp ra mắt"]
    E --> F[Xác nhận đặt hàng COD]
    F --> G{Thông tin, tồn kho và báo giá hợp lệ?}
    G -->|Chưa| H[Hiển thị lỗi hoặc báo giá mới]
    H --> E
    G -->|Có| I[Tạo đơn COD trong một transaction]
    I --> J([Hiển thị trang đặt hàng thành công])
```

- Khách có thể tự điền từ hồ sơ hợp lệ, bổ sung hồ sơ trong checkout hoặc nhập thông tin nhận hàng riêng cho đơn. [UC-02](../use-cases/identity/UC-02-login.md), [UC-04](../use-cases/identity/UC-04-update-customer-profile.md), [UC-18](../use-cases/shopping/UC-18-manage-cart.md), [UC-19](../use-cases/ordering/UC-19-place-order-cod.md)
- Hệ thống áp khuyến mãi sản phẩm trên từng dòng, sau đó chọn mức giảm có lợi hơn giữa khuyến mãi theo hóa đơn và voucher. Hai mức giảm bằng nhau thì ưu tiên voucher. [UC-31](../use-cases/promotion/UC-31-calculate-order-discount.md)

## 2. Xử lý đơn sau khi đặt ở giai đoạn 1

```mermaid
flowchart LR
    A["Chưa xử lý"] -->|"Nhân viên xác nhận"| B["Đã xác nhận"]
    B -->|"Nhân viên bàn giao"| C["Chờ lấy hàng"]
    C -->|"Trang giả lập nhận hàng"| D["Đang giao"]
    D -->|"Đã giao"| E["Giao thành công: ghi nhận đã thanh toán và xuất hóa đơn"]
    D -->|"Giao không thành công"| F["Giao không thành công: cộng lại tồn kho"]
    A -->|"Khách hoặc Nhân viên hủy"| G["Đã hủy"]
    B -->|"Nhân viên hủy"| G
    C -->|"Nhân viên hủy"| G
```

- Nhân viên nhập lý do khi hủy đơn. Mỗi lần đổi trạng thái đơn đều lưu lịch sử. [UC-22](../use-cases/ordering/UC-22-cancel-order.md), [UC-23](../use-cases/ordering/UC-23-confirm-order.md), [UC-40](../use-cases/shipping/UC-40-hand-over-to-shipping.md), [UC-36](../use-cases/shipping/UC-36-update-shipment-status.md), [UC-26](../use-cases/ordering/UC-26-issue-invoice.md), [UC-35](../use-cases/inventory/UC-35-restock-failed-delivery.md)

## 3. Bổ sung thanh toán QR ở giai đoạn 2

![Sơ đồ activity có nhánh VietQR, đối soát SePay và tự hủy đơn QR ở giai đoạn 2](activity-dat-hang-thanh-toan.svg)

- Đặt đơn QR, hiển thị VietQR và cho khách xem lại mã khi đơn còn chờ thanh toán và chưa quá hạn. [UC-20](../use-cases/ordering/UC-20-place-order-qr.md), [UC-21](../use-cases/ordering/UC-21-track-order.md)
- SePay gửi webhook. Hệ thống đối soát giao dịch có nội dung chứa `SOBIE` + mã đơn, đơn còn "Chưa xử lý" và "Chưa thanh toán", còn hạn 24 giờ và số tiền nhận từ tổng thanh toán trở lên. Chuyển thiếu không được cộng dồn. Nhân viên chỉ xác nhận đơn QR đã thanh toán. [UC-25](../use-cases/payment/UC-25-confirm-bank-transfer.md), [UC-23](../use-cases/ordering/UC-23-confirm-order.md)
- Hệ thống tự hủy đơn QR chưa thanh toán quá hạn, hoàn tồn kho và hoàn lượt ưu đãi đã áp. [UC-24](../use-cases/ordering/UC-24-auto-cancel-overdue-qr-order.md)
