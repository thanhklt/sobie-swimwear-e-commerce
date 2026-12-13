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

## Bổ sung bảng tác vụ hóa đơn cho PostgreSQL hiện hữu

Volume mới nhận bảng `ordering.invoice_job` từ `init.sql`. Với volume hiện hữu, chạy đoạn PowerShell từ thư mục gốc trước khi khởi động bản mới. Lệnh chỉ bổ sung bảng và chỉ mục, có thể chạy lại.

```powershell
$schema = Get-Content -LiteralPath 'infra/postgres/init.sql' -Raw
$invoiceJob = [regex]::Match($schema, '(?s)CREATE TABLE IF NOT EXISTS ordering[.]invoice_job \(.*?CREATE INDEX IF NOT EXISTS invoice_job_retry_idx\s+ON ordering[.]invoice_job \(invoice_job_retry_at, invoice_job_order_key\);')
if (-not $invoiceJob.Success) { throw 'Không tìm thấy định nghĩa ordering.invoice_job trong init.sql.' }

$invoiceJob.Value | docker compose -f infra/docker-compose.yml exec -T postgres sh -c 'exec psql -X -v ON_ERROR_STOP=1 --single-transaction -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f -'
if ($LASTEXITCODE -ne 0) { throw 'Không thể bổ sung bảng ordering.invoice_job.' }
```

## Tài khoản test

| Vai trò | Email | Mật khẩu |
| --- | --- | --- |
| Admin | `admin123@gmail.com` | `admin123` |
| Nhân viên | `nhanvien123@gmail.com` | `nhanvien123` |
| Nhân viên | `nhanvien2@example.com`, `nhanvien3@example.com` | `nhanvien2`, `nhanvien3` |
| Khách hàng | `khachhang123@gmail.com` | `khachhang123` |

Các tài khoản này dành cho môi trường dev/demo. Mật khẩu mặc định ở trên được seed băm bằng bcrypt. Có thể ghi đè bằng hash bcrypt qua tùy chọn `-c sobie.seed_test_password_hash=...` (dùng chung cho cả ba) trong biến môi trường `PGOPTIONS` của tiến trình chạy `postgres/seed.sql`; `sobie.seed_employee_password_hash` hoặc `sobie.seed_customer_password_hash` được ưu tiên cho tài khoản tương ứng.

Docker Compose nạp seed khi khởi tạo volume PostgreSQL trống.
