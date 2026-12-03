# Hạ tầng Sobie

## Tài khoản test

| Vai trò | Email | Mật khẩu |
| --- | --- | --- |
| Admin | `admin123@gmail.com` | `admin123` |
| Nhân viên | `nhanvien123@gmail.com` | `nhanvien123` |
| Khách hàng | `khachhang123@gmail.com` | `khachhang123` |

Các tài khoản này dành cho môi trường dev/demo. Mật khẩu mặc định ở trên được seed băm bằng bcrypt. Có thể ghi đè bằng hash bcrypt qua tùy chọn `-c sobie.seed_test_password_hash=...` (dùng chung cho cả ba) trong biến môi trường `PGOPTIONS` của tiến trình chạy `postgres/seed.sql`; `sobie.seed_employee_password_hash` hoặc `sobie.seed_customer_password_hash` được ưu tiên cho tài khoản tương ứng.

Docker Compose nạp seed khi khởi tạo volume PostgreSQL trống.
