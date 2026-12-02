# Hạ tầng Sobie

## Bổ sung bảng gộp giỏ cho PostgreSQL hiện hữu

Volume mới nhận bảng `shopping.cart_merge` khi Docker Compose chạy `init.sql`. Với volume đã có dữ liệu, chạy đoạn PowerShell từ thư mục gốc dự án để áp dụng riêng định nghĩa bảng trong `init.sql`.

```powershell
$schema = Get-Content -LiteralPath 'infra/postgres/init.sql' -Raw
$table = [regex]::Match($schema, '(?ms)^CREATE TABLE IF NOT EXISTS shopping[.]cart_merge \(\r?\n.*?^\);[ \t]*\r?$')
if (-not $table.Success) { throw 'Không tìm thấy định nghĩa shopping.cart_merge trong init.sql.' }

$table.Value | docker compose -f infra/docker-compose.yml exec -T postgres sh -c 'exec psql -X -v ON_ERROR_STOP=1 --single-transaction -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f -'
if ($LASTEXITCODE -ne 0) { throw 'Không thể bổ sung bảng shopping.cart_merge.' }
```

Lệnh chạy trong một transaction và có thể chạy lại khi bảng đã tồn tại.

## Tài khoản test

| Vai trò | Email |
| --- | --- |
| Admin | `admin@gmail.com` |
| Nhân viên | `employee@gmail.com` |
| Khách hàng | `customer@gmail.com` |

Các tài khoản này dành cho môi trường dev/demo. Để cả ba dùng chung một mật khẩu, truyền hash bcrypt của mật khẩu qua tùy chọn `-c sobie.seed_test_password_hash=...` trong biến môi trường `PGOPTIONS` của tiến trình chạy `postgres/seed.sql`. Nếu đặt `sobie.seed_employee_password_hash` hoặc `sobie.seed_customer_password_hash`, giá trị riêng được ưu tiên cho tài khoản tương ứng.

Docker Compose nạp seed khi khởi tạo volume PostgreSQL trống. Nếu không cấp hash chung, Admin giữ mật khẩu từ bước khởi tạo và các tài khoản còn lại dùng hash riêng đã cấp hoặc mật khẩu ngẫu nhiên.
