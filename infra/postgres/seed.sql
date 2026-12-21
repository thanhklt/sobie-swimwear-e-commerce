-- =====================================================================
-- Soobin Swimwear — dữ liệu mẫu cho môi trường dev / demo
-- Chạy sau init.sql, trên database trống. KHÔNG dùng cho production.
--
-- Tài khoản test (chỉ dev/demo) được liệt kê trong README.md gốc và infra/README.md:
--   Admin     admin123@gmail.com     / admin123
--   Nhân viên nhanvien123@gmail.com  / nhanvien123
--   Khách     khachhang123@gmail.com / khachhang123
-- Vẫn có thể ghi đè bằng bcrypt hash qua PGOPTIONS: -c sobie.seed_test_password_hash=...
-- (dùng chung cho mọi tài khoản), hoặc riêng sobie.seed_employee_password_hash / sobie.seed_customer_password_hash.
--
-- Mọi sản phẩm đều lấy từ sobie.vn, ảnh nằm trên Cloudflare R2 (không có ảnh sản phẩm local).
-- Đơn hàng giả lập trải đều từ 01/01 của năm (hiện tại - 2) đến thời điểm seed, có mùa cao điểm
-- hè và ngày đôi, để dashboard và trang thống kê có dữ liệu ở mọi ngày / tháng / quý / năm.
-- Tồn kho đi qua phiếu nhập đã xác nhận (tồn đầu kỳ + nhập bù hằng tháng) để tồn kho và giá vốn khớp nhau.
-- Khách demo có sẵn giỏ hàng, danh sách yêu thích và đơn bán hàng mẫu.
-- =====================================================================

BEGIN;

-- ---------------------------------------------------------------------
-- identity
-- ---------------------------------------------------------------------

-- Dùng lại bản ghi Admin đã tạo trong init.sql để giữ nguyên mã và khóa tài khoản.
UPDATE identity.account
SET account_email = 'admin123@gmail.com',
    account_hash_password = COALESCE(
      NULLIF(current_setting('sobie.seed_test_password_hash', true), ''),
      crypt('admin123', gen_salt('bf', 10))
    )
WHERE account_id = 'AD-QUANTRIVIEN-19950101-0001';

INSERT INTO identity.account (
  account_id, account_role_key, account_email, account_phone_number,
  account_hash_password, account_name, account_date_of_birth, account_created_at
)
SELECT
  'NV-NHANVIENDEMO-19990101-' || identity.next_account_suffix('NV'),
  role_key, 'nhanvien123@gmail.com', '0900000002',
  COALESCE(
    NULLIF(current_setting('sobie.seed_employee_password_hash', true), ''),
    NULLIF(current_setting('sobie.seed_test_password_hash', true), ''),
    crypt('nhanvien123', gen_salt('bf', 10))
  ),
  'Nhân Viên Demo', DATE '1999-01-01',
  (date_trunc('year', now() AT TIME ZONE 'Asia/Ho_Chi_Minh') - interval '2 years 60 days') AT TIME ZONE 'Asia/Ho_Chi_Minh'
FROM identity.role
WHERE role_code = 'employee';

-- Hai nhân viên vào làm sau để thống kê doanh thu theo nhân viên có nhiều người. [GD]
INSERT INTO identity.account (
  account_id, account_role_key, account_email, account_phone_number,
  account_hash_password, account_name, account_date_of_birth, account_created_at
)
SELECT
  x.id_prefix || identity.next_account_suffix('NV'),
  r.role_key, x.email, x.phone,
  COALESCE(
    NULLIF(current_setting('sobie.seed_employee_password_hash', true), ''),
    NULLIF(current_setting('sobie.seed_test_password_hash', true), ''),
    crypt(x.password, gen_salt('bf', 10))
  ),
  x.name, x.dob,
  (date_trunc('year', now() AT TIME ZONE 'Asia/Ho_Chi_Minh') + x.joined_after) AT TIME ZONE 'Asia/Ho_Chi_Minh'
FROM (VALUES
  ('NV-TRANTHUHA-19980312-',  'nhanvien2@example.com', '0900000030', 'nhanvien2', 'Trần Thu Hà',  DATE '1998-03-12', interval '-1 year'),
  ('NV-LEMINHQUAN-20000721-', 'nhanvien3@example.com', '0900000031', 'nhanvien3', 'Lê Minh Quân', DATE '2000-07-21', interval '2 months')
) AS x (id_prefix, email, phone, password, name, dob, joined_after)
CROSS JOIN identity.role r
WHERE r.role_code = 'employee'
ORDER BY x.email;

-- Mã KH- lấy ngày đăng ký theo giờ Việt Nam (Asia/Ho_Chi_Minh, đã chốt 21/11/2026).
INSERT INTO identity.account (
  account_id, account_role_key, account_email, account_phone_number, account_hash_password,
  account_name, account_house_number, account_ward, account_city, account_created_at
)
SELECT
  'KH-' || to_char(x.created_at AT TIME ZONE 'Asia/Ho_Chi_Minh', 'YYYYMMDD') || '-' ||
    identity.next_account_suffix('KH'),
  role_key, 'khachhang123@gmail.com', '0900000003',
  COALESCE(
    NULLIF(current_setting('sobie.seed_customer_password_hash', true), ''),
    NULLIF(current_setting('sobie.seed_test_password_hash', true), ''),
    crypt('khachhang123', gen_salt('bf', 10))
  ),
  'Khách Hàng Demo', '273 An Dương Vương', 'Phường Chợ Quán', 'TP. Hồ Chí Minh',
  x.created_at
FROM identity.role
CROSS JOIN (
  -- Đăng ký trước mốc dữ liệu bán hàng để có lịch sử đơn trải nhiều năm. [GD]
  SELECT (date_trunc('year', now() AT TIME ZONE 'Asia/Ho_Chi_Minh') - interval '2 years 45 days')
           AT TIME ZONE 'Asia/Ho_Chi_Minh' AS created_at
) x
WHERE role_code = 'customer';

-- ---------------------------------------------------------------------
-- catalog: thuộc tính phân loại [GD]
-- ---------------------------------------------------------------------

INSERT INTO catalog.gender (gender_name) VALUES ('Nữ'), ('Nam'), ('Trẻ em');
INSERT INTO catalog.size (size_name) VALUES
  ('XS'), ('S'), ('M'), ('L'), ('XL'), ('2XL'), ('3XL'), ('4XL'), ('36'), ('37'), ('38'), ('39'), ('40'), ('41'), ('42'), ('43'), ('44'), ('Free size');
INSERT INTO catalog.category (category_name, category_size_type) VALUES
  ('Set bikini', 'APPAREL'),
  ('Quần bikini', 'APPAREL'),
  ('Đồ bơi liền thân', 'APPAREL'),
  ('Áo bơi', 'APPAREL'),
  ('Quần bơi', 'APPAREL'),
  ('Quần đi biển', 'APPAREL'),
  ('Chân váy đi biển', 'APPAREL'),
  ('Wetsuit', 'APPAREL'),
  ('Chân vịt', 'APPAREL'),
  ('Giày đi biển', 'SHOES'),
  ('Kính bơi', 'FREE'),
  ('Nón bơi', 'FREE'),
  ('Nón chống nắng', 'FREE'),
  ('Mặt nạ & ống thở', 'FREE'),
  ('Túi & balo', 'FREE'),
  ('Khăn & áo choàng', 'FREE'),
  ('Mút ngực', 'FREE');
INSERT INTO catalog.collection (collection_name, collection_banner_image_url, collection_banner_description) VALUES
  ('Hè 2026', '/static/images/collections/he-2026.jpg', 'Đồ bơi cho kỳ nghỉ hè và những ngày bên làn nước.'),
  ('Demo', '/static/images/collections/demo.jpg', 'Khám phá các thiết kế đồ bơi Sobie.');

-- ---------------------------------------------------------------------
-- inventory: nhà cung cấp
-- ---------------------------------------------------------------------

INSERT INTO inventory.supplier (supplier_id, supplier_name, supplier_phone_number, supplier_email, supplier_address)
VALUES ('NCC-0001', 'Xưởng may đồ bơi Demo', '0280000001', 'ncc@example.com', 'TP. Hồ Chí Minh');

-- ---------------------------------------------------------------------
-- shopping: giỏ hàng và danh sách yêu thích của khách demo
-- Mỗi tài khoản Khách hàng có đúng 1 giỏ và 1 danh sách yêu thích, tạo cùng
-- lúc tạo tài khoản (UC-01, UC-06) (đã chốt 21/11/2026, Q39). Dòng trong giỏ và
-- danh sách yêu thích thêm sau khi nạp sản phẩm.
-- ---------------------------------------------------------------------

INSERT INTO shopping.cart (cart_account_key)
SELECT account_key FROM identity.account WHERE account_email = 'khachhang123@gmail.com';

INSERT INTO shopping.wishlist (wishlist_account_key)
SELECT account_key FROM identity.account WHERE account_email = 'khachhang123@gmail.com';

-- ---------------------------------------------------------------------
-- catalog: 100 products imported from sobie.vn for dev/demo
-- Original product names, prices in VND and gallery order are preserved.
-- The size labels and variant prices come from the product detail data.
-- ---------------------------------------------------------------------

CREATE TEMP TABLE sobie_import_products (
  product_id varchar(10) PRIMARY KEY,
  product_name varchar(255) NOT NULL,
  category_name varchar(255) NOT NULL,
  gender_name varchar(50) NOT NULL
) ON COMMIT DROP;

INSERT INTO sobie_import_products (product_id, product_name, category_name, gender_name)
VALUES
  ('SP-0003', 'Đồ bơi nữ liền thân chuyên tập luyện Performance LANE Short-Sleeve Sotek™ Black', 'Đồ bơi liền thân', 'Nữ'),
  ('SP-0004', 'Đồ bơi nữ SOBIE liền thân váy sát nách Annabella', 'Đồ bơi liền thân', 'Nữ'),
  ('SP-0005', 'Đồ bơi nữ SOBIE liền thân tay ngắn kín đáo Valeria', 'Đồ bơi liền thân', 'Nữ'),
  ('SP-0006', 'Đồ bơi nữ SOBIE liền thân tay dài kín đáo Quincy', 'Đồ bơi liền thân', 'Nữ'),
  ('SP-0007', 'Đồ bơi nữ SOBIE liền thân tay dài kín đáo Navysuit', 'Đồ bơi liền thân', 'Nữ'),
  ('SP-0008', 'Đồ bơi nữ SOBIE liền thân váy tay ngắn kín đáo Angela', 'Đồ bơi liền thân', 'Nữ'),
  ('SP-0009', 'Đồ bơi nữ liền thân chuyên tập luyện Performance LANE Training Soendu™ Black', 'Đồ bơi liền thân', 'Nữ'),
  ('SP-0010', 'Đồ bơi nữ liền thân chuyên tập luyện Performance LANE Open-back Sotek™ Black', 'Đồ bơi liền thân', 'Nữ'),
  ('SP-0011', 'Đồ bơi nữ liền thân chuyên tập luyện Performance LANE Open-back Sotek™Red', 'Đồ bơi liền thân', 'Nữ'),
  ('SP-0012', 'Đồ bơi nữ liền thân chuyên tập luyện Performance LANE Strap X-Back Sotek™ Black', 'Đồ bơi liền thân', 'Nữ'),
  ('SP-0013', 'Đồ bơi nữ liền thân chuyên tập luyện Performance LANE Strap X-Back Sotek™ Red', 'Đồ bơi liền thân', 'Nữ'),
  ('SP-0014', 'Đồ bơi nữ SOBIE liền thân váy tay ngắn kín đáo Sea Side - New', 'Đồ bơi liền thân', 'Nữ'),
  ('SP-0015', 'Wetsuit Nữ SOBIE Full Body sát nách giữ nhiệt 1.5mm Ocean Louisa', 'Wetsuit', 'Nữ'),
  ('SP-0016', 'Wetsuit Nữ SOBIE Full Body giữ nhiệt 2.5mm FrontZip Ocean Wave', 'Wetsuit', 'Nữ'),
  ('SP-0017', 'Wetsuit Nữ SOBIE tay ngắn Half Body giữ nhiệt 1.5mm Ocean Rica', 'Wetsuit', 'Nữ'),
  ('SP-0018', 'Wetsuit Nữ SOBIE tay dài Half Body giữ nhiệt 1.5mm Ocean Santa', 'Wetsuit', 'Nữ'),
  ('SP-0019', 'Đồ bơi nữ SOBIE liền thân monokini Hot Ora', 'Đồ bơi liền thân', 'Nữ'),
  ('SP-0020', 'Đồ bơi nữ SOBIE liền thân monokini kèm váy voan dài Hot Hot', 'Đồ bơi liền thân', 'Nữ'),
  ('SP-0021', 'Đồ bơi nữ SOBIE liền thân monokini Hot Scoop', 'Đồ bơi liền thân', 'Nữ'),
  ('SP-0022', 'Set bikini 2 mảnh SOBIE hoạ tiết caro Hot Golden', 'Set bikini', 'Nữ'),
  ('SP-0023', 'Set bikini SOBIE hoạ tiết caro kèm váy choàng voan So Hot', 'Set bikini', 'Nữ'),
  ('SP-0024', 'Set bikini 2 mảnh SOBIE hoạ tiết caro Hot Pearl', 'Set bikini', 'Nữ'),
  ('SP-0025', 'Chân váy đi biển nữ SOBIE dễ thương kín đáo Sea Lia', 'Chân váy đi biển', 'Nữ'),
  ('SP-0026', 'Quần bikini nữ SOBIE Sea Hot', 'Quần bikini', 'Nữ'),
  ('SP-0027', 'Quần bơi nữ SOBIE short 2 layer kín đáo Sea Nity', 'Quần bơi', 'Nữ'),
  ('SP-0028', 'Quần Đi Biển Nữ Short 2 Layer Sea Naty', 'Quần đi biển', 'Nữ'),
  ('SP-0029', 'Đồ bơi nữ SOBIE monokini cổ yếm quyến rũ Sea Saly', 'Đồ bơi liền thân', 'Nữ'),
  ('SP-0030', 'Đồ bơi nữ SOBIE monokini Sea Abyss', 'Đồ bơi liền thân', 'Nữ'),
  ('SP-0031', 'Áo bơi nữ SOBIE Croptop tay dài Sea Kailani', 'Áo bơi', 'Nữ'),
  ('SP-0032', 'Đồ bơi nữ SOBIE monokini khoét lưng quyến rũ Sea Beryl', 'Đồ bơi liền thân', 'Nữ'),
  ('SP-0033', 'Đồ bơi nữ SOBIE monokini quyến rũ Sea Muriel', 'Đồ bơi liền thân', 'Nữ'),
  ('SP-0034', 'Đồ bơi nữ liền thân SOBIE monokini quyến rũ Sea Ice', 'Đồ bơi liền thân', 'Nữ'),
  ('SP-0035', 'Áo bơi nữ SOBIE khoá kéo tay dài kín đáo chống nắng Sea Dorian', 'Áo bơi', 'Nữ'),
  ('SP-0036', 'Áo bơi nữ SOBIE khoá kéo tay dài xỏ ngón kín đáo chống nắng Sea Tide', 'Áo bơi', 'Nữ'),
  ('SP-0037', 'Áo bơi nữ SOBIE tay dài kín Sea Bay', 'Áo bơi', 'Nữ'),
  ('SP-0038', 'Đồ bơi nữ SOBIE liền thân tay dài chống nắng Sea Shell', 'Đồ bơi liền thân', 'Nữ'),
  ('SP-0039', 'Đồ bơi nữ SOBIE liền thân tay dài chống nắng Sea Horse', 'Đồ bơi liền thân', 'Nữ'),
  ('SP-0040', 'Đồ bơi nữ SOBIE liền thân quần tay dài chống nắng Sea Bless', 'Đồ bơi liền thân', 'Nữ'),
  ('SP-0041', 'Đồ bơi nữ SOBIE liền thân váy tay dài chống nắng Sea Shore', 'Đồ bơi liền thân', 'Nữ'),
  ('SP-0042', 'Đồ bơi nữ SOBIE liền thân váy tay ngắn kín đáo Sea Side', 'Đồ bơi liền thân', 'Nữ'),
  ('SP-0043', 'Quần Boxer bơi Nam Sobie Aqua Daniel', 'Quần bơi', 'Nam'),
  ('SP-0044', 'Quần bơi Nam Sobie Boxer Aqua William', 'Quần bơi', 'Nam'),
  ('SP-0045', 'Quần bơi Nam Sobie Jammer Aqua Andrew', 'Quần bơi', 'Nam'),
  ('SP-0046', 'Quần bơi Nam Sobie Jammer Aqua Chad', 'Quần bơi', 'Nam'),
  ('SP-0047', 'Quần bơi Nam Sobie Jammer Aqua Max', 'Quần bơi', 'Nam'),
  ('SP-0048', 'Wetsuit Nam SOBIE tay ngắn Half Body giữ nhiệt 1.5mm Ocean Tube', 'Wetsuit', 'Nam'),
  ('SP-0049', 'Wetsuit Nam SOBIE tay dài Half Body giữ nhiệt 1.5mm Ocean Swell', 'Wetsuit', 'Nam'),
  ('SP-0050', 'Wetsuit Nam SOBIE Full Body giữ nhiệt 2.5mm FrontZip Ocean Pulse', 'Wetsuit', 'Nam'),
  ('SP-0051', 'Quần đi biển nam SOBIE Sea Morgan', 'Quần đi biển', 'Nam'),
  ('SP-0052', 'Quần đi biển nam SOBIE Sea Shark', 'Quần đi biển', 'Nam'),
  ('SP-0053', 'Quần đi biển nam SOBIE Sea Stripe', 'Quần đi biển', 'Nam'),
  ('SP-0054', 'Quần đi biển nam SOBIE Sea Night', 'Quần đi biển', 'Nam'),
  ('SP-0055', 'Áo bơi nam SOBIE tay dài kín đáo chống nắng Sea Star', 'Áo bơi', 'Nam'),
  ('SP-0056', 'Áo bơi nam SOBIE tay ngắn kín đáo Sea Lion', 'Áo bơi', 'Nam'),
  ('SP-0057', 'Áo bơi nam SOBIE tay dài khóa kéo kín đáo chống nắng Sea Halin', 'Áo bơi', 'Nam'),
  ('SP-0058', 'Áo bơi nam SOBIE tay ngắn kín đáo Sea Crew', 'Áo bơi', 'Nam'),
  ('SP-0059', 'Quần bơi Nam Boxer Aqua Canyon', 'Quần bơi', 'Nam'),
  ('SP-0060', 'Quần bơi Nam Jammer Aqua Sunset', 'Quần bơi', 'Nam'),
  ('SP-0061', 'Quần bơi Nam Jammer Aqua Glacier', 'Quần bơi', 'Nam'),
  ('SP-0062', 'Quần bơi Nam Jammer Aqua Earth', 'Quần bơi', 'Nam'),
  ('SP-0063', 'Quần bơi Nam Jammer Aqua Breeze', 'Quần bơi', 'Nam'),
  ('SP-0064', 'Quần bơi nam Legging Soendu™ LEO Wildskin', 'Quần bơi', 'Nam'),
  ('SP-0065', 'Quần bơi nam Boxer Soendu™ LEO Ferox', 'Quần bơi', 'Nam'),
  ('SP-0066', 'Quần bơi nam Boxer Soendu™ LEO Cheetah', 'Quần bơi', 'Nam'),
  ('SP-0067', 'Quần bơi nam Brief Soendu™ LEO Jungle', 'Quần bơi', 'Nam'),
  ('SP-0068', 'Quần bơi nam Brief Soendu™ LEO Deep', 'Quần bơi', 'Nam'),
  ('SP-0069', 'Quần bơi Nam Jammer Soendu™ LEO Navy', 'Quần bơi', 'Nam'),
  ('SP-0070', 'Quần bơi nam Jammer Soendu™ LEO Savage', 'Quần bơi', 'Nam'),
  ('SP-0071', 'Quần bơi nam Jammer Soendu™ LEO Night', 'Quần bơi', 'Nam'),
  ('SP-0072', 'Quần bơi nam Jammer Soendu™ LEO Claw', 'Quần bơi', 'Nam'),
  ('SP-0073', 'Quần bơi bé gái SOBIE kín đáo Sea Ariel', 'Quần bơi', 'Trẻ em'),
  ('SP-0074', 'Áo bơi bé gái SOBIE tay dài kín đáo Sea Finn', 'Áo bơi', 'Trẻ em'),
  ('SP-0075', 'Quần bơi trẻ em SOBIE dáng dài kín đáo Sea Wade', 'Quần bơi', 'Trẻ em'),
  ('SP-0076', 'Áo bơi bé trai SOBIE tay dài năng động Sea Hurley', 'Áo bơi', 'Trẻ em'),
  ('SP-0077', 'Áo bơi bé trai SOBIE tay ngắn năng động Sea Kai', 'Áo bơi', 'Trẻ em'),
  ('SP-0078', 'Quần đi biển bé trai SOBIE kín đáo Sea Cove', 'Quần đi biển', 'Trẻ em'),
  ('SP-0079', 'Quần đi biển bé trai SOBIE kín đáo Sea Ronan', 'Quần đi biển', 'Trẻ em'),
  ('SP-0080', 'Áo bơi bé trai SOBIE tay dài kín đáo Sea Zale', 'Áo bơi', 'Trẻ em'),
  ('SP-0081', 'Đồ bơi BABY SOBIE liền thân tay dài Sea Mako', 'Đồ bơi liền thân', 'Trẻ em'),
  ('SP-0082', 'Quần váy bơi dài bé gái SOBIE kín đáo Sea Talia', 'Quần bơi', 'Trẻ em'),
  ('SP-0083', 'Đồ bơi bé gái SOBIE liền thân tay dài Sea Perla', 'Đồ bơi liền thân', 'Trẻ em'),
  ('SP-0084', 'Đồ bơi bé gái SOBIE liền thân váy tay dài Sea Dottie', 'Đồ bơi liền thân', 'Trẻ em'),
  ('SP-0085', 'Áo bơi bé gái SOBIE tay dài dễ thương Sea Mimi', 'Áo bơi', 'Trẻ em'),
  ('SP-0086', 'Áo bơi nữ SOBIE khoá kéo tay dài kín đáo chống nắng Sea Baby', 'Áo bơi', 'Trẻ em'),
  ('SP-0087', 'Áo bơi Teen SOBIE Croptop tay dài Sibling Belle', 'Áo bơi', 'Trẻ em'),
  ('SP-0088', 'Quần đi biển Teen bé trai SOBIE thoải mái vận động Sibling Ryan', 'Quần đi biển', 'Trẻ em'),
  ('SP-0089', 'Quần đi biển Teen bé trai SOBIE thoải mái vận động Sibling Rowan', 'Quần đi biển', 'Trẻ em'),
  ('SP-0090', 'Áo bơi Teen SOBIE tay ngắn kín đáo chống nắng Sibling Stone', 'Áo bơi', 'Trẻ em'),
  ('SP-0091', 'Áo bơi Teen SOBIE tay dài kín đáo chống nắng Sibling Cyrus', 'Áo bơi', 'Trẻ em'),
  ('SP-0092', 'Áo bơi Teen SOBIE tay ngắn kín đáo chống nắng Sibling Alan', 'Áo bơi', 'Trẻ em'),
  ('SP-0093', 'Áo bơi Teen SOBIE tay dài kín đáo chống nắng Sibling Atticus', 'Áo bơi', 'Trẻ em'),
  ('SP-0094', 'Quần bơi Teen bé gái SOBIE tôn dáng trẻ trung năng động Sibling Amber', 'Quần bơi', 'Trẻ em'),
  ('SP-0095', 'Quần đi biển Teen bé gái SOBIE nhẹ nhàng thoải mái Sibling Rose', 'Quần đi biển', 'Trẻ em'),
  ('SP-0096', 'Chân váy đi biển Teen bé gái Sibling Freya', 'Chân váy đi biển', 'Trẻ em'),
  ('SP-0097', 'Đồ bơi Teen bé gái SOBIE liền thân tay dài kín đáo chống nắng Sibling Sunny', 'Đồ bơi liền thân', 'Trẻ em'),
  ('SP-0098', 'Áo bơi Teen SOBIE tay dài kín đáo chống nắng Sibling Lillian', 'Áo bơi', 'Trẻ em'),
  ('SP-0099', 'Áo bơi Teen SOBIE croptop tay ngắn Sibling Ruby', 'Áo bơi', 'Trẻ em'),
  ('SP-0100', 'Wetsuit KID bé gái SOBIE liền thân tay dài giữ nhiệt màu hồng Warmy Pink', 'Wetsuit', 'Trẻ em'),
  ('SP-0101', 'Wetsuit KID bé gái SOBIE liền thân tay ngắn giữ nhiệt màu xanh Warmy Ocean Blue', 'Wetsuit', 'Trẻ em'),
  ('SP-0102', 'Wetsuit KID giữ nhiệt màu xanh Warmy Baby Blue', 'Wetsuit', 'Trẻ em');

-- Phụ kiện Sobie cho môi trường dev/demo, theo danh sách công khai ngày 28/11/2026.
-- Nguồn: https://sobie.vn/collections/tat-ca-phu-kien
-- Gán Unisex khi tên nguồn không nêu giới tính hoặc nhóm tuổi cụ thể.
INSERT INTO catalog.gender (gender_name) VALUES ('Unisex')
ON CONFLICT (gender_name) DO NOTHING;

INSERT INTO sobie_import_products (product_id, product_name, category_name, gender_name)
VALUES
  ('SP-0103', 'SET Mặt nạ lặn biển + Ống thở SOBIE White', 'Mặt nạ & ống thở', 'Unisex'),
  ('SP-0104', 'SET Mặt nạ lặn biển + Ống thở SOBIE Mint', 'Mặt nạ & ống thở', 'Unisex'),
  ('SP-0105', 'SET Mặt nạ lặn biển + Ống thở SOBIE Peach', 'Mặt nạ & ống thở', 'Unisex'),
  ('SP-0106', 'SET Mặt nạ lặn biển+Ống thở SOBIE Red', 'Mặt nạ & ống thở', 'Unisex'),
  ('SP-0107', 'SET Mặt nạ lặn biển + Ống thở SOBIE Navy', 'Mặt nạ & ống thở', 'Unisex'),
  ('SP-0108', 'Giày đi biển đa năng SOBIE Ocean Black', 'Giày đi biển', 'Unisex'),
  ('SP-0109', 'Giày đi biển đa năng SOBIE Ocean White', 'Giày đi biển', 'Unisex'),
  ('SP-0110', 'Nón chống nắng đi biển SOBIE Beach Hat Black', 'Nón chống nắng', 'Unisex'),
  ('SP-0111', 'Nón chống nắng đi biển SOBIE Beach Hat Navy', 'Nón chống nắng', 'Unisex'),
  ('SP-0112', 'Nón chống nắng đi biển SOBIE Beach Hat White', 'Nón chống nắng', 'Unisex'),
  ('SP-0113', 'Nón chống nắng đi biển SOBIE Beach Hat Peach', 'Nón chống nắng', 'Unisex'),
  ('SP-0114', 'Nón chống nắng SOBIE lướt sóng Surf Hat Black', 'Nón chống nắng', 'Unisex'),
  ('SP-0115', 'Nón chống nắng lướt sóng SOBIE Surf Hat Blue', 'Nón chống nắng', 'Unisex'),
  ('SP-0116', 'Poncho Trẻ em SOBIE 60x60 Dolphin', 'Khăn & áo choàng', 'Trẻ em'),
  ('SP-0117', 'Poncho Trẻ em SOBIE 60x60 Lemon', 'Khăn & áo choàng', 'Trẻ em'),
  ('SP-0118', 'Poncho Trẻ em SOBIE 60x60 Flamingo', 'Khăn & áo choàng', 'Trẻ em'),
  ('SP-0119', 'Poncho Trẻ em SOBIE 60x60 Mocha', 'Khăn & áo choàng', 'Trẻ em'),
  ('SP-0120', 'Poncho Người Lớn SOBIE 85x190 Yellow', 'Khăn & áo choàng', 'Unisex'),
  ('SP-0121', 'Poncho Người Lớn SOBIE 85x190 Tripple', 'Khăn & áo choàng', 'Unisex'),
  ('SP-0122', 'Nón bơi silicone cao cấp dành cho tóc dài SOBIE Black - Blue S25', 'Nón bơi', 'Unisex'),
  ('SP-0123', 'Nón bơi silicone cao cấp dành cho tóc dài SOBIE Black - White S26', 'Nón bơi', 'Unisex'),
  ('SP-0124', 'Nón bơi silicone cao cấp dành cho tóc dài SOBIE Blue - Wave S27', 'Nón bơi', 'Unisex'),
  ('SP-0125', 'Kính bơi Sobie Signature Sight Solar', 'Kính bơi', 'Unisex'),
  ('SP-0126', 'Kính bơi Sobie Signature Sight Vision', 'Kính bơi', 'Unisex'),
  ('SP-0127', 'Kính bơi Sobie Signature tráng gương Sight Lumina', 'Kính bơi', 'Unisex'),
  ('SP-0128', 'Kính bơi Sobie Signature Sight Navy', 'Kính bơi', 'Unisex'),
  ('SP-0129', 'Kính bơi Sobie Signature tráng gương Sight Arctic', 'Kính bơi', 'Unisex'),
  ('SP-0130', 'Kính bơi Sobie Signature Sight Edge', 'Kính bơi', 'Unisex'),
  ('SP-0131', 'Chân vịt tập bơi Sobie Silicone Blue CoreFins', 'Chân vịt', 'Unisex'),
  ('SP-0132', 'Chân vịt tập bơi Sobie Silicone Yellow CoreFins', 'Chân vịt', 'Unisex'),
  ('SP-0133', 'Chân vịt tập bơi Sobie Silicone Pink CoreFins', 'Chân vịt', 'Unisex'),
  ('SP-0134', 'Khăn bơi Microfiber Caro Blue 70x140', 'Khăn & áo choàng', 'Unisex'),
  ('SP-0135', 'Khăn bơi Microfiber Floral 70x140', 'Khăn & áo choàng', 'Unisex'),
  ('SP-0136', 'Khăn bơi Microfiber Red Dot 70x140', 'Khăn & áo choàng', 'Unisex'),
  ('SP-0137', 'Khăn bơi Microfiber Sand 70x140', 'Khăn & áo choàng', 'Unisex'),
  ('SP-0138', 'Khăn bơi Microfiber Yellow Stripe 70x140', 'Khăn & áo choàng', 'Unisex'),
  ('SP-0139', 'Khăn bơi Microfiber Polka Dot 70x140', 'Khăn & áo choàng', 'Unisex'),
  ('SP-0140', 'Khăn bơi Microfiber Pink Wave 70x140', 'Khăn & áo choàng', 'Unisex'),
  ('SP-0141', 'Khăn bơi Microfiber Caro 70x140', 'Khăn & áo choàng', 'Unisex'),
  ('SP-0142', 'Nón bơi Sobie Silicone Fruit Party', 'Nón bơi', 'Unisex'),
  ('SP-0143', 'Nón bơi SOBIE Ngọn Hải Đăng', 'Nón bơi', 'Unisex'),
  ('SP-0144', 'Nón bơi SOBIE silicone Chợ Nổi', 'Nón bơi', 'Unisex'),
  ('SP-0145', 'Nón bơi SOBIE silicone Cầu Rồng', 'Nón bơi', 'Unisex'),
  ('SP-0146', 'Nón bơi SOBIE silicone Hồ Gươm', 'Nón bơi', 'Unisex'),
  ('SP-0147', 'Nón bơi SOBIE silicone Đá Vôi', 'Nón bơi', 'Unisex'),
  ('SP-0148', 'Túi khô chống nước trong suốt 5L Peach', 'Túi & balo', 'Unisex'),
  ('SP-0149', 'Túi khô chống nước trong suốt 5L Olive', 'Túi & balo', 'Unisex'),
  ('SP-0150', 'Túi khô chống nước trong suốt 5L Opaline', 'Túi & balo', 'Unisex'),
  ('SP-0151', 'Túi khô 5L chống nước trong suốt Lemon', 'Túi & balo', 'Unisex'),
  ('SP-0152', 'Túi khô chống nước cao cấp 5L Pink Cosmos', 'Túi & balo', 'Unisex'),
  ('SP-0153', 'Túi khô chống nước cao cấp 5L Vermilion', 'Túi & balo', 'Unisex'),
  ('SP-0154', 'Túi khô chống nước cao cấp 5L Lime', 'Túi & balo', 'Unisex'),
  ('SP-0155', 'Túi khô chống nước cao cấp 5L Blue', 'Túi & balo', 'Unisex'),
  ('SP-0156', 'Túi khô chống nước cao cấp 10L Night', 'Túi & balo', 'Unisex'),
  ('SP-0157', 'Túi khô chống nước cao cấp 10L Beach', 'Túi & balo', 'Unisex'),
  ('SP-0158', 'Túi khô chống nước cao cấp 10L Sunstruck', 'Túi & balo', 'Unisex'),
  ('SP-0159', 'Túi khô chống nước cao cấp 10L Sobie', 'Túi & balo', 'Unisex'),
  ('SP-0160', 'Nón bơi silicone cao cấp Sobie Be Free Swim Cap S304', 'Nón bơi', 'Unisex'),
  ('SP-0161', 'Áo choàng tắm Poncho trẻ em Whale', 'Khăn & áo choàng', 'Trẻ em'),
  ('SP-0162', 'Áo choàng tắm Poncho trẻ em Dinosaur', 'Khăn & áo choàng', 'Trẻ em'),
  ('SP-0163', 'Áo choàng tắm Poncho trẻ em Bunny', 'Khăn & áo choàng', 'Trẻ em'),
  ('SP-0164', 'Túi đi biển dây rút White Navy SOBIE', 'Túi & balo', 'Unisex'),
  ('SP-0165', 'Balo Chống Nước T.O.U Orange', 'Túi & balo', 'Unisex'),
  ('SP-0166', 'Balo Chống Nước T.O.U Black', 'Túi & balo', 'Unisex'),
  ('SP-0167', 'Balo Chống Nước T.O.U Grey', 'Túi & balo', 'Unisex'),
  ('SP-0168', 'Kính bơi SOBIE cao cấp tráng gương, chống sương, UV - Amber Mirror S06', 'Kính bơi', 'Unisex'),
  ('SP-0169', 'Kính bơi SOBIE cao cấp, chống sương, UV - Blue S04', 'Kính bơi', 'Unisex'),
  ('SP-0170', 'Kính bơi SOBIE cao cấp tráng gương, chống sương, UV - Clear Mirror S05', 'Kính bơi', 'Unisex'),
  ('SP-0171', 'Kính bơi SOBIE cao cấp, chống sương, UV - Dark Grey S03', 'Kính bơi', 'Unisex'),
  ('SP-0172', 'Kính bơi SOBIE cao cấp tráng gương, chống sương, UV - Amber Light Mirror S02', 'Kính bơi', 'Unisex'),
  ('SP-0173', 'Kính bơi SOBIE cao cấp tráng gương, chống sương, UV - Blue Mirror S01', 'Kính bơi', 'Unisex'),
  ('SP-0174', 'Nón chống nắng trẻ em màu đỏ Baby Cute', 'Nón chống nắng', 'Trẻ em'),
  ('SP-0175', 'Nón chống nắng trẻ em màu tím Baby Tee', 'Nón chống nắng', 'Trẻ em'),
  ('SP-0176', 'Nón chống nắng trẻ em màu xanh Baby Boo', 'Nón chống nắng', 'Trẻ em'),
  ('SP-0177', 'Nón chống nắng trẻ em màu vàng Baby Light', 'Nón chống nắng', 'Trẻ em'),
  ('SP-0178', 'Nón chống nắng trẻ em màu xanh Baby Shark', 'Nón chống nắng', 'Trẻ em'),
  ('SP-0179', 'Nón chống nắng trẻ em màu biển Baby Doll', 'Nón chống nắng', 'Trẻ em'),
  ('SP-0180', 'Kính bơi SOBIE cao cấp, chống sương, UV - Blue S07', 'Kính bơi', 'Unisex'),
  ('SP-0181', 'Kính bơi trẻ em SOBIE cao cấp tráng gương, chống sương, UV - Blue Mirror S08', 'Kính bơi', 'Trẻ em'),
  ('SP-0182', 'Kính bơi trẻ em SOBIE cao cấp chống sương, UV - Clear Yellow S09', 'Kính bơi', 'Trẻ em'),
  ('SP-0183', 'Kính bơi trẻ em SOBIE cao cấp tráng gương, chống sương, UV - Pink Mirror S10', 'Kính bơi', 'Trẻ em'),
  ('SP-0184', 'Kính bơi trẻ em SOBIE cao cấp tráng gương, chống sương, UV - Clear Mirror Blue S11', 'Kính bơi', 'Trẻ em'),
  ('SP-0185', 'Nón bơi silicone cao cấp SOBIE Black - Blue S12', 'Nón bơi', 'Unisex'),
  ('SP-0186', 'Nón bơi silicone cao cấp SOBIE Blue - Wave S13', 'Nón bơi', 'Unisex'),
  ('SP-0187', 'Nón bơi silicone cao cấp SOBIE Neon - Black S14', 'Nón bơi', 'Unisex'),
  ('SP-0188', 'Nón bơi silicone cao cấp SOBIE Black - White S15', 'Nón bơi', 'Unisex'),
  ('SP-0189', 'Nón bơi silicone cao cấp SOBIE Good Life S16', 'Nón bơi', 'Unisex'),
  ('SP-0190', 'Nón bơi silicone cao cấp SOBIE SOBIE - Love S17', 'Nón bơi', 'Unisex'),
  ('SP-0191', 'Nón bơi nữ silicone cao cấp dành cho tóc dài SOBIE White S18', 'Nón bơi', 'Nữ'),
  ('SP-0192', 'Nón bơi nữ silicone cao cấp dành cho tóc dài SOBIE Pink S19', 'Nón bơi', 'Nữ'),
  ('SP-0193', 'Nón bơi nữ silicone cao cấp dành cho tóc dài KeepSwimming S20', 'Nón bơi', 'Nữ'),
  ('SP-0194', 'Nón bơi trẻ em sIlicone cao cấp SOBIE - Neon S21', 'Nón bơi', 'Trẻ em'),
  ('SP-0195', 'Nón bơi trẻ em sIlicone cao cấp SOBIE - Black S22', 'Nón bơi', 'Trẻ em'),
  ('SP-0196', 'Nón bơi trẻ em sIlicone cao cấp SOBIE Ribbon Pink S23', 'Nón bơi', 'Trẻ em'),
  ('SP-0197', 'Mút nâng ngực tam giác loại dày siêu đàn hồi cao cấp SOBIE ĐEN', 'Mút ngực', 'Unisex'),
  ('SP-0198', 'Mút nâng ngực tam giác loại dày siêu đàn hồi cao cấp SOBIE DA', 'Mút ngực', 'Unisex');

INSERT INTO catalog.product
  (product_id, product_name, product_status, product_gender_key, product_category_key)
SELECT i.product_id, i.product_name, 'ACTIVE', g.gender_key, c.category_key
FROM sobie_import_products i
JOIN catalog.gender g ON g.gender_name = i.gender_name
JOIN catalog.category c ON c.category_name = i.category_name;

UPDATE catalog.product AS p
SET product_description = v.description
FROM (VALUES
  ('SP-0003', 'Đồ bơi nữ liền thân Performance LANE Short-Sleeve Sotek™ màu đen có tay ngắn, dành cho tập luyện bơi.'),
  ('SP-0004', 'Annabella là mẫu đồ bơi nữ SOBIE liền thân dáng váy, thiết kế sát nách.'),
  ('SP-0005', 'Valeria là đồ bơi nữ liền thân của SOBIE với tay ngắn và kiểu dáng kín đáo.'),
  ('SP-0006', 'Quincy là mẫu đồ bơi nữ SOBIE liền thân kín đáo với tay dài.'),
  ('SP-0007', 'Navysuit có dáng liền thân và tay dài, dành cho người muốn chọn đồ bơi nữ kín đáo.'),
  ('SP-0008', 'Angela là mẫu đồ bơi nữ dáng váy liền thân, tay ngắn và kín đáo.'),
  ('SP-0009', 'Performance LANE Training Soendu™ màu đen là đồ bơi nữ liền thân dành cho tập luyện.'),
  ('SP-0010', 'Performance LANE Open-back Sotek™ màu đen là đồ bơi nữ liền thân hở lưng dành cho tập luyện.'),
  ('SP-0011', 'Mẫu đồ bơi nữ tập luyện Performance LANE Open-back Sotek™ màu đỏ có dáng liền thân và phần lưng hở.'),
  ('SP-0012', 'Mẫu Performance LANE Strap X-Back Sotek™ màu đen là đồ bơi nữ liền thân, có dây bắt chéo chữ X ở lưng và dành cho tập luyện.'),
  ('SP-0013', 'Performance LANE Strap X-Back Sotek™ màu đỏ có dáng liền thân và dây lưng bắt chéo chữ X, dành cho nữ tập luyện bơi.'),
  ('SP-0014', 'Sea Side - New là mẫu đồ bơi nữ SOBIE dáng váy liền thân, tay ngắn và kín đáo.'),
  ('SP-0015', 'Ocean Louisa là wetsuit nữ giữ nhiệt dày 1,5 mm, kiểu toàn thân và sát nách.'),
  ('SP-0016', 'Ocean Wave là wetsuit nữ giữ nhiệt kiểu toàn thân, dày 2,5 mm và có khóa kéo phía trước.'),
  ('SP-0017', 'Wetsuit nữ Ocean Rica có kiểu Half Body tay ngắn, dày 1,5 mm và giữ nhiệt.'),
  ('SP-0018', 'Wetsuit nữ Ocean Santa có kiểu Half Body tay dài, dày 1,5 mm và giữ nhiệt.'),
  ('SP-0019', 'Hot Ora là mẫu đồ bơi nữ SOBIE kiểu monokini liền thân.'),
  ('SP-0020', 'Hot Hot gồm đồ bơi nữ monokini liền thân và váy voan dài đi kèm.'),
  ('SP-0021', 'Hot Scoop là mẫu monokini liền thân dành cho nữ của SOBIE.'),
  ('SP-0022', 'Hot Golden là bộ bikini nữ hai mảnh của SOBIE với họa tiết ca rô.'),
  ('SP-0023', 'So Hot là bộ bikini họa tiết ca rô, đi kèm váy choàng voan.'),
  ('SP-0024', 'Bộ bikini nữ Hot Pearl gồm hai mảnh với họa tiết ca rô.'),
  ('SP-0025', 'Sea Lia là chân váy đi biển nữ của SOBIE có kiểu dáng kín đáo.'),
  ('SP-0026', 'Sea Hot là mẫu quần bikini nữ của SOBIE.'),
  ('SP-0027', 'Sea Nity là quần bơi nữ dáng short hai lớp, kiểu kín đáo.'),
  ('SP-0028', 'Sea Naty là quần đi biển nữ dáng short có hai lớp.'),
  ('SP-0029', 'Sea Saly là mẫu đồ bơi nữ kiểu monokini cổ yếm.'),
  ('SP-0030', 'Sea Abyss là mẫu monokini dành cho nữ của SOBIE.'),
  ('SP-0031', 'Sea Kailani là áo bơi nữ SOBIE dáng croptop với tay dài.'),
  ('SP-0032', 'Sea Beryl là đồ bơi nữ kiểu monokini có phần lưng khoét.'),
  ('SP-0033', 'Sea Muriel là mẫu đồ bơi nữ kiểu monokini của SOBIE.'),
  ('SP-0034', 'Sea Ice là mẫu đồ bơi nữ SOBIE dáng monokini liền thân.'),
  ('SP-0035', 'Sea Dorian là áo bơi nữ tay dài chống nắng với kiểu dáng kín đáo và khóa kéo.'),
  ('SP-0036', 'Sea Tide là áo bơi nữ chống nắng có khóa kéo và tay dài xỏ ngón. Mẫu có kiểu dáng kín đáo.'),
  ('SP-0037', 'Sea Bay là mẫu áo bơi nữ của SOBIE với tay dài và kiểu dáng kín đáo.'),
  ('SP-0038', 'Sea Shell là mẫu đồ bơi nữ SOBIE liền thân, tay dài và chống nắng.'),
  ('SP-0039', 'Sea Horse là đồ bơi nữ kiểu liền thân tay dài trong dòng đồ bơi chống nắng của SOBIE.'),
  ('SP-0040', 'Sea Bless là mẫu đồ bơi nữ chống nắng, kiểu liền thân có phần quần và tay dài.'),
  ('SP-0041', 'Sea Shore là đồ bơi nữ chống nắng dáng váy liền thân với tay dài.'),
  ('SP-0042', 'Sea Side là đồ bơi nữ SOBIE dáng váy liền thân, có tay ngắn và kiểu dáng kín đáo.'),
  ('SP-0043', 'Aqua Daniel là quần bơi nam dáng boxer của Sobie.'),
  ('SP-0044', 'Aqua William là mẫu quần boxer dành cho nam khi bơi.'),
  ('SP-0045', 'Aqua Andrew là quần bơi nam kiểu jammer của Sobie.'),
  ('SP-0046', 'Mẫu Aqua Chad là quần bơi nam dáng jammer.'),
  ('SP-0047', 'Aqua Max là mẫu quần jammer dành cho nam khi bơi.'),
  ('SP-0048', 'Wetsuit nam Ocean Tube có kiểu Half Body tay ngắn, dày 1,5 mm và giữ nhiệt.'),
  ('SP-0049', 'Ocean Swell là wetsuit nam giữ nhiệt kiểu Half Body tay dài, dày 1,5 mm.'),
  ('SP-0050', 'Ocean Pulse là wetsuit nam giữ nhiệt kiểu toàn thân, dày 2,5 mm và có khóa kéo phía trước.'),
  ('SP-0051', 'Sea Morgan là quần đi biển dành cho nam của SOBIE.'),
  ('SP-0052', 'Sea Shark là mẫu quần đi biển nam của SOBIE.'),
  ('SP-0053', 'Mẫu Sea Stripe thuộc dòng quần đi biển nam của SOBIE.'),
  ('SP-0054', 'Sea Night là một mẫu quần đi biển dành cho nam của SOBIE.'),
  ('SP-0055', 'Sea Star là áo bơi nam chống nắng với tay dài và kiểu dáng kín đáo.'),
  ('SP-0056', 'Sea Lion là áo bơi nam SOBIE kiểu tay ngắn kín đáo.'),
  ('SP-0057', 'Sea Halin là áo bơi nam chống nắng có tay dài, khóa kéo và kiểu dáng kín đáo.'),
  ('SP-0058', 'Sea Crew là mẫu áo bơi nam tay ngắn có kiểu dáng kín đáo của SOBIE.'),
  ('SP-0059', 'Aqua Canyon là quần bơi nam kiểu boxer.'),
  ('SP-0060', 'Aqua Sunset là mẫu quần bơi nam dáng jammer.'),
  ('SP-0061', 'Aqua Glacier là quần jammer dành cho nam khi bơi.'),
  ('SP-0062', 'Mẫu Aqua Earth là quần bơi nam kiểu jammer.'),
  ('SP-0063', 'Aqua Breeze là quần bơi nam dáng jammer thuộc dòng Aqua.'),
  ('SP-0064', 'Quần bơi nam Soendu™ LEO Wildskin có dáng legging.'),
  ('SP-0065', 'Soendu™ LEO Ferox là mẫu quần bơi nam dáng boxer.'),
  ('SP-0066', 'Mẫu LEO Cheetah Soendu™ là quần bơi nam kiểu boxer.'),
  ('SP-0067', 'LEO Jungle Soendu™ là quần bơi nam dáng brief.'),
  ('SP-0068', 'Mẫu LEO Deep Soendu™ là quần bơi kiểu brief dành cho nam.'),
  ('SP-0069', 'LEO Navy Soendu™ là quần bơi nam dáng jammer.'),
  ('SP-0070', 'Mẫu LEO Savage Soendu™ là quần jammer dành cho nam khi bơi.'),
  ('SP-0071', 'LEO Night Soendu™ là mẫu quần bơi nam kiểu jammer.'),
  ('SP-0072', 'LEO Claw Soendu™ là quần bơi kiểu jammer dành cho nam.'),
  ('SP-0073', 'Sea Ariel là quần bơi bé gái có kiểu dáng kín đáo của SOBIE.'),
  ('SP-0074', 'Sea Finn là áo bơi bé gái kiểu kín đáo với tay dài.'),
  ('SP-0075', 'Sea Wade là quần bơi trẻ em dáng dài và kín đáo.'),
  ('SP-0076', 'Sea Hurley là mẫu áo bơi tay dài của SOBIE dành cho bé trai.'),
  ('SP-0077', 'Sea Kai là áo bơi tay ngắn của SOBIE dành cho bé trai.'),
  ('SP-0078', 'Sea Cove là quần đi biển dành cho bé trai với kiểu dáng kín đáo.'),
  ('SP-0079', 'Sea Ronan là mẫu quần đi biển kín đáo của SOBIE cho bé trai.'),
  ('SP-0080', 'Sea Zale là áo bơi bé trai kiểu tay dài kín đáo.'),
  ('SP-0081', 'Sea Mako thuộc dòng đồ bơi Baby của SOBIE và có dáng liền thân tay dài.'),
  ('SP-0082', 'Sea Talia là quần váy bơi dáng dài, kiểu kín đáo dành cho bé gái.'),
  ('SP-0083', 'Sea Perla là mẫu đồ bơi liền thân tay dài dành cho bé gái.'),
  ('SP-0084', 'Sea Dottie là đồ bơi bé gái kiểu váy liền thân có tay dài.'),
  ('SP-0085', 'Sea Mimi là áo bơi tay dài của SOBIE dành cho bé gái.'),
  ('SP-0086', 'Sea Baby là áo bơi SOBIE tay dài chống nắng, có khóa kéo và kiểu dáng kín đáo.'),
  ('SP-0087', 'Sibling Belle là áo bơi tuổi teen dáng croptop có tay dài.'),
  ('SP-0088', 'Sibling Ryan là mẫu quần đi biển của SOBIE dành cho bé trai tuổi teen.'),
  ('SP-0089', 'Sibling Rowan là quần đi biển dành cho bé trai tuổi teen.'),
  ('SP-0090', 'Sibling Stone là áo bơi tuổi teen tay ngắn chống nắng, thiết kế kín đáo.'),
  ('SP-0091', 'Sibling Cyrus là áo bơi tuổi teen chống nắng với tay dài và kiểu dáng kín đáo.'),
  ('SP-0092', 'Sibling Alan là mẫu áo bơi tuổi teen tay ngắn, kiểu kín đáo và chống nắng.'),
  ('SP-0093', 'Sibling Atticus là mẫu áo bơi tuổi teen tay dài chống nắng có kiểu dáng kín đáo.'),
  ('SP-0094', 'Sibling Amber là mẫu quần bơi của SOBIE dành cho bé gái tuổi teen.'),
  ('SP-0095', 'Sibling Rose là quần đi biển của SOBIE dành cho bé gái tuổi teen.'),
  ('SP-0096', 'Sibling Freya là chân váy đi biển dành cho bé gái tuổi teen.'),
  ('SP-0097', 'Sibling Sunny là đồ bơi chống nắng dành cho bé gái tuổi teen, kiểu liền thân tay dài kín đáo.'),
  ('SP-0098', 'Sibling Lillian là áo bơi tuổi teen tay dài chống nắng, kiểu kín đáo.'),
  ('SP-0099', 'Sibling Ruby là mẫu áo bơi tuổi teen dáng croptop tay ngắn.'),
  ('SP-0100', 'Warmy Pink là wetsuit giữ nhiệt màu hồng dành cho bé gái, kiểu liền thân tay dài.'),
  ('SP-0101', 'Warmy Ocean Blue là wetsuit giữ nhiệt màu xanh dành cho bé gái, kiểu liền thân tay ngắn.'),
  ('SP-0102', 'Warmy Baby Blue là mẫu wetsuit giữ nhiệt màu xanh dành cho trẻ em.'),
  ('SP-0103', 'Bộ SOBIE White màu trắng gồm mặt nạ lặn biển và ống thở.'),
  ('SP-0104', 'Phiên bản Mint của SOBIE gồm mặt nạ lặn biển và ống thở.'),
  ('SP-0105', 'SOBIE Peach là bộ phụ kiện gồm mặt nạ lặn biển và ống thở.'),
  ('SP-0106', 'Bộ SOBIE Red màu đỏ gồm mặt nạ lặn biển và ống thở.'),
  ('SP-0107', 'Phiên bản Navy của bộ phụ kiện SOBIE gồm mặt nạ lặn biển và ống thở.'),
  ('SP-0108', 'Ocean Black là mẫu giày đi biển đa năng màu đen của SOBIE.'),
  ('SP-0109', 'Ocean White là mẫu giày đi biển đa năng màu trắng của SOBIE.'),
  ('SP-0110', 'Beach Hat Black là nón chống nắng đi biển màu đen của SOBIE. Vòng đầu phù hợp: 55–60 cm.'),
  ('SP-0111', 'Beach Hat Navy là mẫu nón chống nắng đi biển của SOBIE phiên bản Navy. Vòng đầu phù hợp: 55–60 cm.'),
  ('SP-0112', 'Beach Hat White là nón chống nắng màu trắng của SOBIE dùng khi đi biển. Vòng đầu phù hợp: 55–60 cm.'),
  ('SP-0113', 'Beach Hat Peach là mẫu nón chống nắng đi biển phiên bản Peach. Vòng đầu phù hợp: 55–60 cm.'),
  ('SP-0114', 'Surf Hat Black là nón chống nắng màu đen của SOBIE dành cho lướt sóng. Vòng đầu phù hợp: 55–60 cm.'),
  ('SP-0115', 'Surf Hat Blue là nón chống nắng màu xanh của SOBIE dành cho lướt sóng. Vòng đầu phù hợp: 55–60 cm.'),
  ('SP-0116', 'Dolphin là áo choàng poncho của SOBIE dành cho trẻ em, kích thước 60 × 60.'),
  ('SP-0117', 'Phiên bản Lemon là áo choàng poncho trẻ em của SOBIE, kích thước 60 × 60.'),
  ('SP-0118', 'Flamingo là mẫu poncho dành cho trẻ em của SOBIE, kích thước 60 × 60.'),
  ('SP-0119', 'Mocha là mẫu áo choàng poncho trẻ em, kích thước 60 × 60.'),
  ('SP-0120', 'Mẫu poncho Yellow màu vàng của SOBIE dành cho người lớn, kích thước 85 × 190.'),
  ('SP-0121', 'Tripple là áo choàng poncho SOBIE dành cho người lớn, kích thước 85 × 190.'),
  ('SP-0122', 'Mẫu nón bơi silicone S25 phối đen và xanh, dành cho người có tóc dài.'),
  ('SP-0123', 'Mẫu nón bơi silicone S26 phối đen và trắng, dành cho người có tóc dài.'),
  ('SP-0124', 'Blue - Wave S27 là nón bơi silicone của SOBIE dành cho người có tóc dài.'),
  ('SP-0125', 'Sight Solar là một mẫu kính bơi thuộc dòng Sobie Signature.'),
  ('SP-0126', 'Sight Vision là mẫu kính bơi của dòng Sobie Signature.'),
  ('SP-0127', 'Sight Lumina là kính bơi tráng gương thuộc dòng Sobie Signature.'),
  ('SP-0128', 'Sight Navy là mẫu kính bơi thuộc dòng Sobie Signature phiên bản Navy.'),
  ('SP-0129', 'Sight Arctic là mẫu kính bơi Sobie Signature có tròng tráng gương.'),
  ('SP-0130', 'Sight Edge là mẫu kính bơi thuộc dòng Sobie Signature.'),
  ('SP-0131', 'CoreFins Blue là chân vịt silicone màu xanh của Sobie dùng để tập bơi.'),
  ('SP-0132', 'CoreFins Yellow là chân vịt tập bơi bằng silicone, màu vàng.'),
  ('SP-0133', 'CoreFins Pink là chân vịt silicone màu hồng dành cho tập bơi.'),
  ('SP-0134', 'Caro Blue là khăn bơi microfiber họa tiết ca rô xanh, kích thước 70 × 140.'),
  ('SP-0135', 'Floral là khăn bơi microfiber họa tiết hoa, kích thước 70 × 140.'),
  ('SP-0136', 'Red Dot là khăn bơi microfiber họa tiết chấm đỏ, kích thước 70 × 140.'),
  ('SP-0137', 'Khăn bơi microfiber phiên bản Sand có kích thước 70 × 140.'),
  ('SP-0138', 'Yellow Stripe là khăn bơi microfiber họa tiết sọc vàng, kích thước 70 × 140.'),
  ('SP-0139', 'Polka Dot là khăn bơi microfiber họa tiết chấm bi, kích thước 70 × 140.'),
  ('SP-0140', 'Pink Wave là mẫu khăn bơi microfiber kích thước 70 × 140.'),
  ('SP-0141', 'Mẫu khăn bơi microfiber họa tiết ca rô có kích thước 70 × 140.'),
  ('SP-0142', 'Fruit Party là mẫu nón bơi silicone của Sobie.'),
  ('SP-0143', 'Ngọn Hải Đăng là một mẫu nón bơi của SOBIE.'),
  ('SP-0144', 'Chợ Nổi là mẫu nón bơi bằng silicone của SOBIE.'),
  ('SP-0145', 'Cầu Rồng là mẫu nón bơi silicone của SOBIE.'),
  ('SP-0146', 'Hồ Gươm là một mẫu nón bơi silicone của SOBIE.'),
  ('SP-0147', 'Đá Vôi là mẫu nón bơi silicone của SOBIE.'),
  ('SP-0148', 'Mẫu Peach là túi khô chống nước trong suốt, dung tích 5 lít.'),
  ('SP-0149', 'Mẫu Olive là túi khô trong suốt có dung tích 5 lít và thiết kế chống nước.'),
  ('SP-0150', 'Opaline là mẫu túi khô chống nước trong suốt có dung tích 5 lít.'),
  ('SP-0151', 'Lemon là túi khô chống nước, kiểu trong suốt và dung tích 5 lít.'),
  ('SP-0152', 'Pink Cosmos là mẫu túi khô chống nước dung tích 5 lít.'),
  ('SP-0153', 'Mẫu Vermilion là túi khô chống nước dung tích 5 lít.'),
  ('SP-0154', 'Phiên bản Lime là túi khô chống nước dung tích 5 lít.'),
  ('SP-0155', 'Mẫu Blue là túi khô chống nước màu xanh, dung tích 5 lít.'),
  ('SP-0156', 'Night là phiên bản túi khô chống nước có dung tích 10 lít.'),
  ('SP-0157', 'Mẫu Beach là túi khô chống nước dung tích 10 lít.'),
  ('SP-0158', 'Sunstruck là mẫu túi khô chống nước có dung tích 10 lít.'),
  ('SP-0159', 'Phiên bản Sobie là túi khô chống nước dung tích 10 lít.'),
  ('SP-0160', 'Be Free S304 là nón bơi silicone của Sobie.'),
  ('SP-0161', 'Whale là mẫu áo choàng tắm kiểu poncho dành cho trẻ em.'),
  ('SP-0162', 'Dinosaur là áo choàng tắm poncho dành cho trẻ em.'),
  ('SP-0163', 'Bunny là mẫu áo choàng tắm poncho cho trẻ em.'),
  ('SP-0164', 'Túi đi biển SOBIE White Navy có kiểu đóng bằng dây rút.'),
  ('SP-0165', 'T.O.U Orange là balo chống nước màu cam.'),
  ('SP-0166', 'T.O.U Black là mẫu balo chống nước màu đen.'),
  ('SP-0167', 'T.O.U Grey là mẫu balo chống nước màu xám.'),
  ('SP-0168', 'Amber Mirror S06 là kính bơi SOBIE tráng gương, có tính năng chống sương và chống UV.'),
  ('SP-0169', 'Blue S04 là kính bơi SOBIE màu xanh có tính năng chống sương và chống UV.'),
  ('SP-0170', 'Clear Mirror S05 là kính bơi SOBIE tráng gương, chống sương và chống UV.'),
  ('SP-0171', 'Dark Grey S03 là kính bơi SOBIE màu xám đậm có tính năng chống sương và chống UV.'),
  ('SP-0172', 'Amber Light Mirror S02 là kính bơi SOBIE tráng gương có tính năng chống sương và chống UV.'),
  ('SP-0173', 'Blue Mirror S01 là mẫu kính bơi SOBIE tráng gương màu xanh, chống sương và chống UV.'),
  ('SP-0174', 'Baby Cute là nón chống nắng màu đỏ dành cho trẻ em.'),
  ('SP-0175', 'Baby Tee là mẫu nón chống nắng trẻ em màu tím.'),
  ('SP-0176', 'Baby Boo là nón chống nắng trẻ em màu xanh.'),
  ('SP-0177', 'Baby Light là mẫu nón chống nắng màu vàng dành cho trẻ em.'),
  ('SP-0178', 'Baby Shark là nón chống nắng màu xanh dành cho trẻ em.'),
  ('SP-0179', 'Baby Doll là mẫu nón chống nắng trẻ em màu xanh biển.'),
  ('SP-0180', 'Blue S07 là mẫu kính bơi SOBIE màu xanh, có tính năng chống sương và chống UV.'),
  ('SP-0181', 'Blue Mirror S08 là kính bơi trẻ em SOBIE tráng gương màu xanh có tính năng chống sương và chống UV.'),
  ('SP-0182', 'Clear Yellow S09 là kính bơi trẻ em của SOBIE có tính năng chống sương và chống UV.'),
  ('SP-0183', 'Pink Mirror S10 là kính bơi trẻ em SOBIE tráng gương màu hồng, chống sương và chống UV.'),
  ('SP-0184', 'Clear Mirror Blue S11 là kính bơi trẻ em SOBIE tráng gương có tính năng chống sương và chống UV.'),
  ('SP-0185', 'Black - Blue S12 là nón bơi silicone của SOBIE phối đen và xanh.'),
  ('SP-0186', 'Blue - Wave S13 là mẫu nón bơi silicone của SOBIE.'),
  ('SP-0187', 'Neon - Black S14 là nón bơi silicone của SOBIE phối màu neon và đen.'),
  ('SP-0188', 'Black - White S15 là nón bơi silicone của SOBIE phối đen và trắng.'),
  ('SP-0189', 'Good Life S16 là mẫu nón bơi silicone của SOBIE.'),
  ('SP-0190', 'SOBIE - Love S17 là một mẫu nón bơi silicone của SOBIE.'),
  ('SP-0191', 'White S18 là nón bơi silicone màu trắng dành cho nữ có tóc dài.'),
  ('SP-0192', 'Pink S19 là nón bơi silicone màu hồng dành cho nữ có tóc dài.'),
  ('SP-0193', 'KeepSwimming S20 là mẫu nón bơi silicone dành cho nữ có tóc dài.'),
  ('SP-0194', 'Neon S21 là nón bơi silicone của SOBIE dành cho trẻ em, phiên bản Neon.'),
  ('SP-0195', 'Black S22 là nón bơi silicone màu đen dành cho trẻ em.'),
  ('SP-0196', 'Ribbon Pink S23 là mẫu nón bơi silicone dành cho trẻ em, phiên bản Ribbon Pink.'),
  ('SP-0197', 'Mút nâng ngực SOBIE màu đen có dạng tam giác, loại dày và có độ đàn hồi.'),
  ('SP-0198', 'Mút nâng ngực SOBIE màu da có dạng tam giác, loại dày và có độ đàn hồi.')
) AS v(product_id, description)
WHERE p.product_id = v.product_id;

INSERT INTO catalog.gallery (gallery_product_key, gallery_order_no, gallery_url)
SELECT p.product_key, g.order_no, g.url
FROM (VALUES
  ('SP-0003', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-lien-than-chuyen-tap-luyen-performance-lane-short-sleeve-sotek-black/01-e924f092bfd5578335ac.jpg'),
  ('SP-0003', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-lien-than-chuyen-tap-luyen-performance-lane-short-sleeve-sotek-black/02-506e391627fc939a5a62.jpg'),
  ('SP-0003', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-lien-than-chuyen-tap-luyen-performance-lane-short-sleeve-sotek-black/03-502db0e224980d26cc9a.jpg'),
  ('SP-0003', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-lien-than-chuyen-tap-luyen-performance-lane-short-sleeve-sotek-black/04-a2ed8e5d562cb4e3fce2.jpg'),
  ('SP-0003', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-lien-than-chuyen-tap-luyen-performance-lane-short-sleeve-sotek-black/05-16437391bed421f131d7.jpg'),
  ('SP-0003', 6, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-lien-than-chuyen-tap-luyen-performance-lane-short-sleeve-sotek-black/06-d4df346c0745e9514b3d.jpg'),
  ('SP-0003', 7, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-lien-than-chuyen-tap-luyen-performance-lane-short-sleeve-sotek-black/07-e5b4bf5db37a9948cb5b.jpg'),
  ('SP-0004', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-vay-sat-nach-annabella/01-fefe40b18687561ad1ae.png'),
  ('SP-0004', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-vay-sat-nach-annabella/02-caddce98a88dc1ad8d2a.png'),
  ('SP-0004', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-vay-sat-nach-annabella/03-a616dc921ec93e5d6ea7.png'),
  ('SP-0004', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-vay-sat-nach-annabella/04-ab6ca5b1d2b884610d95.png'),
  ('SP-0004', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-vay-sat-nach-annabella/05-6be497a8a4a2e877bf98.png'),
  ('SP-0004', 6, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-vay-sat-nach-annabella/06-fab34370f62b98354719.png'),
  ('SP-0004', 7, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-vay-sat-nach-annabella/07-133bbed47d876d6a1a1c.png'),
  ('SP-0004', 8, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-vay-sat-nach-annabella/08-52066c097621988ddd07.png'),
  ('SP-0005', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-tay-ngan-kin-dao-valeria/01-c7fe1cfae2fc0b8391aa.png'),
  ('SP-0005', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-tay-ngan-kin-dao-valeria/02-90ca433703e73be263d4.png'),
  ('SP-0005', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-tay-ngan-kin-dao-valeria/03-4253048541f92a70a145.png'),
  ('SP-0005', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-tay-ngan-kin-dao-valeria/04-ca2993d808da2702c861.png'),
  ('SP-0005', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-tay-ngan-kin-dao-valeria/05-287bdefe637a0b031cbd.png'),
  ('SP-0005', 6, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-tay-ngan-kin-dao-valeria/06-0dc433a1e554c962fdac.png'),
  ('SP-0005', 7, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-tay-ngan-kin-dao-valeria/07-23ac5eac5179de14a864.png'),
  ('SP-0006', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-tay-dai-kin-dao-quincy/01-aef7060105aef0596d3c.png'),
  ('SP-0006', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-tay-dai-kin-dao-quincy/02-2297153c3e1dff71e8f3.png'),
  ('SP-0006', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-tay-dai-kin-dao-quincy/03-9dce94d4bc2381bf5077.png'),
  ('SP-0006', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-tay-dai-kin-dao-quincy/04-2582da05122cc1b6cdd0.png'),
  ('SP-0006', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-tay-dai-kin-dao-quincy/05-521f80f417ed2fb1cb85.png'),
  ('SP-0006', 6, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-tay-dai-kin-dao-quincy/06-b99c0a01b0d06ab3edf5.png'),
  ('SP-0006', 7, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-tay-dai-kin-dao-quincy/07-bbfd4173bb9425cf5ff1.png'),
  ('SP-0006', 8, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-tay-dai-kin-dao-quincy/08-30ca12e216fa6477e5ec.png'),
  ('SP-0007', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-tay-dai-kin-dao-navysuit/01-ba4cce9d3e33207534fe.png'),
  ('SP-0007', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-tay-dai-kin-dao-navysuit/02-14eeeacd66e260a9d42b.png'),
  ('SP-0007', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-tay-dai-kin-dao-navysuit/03-099d954d8fd6d898f5c6.png'),
  ('SP-0007', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-tay-dai-kin-dao-navysuit/04-40db53470bb26af81eda.png'),
  ('SP-0007', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-tay-dai-kin-dao-navysuit/05-82bb4ac3d721fd0c1093.png'),
  ('SP-0007', 6, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-tay-dai-kin-dao-navysuit/06-6a2c8ae037b470a6de28.png'),
  ('SP-0007', 7, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-tay-dai-kin-dao-navysuit/07-98fa37097feae1c7441d.png'),
  ('SP-0007', 8, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-tay-dai-kin-dao-navysuit/08-92e4c69294301f4b1b92.png'),
  ('SP-0007', 9, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-tay-dai-kin-dao-navysuit/09-fc32f2db51b7ed294641.png'),
  ('SP-0008', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-vay-tay-ngan-kin-dao-angela/01-5a1ee21a30f9a6d17d9e.png'),
  ('SP-0008', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-vay-tay-ngan-kin-dao-angela/02-247a7652a9ed2f115847.png'),
  ('SP-0008', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-vay-tay-ngan-kin-dao-angela/03-49fae2443d8cc975a482.png'),
  ('SP-0008', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-vay-tay-ngan-kin-dao-angela/04-e281817690eaec0a951a.png'),
  ('SP-0008', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-vay-tay-ngan-kin-dao-angela/05-6ef7a3d258b271c73f7b.png'),
  ('SP-0009', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-lien-than-chuyen-tap-luyen-performance-lane-training-soendu-black/01-104e5aae39499118911b.jpg'),
  ('SP-0009', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-lien-than-chuyen-tap-luyen-performance-lane-training-soendu-black/02-2d03eda854539f288839.jpg'),
  ('SP-0009', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-lien-than-chuyen-tap-luyen-performance-lane-training-soendu-black/03-940c21bd93dc597be839.jpg'),
  ('SP-0009', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-lien-than-chuyen-tap-luyen-performance-lane-training-soendu-black/04-327f490c5623214b3a9f.jpg'),
  ('SP-0009', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-lien-than-chuyen-tap-luyen-performance-lane-training-soendu-black/05-acf2084f8e84ca2e011d.jpg'),
  ('SP-0009', 6, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-lien-than-chuyen-tap-luyen-performance-lane-training-soendu-black/06-fe75fdde9cff19677235.jpg'),
  ('SP-0009', 7, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-lien-than-chuyen-tap-luyen-performance-lane-training-soendu-black/07-0e7a00e1551f7dcd315f.jpg'),
  ('SP-0010', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-lien-than-chuyen-tap-luyen-performance-lane-open-back-sotek-black/01-67760d53579a2e3174b6.jpg'),
  ('SP-0010', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-lien-than-chuyen-tap-luyen-performance-lane-open-back-sotek-black/02-d3efa8c9ce7400d07444.jpg'),
  ('SP-0010', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-lien-than-chuyen-tap-luyen-performance-lane-open-back-sotek-black/03-d84fba652c5387c2989c.jpg'),
  ('SP-0010', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-lien-than-chuyen-tap-luyen-performance-lane-open-back-sotek-black/04-bea1c29cabcb3acaa537.jpg'),
  ('SP-0010', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-lien-than-chuyen-tap-luyen-performance-lane-open-back-sotek-black/05-b9e25b2b92ed260d41e0.jpg'),
  ('SP-0010', 6, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-lien-than-chuyen-tap-luyen-performance-lane-open-back-sotek-black/06-3c25e1586efbe6ca8605.jpg'),
  ('SP-0010', 7, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-lien-than-chuyen-tap-luyen-performance-lane-open-back-sotek-black/07-cd46acdfba9834f09f84.jpg'),
  ('SP-0011', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-lien-than-chuyen-tap-luyen-performance-lane-open-back-sotek-red/01-52404cf3239702c5601b.jpg'),
  ('SP-0011', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-lien-than-chuyen-tap-luyen-performance-lane-open-back-sotek-red/02-9ed5a698624bdf937039.jpg'),
  ('SP-0011', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-lien-than-chuyen-tap-luyen-performance-lane-open-back-sotek-red/03-6b45eb4a1e53a8236fd7.jpg'),
  ('SP-0011', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-lien-than-chuyen-tap-luyen-performance-lane-open-back-sotek-red/04-68683d1ab7c1d753f908.jpg'),
  ('SP-0011', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-lien-than-chuyen-tap-luyen-performance-lane-open-back-sotek-red/05-5433102c4e35e45927e9.jpg'),
  ('SP-0011', 6, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-lien-than-chuyen-tap-luyen-performance-lane-open-back-sotek-red/06-6869120bbe12815e7697.jpg'),
  ('SP-0011', 7, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-lien-than-chuyen-tap-luyen-performance-lane-open-back-sotek-red/07-bd932071aed9e4cee394.jpg'),
  ('SP-0012', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-lien-than-chuyen-tap-luyen-performance-lane-strap-x-back-sotek-black/01-e80caeb69b39cf8bc8e7.jpg'),
  ('SP-0012', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-lien-than-chuyen-tap-luyen-performance-lane-strap-x-back-sotek-black/02-e5b0517eb1fcd812c973.jpg'),
  ('SP-0012', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-lien-than-chuyen-tap-luyen-performance-lane-strap-x-back-sotek-black/03-a7e9242e30c9c060ce1b.jpg'),
  ('SP-0012', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-lien-than-chuyen-tap-luyen-performance-lane-strap-x-back-sotek-black/04-32414849a10c8076a92e.jpg'),
  ('SP-0012', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-lien-than-chuyen-tap-luyen-performance-lane-strap-x-back-sotek-black/05-d6f4bbb2b26ac40a00ca.jpg'),
  ('SP-0012', 6, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-lien-than-chuyen-tap-luyen-performance-lane-strap-x-back-sotek-black/06-4b71b3b9002e64f11ac4.jpg'),
  ('SP-0012', 7, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-lien-than-chuyen-tap-luyen-performance-lane-strap-x-back-sotek-black/07-9a9507ae8e4738f1da19.jpg'),
  ('SP-0013', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-lien-than-chuyen-tap-luyen-performance-lane-strap-x-back-sotek-red/01-b9c29a95d55591b5bc20.jpg'),
  ('SP-0013', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-lien-than-chuyen-tap-luyen-performance-lane-strap-x-back-sotek-red/02-61fa12d9b49349a850f9.jpg'),
  ('SP-0013', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-lien-than-chuyen-tap-luyen-performance-lane-strap-x-back-sotek-red/03-7ad6f3c5ff6d84377f5c.jpg'),
  ('SP-0013', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-lien-than-chuyen-tap-luyen-performance-lane-strap-x-back-sotek-red/04-9027f1b2ff7c8bfb2d70.jpg'),
  ('SP-0013', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-lien-than-chuyen-tap-luyen-performance-lane-strap-x-back-sotek-red/05-19352302fb931712db90.jpg'),
  ('SP-0013', 6, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-lien-than-chuyen-tap-luyen-performance-lane-strap-x-back-sotek-red/06-cb2025bb38cbe67f7200.jpg'),
  ('SP-0013', 7, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-lien-than-chuyen-tap-luyen-performance-lane-strap-x-back-sotek-red/07-72f6689f79239b1ba32f.jpg'),
  ('SP-0013', 8, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-lien-than-chuyen-tap-luyen-performance-lane-strap-x-back-sotek-red/08-1515ea72b791b35d5107.jpg'),
  ('SP-0014', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-vay-tay-ngan-kin-dao-sea-side-new-1/01-cb1da86383d9759e4d1d.jpg'),
  ('SP-0014', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-vay-tay-ngan-kin-dao-sea-side-new-1/02-7d4e0cb82d3e3d05f5ce.jpg'),
  ('SP-0014', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-vay-tay-ngan-kin-dao-sea-side-new-1/03-75d7058a6d0a1108916a.jpg'),
  ('SP-0014', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-vay-tay-ngan-kin-dao-sea-side-new-1/04-afc625b1ae461023f097.jpg'),
  ('SP-0014', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-vay-tay-ngan-kin-dao-sea-side-new-1/05-05fb8c247cab16bb194d.jpg'),
  ('SP-0014', 6, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-vay-tay-ngan-kin-dao-sea-side-new-1/06-c5bd562ef9f9e54446dd.jpg'),
  ('SP-0014', 7, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-vay-tay-ngan-kin-dao-sea-side-new-1/07-83c7ed1ecefa5f0f865e.jpg'),
  ('SP-0015', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nu-sobie-full-body-sat-nach-1-5mm-ocean-louisa/01-67f2f0c0dfc2fdada87b.jpg'),
  ('SP-0015', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nu-sobie-full-body-sat-nach-1-5mm-ocean-louisa/02-216ac087ef232463e5de.jpg'),
  ('SP-0015', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nu-sobie-full-body-sat-nach-1-5mm-ocean-louisa/03-a571356ec16e03c59dd1.jpg'),
  ('SP-0015', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nu-sobie-full-body-sat-nach-1-5mm-ocean-louisa/04-65f77a2637c1d92775b2.jpg'),
  ('SP-0015', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nu-sobie-full-body-sat-nach-1-5mm-ocean-louisa/05-1a1ed14ff752d1fd9893.jpg'),
  ('SP-0015', 6, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nu-sobie-full-body-sat-nach-1-5mm-ocean-louisa/06-552603fe397566980761.jpg'),
  ('SP-0015', 7, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nu-sobie-full-body-sat-nach-1-5mm-ocean-louisa/07-92388f9e3d6c4ffef6dd.jpg'),
  ('SP-0015', 8, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nu-sobie-full-body-sat-nach-1-5mm-ocean-louisa/08-a51f5e1468adf27e3509.jpg'),
  ('SP-0016', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nu-sobie-full-body-2-5mm-frontzip-ocean-wave/01-b61a461a621ab3510952.jpg'),
  ('SP-0016', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nu-sobie-full-body-2-5mm-frontzip-ocean-wave/02-01e171f2ea2c1f9277a5.jpg'),
  ('SP-0016', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nu-sobie-full-body-2-5mm-frontzip-ocean-wave/03-46bff67a50abf4c77a4a.jpg'),
  ('SP-0016', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nu-sobie-full-body-2-5mm-frontzip-ocean-wave/04-cadc411405b945e61e09.jpg'),
  ('SP-0016', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nu-sobie-full-body-2-5mm-frontzip-ocean-wave/05-984776fa197eb7e86e32.jpg'),
  ('SP-0016', 6, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nu-sobie-full-body-2-5mm-frontzip-ocean-wave/06-a589710a04caf8b970db.jpg'),
  ('SP-0016', 7, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nu-sobie-full-body-2-5mm-frontzip-ocean-wave/07-08a23bb074138383a665.jpg'),
  ('SP-0016', 8, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nu-sobie-full-body-2-5mm-frontzip-ocean-wave/08-5a2a31b8a6a46f842505.jpg'),
  ('SP-0016', 9, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nu-sobie-full-body-2-5mm-frontzip-ocean-wave/09-3c9e200662ef027c73a2.jpg'),
  ('SP-0017', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nu-sobie-tay-ngan-half-body-1-5mm-ocean-rica/01-e3697d3dc7e60e59c563.jpg'),
  ('SP-0017', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nu-sobie-tay-ngan-half-body-1-5mm-ocean-rica/02-4f2e8e1ea6af68ad5dcd.jpg'),
  ('SP-0017', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nu-sobie-tay-ngan-half-body-1-5mm-ocean-rica/03-39d65153f47e004fb54c.jpg'),
  ('SP-0017', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nu-sobie-tay-ngan-half-body-1-5mm-ocean-rica/04-331e7484c8a74f63dfaf.jpg'),
  ('SP-0017', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nu-sobie-tay-ngan-half-body-1-5mm-ocean-rica/05-1bc8db8b230d4a07d7e5.jpg'),
  ('SP-0017', 6, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nu-sobie-tay-ngan-half-body-1-5mm-ocean-rica/06-eafa3ee11c6309257727.jpg'),
  ('SP-0017', 7, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nu-sobie-tay-ngan-half-body-1-5mm-ocean-rica/07-42177bbc8d07a2ebf311.jpg'),
  ('SP-0017', 8, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nu-sobie-tay-ngan-half-body-1-5mm-ocean-rica/08-6c24b5bdc73c89722441.jpg'),
  ('SP-0018', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nu-sobie-tay-dai-half-body-1-5mm-ocean-santa/01-58a7ef1e03a400622025.jpg'),
  ('SP-0018', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nu-sobie-tay-dai-half-body-1-5mm-ocean-santa/02-0c0be12760fc355a7f39.jpg'),
  ('SP-0018', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nu-sobie-tay-dai-half-body-1-5mm-ocean-santa/03-5409f98f833c14cc618c.jpg'),
  ('SP-0018', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nu-sobie-tay-dai-half-body-1-5mm-ocean-santa/04-c77670ac8b42fb2973db.jpg'),
  ('SP-0018', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nu-sobie-tay-dai-half-body-1-5mm-ocean-santa/05-18b6f64edcbed420a3ab.jpg'),
  ('SP-0018', 6, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nu-sobie-tay-dai-half-body-1-5mm-ocean-santa/06-783f0ad5340cd394990d.jpg'),
  ('SP-0018', 7, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nu-sobie-tay-dai-half-body-1-5mm-ocean-santa/07-c57fe397cac17b08fb2a.jpg'),
  ('SP-0019', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-monokini-hot-ora/01-6105405500d04c715897.jpg'),
  ('SP-0019', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-monokini-hot-ora/02-6df80f08c85536869ce0.jpg'),
  ('SP-0019', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-monokini-hot-ora/03-d7f86e6eb153c24cfb1e.jpg'),
  ('SP-0019', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-monokini-hot-ora/04-2a2dbf0b5392886da941.jpg'),
  ('SP-0019', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-monokini-hot-ora/05-d143acebe3f55b2d8620.jpg'),
  ('SP-0020', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-monokini-kem-vay-voan-dai-hot-hot/01-3c32d990ea7d6bfcec1d.jpg'),
  ('SP-0020', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-monokini-kem-vay-voan-dai-hot-hot/02-e35889f4082b87ed05bf.jpg'),
  ('SP-0020', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-monokini-kem-vay-voan-dai-hot-hot/03-93d6de49bd0eb7fbd8ef.jpg'),
  ('SP-0020', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-monokini-kem-vay-voan-dai-hot-hot/04-b9f24a509fa54ec680a8.jpg'),
  ('SP-0020', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-monokini-kem-vay-voan-dai-hot-hot/05-0cdd1dab169a23823614.jpg'),
  ('SP-0021', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-monokini-hot-scoop/01-abe5010938663b0f7559.jpg'),
  ('SP-0021', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-monokini-hot-scoop/02-0edf6f23823a2312f146.jpg'),
  ('SP-0021', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-monokini-hot-scoop/03-cf0b8741d77889cefc19.jpg'),
  ('SP-0021', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-monokini-hot-scoop/04-3d86222bb2a46d836c98.jpg'),
  ('SP-0021', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-monokini-hot-scoop/05-c4e535ff0b157de79a67.jpg'),
  ('SP-0022', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/set-bikini-2-mang-sobie-hoa-tiet-caro-hot-golden/01-b4d5c03347b3dddbf7a2.jpg'),
  ('SP-0022', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/set-bikini-2-mang-sobie-hoa-tiet-caro-hot-golden/02-51392702eda299b88ac5.jpg'),
  ('SP-0022', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/set-bikini-2-mang-sobie-hoa-tiet-caro-hot-golden/03-0c4563e83630ca3eb5c6.jpg'),
  ('SP-0022', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/set-bikini-2-mang-sobie-hoa-tiet-caro-hot-golden/04-69f59b0a22dd04c3312d.jpg'),
  ('SP-0022', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/set-bikini-2-mang-sobie-hoa-tiet-caro-hot-golden/05-7632b5797e59d47d50f7.jpg'),
  ('SP-0023', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/set-bikini-sobie-hoa-tiet-caro-kem-vay-choang-voan-so-hot/01-38d726335d21def156cf.jpg'),
  ('SP-0023', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/set-bikini-sobie-hoa-tiet-caro-kem-vay-choang-voan-so-hot/02-4a4c0cbb7f887ac67448.jpg'),
  ('SP-0023', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/set-bikini-sobie-hoa-tiet-caro-kem-vay-choang-voan-so-hot/03-375d4328af4193f40d36.jpg'),
  ('SP-0023', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/set-bikini-sobie-hoa-tiet-caro-kem-vay-choang-voan-so-hot/04-8dbc0d1cee798ccd20db.jpg'),
  ('SP-0023', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/set-bikini-sobie-hoa-tiet-caro-kem-vay-choang-voan-so-hot/05-718ce72e2b8f2e7ec138.jpg'),
  ('SP-0023', 6, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/set-bikini-sobie-hoa-tiet-caro-kem-vay-choang-voan-so-hot/06-c1962bd1ee4803370ea1.jpg'),
  ('SP-0023', 7, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/set-bikini-sobie-hoa-tiet-caro-kem-vay-choang-voan-so-hot/07-da44c14da087298093a0.jpg'),
  ('SP-0023', 8, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/set-bikini-sobie-hoa-tiet-caro-kem-vay-choang-voan-so-hot/08-f479d298d7bb623bcb88.jpg'),
  ('SP-0023', 9, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/set-bikini-sobie-hoa-tiet-caro-kem-vay-choang-voan-so-hot/09-a9fb52c8aee94ba4e878.jpg'),
  ('SP-0023', 10, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/set-bikini-sobie-hoa-tiet-caro-kem-vay-choang-voan-so-hot/10-431e06b0d00fdba32d99.jpg'),
  ('SP-0024', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/set-bikini-2-mang-sobie-hoa-tiet-caro-hot-pearl/01-0eb998be052aada0995f.jpg'),
  ('SP-0024', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/set-bikini-2-mang-sobie-hoa-tiet-caro-hot-pearl/02-2cefd19bd0721e3ea58e.jpg'),
  ('SP-0024', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/set-bikini-2-mang-sobie-hoa-tiet-caro-hot-pearl/03-a65075bdcf926bb662b8.jpg'),
  ('SP-0024', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/set-bikini-2-mang-sobie-hoa-tiet-caro-hot-pearl/04-c9399b4f51435f8d3007.jpg'),
  ('SP-0024', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/set-bikini-2-mang-sobie-hoa-tiet-caro-hot-pearl/05-08151263d1c8f1101756.jpg'),
  ('SP-0024', 6, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/set-bikini-2-mang-sobie-hoa-tiet-caro-hot-pearl/06-2cefd19bd0721e3ea58e.jpg'),
  ('SP-0025', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/chan-vay-di-bien-nu-sobie-de-thuong-kin-dao-sea-lia/01-6a1590c5e88b2d746e38.jpg'),
  ('SP-0025', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/chan-vay-di-bien-nu-sobie-de-thuong-kin-dao-sea-lia/02-e1c3540d1f7917f70c90.jpg'),
  ('SP-0025', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/chan-vay-di-bien-nu-sobie-de-thuong-kin-dao-sea-lia/03-7010a5c9b650df814a1e.jpg'),
  ('SP-0025', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/chan-vay-di-bien-nu-sobie-de-thuong-kin-dao-sea-lia/04-7ec3578e7da6afd64d07.jpg'),
  ('SP-0025', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/chan-vay-di-bien-nu-sobie-de-thuong-kin-dao-sea-lia/05-9b636dca313a12aa8f99.jpg'),
  ('SP-0026', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-bikini-nu-sobie-tre-trung-nang-dong-sea-hot/01-2604c1806e2674db6383.jpg'),
  ('SP-0026', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-bikini-nu-sobie-tre-trung-nang-dong-sea-hot/02-bb8fd698c6a40a98cc9d.jpg'),
  ('SP-0026', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-bikini-nu-sobie-tre-trung-nang-dong-sea-hot/03-a77d2a0a0f4336f61155.jpg'),
  ('SP-0026', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-bikini-nu-sobie-tre-trung-nang-dong-sea-hot/04-b540d73a2c865e777a81.jpg'),
  ('SP-0026', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-bikini-nu-sobie-tre-trung-nang-dong-sea-hot/05-2eacafdbcd1d2f748565.jpg'),
  ('SP-0027', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nu-sobie-short-2-layer-kin-dao-sea-nity/01-a36c5ce16d13cfe53b86.jpg'),
  ('SP-0027', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nu-sobie-short-2-layer-kin-dao-sea-nity/02-f84e5da898ce17c22f27.jpg'),
  ('SP-0027', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nu-sobie-short-2-layer-kin-dao-sea-nity/03-b2da14d622db4c0aeb98.jpg'),
  ('SP-0027', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nu-sobie-short-2-layer-kin-dao-sea-nity/04-28cde20a7994f4e1108c.jpg'),
  ('SP-0027', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nu-sobie-short-2-layer-kin-dao-sea-nity/05-fd7cdfd43699fcdc04e6.jpg'),
  ('SP-0028', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-di-bien-nu-sobie-short-2-layer-kin-dao-sea-naty/01-8c5bb27303fa2b3cdbae.jpg'),
  ('SP-0028', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-di-bien-nu-sobie-short-2-layer-kin-dao-sea-naty/02-080e497c751940407785.jpg'),
  ('SP-0028', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-di-bien-nu-sobie-short-2-layer-kin-dao-sea-naty/03-658d7c294a968b9856a6.jpg'),
  ('SP-0028', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-di-bien-nu-sobie-short-2-layer-kin-dao-sea-naty/04-2d6d0d0792824d616766.jpg'),
  ('SP-0028', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-di-bien-nu-sobie-short-2-layer-kin-dao-sea-naty/05-eff5565cefed916d78a8.jpg'),
  ('SP-0029', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-monokini-co-yem-quyen-ru-sea-saly/01-c886b339eeda7740bd10.jpg'),
  ('SP-0029', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-monokini-co-yem-quyen-ru-sea-saly/02-4375889c226c5c780046.jpg'),
  ('SP-0029', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-monokini-co-yem-quyen-ru-sea-saly/03-6be6dd49463f37804d43.jpg'),
  ('SP-0029', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-monokini-co-yem-quyen-ru-sea-saly/04-f6afdeb35db63f3b1407.jpg'),
  ('SP-0029', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-monokini-co-yem-quyen-ru-sea-saly/05-06fe2b9cc8714f9847af.jpg'),
  ('SP-0029', 6, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-monokini-co-yem-quyen-ru-sea-saly/06-4393b8b34e6e3015aadf.jpg'),
  ('SP-0030', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-monokini-hai-day-quyen-ru-sea-abyss/01-431ba8984cdfd9384725.jpg'),
  ('SP-0030', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-monokini-hai-day-quyen-ru-sea-abyss/02-956161e4a8996a2bf224.jpg'),
  ('SP-0030', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-monokini-hai-day-quyen-ru-sea-abyss/03-5722e118eff5fd2f4e26.jpg'),
  ('SP-0030', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-monokini-hai-day-quyen-ru-sea-abyss/04-d949434414461d838978.jpg'),
  ('SP-0030', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-monokini-hai-day-quyen-ru-sea-abyss/05-a22eb80a1ea9082cb89b.jpg'),
  ('SP-0031', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nu-sobie-croptop-tay-dai-sea-kailani/01-f563939882177c348386.jpg'),
  ('SP-0031', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nu-sobie-croptop-tay-dai-sea-kailani/02-90d0974b35a325d5c4c3.jpg'),
  ('SP-0031', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nu-sobie-croptop-tay-dai-sea-kailani/03-b4f288ee052c82cce690.jpg'),
  ('SP-0031', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nu-sobie-croptop-tay-dai-sea-kailani/04-74caf0c970be5c5717bb.jpg'),
  ('SP-0031', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nu-sobie-croptop-tay-dai-sea-kailani/05-894098ff74412a87809a.jpg'),
  ('SP-0032', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-monokini-khoet-lung-quyen-ru-sea-beryl/01-d5e54088984aba37e813.jpg'),
  ('SP-0032', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-monokini-khoet-lung-quyen-ru-sea-beryl/02-2192c87219a74d9d97f5.jpg'),
  ('SP-0032', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-monokini-khoet-lung-quyen-ru-sea-beryl/03-29c4c30d26f5d4117c22.jpg'),
  ('SP-0032', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-monokini-khoet-lung-quyen-ru-sea-beryl/04-f943ce5460e12137e516.jpg'),
  ('SP-0032', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-monokini-khoet-lung-quyen-ru-sea-beryl/05-bc7057a04fac015a1aab.jpg'),
  ('SP-0032', 6, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-monokini-khoet-lung-quyen-ru-sea-beryl/06-b8ebef5383cb8b3612b2.jpg'),
  ('SP-0033', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-monokini-quyen-ru-sea-muriel/01-0412e9939c71ec5d4623.jpg'),
  ('SP-0033', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-monokini-quyen-ru-sea-muriel/02-09808d68d21f32f1564b.jpg'),
  ('SP-0033', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-monokini-quyen-ru-sea-muriel/03-ae26ff796461273c0638.jpg'),
  ('SP-0033', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-monokini-quyen-ru-sea-muriel/04-e01037bd1343111a0e40.jpg'),
  ('SP-0033', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-monokini-quyen-ru-sea-muriel/05-ef719073ef4dd29b28ed.jpg'),
  ('SP-0034', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-monokini-quyen-ru-sea-ice/01-d0ee62739304138df119.jpg'),
  ('SP-0034', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-monokini-quyen-ru-sea-ice/02-14aeb88011e7f2e17be4.jpg'),
  ('SP-0034', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-monokini-quyen-ru-sea-ice/03-c0057f2daa8b864eaa59.jpg'),
  ('SP-0034', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-monokini-quyen-ru-sea-ice/04-b477a09493204372fcab.jpg'),
  ('SP-0034', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-monokini-quyen-ru-sea-ice/05-62a4e2bbee49deaff248.jpg'),
  ('SP-0035', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nu-sobie-khoa-keo-tay-dai-kin-dao-chong-nang-sea-dorian/01-0f368beed29315170fbd.jpg'),
  ('SP-0035', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nu-sobie-khoa-keo-tay-dai-kin-dao-chong-nang-sea-dorian/02-3479406d5b0cbf69e876.jpg'),
  ('SP-0035', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nu-sobie-khoa-keo-tay-dai-kin-dao-chong-nang-sea-dorian/03-71c151155414604d8402.jpg'),
  ('SP-0035', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nu-sobie-khoa-keo-tay-dai-kin-dao-chong-nang-sea-dorian/04-c7a2fb987f7983270e5e.jpg'),
  ('SP-0035', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nu-sobie-khoa-keo-tay-dai-kin-dao-chong-nang-sea-dorian/05-158f10eb0ab1c4b0bb9e.jpg'),
  ('SP-0036', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nu-sobie-khoa-keo-tay-dai-kin-dao-chong-nang-sea-tide/01-432b2d60c2ce648dd385.jpg'),
  ('SP-0036', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nu-sobie-khoa-keo-tay-dai-kin-dao-chong-nang-sea-tide/02-e4bb37b69bba2137e60f.jpg'),
  ('SP-0036', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nu-sobie-khoa-keo-tay-dai-kin-dao-chong-nang-sea-tide/03-9e1ee91ff8bb6131c062.jpg'),
  ('SP-0036', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nu-sobie-khoa-keo-tay-dai-kin-dao-chong-nang-sea-tide/04-d52785cade704379f0f1.jpg'),
  ('SP-0036', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nu-sobie-khoa-keo-tay-dai-kin-dao-chong-nang-sea-tide/05-637d941f2b6550468783.jpg'),
  ('SP-0037', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nu-sobie-khoa-keo-tay-dai-kin-dao-chong-nang-sea-bay/01-79c1c15cc4489d201a8d.jpg'),
  ('SP-0037', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nu-sobie-khoa-keo-tay-dai-kin-dao-chong-nang-sea-bay/02-2c4a94232ff10c89789c.jpg'),
  ('SP-0037', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nu-sobie-khoa-keo-tay-dai-kin-dao-chong-nang-sea-bay/03-dc0c24a9b93dc19a03fc.jpg'),
  ('SP-0037', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nu-sobie-khoa-keo-tay-dai-kin-dao-chong-nang-sea-bay/04-8f7f2d3884e15c4ab51c.jpg'),
  ('SP-0037', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nu-sobie-khoa-keo-tay-dai-kin-dao-chong-nang-sea-bay/05-4f7a176ccf42ffa0fe9c.jpg'),
  ('SP-0038', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-tay-dai-chong-nang-sea-shell/01-6f4bfaae7a1793004305.jpg'),
  ('SP-0038', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-tay-dai-chong-nang-sea-shell/02-f7a9cbd3b4a79bcf0fba.jpg'),
  ('SP-0038', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-tay-dai-chong-nang-sea-shell/03-7bef48b0b231cd1c9e02.jpg'),
  ('SP-0038', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-tay-dai-chong-nang-sea-shell/04-5021e72bc445eb0b8fe8.jpg'),
  ('SP-0038', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-tay-dai-chong-nang-sea-shell/05-8a9e371018b1714f361a.jpg'),
  ('SP-0038', 6, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-tay-dai-chong-nang-sea-shell/06-2d0b16c8c2af90ce9c71.jpg'),
  ('SP-0039', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-tay-dai-chong-nang-sea-horse/01-6a094bd53e8b51e63284.jpg'),
  ('SP-0039', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-tay-dai-chong-nang-sea-horse/02-804d212a134dfb83f99d.jpg'),
  ('SP-0039', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-tay-dai-chong-nang-sea-horse/03-fbb3677d242c849d0df0.jpg'),
  ('SP-0039', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-tay-dai-chong-nang-sea-horse/04-b5c0a0f1dbd941d17668.jpg'),
  ('SP-0039', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-tay-dai-chong-nang-sea-horse/05-b564a1a409a417ccd8e8.jpg'),
  ('SP-0040', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-quan-tay-dai-chong-nang-sea-bless/01-21551e7926414705a73b.jpg'),
  ('SP-0040', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-quan-tay-dai-chong-nang-sea-bless/02-80225694d69ef8b770c0.jpg'),
  ('SP-0040', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-quan-tay-dai-chong-nang-sea-bless/03-8fa826580755d480f01a.jpg'),
  ('SP-0040', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-quan-tay-dai-chong-nang-sea-bless/04-329c9470328f37715b2b.jpg'),
  ('SP-0040', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-quan-tay-dai-chong-nang-sea-bless/05-46c25677e596ba76423d.jpg'),
  ('SP-0041', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-vay-tay-dai-chong-nang-sea-shore/01-b8c217ab6b59287cfb63.jpg'),
  ('SP-0041', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-vay-tay-dai-chong-nang-sea-shore/02-7cb69bbbfb33361c51b7.jpg'),
  ('SP-0041', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-vay-tay-dai-chong-nang-sea-shore/03-c46a7d18def5466a4d8f.jpg'),
  ('SP-0041', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-vay-tay-dai-chong-nang-sea-shore/04-a364a51fb38d6b69fbe0.jpg'),
  ('SP-0041', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-vay-tay-dai-chong-nang-sea-shore/05-2b6d8604887a59cf860f.jpg'),
  ('SP-0042', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-vay-tay-ngan-kin-dao-sea-side/01-02340710879a1b692483.jpg'),
  ('SP-0042', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-vay-tay-ngan-kin-dao-sea-side/02-83c44b6d91e07821a514.jpg'),
  ('SP-0042', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-vay-tay-ngan-kin-dao-sea-side/03-8eea2aa46160626639b5.jpg'),
  ('SP-0042', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-vay-tay-ngan-kin-dao-sea-side/04-a87282aadd15a01f517f.jpg'),
  ('SP-0042', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-vay-tay-ngan-kin-dao-sea-side/05-d71427cbbaa02148ccc7.jpg'),
  ('SP-0042', 6, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-nu-sobie-lien-than-vay-tay-ngan-kin-dao-sea-side/06-7cbe3940cb40cd45f2ae.jpg'),
  ('SP-0043', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-sobie-boxer-aqua-daniel/01-92cde799126f6652549c.jpg'),
  ('SP-0043', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-sobie-boxer-aqua-daniel/02-e53af82f6a7b61d16f02.jpg'),
  ('SP-0043', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-sobie-boxer-aqua-daniel/03-7272df0cb53a84ba1b72.jpg'),
  ('SP-0043', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-sobie-boxer-aqua-daniel/04-91fe6fc35a37da1e5e67.jpg'),
  ('SP-0043', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-sobie-boxer-aqua-daniel/05-5b34ec965cd3bae1b551.jpg'),
  ('SP-0043', 6, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-sobie-boxer-aqua-daniel/06-849153396a3b876dd4c5.jpg'),
  ('SP-0043', 7, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-sobie-boxer-aqua-daniel/07-f7e913e398085f0172ab.jpg'),
  ('SP-0043', 8, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-sobie-boxer-aqua-daniel/08-82d01b24308c0dd48d1f.jpg'),
  ('SP-0044', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-sobie-boxer-aqua-william/01-aaeac961a744c69c5eff.jpg'),
  ('SP-0044', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-sobie-boxer-aqua-william/02-603e943eb4962f89df2c.jpg'),
  ('SP-0044', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-sobie-boxer-aqua-william/03-582aedd022f79d632c74.jpg'),
  ('SP-0044', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-sobie-boxer-aqua-william/04-f9d75938779c61bf5939.jpg'),
  ('SP-0044', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-sobie-boxer-aqua-william/05-b065ff538f0757367745.jpg'),
  ('SP-0044', 6, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-sobie-boxer-aqua-william/06-d817517129eb01a63917.jpg'),
  ('SP-0044', 7, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-sobie-boxer-aqua-william/07-629ade040cf7296a532d.jpg'),
  ('SP-0045', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-sobie-jammer-aqua-andrew/01-8facf7aa8b628af6c2e9.jpg'),
  ('SP-0045', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-sobie-jammer-aqua-andrew/02-df3766fe0686fe28e8f5.jpg'),
  ('SP-0045', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-sobie-jammer-aqua-andrew/03-f7f3a1d2fb2a9ca1779b.jpg'),
  ('SP-0045', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-sobie-jammer-aqua-andrew/04-421a726c431baf0152fa.jpg'),
  ('SP-0045', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-sobie-jammer-aqua-andrew/05-706cef0f47fe9acebeea.jpg'),
  ('SP-0045', 6, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-sobie-jammer-aqua-andrew/06-6ef7f1b363a735c3b8c5.jpg'),
  ('SP-0045', 7, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-sobie-jammer-aqua-andrew/07-ef1ac44c751ff17bfe8d.jpg'),
  ('SP-0046', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-sobie-jammer-aqua-chad/01-23567baf7809ffe4e0bb.jpg'),
  ('SP-0046', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-sobie-jammer-aqua-chad/02-d68e175f205b8c225ef1.jpg'),
  ('SP-0046', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-sobie-jammer-aqua-chad/03-8de22ace0b09de472c21.jpg'),
  ('SP-0046', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-sobie-jammer-aqua-chad/04-433b07e93758b0a86a93.jpg'),
  ('SP-0046', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-sobie-jammer-aqua-chad/05-5a5af4fd5705220b6b40.jpg'),
  ('SP-0046', 6, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-sobie-jammer-aqua-chad/06-116780fb9b565405caae.jpg'),
  ('SP-0046', 7, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-sobie-jammer-aqua-chad/07-64cae40762e2169bc5fa.jpg'),
  ('SP-0047', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-sobie-jammer-aqua-max/01-839121a235ae435637fb.jpg'),
  ('SP-0047', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-sobie-jammer-aqua-max/02-44494d91a648f93a61cb.jpg'),
  ('SP-0047', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-sobie-jammer-aqua-max/03-753aa048d79db9eaacaa.jpg'),
  ('SP-0047', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-sobie-jammer-aqua-max/04-95ded8a307279dbdb839.jpg'),
  ('SP-0047', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-sobie-jammer-aqua-max/05-86fb245a8384ea066a3f.jpg'),
  ('SP-0047', 6, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-sobie-jammer-aqua-max/06-316bef8ef2628b3c95b8.jpg'),
  ('SP-0047', 7, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-sobie-jammer-aqua-max/07-d456c01b3525a4a56d4e.jpg'),
  ('SP-0047', 8, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-sobie-jammer-aqua-max/08-4d342dda66d7ed704ec9.jpg'),
  ('SP-0048', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nam-sobie-tay-ngan-half-body-giu-nhiet-1-5mm-ocean-tube/01-bf73829991f6cb866077.jpg'),
  ('SP-0048', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nam-sobie-tay-ngan-half-body-giu-nhiet-1-5mm-ocean-tube/02-d9c77b81eb946c48b429.jpg'),
  ('SP-0048', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nam-sobie-tay-ngan-half-body-giu-nhiet-1-5mm-ocean-tube/03-1d570b30b66721b1184e.jpg'),
  ('SP-0048', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nam-sobie-tay-ngan-half-body-giu-nhiet-1-5mm-ocean-tube/04-64ac86b85b5f069bec84.jpg'),
  ('SP-0048', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nam-sobie-tay-ngan-half-body-giu-nhiet-1-5mm-ocean-tube/05-01247e9c05c108e6768f.jpg'),
  ('SP-0048', 6, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nam-sobie-tay-ngan-half-body-giu-nhiet-1-5mm-ocean-tube/06-3cb1532afc8d5317433d.jpg'),
  ('SP-0048', 7, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nam-sobie-tay-ngan-half-body-giu-nhiet-1-5mm-ocean-tube/07-9939f156eda399c369c5.jpg'),
  ('SP-0048', 8, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nam-sobie-tay-ngan-half-body-giu-nhiet-1-5mm-ocean-tube/08-19bdd11d7a7f02ae7c42.jpg'),
  ('SP-0048', 9, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nam-sobie-tay-ngan-half-body-giu-nhiet-1-5mm-ocean-tube/09-3b088be8a89a6b669c22.jpg'),
  ('SP-0049', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nam-sobie-tay-dai-half-body-1-5mm-frontzip-ocean-swell/01-593d09ae5f7259b2db15.jpg'),
  ('SP-0049', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nam-sobie-tay-dai-half-body-1-5mm-frontzip-ocean-swell/02-0fbaeb7ce5599df6fce2.jpg'),
  ('SP-0049', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nam-sobie-tay-dai-half-body-1-5mm-frontzip-ocean-swell/03-049fd779103c1116dae7.jpg'),
  ('SP-0049', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nam-sobie-tay-dai-half-body-1-5mm-frontzip-ocean-swell/04-b14a8edecf42cdf7b5b0.jpg'),
  ('SP-0049', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nam-sobie-tay-dai-half-body-1-5mm-frontzip-ocean-swell/05-350c0029046666d94f2d.jpg'),
  ('SP-0049', 6, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nam-sobie-tay-dai-half-body-1-5mm-frontzip-ocean-swell/06-b06a498a79f9b9db5abb.jpg'),
  ('SP-0049', 7, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nam-sobie-tay-dai-half-body-1-5mm-frontzip-ocean-swell/07-9d590b47708d85fb7b49.jpg'),
  ('SP-0049', 8, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nam-sobie-tay-dai-half-body-1-5mm-frontzip-ocean-swell/08-e4a2b644b918cb727ac9.jpg'),
  ('SP-0049', 9, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nam-sobie-tay-dai-half-body-1-5mm-frontzip-ocean-swell/09-bbd7c1ce583c57cce1a8.jpg'),
  ('SP-0049', 10, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nam-sobie-tay-dai-half-body-1-5mm-frontzip-ocean-swell/10-e8c5f382358c6e657c0a.jpg'),
  ('SP-0050', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nam-sobie-full-body-2-5mm-frontzip-ocean-pulse/01-8454211bbc1442ff9fbf.jpg'),
  ('SP-0050', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nam-sobie-full-body-2-5mm-frontzip-ocean-pulse/02-76e9f2bbf2d484db148a.jpg'),
  ('SP-0050', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nam-sobie-full-body-2-5mm-frontzip-ocean-pulse/03-ee7010693af2fca4a9f3.jpg'),
  ('SP-0050', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nam-sobie-full-body-2-5mm-frontzip-ocean-pulse/04-94dfdf3c92d5257507fa.jpg'),
  ('SP-0050', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nam-sobie-full-body-2-5mm-frontzip-ocean-pulse/05-523466553c377f6254c5.jpg'),
  ('SP-0050', 6, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nam-sobie-full-body-2-5mm-frontzip-ocean-pulse/06-976eb8d29f815fe360b8.jpg'),
  ('SP-0050', 7, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nam-sobie-full-body-2-5mm-frontzip-ocean-pulse/07-422a000b0ad12bc4db17.jpg'),
  ('SP-0050', 8, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nam-sobie-full-body-2-5mm-frontzip-ocean-pulse/08-8e15c46af24cc0c96c0b.jpg'),
  ('SP-0050', 9, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nam-sobie-full-body-2-5mm-frontzip-ocean-pulse/09-45a7a5ed2fb2000bec2d.jpg'),
  ('SP-0050', 10, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-nam-sobie-full-body-2-5mm-frontzip-ocean-pulse/10-0f7e96ace56a324cdbf8.jpg'),
  ('SP-0051', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ssm40/01-b08a7834536d6232fd9e.jpg'),
  ('SP-0051', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ssm40/02-105393e955abe857c9a7.jpg'),
  ('SP-0051', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ssm40/03-8e32e0c5aaba5079a537.jpg'),
  ('SP-0051', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ssm40/04-b968fe4799364dd03ee1.jpg'),
  ('SP-0052', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-di-bien-nam-sobie-sea-shark/01-242c9d88f046fa30feba.jpg'),
  ('SP-0052', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-di-bien-nam-sobie-sea-shark/02-e1afa5d460572d37938c.jpg'),
  ('SP-0052', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-di-bien-nam-sobie-sea-shark/03-faa72fc0f66cd2ab81a1.jpg'),
  ('SP-0052', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-di-bien-nam-sobie-sea-shark/04-edd5f09636a3456d09ef.jpg'),
  ('SP-0053', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-di-bien-nam-sobie-sea-stripe/01-91991dc26b1c0ed155fc.jpg'),
  ('SP-0053', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-di-bien-nam-sobie-sea-stripe/02-e4b39c79b9bf5ecc3034.jpg'),
  ('SP-0053', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-di-bien-nam-sobie-sea-stripe/03-3b89d1932a7d681a7802.jpg'),
  ('SP-0053', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-di-bien-nam-sobie-sea-stripe/04-d476b05a7e111fb7a0cf.jpg'),
  ('SP-0054', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-di-bien-nam-sobie-sea-night/01-7e8c8b424b5ec2b44be4.jpg'),
  ('SP-0054', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-di-bien-nam-sobie-sea-night/02-73a2ca9a7f42e4e32190.jpg'),
  ('SP-0054', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-di-bien-nam-sobie-sea-night/03-b2633d61a51a610133f4.jpg'),
  ('SP-0054', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-di-bien-nam-sobie-sea-night/04-e382f974cb1585ecb055.jpg'),
  ('SP-0054', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-di-bien-nam-sobie-sea-night/05-b4544ca6c8e83c6704d2.jpg'),
  ('SP-0055', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nam-sobie-tay-dai-kin-dao-chong-nang-sea-star/01-4d2cc0f1571e829be87c.jpg'),
  ('SP-0055', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nam-sobie-tay-dai-kin-dao-chong-nang-sea-star/02-c9d0bd73f822fe922b67.jpg'),
  ('SP-0055', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nam-sobie-tay-dai-kin-dao-chong-nang-sea-star/03-b7c10f1214870c64df63.jpg'),
  ('SP-0055', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nam-sobie-tay-dai-kin-dao-chong-nang-sea-star/04-98a0b6b68722363ada09.jpg'),
  ('SP-0055', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nam-sobie-tay-dai-kin-dao-chong-nang-sea-star/05-1621461d24d4662569ca.jpg'),
  ('SP-0055', 6, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nam-sobie-tay-dai-kin-dao-chong-nang-sea-star/06-1a8646739cb3562b999c.jpg'),
  ('SP-0056', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nam-sobie-tay-ngan-kin-dao-sea-lion/01-6fd25a25231d6ad96de1.jpg'),
  ('SP-0056', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nam-sobie-tay-ngan-kin-dao-sea-lion/02-28cdfc4459a71713840e.jpg'),
  ('SP-0056', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nam-sobie-tay-ngan-kin-dao-sea-lion/03-02c90cfc6eb1cfb1967d.jpg'),
  ('SP-0056', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nam-sobie-tay-ngan-kin-dao-sea-lion/04-0e7e2b0b5ab20aac8f63.jpg'),
  ('SP-0056', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nam-sobie-tay-ngan-kin-dao-sea-lion/05-812f111051f1afb0ad0d.jpg'),
  ('SP-0057', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nam-sobie-tay-dai-kin-dao-chong-nang-sea-halin/01-f82fa74da22fc73966a1.jpg'),
  ('SP-0057', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nam-sobie-tay-dai-kin-dao-chong-nang-sea-halin/02-136d1cacd4b94f8ce574.jpg'),
  ('SP-0057', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nam-sobie-tay-dai-kin-dao-chong-nang-sea-halin/03-3889e7f2895f5d5127f5.jpg'),
  ('SP-0057', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nam-sobie-tay-dai-kin-dao-chong-nang-sea-halin/04-499aa7f05a199e36a99e.jpg'),
  ('SP-0057', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nam-sobie-tay-dai-kin-dao-chong-nang-sea-halin/05-f9adbbd315abcdde4aa1.jpg'),
  ('SP-0058', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nam-sobie-tay-ngan-kin-dao-sea-crew/01-e1ba93e487e635461936.jpg'),
  ('SP-0058', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nam-sobie-tay-ngan-kin-dao-sea-crew/02-3596ed56b9ee515481e1.jpg'),
  ('SP-0058', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nam-sobie-tay-ngan-kin-dao-sea-crew/03-bdf38141ffbf06e5853e.jpg'),
  ('SP-0058', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nam-sobie-tay-ngan-kin-dao-sea-crew/04-da9f3c7f06704f4b863c.jpg'),
  ('SP-0058', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nam-sobie-tay-ngan-kin-dao-sea-crew/05-0b808253d1ece8d44e1b.jpg'),
  ('SP-0059', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-boxer-aqua-canyon/01-64bbedf815168e8c0c26.jpg'),
  ('SP-0059', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-boxer-aqua-canyon/02-c0b0dab3db08970d8404.jpg'),
  ('SP-0059', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-boxer-aqua-canyon/03-2bc73f9c6e75263cd6ac.jpg'),
  ('SP-0059', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-boxer-aqua-canyon/04-5dcdf10f919236fd2ed1.jpg'),
  ('SP-0059', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-boxer-aqua-canyon/05-99439f22dc2f24d5eb3f.jpg'),
  ('SP-0060', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-jammer-aqua-sunset/01-03efc9e5f7cb75430629.jpg'),
  ('SP-0060', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-jammer-aqua-sunset/02-83c69861722af933e233.jpg'),
  ('SP-0060', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-jammer-aqua-sunset/03-d863d790e389a394596d.jpg'),
  ('SP-0060', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-jammer-aqua-sunset/04-07838689adad8eb96ab1.jpg'),
  ('SP-0060', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-jammer-aqua-sunset/05-fc82e770a1895718a273.jpg'),
  ('SP-0061', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-jammer-aqua-glacier/01-fe042fd3ff6538fcb81d.jpg'),
  ('SP-0061', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-jammer-aqua-glacier/02-6bb0265655c21bc03bb4.jpg'),
  ('SP-0061', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-jammer-aqua-glacier/03-831cf8c5d672aafff07c.jpg'),
  ('SP-0061', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-jammer-aqua-glacier/04-01460a37421de16412ee.jpg'),
  ('SP-0061', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-jammer-aqua-glacier/05-f33343f296c356639888.jpg'),
  ('SP-0062', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-jammer-aqua-earth/01-64ea0b0cd7a00935f6b8.jpg'),
  ('SP-0062', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-jammer-aqua-earth/02-0841e4cee64fd987f609.jpg'),
  ('SP-0062', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-jammer-aqua-earth/03-993a3db07b8ae76aed8e.jpg'),
  ('SP-0062', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-jammer-aqua-earth/04-df2eecfdefd3fe388602.jpg'),
  ('SP-0062', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-jammer-aqua-earth/05-4655867ce2d9cf956e5a.jpg'),
  ('SP-0062', 6, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-jammer-aqua-earth/06-4d19081888e15f0d3980.jpg'),
  ('SP-0062', 7, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-jammer-aqua-earth/07-33f466ba1b9aaf2d982a.jpg'),
  ('SP-0063', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-jammer-aqua-breeze/01-e835c9a07bbef76de9b3.jpg'),
  ('SP-0063', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-jammer-aqua-breeze/02-4a013512aec8a14d90c0.jpg'),
  ('SP-0063', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-jammer-aqua-breeze/03-a66f9656fad57b3dc1c4.jpg'),
  ('SP-0063', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-jammer-aqua-breeze/04-5ea94feae24b05deb174.jpg'),
  ('SP-0063', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-jammer-aqua-breeze/05-2756c914bd2cfd2b2435.jpg'),
  ('SP-0064', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-legging-soendu-leo-wildskin/01-2894f792c3f85d66a80e.jpg'),
  ('SP-0064', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-legging-soendu-leo-wildskin/02-96305281f5cee6367c87.jpg'),
  ('SP-0064', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-legging-soendu-leo-wildskin/03-0c1b44bca463daca208d.jpg'),
  ('SP-0064', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-legging-soendu-leo-wildskin/04-3b3a2a29f1b459150dff.jpg'),
  ('SP-0064', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-legging-soendu-leo-wildskin/05-961b3a08a115586a822a.jpg'),
  ('SP-0064', 6, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-legging-soendu-leo-wildskin/06-34313914cdb15981836e.jpg'),
  ('SP-0065', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-boxer-soendu-leo-ferox/01-9ee37e42a72ad3f0b0d5.jpg'),
  ('SP-0065', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-boxer-soendu-leo-ferox/02-9f8e45f7f587e8c6574b.jpg'),
  ('SP-0065', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-boxer-soendu-leo-ferox/03-852c08bea1d3a250720e.jpg'),
  ('SP-0065', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-boxer-soendu-leo-ferox/04-1a3e085d1b848388535d.jpg'),
  ('SP-0065', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-boxer-soendu-leo-ferox/05-eee55365e896c0e98899.jpg'),
  ('SP-0066', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-boxer-soendu-leo-cheetah/01-dc66cbd6f6d4fb6314bb.jpg'),
  ('SP-0066', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-boxer-soendu-leo-cheetah/02-980a3f30ac0317d7af77.jpg'),
  ('SP-0066', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-boxer-soendu-leo-cheetah/03-813e1fe46bc64ebac9d8.jpg'),
  ('SP-0066', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-boxer-soendu-leo-cheetah/04-f27de78247817483b394.jpg'),
  ('SP-0066', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-boxer-soendu-leo-cheetah/05-d74a556af41be134c658.jpg'),
  ('SP-0067', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-brief-soendu-leo-jungle/01-beabcf334f5096c70d0c.jpg'),
  ('SP-0067', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-brief-soendu-leo-jungle/02-95352d3dead32dbfa754.jpg'),
  ('SP-0067', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-brief-soendu-leo-jungle/03-5692d908fe770dad76ba.jpg'),
  ('SP-0067', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-brief-soendu-leo-jungle/04-475181745ccd73b9dbd2.jpg'),
  ('SP-0067', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-brief-soendu-leo-jungle/05-ec816d950e9459b06ad8.jpg'),
  ('SP-0068', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-brief-soendu-leo-deep/01-2eed2c4be8fdc1f9f950.jpg'),
  ('SP-0068', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-brief-soendu-leo-deep/02-20927408f0b9b3c8fce0.jpg'),
  ('SP-0068', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-brief-soendu-leo-deep/03-664857e0bf34ae517158.jpg'),
  ('SP-0068', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-brief-soendu-leo-deep/04-5abee372e2c9dfe61343.jpg'),
  ('SP-0068', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-brief-soendu-leo-deep/05-e7b9a43c747d177f76c4.jpg'),
  ('SP-0069', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-jammer-soendu-leo-navy/01-3db88e654eaa06217d05.jpg'),
  ('SP-0069', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-jammer-soendu-leo-navy/02-6c4c4f61a0b4b95597dc.jpg'),
  ('SP-0069', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-jammer-soendu-leo-navy/03-f2c69d57bb584e7cc77d.jpg'),
  ('SP-0069', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-jammer-soendu-leo-navy/04-0b7c68641c662c7e217a.jpg'),
  ('SP-0069', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-jammer-soendu-leo-navy/05-d4325effc89e4012afae.jpg'),
  ('SP-0070', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-jammer-soendu-leo-savage/01-d8ec3c316787ec665f35.jpg'),
  ('SP-0070', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-jammer-soendu-leo-savage/02-f0cf88af073c761d43de.jpg'),
  ('SP-0070', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-jammer-soendu-leo-savage/03-60aca6a3776848d6abd2.jpg'),
  ('SP-0070', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-jammer-soendu-leo-savage/04-f8087af57d56070ab3e8.jpg'),
  ('SP-0070', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-jammer-soendu-leo-savage/05-32a81a2a763ede7cfe1a.jpg'),
  ('SP-0071', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-jammer-soendu-leo-night/01-a247803d6834d5c3a439.jpg'),
  ('SP-0071', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-jammer-soendu-leo-night/02-54659c59e2b0e5f8ee76.jpg'),
  ('SP-0071', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-jammer-soendu-leo-night/03-45b034857014d809988f.jpg'),
  ('SP-0071', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-jammer-soendu-leo-night/04-12d367bd764f3b8c79e5.jpg'),
  ('SP-0071', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-jammer-soendu-leo-night/05-a7991a2ae14f8885864c.jpg'),
  ('SP-0072', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-jammer-soendu-leo-claw/01-9629618c10c8d2291cb5.jpg'),
  ('SP-0072', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-jammer-soendu-leo-claw/02-35aa8c226ddb5a086072.jpg'),
  ('SP-0072', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-jammer-soendu-leo-claw/03-59d41e25b05e3bb38a61.jpg'),
  ('SP-0072', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-jammer-soendu-leo-claw/04-e8009fe757c3fc395457.jpg'),
  ('SP-0072', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-nam-jammer-soendu-leo-claw/05-ed1aebd4d4acadef1582.jpg'),
  ('SP-0073', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-be-gai-sobie-kin-dao-sea-ariel/01-4e10cb099c3a6cfe275d.jpg'),
  ('SP-0073', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-be-gai-sobie-kin-dao-sea-ariel/02-bda368ec3651ac7faf6b.jpg'),
  ('SP-0073', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-be-gai-sobie-kin-dao-sea-ariel/03-486f6c47299c997269ee.jpg'),
  ('SP-0073', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-be-gai-sobie-kin-dao-sea-ariel/04-aa5a80dc185739acab6b.jpg'),
  ('SP-0073', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-be-gai-sobie-kin-dao-sea-ariel/05-2e1043acc5144be580cf.jpg'),
  ('SP-0074', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-gai-sobie-tay-dai-kin-dao-sea-finn/01-afcbc8c7c68762bcdad1.jpg'),
  ('SP-0074', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-gai-sobie-tay-dai-kin-dao-sea-finn/02-4698f1a726bf03d3455c.jpg'),
  ('SP-0074', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-gai-sobie-tay-dai-kin-dao-sea-finn/03-f5a74bea5c9f8b78bf16.jpg'),
  ('SP-0074', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-gai-sobie-tay-dai-kin-dao-sea-finn/04-150d32d2ac75ac379b6f.jpg'),
  ('SP-0074', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-gai-sobie-tay-dai-kin-dao-sea-finn/05-de12c2eb8218838f187c.jpg'),
  ('SP-0075', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-tre-em-sobie-dang-dai-kin-dao-sea-wade/01-73b815306eb8912f3b21.jpg'),
  ('SP-0075', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-tre-em-sobie-dang-dai-kin-dao-sea-wade/02-c2690d01e46078875949.jpg'),
  ('SP-0075', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-tre-em-sobie-dang-dai-kin-dao-sea-wade/03-532b5afac9982f10c7a4.jpg'),
  ('SP-0075', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-tre-em-sobie-dang-dai-kin-dao-sea-wade/04-95a76dd8937879231e42.jpg'),
  ('SP-0075', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-tre-em-sobie-dang-dai-kin-dao-sea-wade/05-6a635971bab429ea2158.jpg'),
  ('SP-0076', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-trai-sobie-tay-dai-nang-dong-sea-hurley/01-b1e78a5bd573c5f6210b.jpg'),
  ('SP-0076', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-trai-sobie-tay-dai-nang-dong-sea-hurley/02-c1eeec33b15611d397de.jpg'),
  ('SP-0076', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-trai-sobie-tay-dai-nang-dong-sea-hurley/03-a4f8e3deea6064531b84.jpg'),
  ('SP-0076', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-trai-sobie-tay-dai-nang-dong-sea-hurley/04-355c7cfa0b907ba5afff.jpg'),
  ('SP-0076', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-trai-sobie-tay-dai-nang-dong-sea-hurley/05-caa1cc78320d60dc433d.jpg'),
  ('SP-0077', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-trai-sobie-tay-ngan-nang-dong-sea-kai/01-7e3413e363e162dcba63.jpg'),
  ('SP-0077', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-trai-sobie-tay-ngan-nang-dong-sea-kai/02-075cf084e4c0cb99f65e.jpg'),
  ('SP-0077', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-trai-sobie-tay-ngan-nang-dong-sea-kai/03-ab30b5af4bc62431380f.jpg'),
  ('SP-0077', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-trai-sobie-tay-ngan-nang-dong-sea-kai/04-d8a822fcaf03b01927a9.jpg'),
  ('SP-0077', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-trai-sobie-tay-ngan-nang-dong-sea-kai/05-8744b522d4060910af6f.jpg'),
  ('SP-0078', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-di-bien-be-trai-sobie-kin-dao-sea-cove/01-9c567d9be91c535a3827.jpg'),
  ('SP-0078', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-di-bien-be-trai-sobie-kin-dao-sea-cove/02-91ef42757fd806c1a61d.jpg'),
  ('SP-0078', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-di-bien-be-trai-sobie-kin-dao-sea-cove/03-167b308d7e205608c485.jpg'),
  ('SP-0078', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-di-bien-be-trai-sobie-kin-dao-sea-cove/04-4474d5b4c8f55ab63a38.jpg'),
  ('SP-0079', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-di-bien-be-trai-sobie-kin-dao-sea-ronan/01-e941c5d8d51a4873fd23.jpg'),
  ('SP-0079', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-di-bien-be-trai-sobie-kin-dao-sea-ronan/02-5cd80606f4e7b50f15df.jpg'),
  ('SP-0079', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-di-bien-be-trai-sobie-kin-dao-sea-ronan/03-faa2246c45205da01e74.jpg'),
  ('SP-0079', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-di-bien-be-trai-sobie-kin-dao-sea-ronan/04-f3790b0559e45a77183f.jpg'),
  ('SP-0079', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-di-bien-be-trai-sobie-kin-dao-sea-ronan/05-15279f8d70bad362ba66.jpg'),
  ('SP-0080', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-trai-sobie-tay-dai-kin-dao-sea-zale-1/01-bcee18638f6606aa5659.jpg'),
  ('SP-0080', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-trai-sobie-tay-dai-kin-dao-sea-zale-1/02-1b32b109563009d3ebf9.jpg'),
  ('SP-0080', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-trai-sobie-tay-dai-kin-dao-sea-zale-1/03-7487a408d0e826e13333.jpg'),
  ('SP-0080', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-trai-sobie-tay-dai-kin-dao-sea-zale-1/04-3ff2195390aa61a9450f.jpg'),
  ('SP-0080', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-trai-sobie-tay-dai-kin-dao-sea-zale-1/05-3ff2195390aa61a9450f.jpg'),
  ('SP-0080', 6, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-trai-sobie-tay-dai-kin-dao-sea-zale-1/06-0a4ed520121f26747c80.jpg'),
  ('SP-0081', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-trai-sobie-tay-dai-kin-dao-sea-zale/01-4683f1e8da0dea2d6dc2.jpg'),
  ('SP-0081', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-trai-sobie-tay-dai-kin-dao-sea-zale/02-82d9b51556644feb63fc.jpg'),
  ('SP-0081', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-trai-sobie-tay-dai-kin-dao-sea-zale/03-ba95ce8af8fa23cbb3d7.jpg'),
  ('SP-0081', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-trai-sobie-tay-dai-kin-dao-sea-zale/04-30eb02e596f11ffc069d.jpg'),
  ('SP-0081', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-trai-sobie-tay-dai-kin-dao-sea-zale/05-df5ca728c5250e9ca8cb.jpg'),
  ('SP-0082', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-vay-boi-dai-be-gai-sobie-kin-dao-sea-talia/01-746c2c053f6fcadfb5e5.jpg'),
  ('SP-0082', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-vay-boi-dai-be-gai-sobie-kin-dao-sea-talia/02-a996e3685bf04a986ca1.jpg'),
  ('SP-0082', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-vay-boi-dai-be-gai-sobie-kin-dao-sea-talia/03-50b590580ba3c24e4e82.jpg'),
  ('SP-0082', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-vay-boi-dai-be-gai-sobie-kin-dao-sea-talia/04-7e2fc609ca61e114576b.jpg'),
  ('SP-0082', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-vay-boi-dai-be-gai-sobie-kin-dao-sea-talia/05-914822c7d32cfcd9f34c.jpg'),
  ('SP-0083', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-be-gai-sobie-lien-than-tay-dai-sea-perla/01-ac0b2336af644910e78c.jpg'),
  ('SP-0083', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-be-gai-sobie-lien-than-tay-dai-sea-perla/02-193b2dcfa8b52f7ddccb.jpg'),
  ('SP-0083', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-be-gai-sobie-lien-than-tay-dai-sea-perla/03-2872f150ed3a4dd4cfac.jpg'),
  ('SP-0083', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-be-gai-sobie-lien-than-tay-dai-sea-perla/04-869f015bfde44162f1c4.jpg'),
  ('SP-0083', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-be-gai-sobie-lien-than-tay-dai-sea-perla/05-7e6bc0a6e1673ff8e9eb.jpg'),
  ('SP-0083', 6, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-be-gai-sobie-lien-than-tay-dai-sea-perla/06-7390f18433b992f086d7.jpg'),
  ('SP-0083', 7, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-be-gai-sobie-lien-than-tay-dai-sea-perla/07-12e3945c80d63134456f.jpg'),
  ('SP-0084', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-be-gai-sobie-lien-than-vay-tay-dai-sea-dottie/01-33c4128d2043b162777f.jpg'),
  ('SP-0084', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-be-gai-sobie-lien-than-vay-tay-dai-sea-dottie/02-98494213be7edbde9530.jpg'),
  ('SP-0084', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-be-gai-sobie-lien-than-vay-tay-dai-sea-dottie/03-fb112ddbadc770608b62.jpg'),
  ('SP-0084', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-be-gai-sobie-lien-than-vay-tay-dai-sea-dottie/04-04c43ad673218af04624.jpg'),
  ('SP-0084', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-be-gai-sobie-lien-than-vay-tay-dai-sea-dottie/05-498059bfc10ec77d7ec1.jpg'),
  ('SP-0085', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-gai-sobie-tay-dai-de-thuong-sea-mimi/01-a4276bcadc7dacf6627f.jpg'),
  ('SP-0085', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-gai-sobie-tay-dai-de-thuong-sea-mimi/02-b2e3c1b4549af4a686c0.jpg'),
  ('SP-0085', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-gai-sobie-tay-dai-de-thuong-sea-mimi/03-04fe96a404facd280de1.jpg'),
  ('SP-0085', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-gai-sobie-tay-dai-de-thuong-sea-mimi/04-f966026ca966fff16e43.jpg'),
  ('SP-0085', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-gai-sobie-tay-dai-de-thuong-sea-mimi/05-ee16d32e9c8b9f5f59b5.jpg'),
  ('SP-0086', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nu-sobie-khoa-keo-tay-dai-kin-dao-chong-nang-sea-baby/01-3a6082efafc4c937c58b.jpg'),
  ('SP-0086', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nu-sobie-khoa-keo-tay-dai-kin-dao-chong-nang-sea-baby/02-22157f7c8cf36c821601.jpg'),
  ('SP-0086', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nu-sobie-khoa-keo-tay-dai-kin-dao-chong-nang-sea-baby/03-cf514ab9b757740f49b3.jpg'),
  ('SP-0086', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nu-sobie-khoa-keo-tay-dai-kin-dao-chong-nang-sea-baby/04-65660b83645b6ff3c883.jpg'),
  ('SP-0086', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-nu-sobie-khoa-keo-tay-dai-kin-dao-chong-nang-sea-baby/05-56daf4725432101e4028.jpg'),
  ('SP-0087', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-gai-sobie-croptop-tay-dai-sibling-belle/01-add17d13f3b89f38a565.jpg'),
  ('SP-0087', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-gai-sobie-croptop-tay-dai-sibling-belle/02-df23a82bd0f4b278cccc.jpg'),
  ('SP-0087', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-gai-sobie-croptop-tay-dai-sibling-belle/03-5024469be34b26f8e4ff.jpg'),
  ('SP-0087', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-gai-sobie-croptop-tay-dai-sibling-belle/04-18bfa712d98c02a7f183.jpg'),
  ('SP-0087', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-gai-sobie-croptop-tay-dai-sibling-belle/05-45b8d8040733e6f79c29.jpg'),
  ('SP-0088', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-di-bien-be-trai-sobie-thoai-mai-van-dong-sibling-ryan/01-23b95ce1487e50ce6acf.jpg'),
  ('SP-0088', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-di-bien-be-trai-sobie-thoai-mai-van-dong-sibling-ryan/02-503d34835e6c4272122e.jpg'),
  ('SP-0088', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-di-bien-be-trai-sobie-thoai-mai-van-dong-sibling-ryan/03-d7a09872f1c7900ad862.jpg'),
  ('SP-0088', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-di-bien-be-trai-sobie-thoai-mai-van-dong-sibling-ryan/04-ad19d2e67880c87fb547.jpg'),
  ('SP-0088', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-di-bien-be-trai-sobie-thoai-mai-van-dong-sibling-ryan/05-fbaf63bd5cd163a776ed.jpg'),
  ('SP-0089', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-di-bien-be-trai-sobie-thoai-mai-van-dong-sibling-rowan/01-ba4e2b71b30d4b16ad5f.jpg'),
  ('SP-0089', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-di-bien-be-trai-sobie-thoai-mai-van-dong-sibling-rowan/02-f6ce0d8b56a311c7f332.jpg'),
  ('SP-0089', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-di-bien-be-trai-sobie-thoai-mai-van-dong-sibling-rowan/03-26a7c8a61f5a5bcac51e.jpg'),
  ('SP-0089', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-di-bien-be-trai-sobie-thoai-mai-van-dong-sibling-rowan/04-27e084e3ec48214353a6.jpg'),
  ('SP-0089', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-di-bien-be-trai-sobie-thoai-mai-van-dong-sibling-rowan/05-778c40d630ee51f2a066.jpg'),
  ('SP-0090', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-trai-sobie-tay-ngan-kin-dao-chong-nang-sibling-stone/01-a03dea1f7ff317eef625.jpg'),
  ('SP-0090', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-trai-sobie-tay-ngan-kin-dao-chong-nang-sibling-stone/02-4c85c04b6a2ba41e1af8.jpg'),
  ('SP-0090', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-trai-sobie-tay-ngan-kin-dao-chong-nang-sibling-stone/03-b90b7d46bb5cf9ebcf6f.jpg'),
  ('SP-0090', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-trai-sobie-tay-ngan-kin-dao-chong-nang-sibling-stone/04-1097acda5227d6b66af0.jpg'),
  ('SP-0090', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-trai-sobie-tay-ngan-kin-dao-chong-nang-sibling-stone/05-9c36d64ea6bf559e8edc.jpg'),
  ('SP-0091', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-trai-sobie-tay-dai-kin-dao-chong-nang-sibling-cyrus/01-40088d3630345c9c8bb5.jpg'),
  ('SP-0091', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-trai-sobie-tay-dai-kin-dao-chong-nang-sibling-cyrus/02-af67ab696e21ec0f66b1.jpg'),
  ('SP-0091', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-trai-sobie-tay-dai-kin-dao-chong-nang-sibling-cyrus/03-fed88812a2ba669a23ed.jpg'),
  ('SP-0091', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-trai-sobie-tay-dai-kin-dao-chong-nang-sibling-cyrus/04-2d4d378c72527a4a66fc.jpg'),
  ('SP-0091', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-trai-sobie-tay-dai-kin-dao-chong-nang-sibling-cyrus/05-cfcd38ef67a401b0df95.jpg'),
  ('SP-0092', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-trai-sobie-tay-ngan-kin-dao-chong-nang-sibling-alan/01-b36e0b2dfcf5ec0bb6c1.jpg'),
  ('SP-0092', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-trai-sobie-tay-ngan-kin-dao-chong-nang-sibling-alan/02-9945a3c6be76fb5c7c2f.jpg'),
  ('SP-0092', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-trai-sobie-tay-ngan-kin-dao-chong-nang-sibling-alan/03-3900e3b8c652eb2c018b.jpg'),
  ('SP-0092', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-trai-sobie-tay-ngan-kin-dao-chong-nang-sibling-alan/04-62db8a7622bbbd5b697c.jpg'),
  ('SP-0092', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-trai-sobie-tay-ngan-kin-dao-chong-nang-sibling-alan/05-f2c9bb0c3644e4869de3.jpg'),
  ('SP-0092', 6, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-trai-sobie-tay-ngan-kin-dao-chong-nang-sibling-alan/06-d8c22fa8e314d2a2922f.jpg'),
  ('SP-0093', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-trai-sobie-tay-dai-kin-dao-chong-nang-sibling-atticus/01-5849f40fb7dbccb92554.jpg'),
  ('SP-0093', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-trai-sobie-tay-dai-kin-dao-chong-nang-sibling-atticus/02-e9ceafb72b2b891d22fc.jpg'),
  ('SP-0093', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-trai-sobie-tay-dai-kin-dao-chong-nang-sibling-atticus/03-616898db5ad772b03247.jpg'),
  ('SP-0093', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-trai-sobie-tay-dai-kin-dao-chong-nang-sibling-atticus/04-6f31138da4fb08e9e043.jpg'),
  ('SP-0093', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-trai-sobie-tay-dai-kin-dao-chong-nang-sibling-atticus/05-575949519911ff10131e.jpg'),
  ('SP-0094', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-be-gai-sobie-ton-dang-tre-trung-nang-dong-sibling-amber/01-8acc5535d4d7818e27a4.jpg'),
  ('SP-0094', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-be-gai-sobie-ton-dang-tre-trung-nang-dong-sibling-amber/02-a88af78defb020a8c412.jpg'),
  ('SP-0094', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-be-gai-sobie-ton-dang-tre-trung-nang-dong-sibling-amber/03-9cf3475e8109835cc9a3.jpg'),
  ('SP-0094', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-be-gai-sobie-ton-dang-tre-trung-nang-dong-sibling-amber/04-1a6184d4642632508691.jpg'),
  ('SP-0094', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-boi-be-gai-sobie-ton-dang-tre-trung-nang-dong-sibling-amber/05-9a04504c2d7a0be57e6e.jpg'),
  ('SP-0095', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-di-bien-be-gai-sobie-nhe-nhang-thoai-mai-sibling-rose/01-42a5c0bf139fe394827a.jpg'),
  ('SP-0095', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-di-bien-be-gai-sobie-nhe-nhang-thoai-mai-sibling-rose/02-0c55f00e4e44c7bd2f78.jpg'),
  ('SP-0095', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-di-bien-be-gai-sobie-nhe-nhang-thoai-mai-sibling-rose/03-8d98bf971163ff7d1ace.jpg'),
  ('SP-0095', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-di-bien-be-gai-sobie-nhe-nhang-thoai-mai-sibling-rose/04-38ae6e58e3c15555e2ba.jpg'),
  ('SP-0095', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/quan-di-bien-be-gai-sobie-nhe-nhang-thoai-mai-sibling-rose/05-ff2b319d211680147219.jpg'),
  ('SP-0096', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/chan-vay-di-bien-be-gai-sobie-kin-dao-tre-trung-va-nang-dong-sibling-freya/01-626b45cf9bc97b8eb39a.jpg'),
  ('SP-0096', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/chan-vay-di-bien-be-gai-sobie-kin-dao-tre-trung-va-nang-dong-sibling-freya/02-4694817675eb367fd14a.jpg'),
  ('SP-0096', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/chan-vay-di-bien-be-gai-sobie-kin-dao-tre-trung-va-nang-dong-sibling-freya/03-77012318db3a72f005df.jpg'),
  ('SP-0096', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/chan-vay-di-bien-be-gai-sobie-kin-dao-tre-trung-va-nang-dong-sibling-freya/04-e5657135f9c615b3de91.jpg'),
  ('SP-0096', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/chan-vay-di-bien-be-gai-sobie-kin-dao-tre-trung-va-nang-dong-sibling-freya/05-b78c322515eb6334f27e.jpg'),
  ('SP-0097', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-be-gai-sobie-lien-than-tay-dai-kin-dao-chong-nang-sibling-sunny/01-1b9f39109e226488c1d4.jpg'),
  ('SP-0097', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-be-gai-sobie-lien-than-tay-dai-kin-dao-chong-nang-sibling-sunny/02-402645d143f967200a3b.jpg'),
  ('SP-0097', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-be-gai-sobie-lien-than-tay-dai-kin-dao-chong-nang-sibling-sunny/03-743bb1f0f153a920e763.jpg'),
  ('SP-0097', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-be-gai-sobie-lien-than-tay-dai-kin-dao-chong-nang-sibling-sunny/04-49033b6a2a1ce05e0a5a.jpg'),
  ('SP-0097', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/do-boi-be-gai-sobie-lien-than-tay-dai-kin-dao-chong-nang-sibling-sunny/05-04b3877d7d52ba9cc600.jpg'),
  ('SP-0098', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-gai-sobie-tay-dai-kin-dao-chong-nang-sibling-lillian/01-6be7ca34c17bfa988b0e.jpg'),
  ('SP-0098', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-gai-sobie-tay-dai-kin-dao-chong-nang-sibling-lillian/02-43f558c23971e469ac0b.jpg'),
  ('SP-0098', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-gai-sobie-tay-dai-kin-dao-chong-nang-sibling-lillian/03-e4a22415587271b54697.jpg'),
  ('SP-0098', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-gai-sobie-tay-dai-kin-dao-chong-nang-sibling-lillian/04-953bdd0d4bdb136b1a92.jpg'),
  ('SP-0098', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-gai-sobie-tay-dai-kin-dao-chong-nang-sibling-lillian/05-7535e3831404312274fa.jpg'),
  ('SP-0099', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-gai-sobie-croptop-tay-ngan-sibling-ruby/01-276d9d32481e8104526e.jpg'),
  ('SP-0099', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-gai-sobie-croptop-tay-ngan-sibling-ruby/02-7d0b0a4371375a70dd36.jpg'),
  ('SP-0099', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-gai-sobie-croptop-tay-ngan-sibling-ruby/03-98081e185f4345cb809c.jpg'),
  ('SP-0099', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-gai-sobie-croptop-tay-ngan-sibling-ruby/04-1d7d7b92d1f8ad6acdd4.jpg'),
  ('SP-0099', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/ao-boi-be-gai-sobie-croptop-tay-ngan-sibling-ruby/05-da8926aab26017793b64.jpg'),
  ('SP-0100', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-be-gai-sobie-lien-than-tay-dai-giu-nhiet-mau-hong-warmy-pink/01-841a17d0689746cad538.jpg'),
  ('SP-0100', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-be-gai-sobie-lien-than-tay-dai-giu-nhiet-mau-hong-warmy-pink/02-9cef17d3950a3f59d9ec.jpg'),
  ('SP-0100', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-be-gai-sobie-lien-than-tay-dai-giu-nhiet-mau-hong-warmy-pink/03-8c03262128a6d0a9091e.jpg'),
  ('SP-0100', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-be-gai-sobie-lien-than-tay-dai-giu-nhiet-mau-hong-warmy-pink/04-b36f675cf853ab6a5caf.jpg'),
  ('SP-0100', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-be-gai-sobie-lien-than-tay-dai-giu-nhiet-mau-hong-warmy-pink/05-f7269e1243079e525da0.jpg'),
  ('SP-0101', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-be-gai-sobie-lien-than-tay-ngan-giu-nhiet-mau-xanh-warmy-ocean-blue/01-1093b91e9067fab72599.jpg'),
  ('SP-0101', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-be-gai-sobie-lien-than-tay-ngan-giu-nhiet-mau-xanh-warmy-ocean-blue/02-a2310dd1c013b0bc00f6.jpg'),
  ('SP-0101', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-be-gai-sobie-lien-than-tay-ngan-giu-nhiet-mau-xanh-warmy-ocean-blue/03-fbe4efe5d8402d2ca8df.jpg'),
  ('SP-0101', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-be-gai-sobie-lien-than-tay-ngan-giu-nhiet-mau-xanh-warmy-ocean-blue/04-d99da63171b67f73d276.jpg'),
  ('SP-0101', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-be-gai-sobie-lien-than-tay-ngan-giu-nhiet-mau-xanh-warmy-ocean-blue/05-0e71bd0905bb0634d1ed.jpg'),
  ('SP-0102', 1, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-be-gai-sobie-lien-than-tay-dai-giu-nhiet-mau-xanh-warmy-baby-blue/01-46e4e2c26662ce37fde7.jpg'),
  ('SP-0102', 2, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-be-gai-sobie-lien-than-tay-dai-giu-nhiet-mau-xanh-warmy-baby-blue/02-41a2a9fa173f36186068.jpg'),
  ('SP-0102', 3, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-be-gai-sobie-lien-than-tay-dai-giu-nhiet-mau-xanh-warmy-baby-blue/03-e5ee45c9206bb9cfdb80.jpg'),
  ('SP-0102', 4, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-be-gai-sobie-lien-than-tay-dai-giu-nhiet-mau-xanh-warmy-baby-blue/04-8a4c7ce5fd6e3b434fa4.jpg'),
  ('SP-0102', 5, 'https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-seed/wetsuit-be-gai-sobie-lien-than-tay-dai-giu-nhiet-mau-xanh-warmy-baby-blue/05-823b2e73838ff65911ee.jpg'),
  -- Ảnh phụ kiện giữ đường dẫn và thứ tự từ catalog công khai của Sobie.
  ('SP-0103', 1, 'https://cdn.hstatic.net/products/1000040071/lk-40_f6ccf0c6b77346c2b63b97e56057f7be.jpg'),
  ('SP-0103', 2, 'https://cdn.hstatic.net/products/1000040071/kinh_lan_sobie_1__35__5184fe9a22ce40a4a50bce5fca514adc.jpg'),
  ('SP-0103', 3, 'https://cdn.hstatic.net/products/1000040071/kinh_lan_sobie_1__29__7640502df711482796a610f4d0f3f7c6.jpg'),
  ('SP-0103', 4, 'https://cdn.hstatic.net/products/1000040071/kinh_lan_sobie_1__30__ead79021af6842e8aa4112d20a7780e7.jpg'),
  ('SP-0103', 5, 'https://cdn.hstatic.net/products/1000040071/kinh_lan_sobie_1__31__b846cdd40da447a58829f6c793d32fe1.jpg'),
  ('SP-0103', 6, 'https://cdn.hstatic.net/products/1000040071/kinh_lan_sobie_1__32__ec2456c189ef4aaa9a13eb612d1eab82.jpg'),
  ('SP-0103', 7, 'https://cdn.hstatic.net/products/1000040071/kinh_lan_sobie_1__33__6b32ddbb68d74841b1b3ed4efdd1dfad.jpg'),
  ('SP-0103', 8, 'https://cdn.hstatic.net/products/1000040071/kinh_lan_sobie_1__34__4cfad07b15d4481ebc61f9abb7e9dd2e.jpg'),
  ('SP-0103', 9, 'https://cdn.hstatic.net/products/1000040071/set_m_t_n__l_n_bi_n____ng_th___sobie_white_88_5f85f73977e84de6bcc0e0fef536573d.jpg'),
  ('SP-0103', 10, 'https://cdn.hstatic.net/products/1000040071/set_m_t_n__l_n_bi_n____ng_th___sobie_white_88a_5dd013954d2f4571a1a99d8cd09900f5.jpg'),
  ('SP-0103', 11, 'https://cdn.hstatic.net/products/1000040071/set_m_t_n__l_n_bi_n____ng_th___sobie_white_88c_5ecaf016a27c41c88bbddd1da6455fb5.jpg'),
  ('SP-0103', 12, 'https://cdn.hstatic.net/products/1000040071/set_m_t_n__l_n_bi_n____ng_th___sobie_white_88d_083e15418177489c8dd0430f400e8e8d.jpg'),
  ('SP-0103', 13, 'https://cdn.hstatic.net/products/1000040071/h_p_d_ng_m_t_n___1__af63ce24fa4d49dfbff89b7c111b7076.jpg'),
  ('SP-0103', 14, 'https://cdn.hstatic.net/products/1000040071/h_p_d_ng_m_t_n___2__5b8a1cdc26c54358b7ddbb2566a11d95.jpg'),
  ('SP-0103', 15, 'https://cdn.hstatic.net/products/1000040071/h_p_d_ng_m_t_n___3__096a7a7f361f4cb7a05381f4943807dc.jpg'),
  ('SP-0103', 16, 'https://cdn.hstatic.net/products/1000040071/h_p_d_ng_m_t_n___4__d4d461c5734446e394d194d077fab643.jpg'),
  ('SP-0103', 17, 'https://cdn.hstatic.net/products/1000040071/h_p_d_ng_m_t_n___5__97e3688acb184958b736c2f988fc25e6.jpg'),
  ('SP-0103', 18, 'https://cdn.hstatic.net/products/1000040071/h_p_d_ng_m_t_n___6__fd00df42af0d452da1b6099ad3a6f690.jpg'),
  ('SP-0104', 1, 'https://cdn.hstatic.net/products/1000040071/lk-38_d7cae5cd951047898a149e31cb12b67a.jpg'),
  ('SP-0104', 2, 'https://cdn.hstatic.net/products/1000040071/kinh_lan_sobie_1__14__f9bc50539e07491c9d41cfb80a0be056.jpg'),
  ('SP-0104', 3, 'https://cdn.hstatic.net/products/1000040071/kinh_lan_sobie_1__8__94841692042244b1ad2cb3b0821cd5c4.jpg'),
  ('SP-0104', 4, 'https://cdn.hstatic.net/products/1000040071/kinh_lan_sobie_1__9__ca0d86d3d2f14196bff59b1679651a4a.jpg'),
  ('SP-0104', 5, 'https://cdn.hstatic.net/products/1000040071/kinh_lan_sobie_1__10__97a802382d4544aa8c339667d8b440ab.jpg'),
  ('SP-0104', 6, 'https://cdn.hstatic.net/products/1000040071/kinh_lan_sobie_1__11__37b90f29246d4c57a0c31a6baa762198.jpg'),
  ('SP-0104', 7, 'https://cdn.hstatic.net/products/1000040071/kinh_lan_sobie_1__12__54c3b7483f284ebf967dc6300183708e.jpg'),
  ('SP-0104', 8, 'https://cdn.hstatic.net/products/1000040071/kinh_lan_sobie_1__13__f2b4a04d308048b5a75a5122760037e8.jpg'),
  ('SP-0104', 9, 'https://cdn.hstatic.net/products/1000040071/set_m_t_n__l_n_bi_n____ng_th___sobie_mint_11b_02c97d672db64018b008cac5a060d317.jpg'),
  ('SP-0104', 10, 'https://cdn.hstatic.net/products/1000040071/set_m_t_n__l_n_bi_n____ng_th___sobie_mint_11a_66a03dce17f649879cd72400a0a65046.jpg'),
  ('SP-0104', 11, 'https://cdn.hstatic.net/products/1000040071/set_m_t_n__l_n_bi_n____ng_th___sobie_mint_11_ae880246d649441f99b56fd824b8910e.jpg'),
  ('SP-0104', 12, 'https://cdn.hstatic.net/products/1000040071/h_p_d_ng_m_t_n___1__71d29dc50deb4b4da95f751ff75b9c6a.jpg'),
  ('SP-0104', 13, 'https://cdn.hstatic.net/products/1000040071/h_p_d_ng_m_t_n___2__d75ef3519789474dac036f128f8207fa.jpg'),
  ('SP-0104', 14, 'https://cdn.hstatic.net/products/1000040071/h_p_d_ng_m_t_n___3__1073d84380e24f0f973d97aec21147cb.jpg'),
  ('SP-0104', 15, 'https://cdn.hstatic.net/products/1000040071/h_p_d_ng_m_t_n___4__32969355b90541e7afeed592954c4324.jpg'),
  ('SP-0104', 16, 'https://cdn.hstatic.net/products/1000040071/h_p_d_ng_m_t_n___5__0f0a4f628af340108aa47de36a69ee5b.jpg'),
  ('SP-0104', 17, 'https://cdn.hstatic.net/products/1000040071/h_p_d_ng_m_t_n___6__70f93de39395413d9f274bafcc903cc2.jpg'),
  ('SP-0105', 1, 'https://cdn.hstatic.net/products/1000040071/lk-39_f51bf39a877e433daa95f298047e2a6e.jpg'),
  ('SP-0105', 2, 'https://cdn.hstatic.net/products/1000040071/kinh_lan_sobie_1__7__03254623fa8945b0937a4d79f859707b.jpg'),
  ('SP-0105', 3, 'https://cdn.hstatic.net/products/1000040071/kinh_lan_sobie_1__1__e6a0df75503444c0b1f6dd6083f6a443.jpg'),
  ('SP-0105', 4, 'https://cdn.hstatic.net/products/1000040071/kinh_lan_sobie_1__2__a53e1f3106924fbc93337a28986119ab.jpg'),
  ('SP-0105', 5, 'https://cdn.hstatic.net/products/1000040071/kinh_lan_sobie_1__3__b18114ee2376415abed2d42e149b10cb.jpg'),
  ('SP-0105', 6, 'https://cdn.hstatic.net/products/1000040071/kinh_lan_sobie_1__4__22fd711f0e1a438baa147b41e85cf35b.jpg'),
  ('SP-0105', 7, 'https://cdn.hstatic.net/products/1000040071/kinh_lan_sobie_1__6__837f4aee3850481a809d7e8c679ee5b8.jpg'),
  ('SP-0105', 8, 'https://cdn.hstatic.net/products/1000040071/set_m_t_n__l_n_bi_n____ng_th___sobie_peach_4_0866bbd5ad3342569013663356565e4d.jpeg'),
  ('SP-0105', 9, 'https://cdn.hstatic.net/products/1000040071/set_m_t_n__l_n_bi_n____ng_th___sobie_peach_3_defc915c0eb74207ba8f53885bd0b6b8.jpeg'),
  ('SP-0105', 10, 'https://cdn.hstatic.net/products/1000040071/set_m_t_n__l_n_bi_n____ng_th___sobie_peach_2_32450a1b03d647c582c76b6ca2098239.jpeg'),
  ('SP-0105', 11, 'https://cdn.hstatic.net/products/1000040071/h_p_d_ng_m_t_n___1__90f5afe2ab9a477282ff254ac9ea3707.jpg'),
  ('SP-0105', 12, 'https://cdn.hstatic.net/products/1000040071/h_p_d_ng_m_t_n___2__8d45ac9eb2c84489b5f7bfff294de720.jpg'),
  ('SP-0105', 13, 'https://cdn.hstatic.net/products/1000040071/h_p_d_ng_m_t_n___3__b7874733729b432cb2255b402d16e9ba.jpg'),
  ('SP-0105', 14, 'https://cdn.hstatic.net/products/1000040071/h_p_d_ng_m_t_n___4__1d56f526937744c99c9e0cd7e443f04d.jpg'),
  ('SP-0105', 15, 'https://cdn.hstatic.net/products/1000040071/h_p_d_ng_m_t_n___5__afa73c4acd90439b927a7f54f342970f.jpg'),
  ('SP-0105', 16, 'https://cdn.hstatic.net/products/1000040071/h_p_d_ng_m_t_n___6__aaf350611f2b46b7bb1868bf21ca77f6.jpg'),
  ('SP-0106', 1, 'https://cdn.hstatic.net/products/1000040071/lk-36_8b28672c82634378946700ff7d550649.jpg'),
  ('SP-0106', 2, 'https://cdn.hstatic.net/products/1000040071/kinh_lan_sobie_1__28__6d4c0ac9d64b456db745ce96d2b3fc8c.jpg'),
  ('SP-0106', 3, 'https://cdn.hstatic.net/products/1000040071/kinh_lan_sobie_1__22__b75bb19037814d428aba20ed719c5596.jpg'),
  ('SP-0106', 4, 'https://cdn.hstatic.net/products/1000040071/kinh_lan_sobie_1__23__73f3e2962aac4f7f84aa6583963286c3.jpg'),
  ('SP-0106', 5, 'https://cdn.hstatic.net/products/1000040071/kinh_lan_sobie_1__24__a630c9c4642e4dcda3b1fc809374d71a.jpg'),
  ('SP-0106', 6, 'https://cdn.hstatic.net/products/1000040071/kinh_lan_sobie_1__26__e3e855872add495ebd9e85a418051830.jpg'),
  ('SP-0106', 7, 'https://cdn.hstatic.net/products/1000040071/kinh_lan_sobie_1__27__995974749ede44aea96333445ef3512f.jpg'),
  ('SP-0106', 8, 'https://cdn.hstatic.net/products/1000040071/set_m_t_n__l_n_bi_n____ng_th___sobie_red_1_f096802db556452b987dcdb857fe5496.jpg'),
  ('SP-0106', 9, 'https://cdn.hstatic.net/products/1000040071/set_m_t_n__l_n_bi_n____ng_th___sobie_red_2_02ea0712d43b4b00a7c2cc5f3bd17717.jpeg'),
  ('SP-0106', 10, 'https://cdn.hstatic.net/products/1000040071/set_m_t_n__l_n_bi_n____ng_th___sobie_red_3_95841815e8814d3bb61be1b5f61a895f.jpeg'),
  ('SP-0106', 11, 'https://cdn.hstatic.net/products/1000040071/set_m_t_n__l_n_bi_n____ng_th___sobie_red_4_eaff419d6da04d6699dbdbed7d54d9d2.jpeg'),
  ('SP-0106', 12, 'https://cdn.hstatic.net/products/1000040071/h_p_d_ng_m_t_n___1__d12f43a59f3f42aa93bebf8f34abb1fe.jpg'),
  ('SP-0106', 13, 'https://cdn.hstatic.net/products/1000040071/h_p_d_ng_m_t_n___2__6bbf61472f7f4a8da74139931a3e2170.jpg'),
  ('SP-0106', 14, 'https://cdn.hstatic.net/products/1000040071/h_p_d_ng_m_t_n___3__08fc06ace9684f48ac47bea0908ef730.jpg'),
  ('SP-0106', 15, 'https://cdn.hstatic.net/products/1000040071/h_p_d_ng_m_t_n___4__ae9a3c37ac794e90a554198ed934b1c9.jpg'),
  ('SP-0106', 16, 'https://cdn.hstatic.net/products/1000040071/h_p_d_ng_m_t_n___5__eedb4bca7ba24a5eaf2aef977bf07953.jpg'),
  ('SP-0106', 17, 'https://cdn.hstatic.net/products/1000040071/h_p_d_ng_m_t_n___6__968681e17528428aaf5ef90b66087bb2.jpg'),
  ('SP-0107', 1, 'https://cdn.hstatic.net/products/1000040071/lk-37_a6763c921d994024923b0fa88b800c7d.jpg'),
  ('SP-0107', 2, 'https://cdn.hstatic.net/products/1000040071/kinh_lan_sobie_1__21__c91cfc7354394c84aa7b979dc0a2f3cb.jpg'),
  ('SP-0107', 3, 'https://cdn.hstatic.net/products/1000040071/kinh_lan_sobie_1__15__fbce210f35214a7dae00bf43a3ca4ff6.jpg'),
  ('SP-0107', 4, 'https://cdn.hstatic.net/products/1000040071/kinh_lan_sobie_1__16__6d9073648c624507a431978684677e0b.jpg'),
  ('SP-0107', 5, 'https://cdn.hstatic.net/products/1000040071/kinh_lan_sobie_1__17__067d42460e6345ebba1b4e19b45abca0.jpg'),
  ('SP-0107', 6, 'https://cdn.hstatic.net/products/1000040071/kinh_lan_sobie_1__18__3eb9508345ff404280c6c1ff4e95d432.jpg'),
  ('SP-0107', 7, 'https://cdn.hstatic.net/products/1000040071/kinh_lan_sobie_1__19__80f4a1ecb70f46e393c7b2827a6a9227.jpg'),
  ('SP-0107', 8, 'https://cdn.hstatic.net/products/1000040071/kinh_lan_sobie_1__20__6176d1315861483c8cb8225ce196fec2.jpg'),
  ('SP-0107', 9, 'https://cdn.hstatic.net/products/1000040071/set_m_t_n__l_n_bi_n____ng_th___sobie_navy_55b_d797a0ebbccc4e1ca9c24464db32e3a7.jpg'),
  ('SP-0107', 10, 'https://cdn.hstatic.net/products/1000040071/set_m_t_n__l_n_bi_n____ng_th___sobie_navy_55_cbac903a3fd14ef1874dcbc7fde583f0.jpg'),
  ('SP-0107', 11, 'https://cdn.hstatic.net/products/1000040071/set_m_t_n__l_n_bi_n____ng_th___sobie_navy_55c_15071316324e47749587d5e67bd0b4fe.jpg'),
  ('SP-0107', 12, 'https://cdn.hstatic.net/products/1000040071/set_m_t_n__l_n_bi_n____ng_th___sobie_navy_55a_0cc67a6ce7c34f5e885467d05ca0e907.jpg'),
  ('SP-0107', 13, 'https://cdn.hstatic.net/products/1000040071/h_p_d_ng_m_t_n___1__89c567252e9748829c4ac2d7c807ef5c.jpg'),
  ('SP-0107', 14, 'https://cdn.hstatic.net/products/1000040071/h_p_d_ng_m_t_n___2__aa90eeb1493043e5a3b94b07ea45230c.jpg'),
  ('SP-0107', 15, 'https://cdn.hstatic.net/products/1000040071/h_p_d_ng_m_t_n___3__5f4e21a387b8422ea11ca72ab2746704.jpg'),
  ('SP-0107', 16, 'https://cdn.hstatic.net/products/1000040071/h_p_d_ng_m_t_n___4__64fff7e964e9464b89581d843d385d80.jpg'),
  ('SP-0107', 17, 'https://cdn.hstatic.net/products/1000040071/h_p_d_ng_m_t_n___5__64527ec402244bf3864e29e6a6e7a5be.jpg'),
  ('SP-0107', 18, 'https://cdn.hstatic.net/products/1000040071/h_p_d_ng_m_t_n___6__d14c32d748ef406faf1390e0b031b3e9.jpg'),
  ('SP-0108', 1, 'https://cdn.hstatic.net/products/1000040071/giay_di_bien_sobie_1__1__515583e79f014d29a404eb332c127aff.jpg'),
  ('SP-0108', 2, 'https://cdn.hstatic.net/products/1000040071/giay_di_bien_sobie_1__7__b44a8c14389847f48e63d18060e2ebe2.jpg'),
  ('SP-0108', 3, 'https://cdn.hstatic.net/products/1000040071/giay_di_bien_sobie_1__6__e118ea9075cf42238dc2b754e1d48468.jpg'),
  ('SP-0108', 4, 'https://cdn.hstatic.net/products/1000040071/giay_di_bien_sobie_1__2__972e17e8e9fb48ea92a4aefaf811edc2.jpg'),
  ('SP-0108', 5, 'https://cdn.hstatic.net/products/1000040071/giay_di_bien_sobie_1__3__4b4027c2f9674c7f8abffdd8dfd64483.jpg'),
  ('SP-0108', 6, 'https://cdn.hstatic.net/products/1000040071/gi_y_di_bi_n_da_n_ng_sobie_ocean_black_30_059234f5fe05464abefc1bdc5062cfb7.jpg'),
  ('SP-0108', 7, 'https://cdn.hstatic.net/products/1000040071/gi_y_di_bi_n_da_n_ng_sobie_ocean_black_31_f9670f997e644d24801045fa7e159fdf.jpg'),
  ('SP-0108', 8, 'https://cdn.hstatic.net/products/1000040071/gi_y_di_bi_n_da_n_ng_sobie_ocean_black_32_6283784b15334748ab261925472629a7.jpg'),
  ('SP-0108', 9, 'https://cdn.hstatic.net/products/1000040071/giay_di_bien_sobie_1__5__cb4499281ef4401cb0a7c643cb7bd26e.jpg'),
  ('SP-0108', 10, 'https://cdn.hstatic.net/products/1000040071/giay_di_bien_sobie_1__4__c0055a91fdf24ae39426f6109168aa15.jpg'),
  ('SP-0108', 11, 'https://cdn.hstatic.net/products/1000040071/gi_y_di_bi_n_da_n_ng_sobie_ocean_black_33_c72117bdce434f87b4ce3420aff29571.jpg'),
  ('SP-0108', 12, 'https://cdn.hstatic.net/products/1000040071/gi_y_di_bi_n_da_n_ng_sobie_ocean_black_34_29dd9c5f629f4ae39868a16aace75985.jpg'),
  ('SP-0109', 1, 'https://cdn.hstatic.net/products/1000040071/giay_di_bien_sobie_1__12__36c302bcd7d14f5fbb31fac22c360f4e.jpg'),
  ('SP-0109', 2, 'https://cdn.hstatic.net/products/1000040071/giay_di_bien_sobie_1__14__0469b732239342ea91a2962689f0a953.jpg'),
  ('SP-0109', 3, 'https://cdn.hstatic.net/products/1000040071/giay_di_bien_sobie_1__13__bb7d4eeff4ad45c1aa4c7a31247504b5.jpg'),
  ('SP-0109', 4, 'https://cdn.hstatic.net/products/1000040071/giay_di_bien_sobie_1__9__37e62abe3d8d4e3e85f7258e6869d564.jpg'),
  ('SP-0109', 5, 'https://cdn.hstatic.net/products/1000040071/giay_di_bien_sobie_1__10__cf4525df28a94cf3930d08b6eaf4c79b.jpg'),
  ('SP-0109', 6, 'https://cdn.hstatic.net/products/1000040071/giay_di_bien_sobie_1__11__4f4b22b224644a829400ffeecefb7dee.jpg'),
  ('SP-0109', 7, 'https://cdn.hstatic.net/products/1000040071/giay_di_bien_sobie_1__8__d2e8def2027d4b0db975d56030bb3632.jpg'),
  ('SP-0109', 8, 'https://cdn.hstatic.net/products/1000040071/gi_y_di_bi_n_da_n_ng_sobie_ocean_white_51_d4a7af7e55c14a459a7e984db688bfe7.jpg'),
  ('SP-0109', 9, 'https://cdn.hstatic.net/products/1000040071/gi_y_di_bi_n_da_n_ng_sobie_ocean_white_50_426d387f9ca9446c9fc5166b7f89d6d4.jpg'),
  ('SP-0109', 10, 'https://cdn.hstatic.net/products/1000040071/gi_y_di_bi_n_da_n_ng_sobie_ocean_white_52_5cc34b1d300e4be79ef034703d9ebe6d.jpg'),
  ('SP-0109', 11, 'https://cdn.hstatic.net/products/1000040071/gi_y_di_bi_n_da_n_ng_sobie_ocean_white_53_e468fdf33aa14a169d56e63d794ada7a.jpg'),
  ('SP-0109', 12, 'https://cdn.hstatic.net/products/1000040071/gi_y_di_bi_n_da_n_ng_sobie_ocean_white_54_fa67eb220dc443f1964025502950294c.jpg'),
  ('SP-0110', 1, 'https://cdn.hstatic.net/products/1000040071/lk-25_588762a438b4489180c6f469b438c612.jpg'),
  ('SP-0110', 2, 'https://cdn.hstatic.net/products/1000040071/lk-26_59fbb8b8e3094c82a4a13de2b5ff9c72.jpg'),
  ('SP-0110', 3, 'https://cdn.hstatic.net/products/1000040071/lk-23_d485186d90a14968a74505b88228a87f.jpg'),
  ('SP-0110', 4, 'https://cdn.hstatic.net/products/1000040071/lk-24_b5fcb69c560848528e69888ed554d5be.jpg'),
  ('SP-0110', 5, 'https://cdn.hstatic.net/products/1000040071/lk-27_bc343f2468834b2bbac0e80b83823f5a.jpg'),
  ('SP-0110', 6, 'https://cdn.hstatic.net/products/1000040071/lk-29_41c1a6e8f68343a493a5db088c3e9cca.jpg'),
  ('SP-0110', 7, 'https://cdn.hstatic.net/products/1000040071/lk-30_be5aba7f12034be0a7632a42dd92d5db.jpg'),
  ('SP-0110', 8, 'https://cdn.hstatic.net/products/1000040071/n_n_ch_ng_n_ng_di_bi_n_sobie_beach_hat_black_15b_dd6ef471f4444f86bf4472fd39158c54.jpg'),
  ('SP-0110', 9, 'https://cdn.hstatic.net/products/1000040071/n_n_ch_ng_n_ng_di_bi_n_sobie_beach_hat_black_15_072f39ca902343bf9527420683a73593.jpg'),
  ('SP-0110', 10, 'https://cdn.hstatic.net/products/1000040071/n_n_ch_ng_n_ng_di_bi_n_sobie_beach_hat_black_15a_9baca3aefb8e40b28b222e23ba758b61.jpg'),
  ('SP-0110', 11, 'https://cdn.hstatic.net/products/1000040071/n_n_ch_ng_n_ng_di_bi_n_sobie_beach_hat_black_15d_ca6e510fcad748fe96efe608804d87cb.jpg'),
  ('SP-0110', 12, 'https://cdn.hstatic.net/products/1000040071/lk-28_c0796d8f55144263bd05ae1b4a817747.jpg'),
  ('SP-0111', 1, 'https://cdn.hstatic.net/products/1000040071/lk-7_2124221e026547c4981f78dea85a12f5.jpg'),
  ('SP-0111', 2, 'https://cdn.hstatic.net/products/1000040071/lk-2a_f6ee81e4bda94fbf839ee43551735ae3.jpg'),
  ('SP-0111', 3, 'https://cdn.hstatic.net/products/1000040071/lk-3_f438e9e632164418a841a4f172c7d9df.jpg'),
  ('SP-0111', 4, 'https://cdn.hstatic.net/products/1000040071/lk-4a_820175940ba14accb8af83f652e641f6.jpg'),
  ('SP-0111', 5, 'https://cdn.hstatic.net/products/1000040071/lk-6a_d3e15be1a2a6449a8ec83b8e42c48611.jpg'),
  ('SP-0111', 6, 'https://cdn.hstatic.net/products/1000040071/lk-8_015a2444bf824fd49a09d9b89d5f53a5.jpg'),
  ('SP-0111', 7, 'https://cdn.hstatic.net/products/1000040071/lk-1a_0f9a0e2100fe4ebd90507ebf2e1f650d.jpg'),
  ('SP-0111', 8, 'https://cdn.hstatic.net/products/1000040071/n_n_ch_ng_n_ng_di_bi_n_sobie_beach_hat_navy_20a_110251ecde1046d298259a7a4965eb1e.jpg'),
  ('SP-0111', 9, 'https://cdn.hstatic.net/products/1000040071/n_n_ch_ng_n_ng_di_bi_n_sobie_beach_hat_navy_20f_adb767da0dcb43209ef5aa4ede03932e.jpg'),
  ('SP-0111', 10, 'https://cdn.hstatic.net/products/1000040071/n_n_ch_ng_n_ng_di_bi_n_sobie_beach_hat_navy_20b_9126680a38dd4bb8b9cb651939a454e4.jpg'),
  ('SP-0111', 11, 'https://cdn.hstatic.net/products/1000040071/n_n_ch_ng_n_ng_di_bi_n_sobie_beach_hat_navy_20c_4b204eb66cd0426ba93856d192eb3b52.jpg'),
  ('SP-0111', 12, 'https://cdn.hstatic.net/products/1000040071/n_n_ch_ng_n_ng_di_bi_n_sobie_beach_hat_navy_20e_8f059431c1464034985430d21c74834e.jpg'),
  ('SP-0111', 13, 'https://cdn.hstatic.net/products/1000040071/n_n_ch_ng_n_ng_di_bi_n_sobie_beach_hat_navy_20d_772fecc2b7f4451f8fa7d16b6151bd8f.jpg'),
  ('SP-0111', 14, 'https://cdn.hstatic.net/products/1000040071/lk-5_31866973f7ee4e189b7c8aaf83579415.jpg'),
  ('SP-0112', 1, 'https://cdn.hstatic.net/products/1000040071/lk-17_49b44b7cef7d44daa22fce6ef1030c0e.jpg'),
  ('SP-0112', 2, 'https://cdn.hstatic.net/products/1000040071/lk-18_ec7f415e39494bba81d68ac26138b90c.jpg'),
  ('SP-0112', 3, 'https://cdn.hstatic.net/products/1000040071/lk-19_4108161ba8524fb891cc5ad694dda9d9.jpg'),
  ('SP-0112', 4, 'https://cdn.hstatic.net/products/1000040071/lk-16_3d5c7ef6dce640cdaee0540f236e8293.jpg'),
  ('SP-0112', 5, 'https://cdn.hstatic.net/products/1000040071/lk-20_750a10a25e334ddc839bff62639cb942.jpg'),
  ('SP-0112', 6, 'https://cdn.hstatic.net/products/1000040071/lk-22_c25dbc94ffab4eb38c47fc3a63fa0913.jpg'),
  ('SP-0112', 7, 'https://cdn.hstatic.net/products/1000040071/lk-21_29be22bcaa00459a8f1d80fa7c37e515.jpg'),
  ('SP-0112', 8, 'https://cdn.hstatic.net/products/1000040071/n_n_ch_ng_n_ng_di_bi_n_sobie_beach_hat_white_50e_6c8eb5357cfd4b7e8459a24efdccac1d.jpg'),
  ('SP-0112', 9, 'https://cdn.hstatic.net/products/1000040071/n_n_ch_ng_n_ng_di_bi_n_sobie_beach_hat_white_50c_6b014442427349bf8b9666c15f412305.jpg'),
  ('SP-0112', 10, 'https://cdn.hstatic.net/products/1000040071/n_n_ch_ng_n_ng_di_bi_n_sobie_beach_hat_white_50b_32921f07306d4c2c8d41c8a59e0b36ed.jpg'),
  ('SP-0112', 11, 'https://cdn.hstatic.net/products/1000040071/n_n_ch_ng_n_ng_di_bi_n_sobie_beach_hat_white_50d_5dbf7dfb7bf849d69543330d175421f5.jpg'),
  ('SP-0112', 12, 'https://cdn.hstatic.net/products/1000040071/n_n_ch_ng_n_ng_di_bi_n_sobie_beach_hat_white_50a_bb1cbeca543641a0ac756900080bfbd4.jpg'),
  ('SP-0113', 1, 'https://cdn.hstatic.net/products/1000040071/lk-10_6e3e8073839e4b82b502d15ccc867c59.jpg'),
  ('SP-0113', 2, 'https://cdn.hstatic.net/products/1000040071/lk-11_66f6f6c34aba4cb7b5155358dd48e725.jpg'),
  ('SP-0113', 3, 'https://cdn.hstatic.net/products/1000040071/lk-12_cfefc520c5ef4312ad27ed721d846e94.jpg'),
  ('SP-0113', 4, 'https://cdn.hstatic.net/products/1000040071/lk-9_bf76fb1397cc4613b5efda5e2138e8a1.jpg'),
  ('SP-0113', 5, 'https://cdn.hstatic.net/products/1000040071/lk-13_1557b53799574eee8f1ca3a4aebc16ec.jpg'),
  ('SP-0113', 6, 'https://cdn.hstatic.net/products/1000040071/lk-15_50ff510e0e1a432693d45c549ec9dbc6.jpg'),
  ('SP-0113', 7, 'https://cdn.hstatic.net/products/1000040071/n_n_ch_ng_n_ng_di_bi_n_sobie_beach_hat_peach_11d_ccedd652c0664b35ad75ddee11795cd0.jpg'),
  ('SP-0113', 8, 'https://cdn.hstatic.net/products/1000040071/n_n_ch_ng_n_ng_di_bi_n_sobie_beach_hat_peach_11a_7151c12bc3db402b9d2942e27a9c579b.jpg'),
  ('SP-0113', 9, 'https://cdn.hstatic.net/products/1000040071/n_n_ch_ng_n_ng_di_bi_n_sobie_beach_hat_peach_11e_364449b39ab841f093c67431a8c1989b.jpg'),
  ('SP-0113', 10, 'https://cdn.hstatic.net/products/1000040071/n_n_ch_ng_n_ng_di_bi_n_sobie_beach_hat_peach_11c_2e70dc650da3494fbd2d5a26a9e0512f.jpg'),
  ('SP-0113', 11, 'https://cdn.hstatic.net/products/1000040071/lk-14a_d5710dbc12184cf8b1b2cbc15585a904.jpg'),
  ('SP-0114', 1, 'https://cdn.hstatic.net/products/1000040071/non_di_bien_chong_nang_sobie__5__9031efc674144530b9b17ce94aef9ff0.jpg'),
  ('SP-0114', 2, 'https://cdn.hstatic.net/products/1000040071/non_di_bien_chong_nang_sobie__1__f9a3fa8f5b47486a80d12099720cdb68.jpg'),
  ('SP-0114', 3, 'https://cdn.hstatic.net/products/1000040071/non_di_bien_chong_nang_sobie__4__3904a5424d064a168941b19e493a4ca3.jpg'),
  ('SP-0114', 4, 'https://cdn.hstatic.net/products/1000040071/non_di_bien_chong_nang_sobie__3__108b6cd4f3d549d69ec8cde652566a51.jpg'),
  ('SP-0114', 5, 'https://cdn.hstatic.net/products/1000040071/non_di_bien_chong_nang_sobie__2__dbb1c1bae4934e598648599be548a58a.jpg'),
  ('SP-0114', 6, 'https://cdn.hstatic.net/products/1000040071/non_di_bien_chong_nang_sobie__7__d3de3f6a5c9d454598bd39aa632b8ee5.jpg'),
  ('SP-0114', 7, 'https://cdn.hstatic.net/products/1000040071/n_n_ch_ng_n_ng_l__t_s_ng_sobie_surf_hat_black_50b_f65b4a8de112432abfa12f8071d54411.jpg'),
  ('SP-0114', 8, 'https://cdn.hstatic.net/products/1000040071/n_n_ch_ng_n_ng_l__t_s_ng_sobie_surf_hat_black_50c_bf6e656508a342ddbd127434e5c1f76e.jpg'),
  ('SP-0114', 9, 'https://cdn.hstatic.net/products/1000040071/n_n_ch_ng_n_ng_l__t_s_ng_sobie_surf_hat_black_50a_95695a22bb3c4d6b90209cc478915862.jpg'),
  ('SP-0114', 10, 'https://cdn.hstatic.net/products/1000040071/n_n_ch_ng_n_ng_l__t_s_ng_sobie_surf_hat_black_50d_09df0e7426c24f19961a04d73df1931c.jpg'),
  ('SP-0114', 11, 'https://cdn.hstatic.net/products/1000040071/non_di_bien_chong_nang_sobie__6__29ba95b938c74418beef6bf0bd97ba98.jpg'),
  ('SP-0115', 1, 'https://cdn.hstatic.net/products/1000040071/non_di_bien_chong_nang_sobie__12__c2e1eccfda404f69b642a65ff552fa15.jpg'),
  ('SP-0115', 2, 'https://cdn.hstatic.net/products/1000040071/non_di_bien_chong_nang_sobie__8__7fecd8b7aa564c1086365afce2f064ab.jpg'),
  ('SP-0115', 3, 'https://cdn.hstatic.net/products/1000040071/non_di_bien_chong_nang_sobie__9__0f6283e4d82b4ac69348f9e336b5b292.jpg'),
  ('SP-0115', 4, 'https://cdn.hstatic.net/products/1000040071/non_di_bien_chong_nang_sobie__10__648cbb62b057491eb4916aa613f292bc.jpg'),
  ('SP-0115', 5, 'https://cdn.hstatic.net/products/1000040071/non_di_bien_chong_nang_sobie__11__25e7c3cdb00b437aa083e3bff090d7de.jpg'),
  ('SP-0115', 6, 'https://cdn.hstatic.net/products/1000040071/non_di_bien_chong_nang_sobie__14__77d76e78c1184339b0a2e8cb4072a1ea.jpg'),
  ('SP-0115', 7, 'https://cdn.hstatic.net/products/1000040071/non_di_bien_chong_nang_sobie__13__766eb4cde0f440449f8b10ee8c5ff6fd.jpg'),
  ('SP-0115', 8, 'https://cdn.hstatic.net/products/1000040071/n_n_ch_ng_n_ng_l__t_s_ng_sobie_surf_hat_blue_55b_aadbb864bcf94a429bf6e67ff5890672.jpg'),
  ('SP-0115', 9, 'https://cdn.hstatic.net/products/1000040071/n_n_ch_ng_n_ng_l__t_s_ng_sobie_surf_hat_blue_55c_ea2e3b36a0fc45eeaf6ee702442fcd17.jpg'),
  ('SP-0115', 10, 'https://cdn.hstatic.net/products/1000040071/n_n_ch_ng_n_ng_l__t_s_ng_sobie_surf_hat_blue_55d_a36c3dd4e9134bf996727951d555aa95.jpg'),
  ('SP-0115', 11, 'https://cdn.hstatic.net/products/1000040071/n_n_ch_ng_n_ng_l__t_s_ng_sobie_surf_hat_blue_55e_bac2b113093a48128d820a01fb8429bf.jpg'),
  ('SP-0115', 12, 'https://cdn.hstatic.net/products/1000040071/n_n_ch_ng_n_ng_l__t_s_ng_sobie_surf_hat_blue_55f_6f727a49ef964bdbad4c58ab0bdc052a.jpg'),
  ('SP-0116', 1, 'https://cdn.hstatic.net/products/1000040071/khan_tam_poncho_sobie__22__e90036c760b04a329c0c6bef5ce20ea9.jpg'),
  ('SP-0116', 2, 'https://cdn.hstatic.net/products/1000040071/khan_tam_poncho_sobie__21__46ce16a1536340f090caedf19053f44c.jpg'),
  ('SP-0116', 3, 'https://cdn.hstatic.net/products/1000040071/khan_tam_poncho_sobie__23__e01b2e9b88b44102b384eb1c7377a2e9.jpg'),
  ('SP-0116', 4, 'https://cdn.hstatic.net/products/1000040071/khan_tam_poncho_sobie__24__ba39b0cc1f154a5792f1d1ccd5729ddd.jpg'),
  ('SP-0117', 1, 'https://cdn.hstatic.net/products/1000040071/khan_tam_poncho_sobie__9__08a0af0627864e10bbaf6fb578916904.jpg'),
  ('SP-0117', 2, 'https://cdn.hstatic.net/products/1000040071/khan_tam_poncho_sobie__10__f65f3f3636864f839ea309b4aefa5c14.jpg'),
  ('SP-0117', 3, 'https://cdn.hstatic.net/products/1000040071/khan_tam_poncho_sobie__11__61f0282380f7458b93a05395b461dfac.jpg'),
  ('SP-0117', 4, 'https://cdn.hstatic.net/products/1000040071/khan_tam_poncho_sobie__12__29c8994a676244d18c7ebb9854410a4e.jpg'),
  ('SP-0117', 5, 'https://cdn.hstatic.net/products/1000040071/poncho_tr__em_sobie__60x60_lemon_4_b82c1f09162543d29ca830ad8ac729c8.jpg'),
  ('SP-0117', 6, 'https://cdn.hstatic.net/products/1000040071/poncho_tr__em_sobie__60x60_lemon_1_46ef6d009dbf4e6796298f22b6693daa.jpg'),
  ('SP-0117', 7, 'https://cdn.hstatic.net/products/1000040071/poncho_tr__em_sobie__60x60_lemon_7_136d2929b71146fdb940297bdd43915b.jpg'),
  ('SP-0117', 8, 'https://cdn.hstatic.net/products/1000040071/poncho_tr__em_sobie__60x60_lemon_12_e38a2042946d4f2fb26668fab902bc44.jpg'),
  ('SP-0117', 9, 'https://cdn.hstatic.net/products/1000040071/poncho_tr__em_sobie__60x60_lemon_5_e2c311f643ae4bccbadef9ce9a29eeab.jpg'),
  ('SP-0117', 10, 'https://cdn.hstatic.net/products/1000040071/poncho_tr__em_sobie__60x60_lemon_3_ea2ac1630bd84cdf9fbd122455f3567e.jpg'),
  ('SP-0117', 11, 'https://cdn.hstatic.net/products/1000040071/poncho_tr__em_sobie__60x60_lemon_11_e9a7c0f2024a4d5ba5fdbc25620d2b9d.jpg'),
  ('SP-0117', 12, 'https://cdn.hstatic.net/products/1000040071/poncho_tr__em_sobie__60x60_lemon_10_2aefbc636b504ebcb0d8f13cedc92e3e.jpg'),
  ('SP-0118', 1, 'https://cdn.hstatic.net/products/1000040071/khan_tam_poncho_sobie__14__afbf2d6b19ec487987547cb7144881f1.jpg'),
  ('SP-0118', 2, 'https://cdn.hstatic.net/products/1000040071/khan_tam_poncho_sobie__13__bf7bed400a47456baeea3576dbef7e52.jpg'),
  ('SP-0118', 3, 'https://cdn.hstatic.net/products/1000040071/khan_tam_poncho_sobie__15__7e26bfe278fd4e8a82f70544d23c342e.jpg'),
  ('SP-0118', 4, 'https://cdn.hstatic.net/products/1000040071/khan_tam_poncho_sobie__16__71779fac8e084f0f87f56516e6825e39.jpg'),
  ('SP-0118', 5, 'https://cdn.hstatic.net/products/1000040071/poncho_tr__em_sobie_60x60_flamingo_52_1881b64350b44ee08b94cd3e95cb28aa.jpg'),
  ('SP-0118', 6, 'https://cdn.hstatic.net/products/1000040071/poncho_tr__em_sobie_60x60_flamingo_50_7fed55bfb4fa4f6b84ddcdd4112d4e2b.jpg'),
  ('SP-0118', 7, 'https://cdn.hstatic.net/products/1000040071/poncho_tr__em_sobie_60x60_flamingo_51_7239e92dc8e745fb8afcc4bea4e3f784.jpg'),
  ('SP-0118', 8, 'https://cdn.hstatic.net/products/1000040071/poncho_tr__em_sobie_60x60_flamingo_54_e97834eb5cd547b88c53644f989a0803.jpg'),
  ('SP-0118', 9, 'https://cdn.hstatic.net/products/1000040071/poncho_tr__em_sobie_60x60_flamingo_56_255024e03b5a4492b78129c999f9bfc5.jpg'),
  ('SP-0118', 10, 'https://cdn.hstatic.net/products/1000040071/poncho_tr__em_sobie_60x60_flamingo_57_3af8e963f59b4490afe5e3ea034bb3be.jpg'),
  ('SP-0119', 1, 'https://cdn.hstatic.net/products/1000040071/khan_tam_poncho_sobie__17__db4c8b63362e4310b7898d13e6da3185.jpg'),
  ('SP-0119', 2, 'https://cdn.hstatic.net/products/1000040071/khan_tam_poncho_sobie__18__ff8afb9106bc481eaababdda65aa0866.jpg'),
  ('SP-0119', 3, 'https://cdn.hstatic.net/products/1000040071/khan_tam_poncho_sobie__19__73f389ae244343438caaa2d58aec6935.jpg'),
  ('SP-0119', 4, 'https://cdn.hstatic.net/products/1000040071/khan_tam_poncho_sobie__20__695141abc5b14acd97b124b66613595c.jpg'),
  ('SP-0120', 1, 'https://cdn.hstatic.net/products/1000040071/khan_tam_poncho_sobie__6__9f9510d23e4847d9b20d38f8a24a1380.jpg'),
  ('SP-0120', 2, 'https://cdn.hstatic.net/products/1000040071/khan_tam_poncho_sobie__5__ecc8f90f08d84b8b86065d0b690c2887.jpg'),
  ('SP-0120', 3, 'https://cdn.hstatic.net/products/1000040071/khan_tam_poncho_sobie__7__03af6ccedd4e48eea61670a75d3e9529.jpg'),
  ('SP-0120', 4, 'https://cdn.hstatic.net/products/1000040071/khan_tam_poncho_sobie__8__0fb3685a85194da98909b80f990864f8.jpg'),
  ('SP-0120', 5, 'https://cdn.hstatic.net/products/1000040071/poncho_ng__i_l_n_sobie_85x190_yellow_img_9806_71df7e41a5144398a7e38081103487b0.jpg'),
  ('SP-0120', 6, 'https://cdn.hstatic.net/products/1000040071/poncho_ng__i_l_n_sobie_85x190_yellow_img_9805_45598f0791824cf3b2c83363080cd27f.jpg'),
  ('SP-0120', 7, 'https://cdn.hstatic.net/products/1000040071/poncho_ng__i_l_n_sobie_85x190_yellow_img_9775_e6c3e9e739b746e19f75d6b4a7de5c74.jpg'),
  ('SP-0121', 1, 'https://cdn.hstatic.net/products/1000040071/khan_tam_poncho_sobie__1__4fed605d538f40dd83480c4eacf9db04.jpg'),
  ('SP-0121', 2, 'https://cdn.hstatic.net/products/1000040071/khan_tam_poncho_sobie__2__1e7bdad964754d4282e86a90d0aefe1f.jpg'),
  ('SP-0121', 3, 'https://cdn.hstatic.net/products/1000040071/khan_tam_poncho_sobie__3__43f94e1e866c442b9487519003b025b7.jpg'),
  ('SP-0121', 4, 'https://cdn.hstatic.net/products/1000040071/khan_tam_poncho_sobie__4__f830283a840e4ca1af075909bb1f788f.jpg'),
  ('SP-0122', 1, 'https://cdn.hstatic.net/products/1000040071/sobie0009_f29df014ac214134b63fb84a636ac051.jpg'),
  ('SP-0122', 2, 'https://cdn.hstatic.net/products/1000040071/sobie0012_6ded2e434f624cc5b9a55649f264895c.jpg'),
  ('SP-0122', 3, 'https://cdn.hstatic.net/products/1000040071/sobie0010_f38281b7d84b49f0a37e03e090ccb21b.jpg'),
  ('SP-0122', 4, 'https://cdn.hstatic.net/products/1000040071/sobie0008_a508592b697b4c849b84fb6174ac7885.jpg'),
  ('SP-0123', 1, 'https://cdn.hstatic.net/products/1000040071/sobie0006_fb05cc584c794ab6a2cf8738765c83b9.jpg'),
  ('SP-0123', 2, 'https://cdn.hstatic.net/products/1000040071/sobie0011_684d7e19970940938a49f0735cda1f52.jpg'),
  ('SP-0123', 3, 'https://cdn.hstatic.net/products/1000040071/sobie0007_eab69ed6d7b5410cacafe90de08335bb.jpg'),
  ('SP-0123', 4, 'https://cdn.hstatic.net/products/1000040071/sobie0005_4c334cbae0704fd682d91b29d6d496d2.jpg'),
  ('SP-0124', 1, 'https://cdn.hstatic.net/products/1000040071/sobie0002_2c6b3775686647cc81d44d85b188d933.jpg'),
  ('SP-0124', 2, 'https://cdn.hstatic.net/products/1000040071/sobie0003_3ee5283e2a284134846bff4266a0e869.jpg'),
  ('SP-0124', 3, 'https://cdn.hstatic.net/products/1000040071/sobie0004_509d52b28d81463d8419b19bb1cfffb8.jpg'),
  ('SP-0124', 4, 'https://cdn.hstatic.net/products/1000040071/sobie0001_07c2101771e74d29a11d2858edb43096.jpg'),
  ('SP-0125', 1, 'https://cdn.hstatic.net/products/1000040071/mk1__3__f9d406b168a842df8e4548ec7c6290ad.jpg'),
  ('SP-0125', 2, 'https://cdn.hstatic.net/products/1000040071/mk1__1__bd7ac8e933f0400ba14b3321a3138546.jpg'),
  ('SP-0125', 3, 'https://cdn.hstatic.net/products/1000040071/mk1__2__0ab7183d75d04514b3e87ba3aa6a14de.jpg'),
  ('SP-0125', 4, 'https://cdn.hstatic.net/products/1000040071/mk1__4__c5f61d9c690d41d4a051382345de7658.jpg'),
  ('SP-0125', 5, 'https://cdn.hstatic.net/products/1000040071/k_nh_b_i_sobie_signature_sight_solar__2__0b4fea5d75054dcb93e2107ff8c80de9.jpg'),
  ('SP-0125', 6, 'https://cdn.hstatic.net/products/1000040071/k_nh_b_i_sobie_signature_sight_solar__1__45e7fde7b4df4e9e85897d967f512ce8.jpg'),
  ('SP-0126', 1, 'https://cdn.hstatic.net/products/1000040071/mk4__2__f35771bc381041ee851e4c51784d5b2a.jpg'),
  ('SP-0126', 2, 'https://cdn.hstatic.net/products/1000040071/mk4__4__cdd2f89dbd034a63abc322ef3c7c30ff.jpg'),
  ('SP-0126', 3, 'https://cdn.hstatic.net/products/1000040071/mk4__1__f4b85ffa986d454fa51f1edcf17e6a47.jpg'),
  ('SP-0126', 4, 'https://cdn.hstatic.net/products/1000040071/mk4__3__dbace588e0b74d009b859278cded5210.jpg'),
  ('SP-0126', 5, 'https://cdn.hstatic.net/products/1000040071/k_nh_b_i_sobie_signature_sight_vision__1__7416f75e506f405c957cd0fef11f3398.jpg'),
  ('SP-0126', 6, 'https://cdn.hstatic.net/products/1000040071/k_nh_b_i_sobie_signature_sight_vision__4__f3f3092763c04550b9e5839d2028c0a4.jpg'),
  ('SP-0127', 1, 'https://cdn.hstatic.net/products/1000040071/mk5__3__d1e7434589a346009afb14b66aac76ff.jpg'),
  ('SP-0127', 2, 'https://cdn.hstatic.net/products/1000040071/mk5__1__178a649967d5450e8647a0061ac41b66.jpg'),
  ('SP-0127', 3, 'https://cdn.hstatic.net/products/1000040071/mk5__2__cdc7f7adc8874884885cfcac4083f6ca.jpg'),
  ('SP-0127', 4, 'https://cdn.hstatic.net/products/1000040071/mk5__4__fadd70ca262a4106b2bc3a316c051f18.jpg'),
  ('SP-0127', 5, 'https://cdn.hstatic.net/products/1000040071/k_nh_b_i_sobie_signature_tr_ng_g__ng_sight_lumina_01431919adac4502b96a26660f736c7d.jpg'),
  ('SP-0127', 6, 'https://cdn.hstatic.net/products/1000040071/k_nh_b_i_sobie_signature_tr_ng_g__ng_sight_lumina_fc13bacdf39948199da40190a7c02c03.png'),
  ('SP-0128', 1, 'https://cdn.hstatic.net/products/1000040071/mk6__3__d158faee347345008d049db8687efd85.jpg'),
  ('SP-0128', 2, 'https://cdn.hstatic.net/products/1000040071/mk6__1__6d5242660b9b41db89abcac5965b08de.jpg'),
  ('SP-0128', 3, 'https://cdn.hstatic.net/products/1000040071/mk6__2__fefaee405a96494cbd9d12feff631012.jpg'),
  ('SP-0128', 4, 'https://cdn.hstatic.net/products/1000040071/mk6__4__b75a602891b545f1ba787cb9be4bc6af.jpg'),
  ('SP-0128', 5, 'https://cdn.hstatic.net/products/1000040071/k_nh_b_i_sobie_signature_sight_navy__2__23eb9e59b3d84412a445d3101445c085.jpg'),
  ('SP-0128', 6, 'https://cdn.hstatic.net/products/1000040071/k_nh_b_i_sobie_signature_sight_navy__1__9985862e79244af7a4d44ad42c6f312f.jpg'),
  ('SP-0128', 7, 'https://cdn.hstatic.net/products/1000040071/k_nh_b_i_sobie_signature_sight_navy__3__1dc95e0609e74b8592c3190c900d541a.jpg'),
  ('SP-0129', 1, 'https://cdn.hstatic.net/products/1000040071/mk3__3__d7452c97fedc49008ab027d301d64a0c.jpg'),
  ('SP-0129', 2, 'https://cdn.hstatic.net/products/1000040071/mk3__1__6860b71642f242ef8f3f2c22010cf4f6.jpg'),
  ('SP-0129', 3, 'https://cdn.hstatic.net/products/1000040071/mk3__2__819115ab39fd4fdcadaa39a2f9caf88f.jpg'),
  ('SP-0129', 4, 'https://cdn.hstatic.net/products/1000040071/mk3__4__019c7bc8e15e4c8fa794b0f304f5f261.jpg'),
  ('SP-0129', 5, 'https://cdn.hstatic.net/products/1000040071/k_nh_b_i_sobie_signature_tr_ng_g__ng_sight_arctic__1__d11d2d167bbc4846a1cef195259f9c5e.jpg'),
  ('SP-0129', 6, 'https://cdn.hstatic.net/products/1000040071/k_nh_b_i_sobie_signature_tr_ng_g__ng_sight_arctic__2__96938fa40351424fb9b7bc810171c682.jpg'),
  ('SP-0129', 7, 'https://cdn.hstatic.net/products/1000040071/k_nh_b_i_sobie_signature_tr_ng_g__ng_sight_arctic__3__27112c3effc54f47a212ad2eb2207f07.jpg'),
  ('SP-0130', 1, 'https://cdn.hstatic.net/products/1000040071/mk2__3__61007a1de4ab4570a32562368fa00b33.jpg'),
  ('SP-0130', 2, 'https://cdn.hstatic.net/products/1000040071/mk2__1__e6d32a45c9c9405699567888628a5d51.jpg'),
  ('SP-0130', 3, 'https://cdn.hstatic.net/products/1000040071/mk2__2__0ee9095f597e4ccb9b35930b12f821dd.jpg'),
  ('SP-0130', 4, 'https://cdn.hstatic.net/products/1000040071/mk2__4__e092b82a622d4a7bba8b5d6a6a871a18.jpg'),
  ('SP-0131', 1, 'https://cdn.hstatic.net/products/1000040071/cv3__3__eddaddc28b3248c48b62939f8fa91e82.jpg'),
  ('SP-0131', 2, 'https://cdn.hstatic.net/products/1000040071/cv3__1__b7ea2d7e711a4476aeeb36a0985efa9e.jpg'),
  ('SP-0131', 3, 'https://cdn.hstatic.net/products/1000040071/cv3__2___1__45e14b3b94e54d9ab2fde5c2dc75d0b2.jpg'),
  ('SP-0131', 4, 'https://cdn.hstatic.net/products/1000040071/cv3__4__0839b23e6eda4973bd0244f3db104fce.jpg'),
  ('SP-0131', 5, 'https://cdn.hstatic.net/products/1000040071/ch_n_v_t_t_p_b_i_sobie_silicone_blue_corefins__1__22c9b81ea06d4d88bf4e93bcbe4b7642.jpg'),
  ('SP-0131', 6, 'https://cdn.hstatic.net/products/1000040071/ch_n_v_t_t_p_b_i_sobie_silicone_blue_corefins__2__8d32d756aec94abaa8271c4d4637d4c6.jpg'),
  ('SP-0131', 7, 'https://cdn.hstatic.net/products/1000040071/ch_n_v_t_t_p_b_i_sobie_silicone_blue_corefins__3__8f50afc72d6f49b791352caedca8c70f.jpg'),
  ('SP-0131', 8, 'https://cdn.hstatic.net/products/1000040071/ch_n_v_t_t_p_b_i_sobie_silicone_blue_corefins__4__747c236529af4d0791862365770e4a60.jpg'),
  ('SP-0131', 9, 'https://cdn.hstatic.net/products/1000040071/ch_n_v_t_t_p_b_i_sobie_silicone_blue_corefins__5__76c70518303f4f42a5594ea4b3dd29af.jpg'),
  ('SP-0132', 1, 'https://cdn.hstatic.net/products/1000040071/cv1__3__21cd21e8e27b4c608cb60d6dab488812.jpg'),
  ('SP-0132', 2, 'https://cdn.hstatic.net/products/1000040071/cv1__5__198d501967a94dfb95380be139764162.jpg'),
  ('SP-0132', 3, 'https://cdn.hstatic.net/products/1000040071/cv1__2__033d7399ed894624a8e1c183315868ab.jpg'),
  ('SP-0132', 4, 'https://cdn.hstatic.net/products/1000040071/cv1__4__6a9fe98ad0b840e7853f0d80377a5666.jpg'),
  ('SP-0132', 5, 'https://cdn.hstatic.net/products/1000040071/ch_n_v_t_t_p_b_i_sobie_silicone_yellow_corefins__3__dd715469fd3a4d3486154c39ee013665.jpg'),
  ('SP-0132', 6, 'https://cdn.hstatic.net/products/1000040071/ch_n_v_t_t_p_b_i_sobie_silicone_yellow_corefins__4__eab947397c384bd98af880e46d417743.jpg'),
  ('SP-0132', 7, 'https://cdn.hstatic.net/products/1000040071/ch_n_v_t_t_p_b_i_sobie_silicone_yellow_corefins__5__76dfee4f639343b99f7c20bfa41a5112.jpg'),
  ('SP-0132', 8, 'https://cdn.hstatic.net/products/1000040071/ch_n_v_t_t_p_b_i_sobie_silicone_yellow_corefins__6__322a86ccaec84faf866246ac70e9d20a.jpg'),
  ('SP-0132', 9, 'https://cdn.hstatic.net/products/1000040071/ch_n_v_t_t_p_b_i_sobie_silicone_yellow_corefins__1__f61a982b4b1349b88d1de74f22310ddd.jpg'),
  ('SP-0132', 10, 'https://cdn.hstatic.net/products/1000040071/ch_n_v_t_t_p_b_i_sobie_silicone_yellow_corefins__2__4333622a8613401e885683a5bdbc874c.jpg'),
  ('SP-0133', 1, 'https://cdn.hstatic.net/products/1000040071/cv2__2__a18ac46fe7ad47f999b42dd48a1ac979.jpg'),
  ('SP-0133', 2, 'https://cdn.hstatic.net/products/1000040071/cv2__4__78fa7e1c733e49369aa8749c6e668c90.jpg'),
  ('SP-0133', 3, 'https://cdn.hstatic.net/products/1000040071/cv2__1__b2ab8cc252fa4a5f9c9dd403dd48b752.jpg'),
  ('SP-0133', 4, 'https://cdn.hstatic.net/products/1000040071/cv2__3__91e0da17d0a64dc882c0509d12ab4f35.jpg'),
  ('SP-0133', 5, 'https://cdn.hstatic.net/products/1000040071/ch_n_v_t_t_p_b_i_sobie_silicone_pink_corefins__2__34f9b286db8a4bf5a882322c2a2b24b9.jpg'),
  ('SP-0133', 6, 'https://cdn.hstatic.net/products/1000040071/ch_n_v_t_t_p_b_i_sobie_silicone_pink_corefins__3__accfbe0af8d94290b1893485b087989f.jpg'),
  ('SP-0133', 7, 'https://cdn.hstatic.net/products/1000040071/ch_n_v_t_t_p_b_i_sobie_silicone_pink_corefins__4__10ce3e66c9ef4013bb6348755e1ce632.jpg'),
  ('SP-0133', 8, 'https://cdn.hstatic.net/products/1000040071/ch_n_v_t_t_p_b_i_sobie_silicone_pink_corefins__1__8d36e77c6f684fa2b22d0af777266547.jpg'),
  ('SP-0134', 1, 'https://cdn.hstatic.net/products/1000040071/55c__4__278c3601ca82444f82fe25b9830a1683.jpg'),
  ('SP-0134', 2, 'https://cdn.hstatic.net/products/1000040071/55c__1__76ae7fb5fe5f4899a14d22ab57352fdc.jpg'),
  ('SP-0134', 3, 'https://cdn.hstatic.net/products/1000040071/55c__3__718e2ab357b74d969862a6cfefa3feb8.jpg'),
  ('SP-0134', 4, 'https://cdn.hstatic.net/products/1000040071/55c__2__fcf334378cb94024afe1f0d61dd11355.jpg'),
  ('SP-0134', 5, 'https://cdn.hstatic.net/products/1000040071/kh_n_b_i_microfiber_caro_blue_70x140__1__136a09428c8642ada467fd0bdc51a432.jpg'),
  ('SP-0134', 6, 'https://cdn.hstatic.net/products/1000040071/kh_n_b_i_microfiber_caro_blue_70x140__2__91896cb184bf4ecd8eae0ab4635a9db8.jpg'),
  ('SP-0134', 7, 'https://cdn.hstatic.net/products/1000040071/kh_n_b_i_microfiber_caro_blue_70x140__3__d635c183cbd64b7799ddf54069870560.jpg'),
  ('SP-0135', 1, 'https://cdn.hstatic.net/products/1000040071/55h__4__8ca23e706d7c4d26817db103da846786.jpg'),
  ('SP-0135', 2, 'https://cdn.hstatic.net/products/1000040071/55h__1__edf2db9213e64e288896b532872b7725.jpg'),
  ('SP-0135', 3, 'https://cdn.hstatic.net/products/1000040071/55h__3__bab40c0b7ccc49a48bfd381fe0306396.jpg'),
  ('SP-0135', 4, 'https://cdn.hstatic.net/products/1000040071/55h__2__b19bc28c38534d0194ddb8096a5b9c4d.jpg'),
  ('SP-0135', 5, 'https://cdn.hstatic.net/products/1000040071/kh_n_b_i_microfiber_floral_70x140__2__f80b3fecf16347afa18aaeaa9b433275.jpg'),
  ('SP-0135', 6, 'https://cdn.hstatic.net/products/1000040071/kh_n_b_i_microfiber_floral_70x140__3__d87e43b761214d2cbe8763033760e4ea.jpg'),
  ('SP-0135', 7, 'https://cdn.hstatic.net/products/1000040071/kh_n_b_i_microfiber_floral_70x140__1__9e5c5f3ea02845d1abb15556142516fb.jpg'),
  ('SP-0136', 1, 'https://cdn.hstatic.net/products/1000040071/55e__5__e3c7fa90ba5a46f88cd20ee620ace229.jpg'),
  ('SP-0136', 2, 'https://cdn.hstatic.net/products/1000040071/55e__4__894f7e9a073a4b1caddc44ff73379b74.jpg'),
  ('SP-0136', 3, 'https://cdn.hstatic.net/products/1000040071/55e__1__34d66040e762475d9c03441c74792529.jpg'),
  ('SP-0136', 4, 'https://cdn.hstatic.net/products/1000040071/55e__2__5de3a54b80b945daabd30dc41ba24b5b.jpg'),
  ('SP-0136', 5, 'https://cdn.hstatic.net/products/1000040071/kh_n_b_i_microfiber_red_dot_70x140__1__fe64d2ec1df24d209b963a58c1ce155a.jpg'),
  ('SP-0136', 6, 'https://cdn.hstatic.net/products/1000040071/kh_n_b_i_microfiber_red_dot_70x140__2__6469dd72abe64afc85a9d6e530a338e5.jpg'),
  ('SP-0136', 7, 'https://cdn.hstatic.net/products/1000040071/kh_n_b_i_microfiber_red_dot_70x140__3__b104b6e951de4191be88f4262297d9c1.jpg'),
  ('SP-0137', 1, 'https://cdn.hstatic.net/products/1000040071/55f__6__4ea1b8284ed8494b996b6b6dd20bb219.jpg'),
  ('SP-0137', 2, 'https://cdn.hstatic.net/products/1000040071/55f__1__537eb1cfd9484d0b8b8a6342cfd28b77.jpg'),
  ('SP-0137', 3, 'https://cdn.hstatic.net/products/1000040071/55f__5__bd540537dd4648759977986768f0cb22.jpg'),
  ('SP-0137', 4, 'https://cdn.hstatic.net/products/1000040071/55f__2__9aa01e19e28841e899bd93800b422a89.jpg'),
  ('SP-0137', 5, 'https://cdn.hstatic.net/products/1000040071/kh_n_b_i_microfiber_sand_70x140__3__5db09e62aab64303ab849ce1884d2457.jpg'),
  ('SP-0137', 6, 'https://cdn.hstatic.net/products/1000040071/kh_n_b_i_microfiber_sand_70x140__2__37b6b664b50d4456ba6adbcc50013c4a.jpg'),
  ('SP-0137', 7, 'https://cdn.hstatic.net/products/1000040071/kh_n_b_i_microfiber_sand_70x140__1__2ab8ca8858d740a097d4f8b97852c398.jpg'),
  ('SP-0138', 1, 'https://cdn.hstatic.net/products/1000040071/55a__5__c3a6e23b9dce4bd291623cd8a2a19ec1.jpg'),
  ('SP-0138', 2, 'https://cdn.hstatic.net/products/1000040071/55a__4__ab0e21877e9849fd99a450b54ff339e1.jpg'),
  ('SP-0138', 3, 'https://cdn.hstatic.net/products/1000040071/55a__1__4abc7a51009d4868862409f6240509d8.jpg'),
  ('SP-0138', 4, 'https://cdn.hstatic.net/products/1000040071/55a__2__0b2065fbc25340a2ba0b9b3fedbe582c.jpg'),
  ('SP-0138', 5, 'https://cdn.hstatic.net/products/1000040071/kh_n_b_i_microfiber_yellow_stripe_70x140__1__56daec3db29b4c8abe2e66e9f8d981a5.jpg'),
  ('SP-0138', 6, 'https://cdn.hstatic.net/products/1000040071/kh_n_b_i_microfiber_yellow_stripe_70x140__1__463864b09f3c44b2b0f03ec68cf0765d.png'),
  ('SP-0138', 7, 'https://cdn.hstatic.net/products/1000040071/kh_n_b_i_microfiber_yellow_stripe_70x140__2__5e5c777b80e54598bc23bf6638a60296.png'),
  ('SP-0139', 1, 'https://cdn.hstatic.net/products/1000040071/55j__5__a8f95abbd58443ec8e9251abe5205b0d.jpg'),
  ('SP-0139', 2, 'https://cdn.hstatic.net/products/1000040071/55j__1__1703e2da1ef44bb8a58ee36a41301b6c.jpg'),
  ('SP-0139', 3, 'https://cdn.hstatic.net/products/1000040071/55j__4__ce7ffb0319414e1aa1b4910f91513cbb.jpg'),
  ('SP-0139', 4, 'https://cdn.hstatic.net/products/1000040071/55j__3__fca24be3ea034a8289fa48544425eae6.jpg'),
  ('SP-0139', 5, 'https://cdn.hstatic.net/products/1000040071/55j__2__541a7980bf844cdb87777a91ffe76f07.jpg'),
  ('SP-0139', 6, 'https://cdn.hstatic.net/products/1000040071/kh_n_b_i_microfiber_polka_dot_70x140__1__ddbebd54a3cf4f079b4f3ef7e0849709.jpg'),
  ('SP-0139', 7, 'https://cdn.hstatic.net/products/1000040071/kh_n_b_i_microfiber_polka_dot_70x140__2__13718928779340ddb6d70746bda7e93b.jpg'),
  ('SP-0139', 8, 'https://cdn.hstatic.net/products/1000040071/kh_n_b_i_microfiber_polka_dot_70x140__3__eaea1cb949ea47efb72f8399c709a461.jpg'),
  ('SP-0140', 1, 'https://cdn.hstatic.net/products/1000040071/55d__4__2cf8a7656f3a468da5360e3c44d6f45c.jpg'),
  ('SP-0140', 2, 'https://cdn.hstatic.net/products/1000040071/55d__1__631e47e072f44f09af6ecdfed049e8cb.jpg'),
  ('SP-0140', 3, 'https://cdn.hstatic.net/products/1000040071/55d__3__e81a94f790294ec4b223ec85fa711ccc.jpg'),
  ('SP-0140', 4, 'https://cdn.hstatic.net/products/1000040071/55d__2__50d7219a480f4359a88881f7f9760fde.jpg'),
  ('SP-0140', 5, 'https://cdn.hstatic.net/products/1000040071/kh_n_b_i_microfiber_pink_wave_70x140__1__8ad554a52e7a4ad589bc88d3cf880482.jpg'),
  ('SP-0140', 6, 'https://cdn.hstatic.net/products/1000040071/kh_n_b_i_microfiber_pink_wave_70x140__2__294254bbae684ebea7059eeab79bffdc.jpg'),
  ('SP-0140', 7, 'https://cdn.hstatic.net/products/1000040071/kh_n_b_i_microfiber_pink_wave_70x140__3__fc9a5a3bb73d45229cf351ebc6d4b36d.jpg'),
  ('SP-0141', 1, 'https://cdn.hstatic.net/products/1000040071/55b__4__14fc189219534df0afb31df17afe8129.jpg'),
  ('SP-0141', 2, 'https://cdn.hstatic.net/products/1000040071/55b__3__4c8cfb6e64234007963aeec18286fb75.jpg'),
  ('SP-0141', 3, 'https://cdn.hstatic.net/products/1000040071/55b__1__f6f03ac31e2b4ccbad6562bed848b673.jpg'),
  ('SP-0141', 4, 'https://cdn.hstatic.net/products/1000040071/55b__2__06bf40d1ea6246d8a33629efdd971ee8.jpg'),
  ('SP-0141', 5, 'https://cdn.hstatic.net/products/1000040071/kh_n_b_i_microfiber_caro_70x140__1__118502fde87e4b628c7ba79a331cd9f1.jpg'),
  ('SP-0141', 6, 'https://cdn.hstatic.net/products/1000040071/kh_n_b_i_microfiber_caro_70x140__2__8e6a83a5dfdc400a99b4e60e2763a314.jpg'),
  ('SP-0141', 7, 'https://cdn.hstatic.net/products/1000040071/kh_n_b_i_microfiber_caro_70x140__3__836e30daaa3c4298941dced532f25167.jpg'),
  ('SP-0142', 1, 'https://cdn.hstatic.net/products/1000040071/non1__8__6f1c812934674326b5d1804dc3b3dbe8.jpg'),
  ('SP-0142', 2, 'https://cdn.hstatic.net/products/1000040071/non1__7__8de6fb7b5b9c4eb99b3d1aab29e0adaf.jpg'),
  ('SP-0142', 3, 'https://cdn.hstatic.net/products/1000040071/non1__6__3f520b05acb54e42b2550422e7d663fb.jpg'),
  ('SP-0142', 4, 'https://cdn.hstatic.net/products/1000040071/non1__5__e63b9e5c7aa248179664523d6f0b786a.jpg'),
  ('SP-0143', 1, 'https://cdn.hstatic.net/products/1000040071/non1__23__f12542a3dbf0466e89cb1e1a57a8b895.jpg'),
  ('SP-0143', 2, 'https://cdn.hstatic.net/products/1000040071/non1__24__8d9b1be6f7724534a3e5e564903229e3.jpg'),
  ('SP-0143', 3, 'https://cdn.hstatic.net/products/1000040071/non1__22__6e2c82bf2cd94a438f3210f5155d9b4a.jpg'),
  ('SP-0143', 4, 'https://cdn.hstatic.net/products/1000040071/non1__21__0b882311ca7c46c2882eed6ed2f70216.jpg'),
  ('SP-0144', 1, 'https://cdn.hstatic.net/products/1000040071/non1__12__06b334bccd7646ffa897c53bc65b838e.jpg'),
  ('SP-0144', 2, 'https://cdn.hstatic.net/products/1000040071/non1__11__1ed4c48b17da428e99d0258ca8798090.jpg'),
  ('SP-0144', 3, 'https://cdn.hstatic.net/products/1000040071/non1__10__77f938368ead4d45bd3046448a49a08c.jpg'),
  ('SP-0144', 4, 'https://cdn.hstatic.net/products/1000040071/non1__9__a3a582c7021d41bab095c363b2f211d7.jpg'),
  ('SP-0145', 1, 'https://cdn.hstatic.net/products/1000040071/non1__15__ad35f9852de44ee386958678c8d13ee0.jpg'),
  ('SP-0145', 2, 'https://cdn.hstatic.net/products/1000040071/non1__16__a3393bc9777d444db75d3694c7888c45.jpg'),
  ('SP-0145', 3, 'https://cdn.hstatic.net/products/1000040071/non1__14__ba6458db2c084da39fa831b5cf1b7024.jpg'),
  ('SP-0145', 4, 'https://cdn.hstatic.net/products/1000040071/non1__13__0b75e3b77b844247a7c834260113521e.jpg'),
  ('SP-0146', 1, 'https://cdn.hstatic.net/products/1000040071/non1__27__3e51f765779c4cadbf31035d3d3ad1cd.jpg'),
  ('SP-0146', 2, 'https://cdn.hstatic.net/products/1000040071/non1__28__8887a808c5f84b7b8d0492f471f4547f.jpg'),
  ('SP-0146', 3, 'https://cdn.hstatic.net/products/1000040071/non1__26__1bbc68843d9f4a99b083180fd532686d.jpg'),
  ('SP-0146', 4, 'https://cdn.hstatic.net/products/1000040071/non1__25__3086989952914d07a7669f8a585c5464.jpg'),
  ('SP-0147', 1, 'https://cdn.hstatic.net/products/1000040071/non1__19__73d27199ddce47bf91fe4528e732bef7.jpg'),
  ('SP-0147', 2, 'https://cdn.hstatic.net/products/1000040071/non1__20__2c1126e91ec746429fabdba4f7671698.jpg'),
  ('SP-0147', 3, 'https://cdn.hstatic.net/products/1000040071/non1__18__d60054d05645455ea3df613105919849.jpg'),
  ('SP-0147', 4, 'https://cdn.hstatic.net/products/1000040071/non1__17__e9c811b788764ff09271fbee62c4d634.jpg'),
  ('SP-0148', 1, 'https://cdn.hstatic.net/products/1000040071/catalogeu041_a5deb6b1803d422fa9088ccd7184d28d.jpg'),
  ('SP-0148', 2, 'https://cdn.hstatic.net/products/1000040071/catalogeu042_36395a98404f4a41a73bed5c42dc7e5e.jpg'),
  ('SP-0148', 3, 'https://cdn.hstatic.net/products/1000040071/catalogeu043_5a26e9a710b243e2aacc4f46e80c9251.jpg'),
  ('SP-0148', 4, 'https://cdn.hstatic.net/products/1000040071/catalogeu044_c6e32452b3cf4afbad286d09e24e73b0.jpg'),
  ('SP-0148', 5, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_trong_su_t_5l_peach__1__8ed18beb8c404b86b877b435981a8b5c.jpg'),
  ('SP-0148', 6, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_trong_su_t_5l_peach__2__597f3f58a13b4c77af709df61b281fca.jpg'),
  ('SP-0148', 7, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_trong_su_t_5l_peach__3__003d85d7fe9948eeba5fb67b3641ca3e.jpg'),
  ('SP-0148', 8, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_trong_su_t_5l_peach__4__35596691f7494255a427a1a783d460f6.jpg'),
  ('SP-0149', 1, 'https://cdn.hstatic.net/products/1000040071/catalogeu045_8e3a9fe33a274f1ab314e11663448402.jpg'),
  ('SP-0149', 2, 'https://cdn.hstatic.net/products/1000040071/catalogeu046_e37273cce59e4fa696e86909b45b90a1.jpg'),
  ('SP-0149', 3, 'https://cdn.hstatic.net/products/1000040071/catalogeu047_cb69a7f3a9434be2a07c558ddfa037bc.jpg'),
  ('SP-0149', 4, 'https://cdn.hstatic.net/products/1000040071/catalogeu048_ab09020e2b8642af9bb0e2d9d1e42e6f.jpg'),
  ('SP-0149', 5, 'https://product.hstatic.net/1000040071/product/khang_nuoc002_9491a23d53694ad4b76f7234df3cbbf9.jpg'),
  ('SP-0149', 6, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_trong_su_t_5l_olive__1__2ec2e2e556d141698fa555bf0eada153.jpg'),
  ('SP-0149', 7, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_trong_su_t_5l_olive__2__2bd6b8e0f711482caeceef1e71abbb81.jpg'),
  ('SP-0149', 8, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_trong_su_t_5l_olive__3__cfa0198c629e4054ae4cfa7c5eca4292.jpg'),
  ('SP-0149', 9, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_trong_su_t_5l_olive__4__7da7fbc2e75044aa86462e84833422df.jpg'),
  ('SP-0150', 1, 'https://cdn.hstatic.net/products/1000040071/catalogeu036_a8490c82c98042c188e32abd9534ab7c.jpg'),
  ('SP-0150', 2, 'https://cdn.hstatic.net/products/1000040071/catalogeu037_54aa5d6203ea4833a318f95d58ed6166.jpg'),
  ('SP-0150', 3, 'https://cdn.hstatic.net/products/1000040071/catalogeu038_fdba7940c1d346e0b9405ca1e39f8863.jpg'),
  ('SP-0150', 4, 'https://cdn.hstatic.net/products/1000040071/catalogeu040_b0ea421e944c41b898fb346b91039f36.jpg'),
  ('SP-0150', 5, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_trong_su_t_5l_opaline__1__57f1717421a543ec95dd9ecb83f18623.jpg'),
  ('SP-0150', 6, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_trong_su_t_5l_opaline__2__cb4de8ea859f4ad6bb37d919ef9da802.jpg'),
  ('SP-0150', 7, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_trong_su_t_5l_opaline__3__258d42f863ff4e70afea562d0de6f54b.jpg'),
  ('SP-0150', 8, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_trong_su_t_5l_opaline__4__19fe43481c3147adb6481e8f1ab47dd6.jpg'),
  ('SP-0150', 9, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_trong_su_t_5l_opaline__5__36ee67b7548844a8916ce764b36cb5b2.jpg'),
  ('SP-0151', 1, 'https://cdn.hstatic.net/products/1000040071/catalogeu032_fe9583fe769b41d180c923bd2382ad53.jpg'),
  ('SP-0151', 2, 'https://cdn.hstatic.net/products/1000040071/catalogeu033_43aeb7eca8f4450d8004d1cd259c78aa.jpg'),
  ('SP-0151', 3, 'https://cdn.hstatic.net/products/1000040071/catalogeu034_7b7d1ad832cf4b43beb0618f8c57d1d6.jpg'),
  ('SP-0151', 4, 'https://cdn.hstatic.net/products/1000040071/catalogeu035_b0709b62cd274861b2fbea4ec57e832d.jpg'),
  ('SP-0151', 5, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_trong_su_t_5l_lemon__1__161ec2b48a294b198b4f57b898506510.jpg'),
  ('SP-0151', 6, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_trong_su_t_5l_lemon__2__56daaad6f232477788ca64a5644851e2.jpg'),
  ('SP-0151', 7, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_trong_su_t_5l_lemon__3__01d477d790be4f44bdf40c80d1e86114.jpg'),
  ('SP-0152', 1, 'https://cdn.hstatic.net/products/1000040071/catalogeu017_e75f9b27970f49dd88f86747656e3649.jpg'),
  ('SP-0152', 2, 'https://cdn.hstatic.net/products/1000040071/catalogeu018_75c480ee120d4aed85af3e83be988b9b.jpg'),
  ('SP-0152', 3, 'https://cdn.hstatic.net/products/1000040071/catalogeu019_0b237733ca894cd2acaa1ce3d9e3235a.jpg'),
  ('SP-0152', 4, 'https://cdn.hstatic.net/products/1000040071/catalogeu020_dc01a3075a2f4a3b91afedae829e6f89.jpg'),
  ('SP-0152', 5, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_cao_c_p_5l_pink_cosmos__1__eafe1fb190604d9ab1cc8db282f060e6.jpeg'),
  ('SP-0152', 6, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_cao_c_p_5l_pink_cosmos__1__ecc56eb54f0c431c99b156e62b8275e7.png'),
  ('SP-0152', 7, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_cao_c_p_5l_pink_cosmos__2__2122b4e2b12c42dda0905d1c158f3875.png'),
  ('SP-0152', 8, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_cao_c_p_5l_pink_cosmos__3__3387bb3bf09140309a11a083a64d41a2.png'),
  ('SP-0152', 9, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_cao_c_p_5l_pink_cosmos__4__129314fcf35049979624c1d07bca849b.png'),
  ('SP-0153', 1, 'https://cdn.hstatic.net/products/1000040071/catalogeu005_cc5bcf8db2504166a71a3df58f2b0f89.jpg'),
  ('SP-0153', 2, 'https://cdn.hstatic.net/products/1000040071/catalogeu006_acf6ea61ecf9483c973c4a0f0b570c0d.jpg'),
  ('SP-0153', 3, 'https://cdn.hstatic.net/products/1000040071/catalogeu007_c0725c67948e4f4f9ebc85a526f9113f.jpg'),
  ('SP-0153', 4, 'https://cdn.hstatic.net/products/1000040071/catalogeu008_38cb4fda184541a3b6b6e32a060c8f3e.jpg'),
  ('SP-0153', 5, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_cao_c_p_5l_vermilion__1__dbbbab1948104ca889ec26ba274139a6.jpg'),
  ('SP-0153', 6, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_cao_c_p_5l_vermilion__3__645e5a972a4e4c7686c77beb45fed621.jpg'),
  ('SP-0153', 7, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_cao_c_p_5l_vermilion__4__8af31e9d920f401a8a341d10bf4c1872.jpg'),
  ('SP-0153', 8, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_cao_c_p_5l_vermilion__5__e774125b046d4fc3bd98f25bdb876683.jpg'),
  ('SP-0153', 9, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_cao_c_p_5l_vermilion__2__43920366e60f4357b0eb5a1f84af029d.jpg'),
  ('SP-0154', 1, 'https://cdn.hstatic.net/products/1000040071/catalogeu013_55ad7292273040d59929054c822118dc.jpg'),
  ('SP-0154', 2, 'https://cdn.hstatic.net/products/1000040071/catalogeu014_bddb0d8e2171468090a19d2f6c1835df.jpg'),
  ('SP-0154', 3, 'https://cdn.hstatic.net/products/1000040071/catalogeu015_598a15779fcd4cf994585e2b6e63849b.jpg'),
  ('SP-0154', 4, 'https://cdn.hstatic.net/products/1000040071/catalogeu016_112a6d3e702342d6a53e2fa54993f7e7.jpg'),
  ('SP-0154', 5, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_cao_c_p_5l_lime__1__6403efb29ca245c0a453937829d8aaf8.jpg'),
  ('SP-0154', 6, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_cao_c_p_5l_lime__2__1457c7c1b24d493ab631dccd33083aff.jpg'),
  ('SP-0155', 1, 'https://cdn.hstatic.net/products/1000040071/catalogeu009_c5afe318632b41d89916adca313015ca.jpg'),
  ('SP-0155', 2, 'https://cdn.hstatic.net/products/1000040071/catalogeu010_ceec04b3c6734bcea2f3010c0dfffedf.jpg'),
  ('SP-0155', 3, 'https://cdn.hstatic.net/products/1000040071/catalogeu011_522dac8ac3e84cc3b85bd8745ab37d87.jpg'),
  ('SP-0155', 4, 'https://cdn.hstatic.net/products/1000040071/catalogeu012_58f2805fe077472fb9317f95efb6f2e9.jpg'),
  ('SP-0155', 5, 'https://product.hstatic.net/1000040071/product/khang_nuoc003_31ae60ff895b4941a0d281557c531596.jpg'),
  ('SP-0155', 6, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_cao_c_p_5l_blue__1__ebe1506178e149acb760ae0196ec124a.jpg'),
  ('SP-0155', 7, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_cao_c_p_5l_blue__2__b8dd36c344ed490d9f848c854be37a31.jpg'),
  ('SP-0155', 8, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_cao_c_p_5l_blue__3__dbf6208b07f64f2c9dfc874be40b88a5.jpg'),
  ('SP-0156', 1, 'https://cdn.hstatic.net/products/1000040071/catalogeu002_18fdce318fcb49cdaeb1af2c20426ebb.jpg'),
  ('SP-0156', 2, 'https://cdn.hstatic.net/products/1000040071/catalogeu003_08044d2160b64796a6accb749e6409ea.jpg'),
  ('SP-0156', 3, 'https://cdn.hstatic.net/products/1000040071/catalogeu004_d4ad20f0755641c3be0711fb1f41e15b.jpg'),
  ('SP-0156', 4, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_cao_c_p_10l_night__2__819f2c02108147c4a39d075fc4ec7c06.jpg'),
  ('SP-0156', 5, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_cao_c_p_10l_night__3__ac71f35d905c41f8a7ede5224ac012c5.jpg'),
  ('SP-0156', 6, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_cao_c_p_10l_night__1__a23c6fd012c4424b93a4a23db555a976.jpg'),
  ('SP-0157', 1, 'https://cdn.hstatic.net/products/1000040071/catalogeu028_94cf5d97af5e42d2a50bc8b7b45f45b1.jpg'),
  ('SP-0157', 2, 'https://cdn.hstatic.net/products/1000040071/catalogeu029_f813c54129ce474885342e14a56400d0.jpg'),
  ('SP-0157', 3, 'https://cdn.hstatic.net/products/1000040071/catalogeu030_f5f0fda3adc84b82b8944e638b78e152.jpg'),
  ('SP-0157', 4, 'https://cdn.hstatic.net/products/1000040071/catalogeu031_edd176b837c14dc2a1504b98eb393891.jpg'),
  ('SP-0157', 5, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_cao_c_p_10l_beach__1__89bcd95b7af546e28f82f031526d0794.jpg'),
  ('SP-0157', 6, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_cao_c_p_10l_beach__1__2b85be54dfba4259ba6cb0314a52185e.png'),
  ('SP-0157', 7, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_cao_c_p_10l_beach__2__16c0dbb9567440879dcffbebb9882224.png'),
  ('SP-0157', 8, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_cao_c_p_10l_beach__4__183cc18fa2d742739b94f156c5e905d5.png'),
  ('SP-0157', 9, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_cao_c_p_10l_beach__5__43893df871a54dc1a975b4b62c212e87.png'),
  ('SP-0157', 10, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_cao_c_p_10l_beach__6__3b2d5d9e78c942cea27a5ac6234df34e.png'),
  ('SP-0158', 1, 'https://cdn.hstatic.net/products/1000040071/catalogeu021_cbb2b54bc7364e639cfa16d076b52b5a.jpg'),
  ('SP-0158', 2, 'https://cdn.hstatic.net/products/1000040071/catalogeu022_01ab7a7c31f448919e6aca9f6e974526.jpg'),
  ('SP-0158', 3, 'https://cdn.hstatic.net/products/1000040071/catalogeu023_10d1d56295864832a932cfdf640e48da.jpg'),
  ('SP-0158', 4, 'https://cdn.hstatic.net/products/1000040071/catalogeu024_3a563655d6214129acafe8194a3a88d4.jpg'),
  ('SP-0158', 5, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_cao_c_p_10l_sunstruck__1__2ffe182fe5f543218c210d3846be8e0e.jpg'),
  ('SP-0158', 6, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_cao_c_p_10l_sunstruck__2__a84e19f46bfc44429682fa8eb6cc38af.jpg'),
  ('SP-0158', 7, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_cao_c_p_10l_sunstruck__3__9ee70c9231fe4eb4b2771506062516e0.jpg'),
  ('SP-0159', 1, 'https://cdn.hstatic.net/products/1000040071/catalogeu025_4cb576cfb7a54fa998e603be023551d9.jpg'),
  ('SP-0159', 2, 'https://cdn.hstatic.net/products/1000040071/catalogeu026_39b3ca69582a49bc926ff7929b94effd.jpg'),
  ('SP-0159', 3, 'https://cdn.hstatic.net/products/1000040071/catalogeu026a_adab3a15d83e403a8636861f93dbe7e7.jpg'),
  ('SP-0159', 4, 'https://cdn.hstatic.net/products/1000040071/catalogeu027_f074b96da3854d019714f631935361cf.jpg'),
  ('SP-0159', 5, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_cao_c_p_10l_sobie__1__6fd98be384c24c3685ceca1c0847861c.jpg'),
  ('SP-0159', 6, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_cao_c_p_10l_sobie__2__1a54eb8e407e472cb081e5890373eb90.jpg'),
  ('SP-0159', 7, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_cao_c_p_10l_sobie__3__fa19fb7a81684eecbb655e3e9806a7e4.jpg'),
  ('SP-0159', 8, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_cao_c_p_10l_sobie__4__d39f167bc75040879f5fd1921eb6e7d4.jpg'),
  ('SP-0159', 9, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_cao_c_p_10l_sobie__5__723ef456ae724385a7b475cfe28cdf79.jpg'),
  ('SP-0159', 10, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_cao_c_p_10l_sobie__6__9174dad7dec64b2597bb29f331bd9bca.jpg'),
  ('SP-0159', 11, 'https://cdn.hstatic.net/products/1000040071/t_i_kh__ch_ng_n__c_cao_c_p_10l_sobie__7__aa374696e72641fe8ce858f3062521f0.jpg'),
  ('SP-0160', 1, 'https://product.hstatic.net/1000040071/product/swim_cap_gift_left_e66c7883e7e44bf3b704f32c9a11ae1d.jpg'),
  ('SP-0160', 2, 'https://product.hstatic.net/1000040071/product/swim_cap_gift_right_91a701cb0ab441d7907e68b029b05844.jpg'),
  ('SP-0161', 1, 'https://product.hstatic.net/1000040071/product/22__4__d546845ee2d24592b7fd5971bab65e2d.jpg'),
  ('SP-0161', 2, 'https://product.hstatic.net/1000040071/product/22__5__da7afda521764da1adc4432d7e37ea79.jpg'),
  ('SP-0161', 3, 'https://product.hstatic.net/1000040071/product/22__1__0c6309180e054555b0ed3fa493a513a4.jpg'),
  ('SP-0161', 4, 'https://product.hstatic.net/1000040071/product/22__11__2d2d3f29b3ff44dfaf23ff404a10d9d8.jpg'),
  ('SP-0162', 1, 'https://product.hstatic.net/1000040071/product/22__7__02257b4c01b042329aab6169c8f738d8.jpg'),
  ('SP-0162', 2, 'https://product.hstatic.net/1000040071/product/22__6__1974fb315fc04c0f9914bf06ed3ba246.jpg'),
  ('SP-0162', 3, 'https://product.hstatic.net/1000040071/product/22__3__cbda65ea0b3c4605a5fe296c27b21dd3.jpg'),
  ('SP-0162', 4, 'https://product.hstatic.net/1000040071/product/22__10__ae6bd778d7324b9dabfa7e370173ef7f.jpg'),
  ('SP-0163', 1, 'https://product.hstatic.net/1000040071/product/22__8__28effaa725254448b5f2ab3d85ddc280.jpg'),
  ('SP-0163', 2, 'https://product.hstatic.net/1000040071/product/22__9__e53fa1111285446d94d59778c85e843d.jpg'),
  ('SP-0163', 3, 'https://product.hstatic.net/1000040071/product/22__2__53bd871cd0ba4d328d355d6fa0f6795f.jpg'),
  ('SP-0163', 4, 'https://product.hstatic.net/1000040071/product/22__12__69b4dd3f057c492f8bc0a94d3ba32f2c.jpg'),
  ('SP-0164', 1, 'https://cdn.hstatic.net/products/1000040071/img_4867_752f541ed86f4c15ac6559174bc5de44.jpg'),
  ('SP-0164', 2, 'https://cdn.hstatic.net/products/1000040071/img_4868_283ed45722904ec198f488953efb1362.jpg'),
  ('SP-0164', 3, 'https://cdn.hstatic.net/products/1000040071/img_4869_0a2fe5599541434e9efbeeaa88424453.jpg'),
  ('SP-0164', 4, 'https://cdn.hstatic.net/products/1000040071/img_4870_251ab6362db8455c8e892872177d8519.jpg'),
  ('SP-0164', 5, 'https://cdn.hstatic.net/products/1000040071/img_4878_23f14ae4fb26410a938a747d1b1d10c5.jpg'),
  ('SP-0164', 6, 'https://cdn.hstatic.net/products/1000040071/img_4874_9b00aacf32d5485da63e19143f3afbe8.jpg'),
  ('SP-0165', 1, 'https://product.hstatic.net/1000040071/product/ba_lo_chong_nuoc__a4ab80f0722149779c2dd233b10fb781.jpg'),
  ('SP-0165', 2, 'https://product.hstatic.net/1000040071/product/ba_lo_chong_nuoc_1_3d7182be3df14151a5309d38b91149a4.jpg'),
  ('SP-0165', 3, 'https://product.hstatic.net/1000040071/product/ba_lo_chong_nuoc_3_679ad00637f14d4ca68b69c611989f4b.jpg'),
  ('SP-0165', 4, 'https://product.hstatic.net/1000040071/product/ba_lo_chong_nuoc_4_bb848ccb67954ec6a73dc25a3df1fa87.jpg'),
  ('SP-0165', 5, 'https://product.hstatic.net/1000040071/product/ba_lo_chong_nuoc_2_e4e1a7b4bd0a402192be84873be2a281.jpg'),
  ('SP-0166', 1, 'https://product.hstatic.net/1000040071/product/balo_chong_nuoc_sobie__7d8a194a620c4f3ea7d4849d79881957.jpg'),
  ('SP-0166', 2, 'https://product.hstatic.net/1000040071/product/balo_chong_nuoc_sobie_1_1436a8fdec6f431584f7604d8f6b4839.jpg'),
  ('SP-0166', 3, 'https://product.hstatic.net/1000040071/product/balo_chong_nuoc_sobie_2_0469d5e38d354c69b996da06617889ce.jpg'),
  ('SP-0166', 4, 'https://product.hstatic.net/1000040071/product/balo_chong_nuoc__3__866e585226314ed79bdee464e3177635.jpg'),
  ('SP-0167', 1, 'https://product.hstatic.net/1000040071/product/balo_chong_nuoc_sobie_3_b647a0c241af422ba7a36744ddb4019f.jpg'),
  ('SP-0168', 1, 'https://cdn.hstatic.net/products/1000040071/27_1fcb55c671c44e6b8fc4582f8b30b7e4.jpg'),
  ('SP-0168', 2, 'https://cdn.hstatic.net/products/1000040071/25_c9a93066d12a419e9c0c7cf1c53fedce.jpg'),
  ('SP-0168', 3, 'https://cdn.hstatic.net/products/1000040071/26_6598cf6443b04fa59182fb605d2f9953.jpg'),
  ('SP-0168', 4, 'https://cdn.hstatic.net/products/1000040071/28_970e106bbf79414589e68d1c41f90ec7.jpg'),
  ('SP-0168', 5, 'https://cdn.hstatic.net/products/1000040071/_b_i_sobie_cao_c_p_tr_ng_g__ng__ch_ng_s__ng__uv_-_amber_mirror_s06__1__0ad9b3575e0d4418a244f7ee53155b12.jpg'),
  ('SP-0168', 6, 'https://cdn.hstatic.net/products/1000040071/_b_i_sobie_cao_c_p_tr_ng_g__ng__ch_ng_s__ng__uv_-_amber_mirror_s06__2__24b4405e5c02407b98c8a01a78633f2f.jpg'),
  ('SP-0168', 7, 'https://cdn.hstatic.net/products/1000040071/_b_i_sobie_cao_c_p_tr_ng_g__ng__ch_ng_s__ng__uv_-_amber_mirror_s06__3__4387585403b048d98ff3a8a81b7a9b3c.jpg'),
  ('SP-0169', 1, 'https://cdn.hstatic.net/products/1000040071/15_4168f179fc724fdbb0d0fbedf6fda8c6.jpg'),
  ('SP-0169', 2, 'https://cdn.hstatic.net/products/1000040071/13_3520a8fd18014fd3ab0db767ea703b16.jpg'),
  ('SP-0169', 3, 'https://cdn.hstatic.net/products/1000040071/14_d7a648de966d42ecb01117036e1595df.jpg'),
  ('SP-0169', 4, 'https://cdn.hstatic.net/products/1000040071/16_bde268303cf7480594808aa683da0647.jpg'),
  ('SP-0170', 1, 'https://cdn.hstatic.net/products/1000040071/11_b5f71a87490049d095949124ab1947ea.jpg'),
  ('SP-0170', 2, 'https://cdn.hstatic.net/products/1000040071/9_b77659ca80874759ac4e85cef61c81d0.jpg'),
  ('SP-0170', 3, 'https://cdn.hstatic.net/products/1000040071/10_31b78333226a4b8faea20c4feec79286.jpg'),
  ('SP-0170', 4, 'https://cdn.hstatic.net/products/1000040071/12_6aaba3ba97be4f058cacb39ba6894a4f.jpg'),
  ('SP-0170', 5, 'https://cdn.hstatic.net/products/1000040071/_b_i_sobie_cao_c_p_tr_ng_g__ng__ch_ng_s__ng__uv_-_clear_mirror_s05__1__dcb859d1b14e48e8ac72c4f5882b9b4d.jpeg'),
  ('SP-0170', 6, 'https://cdn.hstatic.net/products/1000040071/_b_i_sobie_cao_c_p_tr_ng_g__ng__ch_ng_s__ng__uv_-_clear_mirror_s05__1__fc52fd89f21d4798a63ac65fc42cecf1.jpg'),
  ('SP-0170', 7, 'https://cdn.hstatic.net/products/1000040071/_b_i_sobie_cao_c_p_tr_ng_g__ng__ch_ng_s__ng__uv_-_clear_mirror_s05__2__83384f92adc8492e8f00cb7891775d30.jpg'),
  ('SP-0170', 8, 'https://cdn.hstatic.net/products/1000040071/_b_i_sobie_cao_c_p_tr_ng_g__ng__ch_ng_s__ng__uv_-_clear_mirror_s05__3__51590053dc8a46b29e8d845aec87cf01.jpg'),
  ('SP-0170', 9, 'https://cdn.hstatic.net/products/1000040071/_b_i_sobie_cao_c_p_tr_ng_g__ng__ch_ng_s__ng__uv_-_clear_mirror_s05__4__d19a6781d8d54c969ef4ff06c66fdf15.jpg'),
  ('SP-0170', 10, 'https://cdn.hstatic.net/products/1000040071/_b_i_sobie_cao_c_p_tr_ng_g__ng__ch_ng_s__ng__uv_-_clear_mirror_s05__5__0738187d3d74400fa216478bb788cefa.jpg'),
  ('SP-0171', 1, 'https://cdn.hstatic.net/products/1000040071/7_6dd8cdfbd78645dbb89cd7299aaf0f5c.jpg'),
  ('SP-0171', 2, 'https://cdn.hstatic.net/products/1000040071/5_55230e5f3d5b48ba83e3a086c6988cd7.jpg'),
  ('SP-0171', 3, 'https://cdn.hstatic.net/products/1000040071/6_677d3d1c696345c8a2792d7c519c0053.jpg'),
  ('SP-0171', 4, 'https://cdn.hstatic.net/products/1000040071/8_f68fcd0d2ebb4e4fae5fcde5c3dcc164.jpg'),
  ('SP-0172', 1, 'https://cdn.hstatic.net/products/1000040071/44_3e92cc186604483284a0fe921abb6cf7.jpg'),
  ('SP-0172', 2, 'https://cdn.hstatic.net/products/1000040071/42_ecfee69357414ada9a2ff9a827d6adb3.jpg'),
  ('SP-0172', 3, 'https://cdn.hstatic.net/products/1000040071/41_c7de0727fc99487da8b1ad0877792096.jpg'),
  ('SP-0172', 4, 'https://cdn.hstatic.net/products/1000040071/43_18cbe0af5976446aa34f4d1137443e84.jpg'),
  ('SP-0172', 5, 'https://cdn.hstatic.net/products/1000040071/obie_cao_c_p_tr_ng_g__ng__ch_ng_s__ng__uv_-_amber_light_mirror_s02__1__c79d20ddbd5049b7ae8ec94c4f96f5c0.jpg'),
  ('SP-0172', 6, 'https://cdn.hstatic.net/products/1000040071/obie_cao_c_p_tr_ng_g__ng__ch_ng_s__ng__uv_-_amber_light_mirror_s02__2__600508c7b6a04e12b33559d523102d03.jpg'),
  ('SP-0172', 7, 'https://cdn.hstatic.net/products/1000040071/obie_cao_c_p_tr_ng_g__ng__ch_ng_s__ng__uv_-_amber_light_mirror_s02__3__a95b9543590d43ec93551636fd891ef5.jpg'),
  ('SP-0173', 1, 'https://cdn.hstatic.net/products/1000040071/23_fc35e714276d4066b06c954bc6cf3c60.jpg'),
  ('SP-0173', 2, 'https://cdn.hstatic.net/products/1000040071/22_d080314748eb495f912e9f2d60b855f3.jpg'),
  ('SP-0173', 3, 'https://cdn.hstatic.net/products/1000040071/21_6666ac7b65fc49ef98f5db91ce5f745d.jpg'),
  ('SP-0173', 4, 'https://cdn.hstatic.net/products/1000040071/24_9d7442e3b7d244e08795fad475041837.jpg'),
  ('SP-0173', 5, 'https://cdn.hstatic.net/products/1000040071/h_b_i_sobie_cao_c_p_tr_ng_g__ng__ch_ng_s__ng__uv_-_blue_mirror_s01__1__c27447aced8f452b931be8fa5c958835.jpg'),
  ('SP-0173', 6, 'https://cdn.hstatic.net/products/1000040071/h_b_i_sobie_cao_c_p_tr_ng_g__ng__ch_ng_s__ng__uv_-_blue_mirror_s01__2__d0f5afb2f5d14806a3891f90aece6887.jpg'),
  ('SP-0173', 7, 'https://cdn.hstatic.net/products/1000040071/h_b_i_sobie_cao_c_p_tr_ng_g__ng__ch_ng_s__ng__uv_-_blue_mirror_s01__3__5de1b65b93d94e3cb57745337edc4d7b.jpg'),
  ('SP-0173', 8, 'https://cdn.hstatic.net/products/1000040071/h_b_i_sobie_cao_c_p_tr_ng_g__ng__ch_ng_s__ng__uv_-_blue_mirror_s01__4__60bf96a3aeaa4564afc617b6227ef17b.jpg'),
  ('SP-0173', 9, 'https://cdn.hstatic.net/products/1000040071/h_b_i_sobie_cao_c_p_tr_ng_g__ng__ch_ng_s__ng__uv_-_blue_mirror_s01__5__e79328b361524189a43cc91a7ce25e94.jpg'),
  ('SP-0173', 10, 'https://cdn.hstatic.net/products/1000040071/h_b_i_sobie_cao_c_p_tr_ng_g__ng__ch_ng_s__ng__uv_-_blue_mirror_s01__6__91e3a88623914425bcc4816dc1d3b430.jpg'),
  ('SP-0174', 1, 'https://product.hstatic.net/1000040071/product/mu_chong_nang_di_bien_cho_be_5_262607e4d35343d18365c11f7f04bbf8.jpg'),
  ('SP-0174', 2, 'https://product.hstatic.net/1000040071/product/mu_chong_nang_di_bien_cho_be_4_b25787efd94b4cca8abcf3ae644e3dfe.jpg'),
  ('SP-0174', 3, 'https://product.hstatic.net/1000040071/product/mu_chong_nang_di_bien_cho_be_7_519dfd23a0f1494195d964635decb182.jpg'),
  ('SP-0174', 4, 'https://product.hstatic.net/1000040071/product/mu_chong_nang_di_bien_cho_be_6_d3131221f21441dfbe3e914cc4c9fe70.jpg'),
  ('SP-0175', 1, 'https://product.hstatic.net/1000040071/product/mu_chong_nang_di_bien_cho_be_23_3d719447d2484d7a910b92b8ef1c84e0.jpg'),
  ('SP-0175', 2, 'https://product.hstatic.net/1000040071/product/mu_chong_nang_di_bien_cho_be_25_bed6f383d5264153bba70888bf8f1364.jpg'),
  ('SP-0175', 3, 'https://product.hstatic.net/1000040071/product/mu_chong_nang_di_bien_cho_be_24_a7efa6facb7142f39fbd7317b8b33057.jpg'),
  ('SP-0175', 4, 'https://product.hstatic.net/1000040071/product/mu_chong_nang_di_bien_cho_be_22_c99ed08975824b08a16fbb966c9b5fff.jpg'),
  ('SP-0176', 1, 'https://product.hstatic.net/1000040071/product/mu_chong_nang_di_bien_cho_be_18_64d5ce10b20c48d59cd5ecd957371bda.jpg'),
  ('SP-0176', 2, 'https://product.hstatic.net/1000040071/product/mu_chong_nang_di_bien_cho_be_20_c2d3a7affda547618057fe2c7d5562a5.jpg'),
  ('SP-0176', 3, 'https://product.hstatic.net/1000040071/product/mu_chong_nang_di_bien_cho_be_17_d4bfecd774c94866b3238347de44b55d.jpg'),
  ('SP-0176', 4, 'https://product.hstatic.net/1000040071/product/mu_chong_nang_di_bien_cho_be_19_10be6f1e7b6c4549a0c8a2497aa3def7.jpg'),
  ('SP-0177', 1, 'https://product.hstatic.net/1000040071/product/mu_chong_nang_di_bien_cho_be_8_afaee92391eb42d49fb23657940e7f32.jpg'),
  ('SP-0177', 2, 'https://product.hstatic.net/1000040071/product/mu_chong_nang_di_bien_cho_be_11_98504cdc19d341bf955f41e5eb1940d3.jpg'),
  ('SP-0177', 3, 'https://product.hstatic.net/1000040071/product/mu_chong_nang_di_bien_cho_be_9_111a35f466bc46c4ad303005b3eed751.jpg'),
  ('SP-0177', 4, 'https://product.hstatic.net/1000040071/product/mu_chong_nang_di_bien_cho_be_10_1e7a6c2018374f5a8746574a210b43cc.jpg'),
  ('SP-0178', 1, 'https://product.hstatic.net/1000040071/product/mu_chong_nang_di_bien_cho_be_3_25b72fc9a9e944a2a20fac8d76bd29c8.jpg'),
  ('SP-0178', 2, 'https://product.hstatic.net/1000040071/product/mu_chong_nang_di_bien_cho_be_1_c5e38241914b4240b235b59cab01a68d.jpg'),
  ('SP-0178', 3, 'https://product.hstatic.net/1000040071/product/mu_chong_nang_di_bien_cho_be_2_c39d456592854ef695b81b941a95018e.jpg'),
  ('SP-0178', 4, 'https://product.hstatic.net/1000040071/product/mu_chong_nang_di_bien_cho_be__b028b98bac414a1da43eea7b2822fbd4.jpg'),
  ('SP-0179', 1, 'https://product.hstatic.net/1000040071/product/mu_chong_nang_di_bien_cho_be_15_e046d6a339fc4f1ea8bc5feeabbb71a5.jpg'),
  ('SP-0179', 2, 'https://product.hstatic.net/1000040071/product/mu_chong_nang_di_bien_cho_be_13_2fd76fe1f0084a5b97e4c8bd26fbcd86.jpg'),
  ('SP-0179', 3, 'https://product.hstatic.net/1000040071/product/mu_chong_nang_di_bien_cho_be_16_f5787c02cc2747ad85a3c9316854f9b0.jpg'),
  ('SP-0179', 4, 'https://product.hstatic.net/1000040071/product/mu_chong_nang_di_bien_cho_be_14_7055b42598934b4fac0c9e1e4d5220b8.jpg'),
  ('SP-0180', 1, 'https://cdn.hstatic.net/products/1000040071/39_20bfedfa300546e6a6d4555f0832caed.jpg'),
  ('SP-0180', 2, 'https://cdn.hstatic.net/products/1000040071/37_ed7f1418cbdc453d9485c717d5caf986.jpg'),
  ('SP-0180', 3, 'https://cdn.hstatic.net/products/1000040071/38_119d2edad43345a78df03b37fe6879db.jpg'),
  ('SP-0180', 4, 'https://cdn.hstatic.net/products/1000040071/40_82531104752f4d039fef5c79d594209a.jpg'),
  ('SP-0180', 5, 'https://cdn.hstatic.net/products/1000040071/k_nh_b_i_sobie_cao_c_p__ch_ng_s__ng__uv_-_blue_s07__1__1c028af9d4da4cafbb1e63d3de30ad5d.jpg'),
  ('SP-0180', 6, 'https://cdn.hstatic.net/products/1000040071/k_nh_b_i_sobie_cao_c_p__ch_ng_s__ng__uv_-_blue_s07__2__df24d709021448e69555f703c3896f97.jpg'),
  ('SP-0180', 7, 'https://cdn.hstatic.net/products/1000040071/k_nh_b_i_sobie_cao_c_p__ch_ng_s__ng__uv_-_blue_s07__3__68862a29eda94661b7c16b291e7aafbb.jpg'),
  ('SP-0181', 1, 'https://cdn.hstatic.net/products/1000040071/31_575279449e564bed8f434047c5fd1ee0.jpg'),
  ('SP-0181', 2, 'https://cdn.hstatic.net/products/1000040071/30_685a1b17be9a41f7ac3ab821a0c53f83.jpg'),
  ('SP-0181', 3, 'https://cdn.hstatic.net/products/1000040071/29_c1250ad701a04491b2a939b0e941199f.jpg'),
  ('SP-0181', 4, 'https://cdn.hstatic.net/products/1000040071/32_93e6a6f971fb4c1bbe362b00bdf1cc1a.jpg'),
  ('SP-0182', 1, 'https://cdn.hstatic.net/products/1000040071/19_23d4f3d7fbf74c2785bb997a9c3abe94.jpg'),
  ('SP-0182', 2, 'https://cdn.hstatic.net/products/1000040071/17_8fcce6935aed4a0da03d8d8e15e440fe.jpg'),
  ('SP-0182', 3, 'https://cdn.hstatic.net/products/1000040071/18_84967e0a8cf34157878ee7ffe405cc6e.jpg'),
  ('SP-0182', 4, 'https://cdn.hstatic.net/products/1000040071/20_edfb4e92c27b47a1a6f4c51174abc37b.jpg'),
  ('SP-0183', 1, 'https://cdn.hstatic.net/products/1000040071/3_1719c8dc96d941c1a058529b4d872ff6.jpg'),
  ('SP-0183', 2, 'https://cdn.hstatic.net/products/1000040071/1_c6395b447c2f48618c1e6916edd81506.jpg'),
  ('SP-0183', 3, 'https://cdn.hstatic.net/products/1000040071/2_db063d410edf4d90979e96867c1745c2.jpg'),
  ('SP-0183', 4, 'https://cdn.hstatic.net/products/1000040071/4_89483c39f7134d02a79153549af249f2.jpg'),
  ('SP-0184', 1, 'https://cdn.hstatic.net/products/1000040071/36_f726773a922d40229a9ad3200a2480ed.jpg'),
  ('SP-0184', 2, 'https://cdn.hstatic.net/products/1000040071/35_0c820aac001d43f78ad5fc07109dd9a1.jpg'),
  ('SP-0184', 3, 'https://cdn.hstatic.net/products/1000040071/34_85cc9cecf7364839949da921234d97ad.jpg'),
  ('SP-0184', 4, 'https://cdn.hstatic.net/products/1000040071/33_26dc62105bc748fc8e9e7c3a7ad71258.jpg'),
  ('SP-0185', 1, 'https://cdn.hstatic.net/products/1000040071/ayya9443_2aa45a943e0749ea8b272cb1a830aa69.jpg'),
  ('SP-0185', 2, 'https://cdn.hstatic.net/products/1000040071/ayya9440_43e2b505cc644fa1b3eb48d68301e087.jpg'),
  ('SP-0185', 3, 'https://cdn.hstatic.net/products/1000040071/ayya9442_ff64caffe49f40279efc952b8e2db0c5.jpg'),
  ('SP-0185', 4, 'https://cdn.hstatic.net/products/1000040071/ayya9444_f5c7493da1334805a84805e5bdf9dacf.jpg'),
  ('SP-0186', 1, 'https://cdn.hstatic.net/products/1000040071/ayya9361_27752fd6161248f5b1a0908a69bbb9e4.jpg'),
  ('SP-0186', 2, 'https://cdn.hstatic.net/products/1000040071/ayya9353_3d9e845d2ee74ab08cc8ae64d2a92eb7.jpg'),
  ('SP-0186', 3, 'https://cdn.hstatic.net/products/1000040071/ayya9356_fa8b3e0ee6eb4be093ce8697b878cbfe.jpg'),
  ('SP-0186', 4, 'https://cdn.hstatic.net/products/1000040071/ayya9357_813ed1846e374ea19203e9f41ebf57f5.jpg'),
  ('SP-0187', 1, 'https://cdn.hstatic.net/products/1000040071/ayya9399_429b0a5f2fd84025934363ae0b40da14.jpg'),
  ('SP-0187', 2, 'https://cdn.hstatic.net/products/1000040071/ayya9398_a547590656194c5299ec4944032cde86.jpg'),
  ('SP-0187', 3, 'https://cdn.hstatic.net/products/1000040071/ayya9402_941898793b6040618410d8940688fb45.jpg'),
  ('SP-0187', 4, 'https://cdn.hstatic.net/products/1000040071/ayya9403_cf4edbec248d47698861cce4d43ab66c.jpg'),
  ('SP-0188', 1, 'https://cdn.hstatic.net/products/1000040071/ayya9415_8ca2711b46b143c0a86856593f2707b8.jpg'),
  ('SP-0188', 2, 'https://cdn.hstatic.net/products/1000040071/ayya9416_fed2d72365e54fb4960486d3a0f7a1b0.jpg'),
  ('SP-0188', 3, 'https://cdn.hstatic.net/products/1000040071/ayya9412_85199d748dbe4a56a9a430a1d916f956.jpg'),
  ('SP-0188', 4, 'https://cdn.hstatic.net/products/1000040071/ayya9414_d948a198c82e403aa96f38401aaef24b.jpg'),
  ('SP-0189', 1, 'https://cdn.hstatic.net/products/1000040071/ayya9409_f7a863b6b712473e9e77049ed0a5aae3.jpg'),
  ('SP-0189', 2, 'https://cdn.hstatic.net/products/1000040071/ayya9410_a6b42ee61a2d45fd89356bcdb7127114.jpg'),
  ('SP-0189', 3, 'https://cdn.hstatic.net/products/1000040071/ayya9406_6c2e784eab37422cb8a4511b0a29a11a.jpg'),
  ('SP-0189', 4, 'https://cdn.hstatic.net/products/1000040071/ayya9407_744f0c97821b4240b4bc3e3427c42bb0.jpg'),
  ('SP-0190', 1, 'https://cdn.hstatic.net/products/1000040071/ayya9376_e7f7e822a7a747d09642173fa8b49dde.jpg'),
  ('SP-0190', 2, 'https://cdn.hstatic.net/products/1000040071/ayya9367_acd7ea6f1355484c82b14b832d836388.jpg'),
  ('SP-0190', 3, 'https://cdn.hstatic.net/products/1000040071/ayya9370_605512f208d3413096bc880036c19696.jpg'),
  ('SP-0190', 4, 'https://cdn.hstatic.net/products/1000040071/ayya9368_3d6ef8e2e3bf47a8a57ce40d1ff791cf.jpg'),
  ('SP-0191', 1, 'https://cdn.hstatic.net/products/1000040071/ayya9447_a4f527cab1e14499b6c92e7a16b797af.jpg'),
  ('SP-0191', 2, 'https://cdn.hstatic.net/products/1000040071/ayya9449_eb30c1b5f96f41fd86c0895eac315c2f.jpg'),
  ('SP-0191', 3, 'https://cdn.hstatic.net/products/1000040071/ayya9445_9520529451da4a41ab045b2f8572f0f6.jpg'),
  ('SP-0191', 4, 'https://cdn.hstatic.net/products/1000040071/ayya9446_d2b948b484ad476a8585e8e6f105ac02.jpg'),
  ('SP-0192', 1, 'https://cdn.hstatic.net/products/1000040071/ayya9422_09972f8e016c454eb67b0fb097e8fd9a.jpg'),
  ('SP-0192', 2, 'https://cdn.hstatic.net/products/1000040071/ayya9423_b095afb7624040a58517ea13cc991206.jpg'),
  ('SP-0192', 3, 'https://cdn.hstatic.net/products/1000040071/ayya9419_ad5196d2ae3e461993cd507a6fa79cf5.jpg'),
  ('SP-0192', 4, 'https://cdn.hstatic.net/products/1000040071/ayya9420_a5903ef91edd4848854c9931ca167a9a.jpg'),
  ('SP-0193', 1, 'https://cdn.hstatic.net/products/1000040071/ayya945602_34fdf6f8d3e14687af00b8349ae0e985.jpg'),
  ('SP-0193', 2, 'https://cdn.hstatic.net/products/1000040071/ayya945603_d795fa3492ba44fca8494573d0389d7c.jpg'),
  ('SP-0193', 3, 'https://cdn.hstatic.net/products/1000040071/ayya945602__1__29e56815cc2947a19a84f83dfa72f3e2.jpg'),
  ('SP-0193', 4, 'https://cdn.hstatic.net/products/1000040071/ayya945601_084610b174864b77b3e2002d323f020b.jpg'),
  ('SP-0194', 1, 'https://cdn.hstatic.net/products/1000040071/ayya8965_4863245902a740b587695972d25e9781.jpg'),
  ('SP-0194', 2, 'https://cdn.hstatic.net/products/1000040071/ayya8973_00ffab09229147a2b23c60a65c5817ea.jpg'),
  ('SP-0194', 3, 'https://cdn.hstatic.net/products/1000040071/ayya8959_c8e001cab8fc4adb9dba0798fc1238ae.jpg'),
  ('SP-0194', 4, 'https://cdn.hstatic.net/products/1000040071/ayya8976_62059b74df744105a1fba612df06f44d.jpg'),
  ('SP-0195', 1, 'https://cdn.hstatic.net/products/1000040071/ayya9426_d5fb0549b1df4187b340bd605422ea2a.jpg'),
  ('SP-0195', 2, 'https://cdn.hstatic.net/products/1000040071/ayya9425_a4ea2050265f41c98a560221a2a102b8.jpg'),
  ('SP-0195', 3, 'https://cdn.hstatic.net/products/1000040071/ayya9427_d9bb096c5d764ac18f43b6200ef63c68.jpg'),
  ('SP-0195', 4, 'https://cdn.hstatic.net/products/1000040071/ayya9428_641721b232a549c3aa8b452824c046b9.jpg'),
  ('SP-0196', 1, 'https://cdn.hstatic.net/products/1000040071/ayya9431_8f29afc646dd4a41b638afa15b6db257.jpg'),
  ('SP-0196', 2, 'https://cdn.hstatic.net/products/1000040071/ayya9434_490429952cf947c5a6a87d8b4f2a1dc9.jpg'),
  ('SP-0196', 3, 'https://cdn.hstatic.net/products/1000040071/ayya9433_6f6c4bcf11a448b09d0f3b94d3850cb3.jpg'),
  ('SP-0196', 4, 'https://cdn.hstatic.net/products/1000040071/ayya9430_887a9bd78ead4511be3233f74a30f43d.jpg'),
  ('SP-0197', 1, 'https://product.hstatic.net/1000040071/product/1024._mut_den___doc_d78eb78980ce4f9593d662bf18e7e8d9.png'),
  ('SP-0197', 2, 'https://product.hstatic.net/1000040071/product/at1a9692_f88b0bfe337942ecbc3da94150dc7bb8.jpg'),
  ('SP-0197', 3, 'https://product.hstatic.net/1000040071/product/at1a9695_fd811e21753247f5aa73f2c8b17dfe08.jpg'),
  ('SP-0197', 4, 'https://product.hstatic.net/1000040071/product/at1a9690_d83a71f336ea4e5db3d799027819b320.jpg'),
  ('SP-0197', 5, 'https://product.hstatic.net/1000040071/product/at1a9700_a3597b02dd5d4e169fbd715366b027f9.jpg'),
  ('SP-0198', 1, 'https://product.hstatic.net/1000040071/product/1025._mut_kem___doc_25bc58ba265341b7b30f6ef2498b6205.png'),
  ('SP-0198', 2, 'https://product.hstatic.net/1000040071/product/at1a9705_805ca555c86f45b6a7fbfc42e07b9849.jpg'),
  ('SP-0198', 3, 'https://product.hstatic.net/1000040071/product/at1a9706_c8b855bd2bb844afb62e8d348a816d61.jpg'),
  ('SP-0198', 4, 'https://product.hstatic.net/1000040071/product/at1a9704_5fa34426b16449bcbd53413c18098ceb.jpg'),
  ('SP-0198', 5, 'https://product.hstatic.net/1000040071/product/at1a9709_462e51ad0cbb4eeaa6af5e5e1349cf6b.jpg')
) AS g (product_id, order_no, url)
JOIN catalog.product p ON p.product_id = g.product_id;

CREATE TEMP TABLE sobie_import_variants (
  product_id varchar(10) NOT NULL,
  size_name varchar(50) NOT NULL,
  size_code varchar(45) NOT NULL,
  sell_price numeric(12, 0) NOT NULL CHECK (sell_price > 0),
  PRIMARY KEY (product_id, size_name)
) ON COMMIT DROP;

INSERT INTO sobie_import_variants (product_id, size_name, size_code, sell_price)
VALUES
  ('SP-0003', 'S', 'S', 640000),
  ('SP-0003', 'M', 'M', 640000),
  ('SP-0003', 'L', 'L', 640000),
  ('SP-0003', 'XL', 'XL', 640000),
  ('SP-0004', 'S', 'S', 590000),
  ('SP-0004', 'M', 'M', 590000),
  ('SP-0004', 'L', 'L', 590000),
  ('SP-0004', 'XL', 'XL', 590000),
  ('SP-0005', 'S', 'S', 560000),
  ('SP-0005', 'M', 'M', 560000),
  ('SP-0005', 'L', 'L', 560000),
  ('SP-0005', 'XL', 'XL', 560000),
  ('SP-0006', 'S', 'S', 560000),
  ('SP-0006', 'M', 'M', 560000),
  ('SP-0006', 'L', 'L', 560000),
  ('SP-0006', 'XL', 'XL', 560000),
  ('SP-0007', 'S', 'S', 560000),
  ('SP-0007', 'M', 'M', 560000),
  ('SP-0007', 'L', 'L', 560000),
  ('SP-0007', 'XL', 'XL', 560000),
  ('SP-0008', 'S', 'S', 590000),
  ('SP-0008', 'M', 'M', 590000),
  ('SP-0008', 'L', 'L', 590000),
  ('SP-0008', 'XL', 'XL', 590000),
  ('SP-0009', 'S', 'S', 520000),
  ('SP-0009', 'M', 'M', 520000),
  ('SP-0009', 'L', 'L', 520000),
  ('SP-0009', 'XL', 'XL', 520000),
  ('SP-0009', 'XS', 'XS', 520000),
  ('SP-0010', 'S', 'S', 550000),
  ('SP-0010', 'M', 'M', 550000),
  ('SP-0010', 'L', 'L', 550000),
  ('SP-0010', 'XL', 'XL', 550000),
  ('SP-0010', 'XS', 'XS', 550000),
  ('SP-0011', 'S', 'S', 550000),
  ('SP-0011', 'M', 'M', 550000),
  ('SP-0011', 'L', 'L', 550000),
  ('SP-0011', 'XL', 'XL', 550000),
  ('SP-0011', 'XS', 'XS', 550000),
  ('SP-0012', 'S', 'S', 550000),
  ('SP-0012', 'M', 'M', 550000),
  ('SP-0012', 'L', 'L', 550000),
  ('SP-0012', 'XL', 'XL', 550000),
  ('SP-0012', 'XS', 'XS', 550000),
  ('SP-0013', 'S', 'S', 550000),
  ('SP-0013', 'M', 'M', 550000),
  ('SP-0013', 'L', 'L', 550000),
  ('SP-0013', 'XL', 'XL', 550000),
  ('SP-0013', 'XS', 'XS', 550000),
  ('SP-0014', 'XS', 'XS', 590000),
  ('SP-0014', 'S', 'S', 590000),
  ('SP-0014', 'M', 'M', 590000),
  ('SP-0014', 'L', 'L', 590000),
  ('SP-0014', 'XL', 'XL', 590000),
  ('SP-0015', 'S', 'S', 1250000),
  ('SP-0015', 'M', 'M', 1250000),
  ('SP-0015', 'L', 'L', 1250000),
  ('SP-0015', 'XL', 'XL', 1250000),
  ('SP-0016', 'S', 'S', 1800000),
  ('SP-0016', 'M', 'M', 1800000),
  ('SP-0016', 'L', 'L', 1800000),
  ('SP-0016', 'XL', 'XL', 1800000),
  ('SP-0017', 'S', 'S', 990000),
  ('SP-0017', 'M', 'M', 990000),
  ('SP-0017', 'L', 'L', 990000),
  ('SP-0017', 'XL', 'XL', 990000),
  ('SP-0018', 'S', 'S', 990000),
  ('SP-0018', 'M', 'M', 990000),
  ('SP-0018', 'L', 'L', 990000),
  ('SP-0018', 'XL', 'XL', 990000),
  ('SP-0019', 'S', 'S', 490000),
  ('SP-0019', 'M', 'M', 490000),
  ('SP-0019', 'L', 'L', 490000),
  ('SP-0020', 'S', 'S', 520000),
  ('SP-0020', 'M', 'M', 520000),
  ('SP-0020', 'L', 'L', 520000),
  ('SP-0021', 'S', 'S', 490000),
  ('SP-0021', 'M', 'M', 490000),
  ('SP-0021', 'L', 'L', 490000),
  ('SP-0022', 'S', 'S', 470000),
  ('SP-0022', 'M', 'M', 470000),
  ('SP-0022', 'L', 'L', 470000),
  ('SP-0023', 'S', 'S', 490000),
  ('SP-0023', 'M', 'M', 490000),
  ('SP-0023', 'L', 'L', 490000),
  ('SP-0024', 'S', 'S', 470000),
  ('SP-0024', 'M', 'M', 470000),
  ('SP-0024', 'L', 'L', 470000),
  ('SP-0025', 'S', 'S', 390000),
  ('SP-0025', 'M', 'M', 390000),
  ('SP-0025', 'L', 'L', 390000),
  ('SP-0025', 'XL', 'XL', 390000),
  ('SP-0026', 'S', 'S', 250000),
  ('SP-0026', 'M', 'M', 250000),
  ('SP-0026', 'L', 'L', 250000),
  ('SP-0027', 'S', 'S', 390000),
  ('SP-0027', 'M', 'M', 390000),
  ('SP-0027', 'L', 'L', 390000),
  ('SP-0027', 'XL', 'XL', 390000),
  ('SP-0028', 'S', 'S', 390000),
  ('SP-0028', 'M', 'M', 390000),
  ('SP-0028', 'L', 'L', 390000),
  ('SP-0028', 'XL', 'XL', 390000),
  ('SP-0029', 'S', 'S', 490000),
  ('SP-0029', 'M', 'M', 490000),
  ('SP-0029', 'L', 'L', 490000),
  ('SP-0030', 'S', 'S', 560000),
  ('SP-0030', 'M', 'M', 560000),
  ('SP-0030', 'L', 'L', 560000),
  ('SP-0031', 'S', 'S', 360000),
  ('SP-0031', 'M', 'M', 360000),
  ('SP-0031', 'L', 'L', 360000),
  ('SP-0031', 'XL', 'XL', 360000),
  ('SP-0032', 'S', 'S', 448000),
  ('SP-0032', 'M', 'M', 448000),
  ('SP-0032', 'L', 'L', 448000),
  ('SP-0032', 'XL', 'XL', 448000),
  ('SP-0033', 'S', 'S', 448000),
  ('SP-0033', 'M', 'M', 448000),
  ('SP-0033', 'L', 'L', 448000),
  ('SP-0033', 'XL', 'XL', 448000),
  ('SP-0034', 'S', 'S', 560000),
  ('SP-0034', 'M', 'M', 560000),
  ('SP-0034', 'L', 'L', 560000),
  ('SP-0034', 'XL', 'XL', 560000),
  ('SP-0035', 'S', 'S', 495000),
  ('SP-0035', 'M', 'M', 495000),
  ('SP-0035', 'L', 'L', 495000),
  ('SP-0035', 'XL', 'XL', 495000),
  ('SP-0036', 'S', 'S', 495000),
  ('SP-0036', 'M', 'M', 495000),
  ('SP-0036', 'L', 'L', 495000),
  ('SP-0036', 'XL', 'XL', 495000),
  ('SP-0037', 'S', 'S', 480000),
  ('SP-0037', 'M', 'M', 480000),
  ('SP-0037', 'L', 'L', 480000),
  ('SP-0037', 'XL', 'XL', 480000),
  ('SP-0038', 'S', 'S', 560000),
  ('SP-0038', 'M', 'M', 560000),
  ('SP-0038', 'L', 'L', 560000),
  ('SP-0038', 'XL', 'XL', 560000),
  ('SP-0039', 'S', 'S', 560000),
  ('SP-0039', 'M', 'M', 560000),
  ('SP-0039', 'L', 'L', 560000),
  ('SP-0039', 'XL', 'XL', 560000),
  ('SP-0040', 'S', 'S', 590000),
  ('SP-0040', 'M', 'M', 590000),
  ('SP-0040', 'L', 'L', 590000),
  ('SP-0040', 'XL', 'XL', 590000),
  ('SP-0041', 'S', 'S', 590000),
  ('SP-0041', 'M', 'M', 590000),
  ('SP-0041', 'L', 'L', 590000),
  ('SP-0041', 'XL', 'XL', 590000),
  ('SP-0042', 'S', 'S', 590000),
  ('SP-0042', 'M', 'M', 590000),
  ('SP-0042', 'L', 'L', 590000),
  ('SP-0042', 'XL', 'XL', 590000),
  ('SP-0042', '2XL', '2XL', 590000),
  ('SP-0042', 'XS', 'XS', 590000),
  ('SP-0043', 'S', 'S', 360000),
  ('SP-0043', 'M', 'M', 360000),
  ('SP-0043', 'L', 'L', 360000),
  ('SP-0043', 'XL', 'XL', 360000),
  ('SP-0044', 'S', 'S', 360000),
  ('SP-0044', 'M', 'M', 360000),
  ('SP-0044', 'L', 'L', 360000),
  ('SP-0044', 'XL', 'XL', 360000),
  ('SP-0045', 'S', 'S', 390000),
  ('SP-0045', 'M', 'M', 390000),
  ('SP-0045', 'L', 'L', 390000),
  ('SP-0045', 'XL', 'XL', 390000),
  ('SP-0046', 'S', 'S', 390000),
  ('SP-0046', 'M', 'M', 390000),
  ('SP-0046', 'L', 'L', 390000),
  ('SP-0046', 'XL', 'XL', 390000),
  ('SP-0047', 'S', 'S', 390000),
  ('SP-0047', 'M', 'M', 390000),
  ('SP-0047', 'L', 'L', 390000),
  ('SP-0047', 'XL', 'XL', 390000),
  ('SP-0048', 'S', 'S', 990000),
  ('SP-0048', 'M', 'M', 990000),
  ('SP-0048', 'L', 'L', 990000),
  ('SP-0048', 'XL', 'XL', 990000),
  ('SP-0049', 'S', 'S', 1250000),
  ('SP-0049', 'M', 'M', 1250000),
  ('SP-0049', 'L', 'L', 1250000),
  ('SP-0049', 'XL', 'XL', 1250000),
  ('SP-0050', 'S', 'S', 1800000),
  ('SP-0050', 'M', 'M', 1800000),
  ('SP-0050', 'L', 'L', 1800000),
  ('SP-0050', 'XL', 'XL', 1800000),
  ('SP-0051', 'S', 'S', 210000),
  ('SP-0051', 'M', 'M', 210000),
  ('SP-0051', 'L', 'L', 210000),
  ('SP-0051', 'XL', 'XL', 210000),
  ('SP-0052', 'S', 'S', 210000),
  ('SP-0052', 'M', 'M', 210000),
  ('SP-0052', 'L', 'L', 210000),
  ('SP-0052', 'XL', 'XL', 210000),
  ('SP-0053', 'S', 'S', 210000),
  ('SP-0053', 'M', 'M', 210000),
  ('SP-0053', 'L', 'L', 210000),
  ('SP-0053', 'XL', 'XL', 210000),
  ('SP-0054', 'S', 'S', 210000),
  ('SP-0054', 'M', 'M', 210000),
  ('SP-0054', 'L', 'L', 210000),
  ('SP-0054', 'XL', 'XL', 210000),
  ('SP-0055', 'S', 'S', 392000),
  ('SP-0055', 'M', 'M', 392000),
  ('SP-0055', 'L', 'L', 392000),
  ('SP-0055', 'XL', 'XL', 392000),
  ('SP-0056', 'S', 'S', 480000),
  ('SP-0056', 'M', 'M', 480000),
  ('SP-0056', 'L', 'L', 480000),
  ('SP-0056', 'XL', 'XL', 480000),
  ('SP-0057', 'S', 'S', 396000),
  ('SP-0057', 'M', 'M', 396000),
  ('SP-0057', 'L', 'L', 396000),
  ('SP-0057', 'XL', 'XL', 396000),
  ('SP-0058', 'S', 'S', 490000),
  ('SP-0058', 'M', 'M', 490000),
  ('SP-0058', 'L', 'L', 490000),
  ('SP-0058', 'XL', 'XL', 490000),
  ('SP-0059', 'S', 'S', 260000),
  ('SP-0059', 'M', 'M', 260000),
  ('SP-0059', 'L', 'L', 260000),
  ('SP-0059', 'XL', 'XL', 260000),
  ('SP-0060', 'S', 'S', 290000),
  ('SP-0060', 'M', 'M', 290000),
  ('SP-0060', 'L', 'L', 290000),
  ('SP-0060', 'XL', 'XL', 290000),
  ('SP-0061', 'S', 'S', 290000),
  ('SP-0061', 'M', 'M', 290000),
  ('SP-0061', 'L', 'L', 290000),
  ('SP-0061', 'XL', 'XL', 290000),
  ('SP-0062', 'S', 'S', 290000),
  ('SP-0062', 'M', 'M', 290000),
  ('SP-0062', 'L', 'L', 290000),
  ('SP-0062', 'XL', 'XL', 290000),
  ('SP-0063', 'S', 'S', 290000),
  ('SP-0063', 'M', 'M', 290000),
  ('SP-0063', 'L', 'L', 290000),
  ('SP-0063', 'XL', 'XL', 290000),
  ('SP-0064', 'S', 'S', 490000),
  ('SP-0064', 'M', 'M', 490000),
  ('SP-0064', 'L', 'L', 490000),
  ('SP-0064', 'XL', 'XL', 490000),
  ('SP-0065', 'S', 'S', 430000),
  ('SP-0065', 'M', 'M', 430000),
  ('SP-0065', 'L', 'L', 430000),
  ('SP-0065', 'XL', 'XL', 430000),
  ('SP-0066', 'S', 'S', 430000),
  ('SP-0066', 'M', 'M', 430000),
  ('SP-0066', 'L', 'L', 430000),
  ('SP-0066', 'XL', 'XL', 430000),
  ('SP-0067', 'S', 'S', 410000),
  ('SP-0067', 'M', 'M', 410000),
  ('SP-0067', 'L', 'L', 410000),
  ('SP-0067', 'XL', 'XL', 410000),
  ('SP-0068', 'S', 'S', 410000),
  ('SP-0068', 'M', 'M', 410000),
  ('SP-0068', 'L', 'L', 410000),
  ('SP-0068', 'XL', 'XL', 410000),
  ('SP-0069', 'S', 'S', 450000),
  ('SP-0069', 'M', 'M', 450000),
  ('SP-0069', 'L', 'L', 450000),
  ('SP-0069', 'XL', 'XL', 450000),
  ('SP-0070', 'S', 'S', 450000),
  ('SP-0070', 'M', 'M', 450000),
  ('SP-0070', 'L', 'L', 450000),
  ('SP-0070', 'XL', 'XL', 450000),
  ('SP-0071', 'S', 'S', 450000),
  ('SP-0071', 'M', 'M', 450000),
  ('SP-0071', 'L', 'L', 450000),
  ('SP-0071', 'XL', 'XL', 450000),
  ('SP-0072', 'S', 'S', 450000),
  ('SP-0072', 'M', 'M', 450000),
  ('SP-0072', 'L', 'L', 450000),
  ('SP-0072', 'XL', 'XL', 450000),
  ('SP-0073', 'S', 'S', 180000),
  ('SP-0073', 'M', 'M', 180000),
  ('SP-0073', 'L', 'L', 180000),
  ('SP-0073', 'XL', 'XL', 180000),
  ('SP-0074', 'S', 'S', 330000),
  ('SP-0074', 'M', 'M', 330000),
  ('SP-0074', 'L', 'L', 330000),
  ('SP-0074', 'XL', 'XL', 330000),
  ('SP-0075', 'S', 'S', 250000),
  ('SP-0075', 'M', 'M', 250000),
  ('SP-0075', 'L', 'L', 250000),
  ('SP-0075', 'XL', 'XL', 250000),
  ('SP-0076', 'S', 'S', 330000),
  ('SP-0076', 'M', 'M', 330000),
  ('SP-0076', 'L', 'L', 330000),
  ('SP-0076', 'XL', 'XL', 330000),
  ('SP-0077', 'S', 'S', 330000),
  ('SP-0077', 'M', 'M', 330000),
  ('SP-0077', 'L', 'L', 330000),
  ('SP-0077', 'XL', 'XL', 330000),
  ('SP-0078', 'S', 'S', 150000),
  ('SP-0078', 'M', 'M', 150000),
  ('SP-0078', 'L', 'L', 150000),
  ('SP-0078', 'XL', 'XL', 150000),
  ('SP-0079', 'S', 'S', 150000),
  ('SP-0079', 'M', 'M', 150000),
  ('SP-0079', 'L', 'L', 150000),
  ('SP-0079', 'XL', 'XL', 150000),
  ('SP-0080', 'S', 'S', 330000),
  ('SP-0080', 'M', 'M', 330000),
  ('SP-0080', 'L', 'L', 330000),
  ('SP-0080', 'XL', 'XL', 330000),
  ('SP-0081', 'S', 'S', 480000),
  ('SP-0081', 'M', 'M', 480000),
  ('SP-0081', 'L', 'L', 480000),
  ('SP-0081', 'XL', 'XL', 480000),
  ('SP-0082', 'S', 'S', 360000),
  ('SP-0082', 'M', 'M', 360000),
  ('SP-0082', 'L', 'L', 360000),
  ('SP-0082', 'XL', 'XL', 360000),
  ('SP-0083', 'S', 'S', 465000),
  ('SP-0083', 'M', 'M', 465000),
  ('SP-0083', 'L', 'L', 465000),
  ('SP-0083', 'XL', 'XL', 465000),
  ('SP-0084', 'S', 'S', 510000),
  ('SP-0084', 'M', 'M', 510000),
  ('SP-0084', 'L', 'L', 510000),
  ('SP-0084', 'XL', 'XL', 510000),
  ('SP-0085', 'S', 'S', 330000),
  ('SP-0085', 'M', 'M', 330000),
  ('SP-0085', 'L', 'L', 330000),
  ('SP-0085', 'XL', 'XL', 330000),
  ('SP-0086', 'S', 'S', 495000),
  ('SP-0086', 'M', 'M', 495000),
  ('SP-0086', 'L', 'L', 495000),
  ('SP-0086', 'XL', 'XL', 495000),
  ('SP-0087', '2XL', '2XL', 450000),
  ('SP-0087', '3XL', '3XL', 450000),
  ('SP-0087', '4XL', '4XL', 450000),
  ('SP-0088', '2XL', '2XL', 180000),
  ('SP-0088', '3XL', '3XL', 180000),
  ('SP-0088', '4XL', '4XL', 180000),
  ('SP-0089', '2XL', '2XL', 180000),
  ('SP-0089', '3XL', '3XL', 180000),
  ('SP-0089', '4XL', '4XL', 180000),
  ('SP-0090', '2XL', '2XL', 450000),
  ('SP-0090', '3XL', '3XL', 450000),
  ('SP-0090', '4XL', '4XL', 450000),
  ('SP-0091', '2XL', '2XL', 470000),
  ('SP-0091', '3XL', '3XL', 470000),
  ('SP-0091', '4XL', '4XL', 470000),
  ('SP-0092', '2XL', '2XL', 450000),
  ('SP-0092', '3XL', '3XL', 450000),
  ('SP-0092', '4XL', '4XL', 450000),
  ('SP-0093', '2XL', '2XL', 470000),
  ('SP-0093', '3XL', '3XL', 470000),
  ('SP-0093', '4XL', '4XL', 470000),
  ('SP-0094', '2XL', '2XL', 180000),
  ('SP-0094', '3XL', '3XL', 180000),
  ('SP-0094', '4XL', '4XL', 180000),
  ('SP-0095', '2XL', '2XL', 180000),
  ('SP-0095', '3XL', '3XL', 180000),
  ('SP-0095', '4XL', '4XL', 180000),
  ('SP-0096', '2XL', '2XL', 360000),
  ('SP-0096', '3XL', '3XL', 360000),
  ('SP-0096', '4XL', '4XL', 360000),
  ('SP-0097', '2XL', '2XL', 500000),
  ('SP-0097', '3XL', '3XL', 500000),
  ('SP-0097', '4XL', '4XL', 500000),
  ('SP-0098', '2XL', '2XL', 470000),
  ('SP-0098', '3XL', '3XL', 470000),
  ('SP-0098', '4XL', '4XL', 470000),
  ('SP-0099', '2XL', '2XL', 420000),
  ('SP-0099', '3XL', '3XL', 420000),
  ('SP-0099', '4XL', '4XL', 420000),
  ('SP-0100', 'S', 'S', 750000),
  ('SP-0100', 'M', 'M', 750000),
  ('SP-0100', 'L', 'L', 750000),
  ('SP-0100', 'XL', 'XL', 750000),
  ('SP-0101', 'S', 'S', 650000),
  ('SP-0101', 'M', 'M', 650000),
  ('SP-0101', 'L', 'L', 650000),
  ('SP-0101', 'XL', 'XL', 650000),
  ('SP-0102', 'S', 'S', 690000),
  ('SP-0102', 'M', 'M', 690000),
  ('SP-0102', 'L', 'L', 690000),
  ('SP-0102', 'XL', 'XL', 690000);

-- Danh mục FREE dùng một biến thể Free size cho mỗi sản phẩm.
INSERT INTO sobie_import_variants (product_id, size_name, size_code, sell_price)
VALUES
  ('SP-0103', 'Free size', 'FREESIZE', 590000),
  ('SP-0104', 'Free size', 'FREESIZE', 590000),
  ('SP-0105', 'Free size', 'FREESIZE', 590000),
  ('SP-0106', 'Free size', 'FREESIZE', 590000),
  ('SP-0107', 'Free size', 'FREESIZE', 590000),
  ('SP-0108', '36', '36', 399000),
  ('SP-0108', '38', '38', 399000),
  ('SP-0108', '40', '40', 399000),
  ('SP-0108', '42', '42', 399000),
  ('SP-0108', '44', '44', 399000),
  ('SP-0109', '36', '36', 399000),
  ('SP-0109', '38', '38', 399000),
  ('SP-0109', '40', '40', 399000),
  ('SP-0109', '42', '42', 399000),
  ('SP-0109', '44', '44', 399000),
  ('SP-0110', 'Free size', 'FREESIZE', 250000),
  ('SP-0111', 'Free size', 'FREESIZE', 250000),
  ('SP-0112', 'Free size', 'FREESIZE', 250000),
  ('SP-0113', 'Free size', 'FREESIZE', 250000),
  ('SP-0114', 'Free size', 'FREESIZE', 250000),
  ('SP-0115', 'Free size', 'FREESIZE', 250000),
  ('SP-0116', 'Free size', 'FREESIZE', 290000),
  ('SP-0117', 'Free size', 'FREESIZE', 290000),
  ('SP-0118', 'Free size', 'FREESIZE', 290000),
  ('SP-0119', 'Free size', 'FREESIZE', 290000),
  ('SP-0120', 'Free size', 'FREESIZE', 450000),
  ('SP-0121', 'Free size', 'FREESIZE', 450000),
  ('SP-0122', 'Free size', 'FREESIZE', 140000),
  ('SP-0123', 'Free size', 'FREESIZE', 140000),
  ('SP-0124', 'Free size', 'FREESIZE', 140000),
  ('SP-0125', 'Free size', 'FREESIZE', 250000),
  ('SP-0126', 'Free size', 'FREESIZE', 250000),
  ('SP-0127', 'Free size', 'FREESIZE', 250000),
  ('SP-0128', 'Free size', 'FREESIZE', 250000),
  ('SP-0129', 'Free size', 'FREESIZE', 250000),
  ('SP-0130', 'Free size', 'FREESIZE', 250000),
  ('SP-0131', 'XS', 'XS', 580000),
  ('SP-0131', 'S', 'S', 580000),
  ('SP-0131', 'M', 'M', 580000),
  ('SP-0131', 'L', 'L', 580000),
  ('SP-0132', 'XS', 'XS', 580000),
  ('SP-0132', 'S', 'S', 580000),
  ('SP-0132', 'M', 'M', 580000),
  ('SP-0132', 'L', 'L', 580000),
  ('SP-0133', 'XS', 'XS', 580000),
  ('SP-0133', 'S', 'S', 580000),
  ('SP-0133', 'M', 'M', 580000),
  ('SP-0133', 'L', 'L', 580000),
  ('SP-0134', 'Free size', 'FREESIZE', 250000),
  ('SP-0135', 'Free size', 'FREESIZE', 250000),
  ('SP-0136', 'Free size', 'FREESIZE', 250000),
  ('SP-0137', 'Free size', 'FREESIZE', 250000),
  ('SP-0138', 'Free size', 'FREESIZE', 250000),
  ('SP-0139', 'Free size', 'FREESIZE', 250000),
  ('SP-0140', 'Free size', 'FREESIZE', 250000),
  ('SP-0141', 'Free size', 'FREESIZE', 250000),
  ('SP-0142', 'Free size', 'FREESIZE', 120000),
  ('SP-0143', 'Free size', 'FREESIZE', 105000),
  ('SP-0144', 'Free size', 'FREESIZE', 150000),
  ('SP-0145', 'Free size', 'FREESIZE', 105000),
  ('SP-0146', 'Free size', 'FREESIZE', 150000),
  ('SP-0147', 'Free size', 'FREESIZE', 105000),
  ('SP-0148', 'Free size', 'FREESIZE', 190000),
  ('SP-0149', 'Free size', 'FREESIZE', 190000),
  ('SP-0150', 'Free size', 'FREESIZE', 190000),
  ('SP-0151', 'Free size', 'FREESIZE', 190000),
  ('SP-0152', 'Free size', 'FREESIZE', 290000),
  ('SP-0153', 'Free size', 'FREESIZE', 290000),
  ('SP-0154', 'Free size', 'FREESIZE', 290000),
  ('SP-0155', 'Free size', 'FREESIZE', 290000),
  ('SP-0156', 'Free size', 'FREESIZE', 350000),
  ('SP-0157', 'Free size', 'FREESIZE', 350000),
  ('SP-0158', 'Free size', 'FREESIZE', 350000),
  ('SP-0159', 'Free size', 'FREESIZE', 350000),
  ('SP-0160', 'Free size', 'FREESIZE', 140000),
  ('SP-0161', 'Free size', 'FREESIZE', 390000),
  ('SP-0162', 'Free size', 'FREESIZE', 390000),
  ('SP-0163', 'Free size', 'FREESIZE', 390000),
  ('SP-0164', 'Free size', 'FREESIZE', 220000),
  ('SP-0165', 'Free size', 'FREESIZE', 1390000),
  ('SP-0166', 'Free size', 'FREESIZE', 1390000),
  ('SP-0167', 'Free size', 'FREESIZE', 1390000),
  ('SP-0168', 'Free size', 'FREESIZE', 250000),
  ('SP-0169', 'Free size', 'FREESIZE', 250000),
  ('SP-0170', 'Free size', 'FREESIZE', 250000),
  ('SP-0171', 'Free size', 'FREESIZE', 250000),
  ('SP-0172', 'Free size', 'FREESIZE', 250000),
  ('SP-0173', 'Free size', 'FREESIZE', 250000),
  ('SP-0174', 'Free size', 'FREESIZE', 240000),
  ('SP-0175', 'Free size', 'FREESIZE', 240000),
  ('SP-0176', 'Free size', 'FREESIZE', 240000),
  ('SP-0177', 'Free size', 'FREESIZE', 240000),
  ('SP-0178', 'Free size', 'FREESIZE', 240000),
  ('SP-0179', 'Free size', 'FREESIZE', 240000),
  ('SP-0180', 'Free size', 'FREESIZE', 250000),
  ('SP-0181', 'Free size', 'FREESIZE', 190000),
  ('SP-0182', 'Free size', 'FREESIZE', 190000),
  ('SP-0183', 'Free size', 'FREESIZE', 190000),
  ('SP-0184', 'Free size', 'FREESIZE', 190000),
  ('SP-0185', 'Free size', 'FREESIZE', 110000),
  ('SP-0186', 'Free size', 'FREESIZE', 110000),
  ('SP-0187', 'Free size', 'FREESIZE', 110000),
  ('SP-0188', 'Free size', 'FREESIZE', 110000),
  ('SP-0189', 'Free size', 'FREESIZE', 110000),
  ('SP-0190', 'Free size', 'FREESIZE', 110000),
  ('SP-0191', 'Free size', 'FREESIZE', 140000),
  ('SP-0192', 'Free size', 'FREESIZE', 140000),
  ('SP-0193', 'Free size', 'FREESIZE', 140000),
  ('SP-0194', 'Free size', 'FREESIZE', 90000),
  ('SP-0195', 'Free size', 'FREESIZE', 90000),
  ('SP-0196', 'Free size', 'FREESIZE', 90000),
  ('SP-0197', 'Free size', 'FREESIZE', 40000),
  ('SP-0198', 'Free size', 'FREESIZE', 40000);

INSERT INTO catalog.variant (variant_id, variant_product_key, variant_size_key, variant_sell_price)
SELECT p.product_id || '-' || i.size_code, p.product_key, s.size_key, i.sell_price
FROM sobie_import_variants i
JOIN catalog.product p ON p.product_id = i.product_id
JOIN catalog.size s ON s.size_name = i.size_name;

-- ---------------------------------------------------------------------
-- Dữ liệu test cho các lỗi trang khách hàng (docs/plans/storefront-customer-fixes.md)
-- Chỉ dùng cho dev/demo.
-- ---------------------------------------------------------------------

-- Sản phẩm ngừng bán để kiểm tra nhãn "Ngừng bán" trong danh sách yêu thích (UC-38 4b).
-- Dùng một sản phẩm thật trên R2 thay cho sản phẩm demo có ảnh local trước đây. [GD]
UPDATE catalog.product SET product_status = 'INACTIVE' WHERE product_id = 'SP-0022';

-- Giỏ demo gồm 1 cái SP-0006-M và 2 cái SP-0045-M (đều có tồn đầu kỳ).
INSERT INTO shopping.cart_item (cart_item_cart_key, cart_item_variant_key, cart_item_quantity)
SELECT c.cart_key, v.variant_key, x.quantity
FROM (VALUES ('SP-0006-M', 1), ('SP-0045-M', 2)) AS x (variant_id, quantity)
JOIN catalog.variant v ON v.variant_id = x.variant_id
CROSS JOIN shopping.cart c
JOIN identity.account a ON a.account_key = c.cart_account_key
WHERE a.account_email = 'khachhang123@gmail.com';

-- Danh sách yêu thích của khách test có 15 sản phẩm (2 trang, 12 sp/trang).
-- Thứ tự thêm: còn hàng trước, rồi hết hàng (không có tồn kho), cuối cùng ngừng bán,
-- nên trang 1 (mới thêm nhất trước) có đủ 3 trạng thái.
INSERT INTO shopping.wishlist_item (wishlist_item_wishlist_key, wishlist_item_product_key, wishlist_item_added_at)
SELECT w.wishlist_key, p.product_key, now() - (16 - x.position) * interval '1 second'
FROM (VALUES
  (1, 'SP-0006'), (2, 'SP-0045'),
  (3, 'SP-0004'), (4, 'SP-0011'), (5, 'SP-0024'), (6, 'SP-0048'), (7, 'SP-0056'),
  (8, 'SP-0057'), (9, 'SP-0080'), (10, 'SP-0102'),
  (11, 'SP-0003'), (12, 'SP-0015'), (13, 'SP-0043'), (14, 'SP-0192'),
  (15, 'SP-0022')
) AS x (position, product_id)
JOIN catalog.product p ON p.product_id = x.product_id
CROSS JOIN shopping.wishlist w
JOIN identity.account a ON a.account_key = w.wishlist_account_key
WHERE a.account_email = 'khachhang123@gmail.com';

-- Chiến dịch khuyến mãi và các chương trình khuyến mãi con (PRODUCT / ORDER / CODE).
WITH seed_day AS (
  SELECT (now() AT TIME ZONE 'Asia/Ho_Chi_Minh')::date AS today
)
INSERT INTO promotion.campaign (
  campaign_id, campaign_name, campaign_description,
  campaign_budget_amount, campaign_start_date, campaign_end_date, campaign_status
)
SELECT c.id, c.name, c.description, c.budget,
       (today + c.start_day)::timestamp AT TIME ZONE 'Asia/Ho_Chi_Minh',
       -- The last campaign day is inclusive. Store the following midnight.
       (today + c.end_day + 1)::timestamp AT TIME ZONE 'Asia/Ho_Chi_Minh',
       c.status
FROM seed_day CROSS JOIN (VALUES
  ('CD-0001', 'Chiến dịch Chào Hè Rực Rỡ', 'Ưu đãi chủ lực mùa hè cho sản phẩm, hóa đơn và voucher trang chủ.', 500000000, -15, 30, 'ENABLED'),
  ('CD-0002', 'Tuần Lễ Biển Xanh', 'Voucher ngắn hạn dành cho đơn hàng giữa mùa.', 200000000, -5, 14, 'ENABLED'),
  ('CD-0003', 'Đón Sóng Cuối Tháng', 'Chiến dịch sắp diễn ra với ưu đãi đơn lớn và mã mới.', 150000000, 3, 18, 'ENABLED'),
  ('CD-0004', 'Mở Màn Đầu Mùa', 'Chiến dịch đã kết thúc theo thời hạn.', 100000000, -60, -1, 'ENABLED'),
  ('CD-0005', 'Flash Sale Tạm Dừng', 'Chiến dịch đã được nhân viên ngừng sớm trước hạn.', 80000000, -3, 20, 'DISABLED')
) AS c(id, name, description, budget, start_day, end_day, status);

INSERT INTO promotion.promotion
  (promotion_id, promotion_campaign_key, promotion_type, promotion_quantity, promotion_home_order_no)
SELECT x.promotion_id, c.campaign_key, x.promotion_type, x.quantity, x.home_order_no
FROM (VALUES
  ('KM-0001', 'CD-0001', 'PRODUCT', NULL::int, NULL::int),
  ('KM-0002', 'CD-0001', 'PRODUCT', NULL::int, NULL::int),
  ('KM-0003', 'CD-0001', 'CODE',    100,       1),
  ('KM-0004', 'CD-0002', 'CODE',    50,        NULL),
  ('KM-0005', 'CD-0004', 'CODE',    20,        NULL)
) AS x (promotion_id, campaign_id, promotion_type, quantity, home_order_no)
JOIN promotion.campaign c ON c.campaign_id = x.campaign_id;

INSERT INTO promotion.product_promotion
  (promotion_key, product_promotion_product_key, product_promotion_discount_percentage)
SELECT pr.promotion_key, p.product_key, x.percentage
FROM (VALUES ('KM-0001', 'SP-0024', 20.00), ('KM-0002', 'SP-0057', 10.00)) AS x (promotion_id, product_id, percentage)
JOIN promotion.promotion pr ON pr.promotion_id = x.promotion_id
JOIN catalog.product p ON p.product_id = x.product_id;

INSERT INTO promotion.code_promotion
  (promotion_key, code_promotion_code, code_promotion_discount_percentage, code_promotion_thresh_price)
SELECT pr.promotion_key, x.code, x.percentage, x.threshold
FROM (VALUES
  ('KM-0003', 'HE2026', 15.00, 300000),
  ('KM-0004', 'SOBIE10', 10.00, 500000),
  ('KM-0005', 'HETHAN5', 5.00, 0)
) AS x (promotion_id, code, percentage, threshold)
JOIN promotion.promotion pr ON pr.promotion_id = x.promotion_id;

-- ---------------------------------------------------------------------
-- Dữ liệu mở rộng cho storefront và portal
-- ---------------------------------------------------------------------

SET LOCAL TIME ZONE 'UTC';

INSERT INTO identity.account (
  account_id, account_role_key, account_email, account_phone_number, account_hash_password,
  account_name, account_date_of_birth, account_house_number, account_ward, account_city,
  account_status, account_created_at
)
SELECT 'KH-' || to_char(x.created_at AT TIME ZONE 'Asia/Ho_Chi_Minh', 'YYYYMMDD') || '-' ||
         identity.next_account_suffix('KH'),
       r.role_key, 'khachhang' || x.n || '@example.com', x.phone,
       COALESCE(
         NULLIF(current_setting('sobie.seed_customer_password_hash', true), ''),
         NULLIF(current_setting('sobie.seed_test_password_hash', true), ''),
         crypt('khachhang' || x.n, gen_salt('bf', 10))
       ),
       x.name, x.dob, x.house_number, x.ward, x.city, x.status, x.created_at
FROM (
  -- Ngày đăng ký rải từ trước mốc dữ liệu bán hàng đến gần đây để khách có lịch sử đơn khác nhau.
  SELECT v.*,
         least(
           now() - interval '3 days',
           (date_trunc('year', now() AT TIME ZONE 'Asia/Ho_Chi_Minh') - interval '2 years'
             + v.days_after_start * interval '1 day' + interval '10 hours') AT TIME ZONE 'Asia/Ho_Chi_Minh'
         ) AS created_at
  FROM (VALUES
  (2, '0900000004', 'Khách Hàng Demo 2', NULL::date, '12 An Dương Vương', 'Phường Chợ Quán', 'TP. Hồ Chí Minh', 'ACTIVE', -40),
  (3, '0900000005', 'Khách Hàng Demo 3', NULL::date, '34 An Dương Vương', 'Phường Chợ Quán', 'TP. Hồ Chí Minh', 'ACTIVE', -25),
  (4, '0900000006', 'Khách Hàng Demo 4', NULL::date, '56 An Dương Vương', 'Phường Chợ Quán', 'TP. Hồ Chí Minh', 'LOCKED', -10),
  (5,  '0900000007', 'Nguyễn Minh Anh',  DATE '1997-04-12', '128 Nguyễn Thị Minh Khai', 'Phường Võ Thị Sáu', 'TP. Hồ Chí Minh', 'ACTIVE', 15),
  (6,  '0900000008', 'Trần Bảo Ngọc',    DATE '1999-08-23', '45 Lê Lợi',                'Phường Bến Nghé',   'TP. Hồ Chí Minh', 'ACTIVE', 40),
  (7,  '0900000009', 'Lê Hoàng Phúc',    DATE '1994-11-05', '19 Phan Châu Trinh',       'Phường Hải Châu',   'Đà Nẵng',         'LOCKED', 70),
  (8,  '0900000010', 'Phạm Thảo Vy',     DATE '2000-02-18', '74 Hai Bà Trưng',          'Phường Tràng Tiền', 'Hà Nội',          'ACTIVE', 100),
  (9,  '0900000011', 'Võ Gia Huy',       DATE '1996-06-30', '210 Trần Hưng Đạo',        'Phường Cầu Kho',    'TP. Hồ Chí Minh', 'ACTIVE', 135),
  (10, '0900000012', 'Đặng Khánh Linh',  DATE '1998-09-14', '88 Nguyễn Huệ',            'Phường Bến Nghé',   'TP. Hồ Chí Minh', 'ACTIVE', 170),
  (11, '0900000013', 'Hoàng Đức Thịnh',  DATE '1993-01-27', '15 Lý Thường Kiệt',        'Phường Hàng Bài',   'Hà Nội',          'ACTIVE', 210),
  (12, '0900000014', 'Bùi Phương Uyên',  DATE '2001-05-09', '302 Võ Văn Tần',           'Phường 5',          'TP. Hồ Chí Minh', 'ACTIVE', 255),
  (13, '0900000015', 'Ngô Tuấn Kiệt',    DATE '1995-12-19', '64 Bạch Đằng',             'Phường Thạch Thang','Đà Nẵng',         'LOCKED', 300),
  (14, '0900000016', 'Dương Ngọc Hân',   DATE '1998-03-22', '112 Cách Mạng Tháng Tám',  'Phường 7',          'TP. Hồ Chí Minh', 'ACTIVE', 350),
  (15, '0900000017', 'Vũ Quang Minh',    DATE '1992-07-08', '53 Phố Huế',               'Phường Phạm Đình Hổ','Hà Nội',         'ACTIVE', 400),
  (16, '0900000018', 'Hồ Cẩm Tú',        DATE '2000-10-11', '95 Trần Phú',              'Phường Lộc Thọ',    'Khánh Hòa',       'ACTIVE', 450),
  (17, '0900000019', 'Lý Hải Đăng',      DATE '1997-01-16', '177 Nguyễn Văn Linh',      'Phường Tân Phong',  'TP. Hồ Chí Minh', 'ACTIVE', 505),
  (18, '0900000020', 'Phan Thanh Trúc',  DATE '1999-04-29', '26 Hòa Bình',              'Phường Tân An',     'Cần Thơ',         'ACTIVE', 560),
  (19, '0900000021', 'Trịnh Công Danh',  DATE '1995-08-03', '410 Điện Biên Phủ',        'Phường 17',         'TP. Hồ Chí Minh', 'ACTIVE', 620),
  (20, '0900000022', 'Đoàn Mỹ Duyên',    DATE '2002-11-25', '81 Nguyễn Trãi',           'Phường Thanh Xuân', 'Hà Nội',          'LOCKED', 680),
  (21, '0900000023', 'Tạ Quốc Bảo',      DATE '1996-02-07', '143 Lê Duẩn',              'Phường Thạc Gián',  'Đà Nẵng',         'ACTIVE', 745),
  (22, '0900000024', 'Lâm Quỳnh Nhi',    DATE '1998-06-14', '67 Pasteur',               'Phường Bến Nghé',   'TP. Hồ Chí Minh', 'ACTIVE', 810),
  (23, '0900000025', 'Chu Thành Đạt',    DATE '1994-09-28', '290 Hoàng Diệu',           'Phường Bình Hiên',  'Đà Nẵng',         'ACTIVE', 1040),
  (24, '0900000026', 'Mai Kim Ngân',     DATE '2001-12-04', '39 Nam Kỳ Khởi Nghĩa',     'Phường Nguyễn Thái Bình', 'TP. Hồ Chí Minh', 'ACTIVE', 1070)
  ) AS v (n, phone, name, dob, house_number, ward, city, status, days_after_start)
) x
CROSS JOIN identity.role r
WHERE r.role_code = 'customer'
ORDER BY x.n;

INSERT INTO shopping.cart (cart_account_key)
SELECT account_key FROM identity.account
WHERE account_email ~ '^khachhang([2-9]|1[0-9]|2[0-4])@example\.com$';

INSERT INTO shopping.wishlist (wishlist_account_key)
SELECT account_key FROM identity.account
WHERE account_email ~ '^khachhang([2-9]|1[0-9]|2[0-4])@example\.com$';

INSERT INTO inventory.supplier
  (supplier_id, supplier_name, supplier_phone_number, supplier_email, supplier_address, supplier_status)
VALUES
  ('NCC-0002', 'Xưởng may đồ bơi Mẫu 2', '0280000002', 'ncc2@example.com', 'TP. Hồ Chí Minh', 'ACTIVE'),
  ('NCC-0003', 'Xưởng may đồ bơi Mẫu 3', '0280000003', 'ncc3@example.com', 'TP. Hồ Chí Minh', 'INACTIVE');

INSERT INTO promotion.promotion (promotion_id, promotion_campaign_key, promotion_type, promotion_status)
SELECT x.promotion_id, c.campaign_key, 'PRODUCT', x.status
FROM (VALUES
  ('KM-0006', 'CD-0001', 'ENABLED'), ('KM-0007', 'CD-0001', 'ENABLED'),
  ('KM-0008', 'CD-0001', 'ENABLED'), ('KM-0009', 'CD-0001', 'ENABLED'),
  ('KM-0010', 'CD-0002', 'ENABLED'), ('KM-0011', 'CD-0002', 'ENABLED'),
  ('KM-0012', 'CD-0002', 'ENABLED'), ('KM-0013', 'CD-0005', 'DISABLED')
) AS x (promotion_id, campaign_id, status)
JOIN promotion.campaign c ON c.campaign_id = x.campaign_id;

INSERT INTO promotion.product_promotion
  (promotion_key, product_promotion_product_key, product_promotion_discount_percentage)
SELECT pr.promotion_key, p.product_key, x.percentage
FROM (VALUES
  ('KM-0006', 'SP-0007', 15.00), ('KM-0007', 'SP-0003', 25.00),
  ('KM-0008', 'SP-0014', 30.00), ('KM-0009', 'SP-0115', 50.00),
  ('KM-0010', 'SP-0045', 15.00), ('KM-0011', 'SP-0020', 25.00),
  ('KM-0012', 'SP-0154', 30.00), ('KM-0013', 'SP-0024', 50.00)
) AS x (promotion_id, product_id, percentage)
JOIN promotion.promotion pr ON pr.promotion_id = x.promotion_id
JOIN catalog.product p ON p.product_id = x.product_id;

INSERT INTO promotion.promotion (
  promotion_id, promotion_campaign_key, promotion_type, promotion_quantity,
  promotion_status, promotion_home_order_no
)
SELECT x.promotion_id, c.campaign_key, x.promotion_type, x.quantity, x.status, x.home_order_no
FROM (VALUES
  ('KM-0014', 'CD-0001', 'ORDER', 100, 'ENABLED',  NULL::int),
  ('KM-0015', 'CD-0001', 'ORDER', 100, 'ENABLED',  NULL::int),
  ('KM-0016', 'CD-0003', 'ORDER', 100, 'ENABLED',  NULL::int),
  ('KM-0017', 'CD-0004', 'ORDER', 100, 'ENABLED',  NULL::int),
  ('KM-0018', 'CD-0005', 'ORDER', 100, 'DISABLED', NULL::int),
  ('KM-0019', 'CD-0001', 'ORDER',   1, 'ENABLED',  NULL::int),
  ('KM-0020', 'CD-0003', 'CODE',   50, 'ENABLED',  NULL::int),
  ('KM-0021', 'CD-0001', 'CODE',    1, 'ENABLED',  NULL::int),
  ('KM-0022', 'CD-0005', 'CODE',   50, 'DISABLED', NULL::int),
  ('KM-0023', 'CD-0002', 'CODE',   50, 'ENABLED',  3)
) AS x (promotion_id, campaign_id, promotion_type, quantity, status, home_order_no)
JOIN promotion.campaign c ON c.campaign_id = x.campaign_id;

UPDATE promotion.promotion SET promotion_home_order_no = 2 WHERE promotion_id = 'KM-0004';

INSERT INTO promotion.order_promotion
  (promotion_key, order_promotion_discount_percentage, order_promotion_thresh_price)
SELECT pr.promotion_key, x.percentage, x.threshold
FROM (VALUES
  ('KM-0014', 5.00, 1000000), ('KM-0015', 8.00, 2000000),
  ('KM-0016', 10.00, 1500000), ('KM-0017', 7.00, 1500000),
  ('KM-0018', 15.00, 1000000), ('KM-0019', 3.33, 1000000)
) AS x (promotion_id, percentage, threshold)
JOIN promotion.promotion pr ON pr.promotion_id = x.promotion_id;

INSERT INTO promotion.code_promotion
  (promotion_key, code_promotion_code, code_promotion_discount_percentage, code_promotion_thresh_price)
SELECT pr.promotion_key, x.code, x.percentage, x.threshold
FROM (VALUES
  ('KM-0020', 'SAPMO12', 12.00, 500000), ('KM-0021', 'HETLUOT4', 4.00, 300000),
  ('KM-0022', 'TAMDUNG20', 20.00, 500000), ('KM-0023', 'Sobie15', 15.00, 500000)
) AS x (promotion_id, code, percentage, threshold)
JOIN promotion.promotion pr ON pr.promotion_id = x.promotion_id;

-- ---------------------------------------------------------------------
-- Tồn kho, phiếu nhập và đơn hàng từ 01/01 năm (hiện tại - 2) đến thời điểm seed
-- Dữ liệu giả lập để dashboard và trang thống kê (UC-37) có số liệu ở mọi ngày / tháng / quý / năm.
-- Số đơn mỗi ngày tăng theo năm, cao điểm mùa hè, cuối tuần và ngày đôi (6/6, 7/7, 12/12...).
-- setseed cố định chuỗi ngẫu nhiên; tổng số đơn vẫn đổi theo ngày chạy seed. [GD]
-- ---------------------------------------------------------------------

SELECT setseed(0.2026);

CREATE TEMP TABLE sobie_seed_clock ON COMMIT DROP AS
SELECT date_trunc('year', now() AT TIME ZONE 'Asia/Ho_Chi_Minh') - interval '2 years' AS start_local,
       (now() AT TIME ZONE 'Asia/Ho_Chi_Minh')::date AS today_local;

-- Nhóm sản phẩm bán thường xuyên; trọng số càng lớn càng bán chạy.
CREATE TEMP TABLE sobie_seed_sales_products (
  product_id varchar(10) PRIMARY KEY,
  weight     int         NOT NULL CHECK (weight > 0)
) ON COMMIT DROP;

INSERT INTO sobie_seed_sales_products (product_id, weight) VALUES
  -- Nữ
  ('SP-0004', 10), ('SP-0005', 8), ('SP-0006', 9), ('SP-0007', 7), ('SP-0008', 6), ('SP-0009', 5),
  ('SP-0011', 6),  ('SP-0014', 5), ('SP-0016', 2), ('SP-0017', 4), ('SP-0018', 3), ('SP-0019', 6),
  ('SP-0024', 9),  ('SP-0025', 3), ('SP-0026', 4), ('SP-0027', 4), ('SP-0028', 3), ('SP-0029', 5),
  ('SP-0035', 4),  ('SP-0036', 3), ('SP-0037', 3), ('SP-0038', 6), ('SP-0039', 3),
  -- Nam
  ('SP-0044', 3),  ('SP-0045', 8), ('SP-0046', 5), ('SP-0047', 5), ('SP-0048', 6), ('SP-0049', 4),
  ('SP-0055', 5),  ('SP-0056', 6), ('SP-0057', 6), ('SP-0058', 5), ('SP-0059', 3), ('SP-0065', 3),
  ('SP-0068', 2),
  -- Trẻ em
  ('SP-0075', 4),  ('SP-0076', 3), ('SP-0077', 3), ('SP-0078', 3), ('SP-0080', 6), ('SP-0097', 3),
  ('SP-0098', 3),  ('SP-0102', 7),
  -- Phụ kiện
  ('SP-0108', 5),  ('SP-0109', 3), ('SP-0125', 4), ('SP-0126', 3), ('SP-0136', 2), ('SP-0146', 3),
  ('SP-0155', 2),  ('SP-0166', 1), ('SP-0178', 2), ('SP-0188', 3), ('SP-0197', 2);

-- Size M, L bán nhiều hơn size biên. Giá vốn = 55–65% giá bán, làm tròn nghìn đồng.
CREATE TEMP TABLE sobie_seed_sales_variants ON COMMIT DROP AS
SELECT v.variant_key, v.variant_id, right(sp.product_id, 4)::int AS n,
       sp.weight * CASE s.size_name
         WHEN 'M' THEN 5 WHEN 'L' THEN 4 WHEN 'S' THEN 3 WHEN 'XL' THEN 2
         WHEN '38' THEN 4 WHEN '40' THEN 4 WHEN '36' THEN 2 WHEN '42' THEN 2
         WHEN 'Free size' THEN 12 ELSE 1
       END AS weight,
       round(v.variant_sell_price * (55 + right(sp.product_id, 4)::int % 11) / 100, -3) AS cost_price
FROM sobie_seed_sales_products sp
JOIN catalog.product p ON p.product_id = sp.product_id
JOIN catalog.variant v ON v.variant_product_key = p.product_key
JOIN catalog.size s ON s.size_key = v.variant_size_key
WHERE p.product_status = 'ACTIVE' AND v.variant_sell_price > 0;

CREATE TEMP TABLE sobie_seed_sales_ranges ON COMMIT DROP AS
SELECT variant_id,
       sum(weight) OVER (ORDER BY variant_id) - weight AS range_lo,
       sum(weight) OVER (ORDER BY variant_id) AS range_hi
FROM sobie_seed_sales_variants;

CREATE TEMP TABLE sobie_seed_receipts (
  receipt_id  varchar(10) PRIMARY KEY,
  supplier_id varchar(10) NOT NULL,
  status      varchar(20) NOT NULL,
  created_at  timestamptz NOT NULL
) ON COMMIT DROP;

CREATE TEMP TABLE sobie_seed_receipt_lines (
  receipt_id  varchar(10)   NOT NULL REFERENCES sobie_seed_receipts (receipt_id),
  variant_key uuid          NOT NULL,
  quantity    int           NOT NULL CHECK (quantity > 0),
  unit_price  numeric(12,0) NOT NULL,
  PRIMARY KEY (receipt_id, variant_key)
) ON COMMIT DROP;

-- PN-0001: tồn đầu kỳ, lập trước đơn đầu tiên.
INSERT INTO sobie_seed_receipts (receipt_id, supplier_id, status, created_at)
SELECT 'PN-0001', 'NCC-0002', 'CONFIRMED',
       (c.start_local - interval '20 days' + interval '9 hours') AT TIME ZONE 'Asia/Ho_Chi_Minh'
FROM sobie_seed_clock c;

-- Sản phẩm ngoài nhóm bán thường xuyên chia tầng tồn: hết hàng, còn một size, tồn thấp, tồn thường.
-- Bốn sản phẩm hết hàng trong danh sách yêu thích demo không có tồn.
-- Thứ tự size giống catalog.repository._variant_size_order.
CREATE TEMP TABLE sobie_seed_stock_tiers ON COMMIT DROP AS
SELECT v.variant_key, p.product_id, v.variant_sell_price AS sell_price,
       right(p.product_id, 4)::int AS n,
       row_number() OVER (
         PARTITION BY p.product_key
         ORDER BY array_position(
                    ARRAY['XS', 'S', 'M', 'L', 'XL', '2XL', '3XL', '4XL',
                          '36', '37', '38', '39', '40', '41', '42', '43', '44', 'Free size'],
                    s.size_name::text
                  ), v.variant_id
       ) AS size_order
FROM catalog.product p
JOIN catalog.variant v ON v.variant_product_key = p.product_key
JOIN catalog.size s ON s.size_key = v.variant_size_key
WHERE p.product_status = 'ACTIVE' AND v.variant_sell_price > 0
  AND p.product_id NOT IN ('SP-0003', 'SP-0015', 'SP-0043', 'SP-0192')
  AND p.product_id NOT IN (SELECT product_id FROM sobie_seed_sales_products);

INSERT INTO sobie_seed_receipt_lines (receipt_id, variant_key, quantity, unit_price)
SELECT 'PN-0001', t.variant_key, t.quantity, round(t.sell_price * (55 + t.n % 11) / 100, -3)
FROM (
  SELECT t.*,
         CASE
           WHEN t.n % 10 IN (0, 1, 2) THEN 0
           WHEN t.n % 10 = 3 THEN CASE WHEN t.size_order = 1 THEN 2 ELSE 0 END
           WHEN t.n % 10 = 4 THEN 2 + (t.size_order::int - 1) % 3
           ELSE 8 + (t.n * 7) % 33
         END AS quantity
  FROM sobie_seed_stock_tiers t
) t
WHERE t.quantity > 0
UNION ALL
SELECT 'PN-0001', sv.variant_key, 10 + (sv.n * 7 + ascii(right(sv.variant_id, 1))) % 21, sv.cost_price
FROM sobie_seed_sales_variants sv;

-- Giá vốn có trước khi tạo đơn; các phiếu nhập bù dùng lại giá này nên bình quân không đổi.
UPDATE catalog.variant v
SET variant_cost_price = li.unit_price
FROM sobie_seed_receipt_lines li
WHERE li.receipt_id = 'PN-0001' AND li.variant_key = v.variant_key;

CREATE TEMP TABLE sobie_seed_order_headers (
  order_code          varchar(8)   PRIMARY KEY,
  account_email       varchar(255) NOT NULL,
  employee_email      varchar(255) NOT NULL,
  created_at          timestamptz  NOT NULL,
  order_status        varchar(20)  NOT NULL,
  payment_method      varchar(3)   NOT NULL,
  voucher_code        varchar(50),
  order_promotion_id  varchar(10),
  cancellation_source varchar(20),
  cancellation_note   text,
  -- Số giờ tính từ lúc đặt đến từng bước của đơn.
  confirm_h           numeric      NOT NULL DEFAULT 1,
  pickup_h            numeric      NOT NULL DEFAULT 2,
  ship_h              numeric      NOT NULL DEFAULT 3,
  finish_h            numeric      NOT NULL DEFAULT 5,
  cancel_h            numeric
) ON COMMIT DROP;

-- Đơn mẫu cố định: đủ trạng thái, voucher, KM theo đơn, đơn QR và voucher hết lượt.
INSERT INTO sobie_seed_order_headers
  (order_code, account_email, employee_email, created_at, order_status, payment_method,
   voucher_code, order_promotion_id, cancellation_source, cancellation_note, cancel_h)
SELECT x.order_code, x.account_email, 'nhanvien123@gmail.com', now() - x.age_hours * interval '1 hour',
       x.order_status, x.payment_method, x.voucher_code, x.order_promotion_id,
       x.cancellation_source, x.cancellation_note,
       CASE x.cancellation_source WHEN 'EMPLOYEE' THEN 2 WHEN 'SYSTEM' THEN 25 WHEN 'CUSTOMER' THEN 1 END
FROM (VALUES
  ('S5D00001', 'khachhang123@gmail.com',  12, 'PENDING',         'COD', NULL,       'KM-0014', NULL,       NULL),
  ('S5D00002', 'khachhang123@gmail.com',  10, 'PENDING',         'COD', NULL,       'KM-0015', NULL,       NULL),
  ('S5D00003', 'khachhang123@gmail.com',  36, 'CONFIRMED',       'COD', NULL,       NULL,      NULL,       NULL),
  ('S5D00004', 'khachhang123@gmail.com',  32, 'AWAITING_PICKUP', 'COD', NULL,       NULL,      NULL,       NULL),
  ('S5D00005', 'khachhang123@gmail.com',  28, 'SHIPPING',        'COD', NULL,       'KM-0014', NULL,       NULL),
  ('S5D00006', 'khachhang123@gmail.com',  21, 'CANCELLED',       'COD', 'HE2026',   NULL,      'CUSTOMER', NULL),
  ('S5D00007', 'khachhang123@gmail.com',  44, 'CANCELLED',       'COD', NULL,       NULL,      'EMPLOYEE', 'Khách báo đã đặt trùng đơn.'),
  ('S5D00008', 'khachhang123@gmail.com',  20, 'DELIVERED',       'COD', 'HE2026',   NULL,      NULL,       NULL),
  ('S5D00009', 'khachhang123@gmail.com', 120, 'DELIVERED',       'COD', NULL,       'KM-0015', NULL,       NULL),
  ('S5D00010', 'khachhang123@gmail.com', 216, 'DELIVERED',       'COD', NULL,       'KM-0019', NULL,       NULL),
  ('S5D00011', 'khachhang123@gmail.com',  76, 'DELIVERED',       'QR',  NULL,       'KM-0015', NULL,       NULL),
  ('S5D00012', 'khachhang123@gmail.com',  72, 'CANCELLED',       'QR',  NULL,       NULL,      'SYSTEM',   'Quá hạn thanh toán'),
  ('S5D00030', 'khachhang2@example.com', 240, 'DELIVERED',       'COD', 'HETLUOT4', NULL,      NULL,       NULL)
) AS x (order_code, account_email, age_hours, order_status, payment_method, voucher_code, order_promotion_id,
        cancellation_source, cancellation_note);

CREATE TEMP TABLE sobie_seed_order_lines (
  order_code varchar(8) REFERENCES sobie_seed_order_headers (order_code),
  variant_id varchar(60),
  quantity int NOT NULL CHECK (quantity > 0),
  PRIMARY KEY (order_code, variant_id)
) ON COMMIT DROP;

INSERT INTO sobie_seed_order_lines VALUES
  ('S5D00001', 'SP-0006-M', 1), ('S5D00001', 'SP-0008-L', 1), ('S5D00001', 'SP-0045-M', 1),
  ('S5D00002', 'SP-0007-M', 1), ('S5D00002', 'SP-0009-M', 1), ('S5D00002', 'SP-0044-M', 1),
  ('S5D00002', 'SP-0046-M', 1), ('S5D00002', 'SP-0027-L', 1),
  ('S5D00003', 'SP-0028-L', 1),
  ('S5D00004', 'SP-0026-L', 1), ('S5D00004', 'SP-0045-S', 1),
  ('S5D00005', 'SP-0006-S', 1), ('S5D00005', 'SP-0044-L', 1), ('S5D00005', 'SP-0047-M', 1),
  ('S5D00006', 'SP-0024-M', 1), ('S5D00006', 'SP-0006-L', 1),
  ('S5D00007', 'SP-0005-S', 1),
  ('S5D00008', 'SP-0038-M', 7), ('S5D00008', 'SP-0038-L', 5),
  ('S5D00009', 'SP-0029-M', 6), ('S5D00009', 'SP-0029-L', 3),
  ('S5D00010', 'SP-0024-M', 1), ('S5D00010', 'SP-0055-M', 3),
  ('S5D00011', 'SP-0019-M', 7),
  ('S5D00012', 'SP-0037-M', 1),
  ('S5D00030', 'SP-0027-L', 2);

-- Đơn sinh theo ngày (giờ Việt Nam, 7h–23h). Số đơn kỳ vọng mỗi ngày:
-- 0,9 x 1,5^(số năm từ mốc) x hệ số tháng x 1,25 cuối tuần x 2,5 ngày đôi, cộng phần lẻ ngẫu nhiên.
CREATE TEMP TABLE sobie_seed_generated_orders ON COMMIT DROP AS
SELECT 'H' || lpad((row_number() OVER (ORDER BY g.created_at))::text, 7, '0') AS order_code, g.*
FROM (
  SELECT (d.day_local + interval '7 hours' + random() * interval '16 hours') AT TIME ZONE 'Asia/Ho_Chi_Minh'
           AS created_at,
         random() AS outcome_roll,
         random() AS line_roll,
         random() AS note_roll,
         0.5 + random() * 7.5 AS confirm_h,
         1 + random() * 5 AS pickup_gap_h,
         4 + random() * 20 AS ship_gap_h,
         18 + random() * 54 AS finish_gap_h,
         random() AS cancel_roll
  FROM (
    SELECT day_local,
           floor(
             0.9 * power(1.5, extract(year FROM day_local) - extract(year FROM c.start_local))
               * (ARRAY[0.6, 0.7, 0.9, 1.2, 1.6, 1.9, 1.9, 1.5, 1.0, 0.8, 0.9, 0.9])[extract(month FROM day_local)::int]
               * CASE WHEN extract(isodow FROM day_local) IN (6, 7) THEN 1.25 ELSE 1 END
               * CASE WHEN extract(day FROM day_local) = extract(month FROM day_local) THEN 2.5 ELSE 1 END
             + random()
           )::int AS order_count
    FROM sobie_seed_clock c
    CROSS JOIN generate_series(c.start_local, c.today_local::timestamp, interval '1 day') AS day_local
  ) d
  CROSS JOIN LATERAL generate_series(1, d.order_count) AS order_no
) g
WHERE g.created_at <= now() - interval '10 minutes';

-- 5% khách hủy khi chờ xác nhận, 2% nhân viên hủy sau xác nhận, 3% giao thất bại, còn lại giao thành công.
-- Bước nào chưa tới thời điểm seed thì đơn dừng ở trạng thái trước đó.
CREATE TEMP TABLE sobie_seed_generated_timeline ON COMMIT DROP AS
SELECT g.order_code, g.created_at, g.note_roll, o.outcome,
       g.confirm_h,
       g.confirm_h + g.pickup_gap_h AS pickup_h,
       g.confirm_h + g.pickup_gap_h + g.ship_gap_h AS ship_h,
       g.confirm_h + g.pickup_gap_h + g.ship_gap_h + g.finish_gap_h AS finish_h,
       CASE o.outcome
         WHEN 'CUSTOMER' THEN g.confirm_h * (0.2 + 0.6 * g.cancel_roll)
         WHEN 'EMPLOYEE' THEN g.confirm_h + 0.5 + 3 * g.cancel_roll
       END AS cancel_h
FROM sobie_seed_generated_orders g
CROSS JOIN LATERAL (
  SELECT CASE
    WHEN g.outcome_roll < 0.05 THEN 'CUSTOMER'
    WHEN g.outcome_roll < 0.07 THEN 'EMPLOYEE'
    WHEN g.outcome_roll < 0.10 THEN 'DELIVERY_FAILED'
    ELSE 'DELIVERED'
  END AS outcome
) o;

-- Khách và nhân viên chọn ngẫu nhiên có trọng số trong số tài khoản đã tạo trước ngày đặt.
CREATE TEMP TABLE sobie_seed_buyers ON COMMIT DROP AS
SELECT a.account_email, a.account_created_at AS created_at,
       CASE WHEN a.account_email = 'khachhang123@gmail.com' OR a.account_status = 'LOCKED' THEN 1
            ELSE 1 + (row_number() OVER (ORDER BY a.account_email) * 5) % 4
       END AS weight
FROM identity.account a
JOIN identity.role r ON r.role_key = a.account_role_key
WHERE r.role_code = 'customer';

CREATE TEMP TABLE sobie_seed_staff ON COMMIT DROP AS
SELECT a.account_email, a.account_created_at AS created_at,
       CASE WHEN a.account_email = 'nhanvien123@gmail.com' THEN 3 ELSE 2 END AS weight
FROM identity.account a
JOIN identity.role r ON r.role_key = a.account_role_key
WHERE r.role_code = 'employee';

INSERT INTO sobie_seed_order_headers
  (order_code, account_email, employee_email, created_at, order_status, payment_method,
   cancellation_source, cancellation_note, confirm_h, pickup_h, ship_h, finish_h, cancel_h)
SELECT t.order_code, buyer.account_email, staff.account_email, t.created_at, st.order_status, 'COD',
       CASE WHEN st.order_status = 'CANCELLED' THEN t.outcome END,
       CASE WHEN st.order_status = 'CANCELLED' AND t.outcome = 'EMPLOYEE' THEN
         (ARRAY['Khách yêu cầu hủy qua hotline.', 'Không liên hệ được khách để xác nhận đơn.',
                'Khách đổi ý, đặt lại đơn khác.'])[1 + floor(t.note_roll * 3)::int]
       END,
       t.confirm_h, t.pickup_h, t.ship_h, t.finish_h, t.cancel_h
FROM sobie_seed_generated_timeline t
CROSS JOIN LATERAL (
  SELECT CASE
    WHEN t.outcome = 'CUSTOMER' THEN
      CASE WHEN t.created_at + t.cancel_h * interval '1 hour' <= now() THEN 'CANCELLED' ELSE 'PENDING' END
    WHEN t.outcome = 'EMPLOYEE' AND t.created_at + t.cancel_h * interval '1 hour' <= now() THEN 'CANCELLED'
    WHEN t.outcome <> 'EMPLOYEE' AND t.created_at + t.finish_h * interval '1 hour' <= now() THEN t.outcome
    WHEN t.outcome <> 'EMPLOYEE' AND t.created_at + t.ship_h * interval '1 hour' <= now() THEN 'SHIPPING'
    WHEN t.outcome <> 'EMPLOYEE' AND t.created_at + t.pickup_h * interval '1 hour' <= now() THEN 'AWAITING_PICKUP'
    WHEN t.created_at + t.confirm_h * interval '1 hour' <= now() THEN 'CONFIRMED'
    ELSE 'PENDING'
  END AS order_status
) st
CROSS JOIN LATERAL (
  SELECT b.account_email FROM sobie_seed_buyers b
  WHERE b.created_at < t.created_at
  ORDER BY -ln(1 - random()) / b.weight
  LIMIT 1
) buyer
CROSS JOIN LATERAL (
  SELECT s.account_email FROM sobie_seed_staff s
  WHERE s.created_at < t.created_at
  ORDER BY -ln(1 - random()) / s.weight
  LIMIT 1
) staff;

-- Mỗi đơn 1–3 dòng (60/30/10%), mỗi dòng 1–3 cái (82/15/3%), chọn biến thể theo trọng số.
INSERT INTO sobie_seed_order_lines (order_code, variant_id, quantity)
SELECT picks.order_code, r.variant_id,
       sum(CASE WHEN picks.quantity_roll < 0.82 THEN 1 WHEN picks.quantity_roll < 0.97 THEN 2 ELSE 3 END)
FROM (
  SELECT g.order_code,
         random() * (SELECT max(range_hi) FROM sobie_seed_sales_ranges) AS pick,
         random() AS quantity_roll
  FROM sobie_seed_generated_orders g
  CROSS JOIN LATERAL generate_series(
    1, CASE WHEN g.line_roll < 0.6 THEN 1 WHEN g.line_roll < 0.9 THEN 2 ELSE 3 END
  ) AS line_no
) picks
JOIN sobie_seed_sales_ranges r ON picks.pick >= r.range_lo AND picks.pick < r.range_hi
GROUP BY picks.order_code, r.variant_id;

CREATE TEMP TABLE sobie_seed_order_prices ON COMMIT DROP AS
SELECT li.order_code, v.variant_key, li.quantity, v.variant_sell_price AS unit_price,
       v.variant_cost_price AS cost_price, active_pp.promotion_key AS product_promotion_key,
       li.quantity * round(v.variant_sell_price * (100 - coalesce(active_pp.product_promotion_discount_percentage, 0)) / 100)
         AS line_subtotal
FROM sobie_seed_order_lines li
JOIN sobie_seed_order_headers h ON h.order_code = li.order_code
JOIN catalog.variant v ON v.variant_id = li.variant_id
LEFT JOIN LATERAL (
  SELECT pp.promotion_key, pp.product_promotion_discount_percentage
  FROM promotion.product_promotion pp
  JOIN promotion.promotion pr ON pr.promotion_key = pp.promotion_key
  JOIN promotion.campaign c ON c.campaign_key = pr.promotion_campaign_key
  WHERE pp.product_promotion_product_key = v.variant_product_key
    AND pr.promotion_status = 'ENABLED'
    AND c.campaign_status = 'ENABLED'
    AND h.created_at >= c.campaign_start_date AND h.created_at < c.campaign_end_date
  ORDER BY pr.promotion_id
  LIMIT 1
) active_pp ON true;

-- Nhập bù hằng tháng đúng lượng hàng đơn trong tháng đang giữ hoặc đã bán, lập 8h sáng ngày 1 của tháng,
-- nên tồn cuối của nhóm bán thường xuyên bằng tồn đầu kỳ.
CREATE TEMP TABLE sobie_seed_restock ON COMMIT DROP AS
SELECT date_trunc('month', h.created_at AT TIME ZONE 'Asia/Ho_Chi_Minh') AS month_local,
       p.variant_key, sum(p.quantity) AS quantity
FROM sobie_seed_order_prices p
JOIN sobie_seed_order_headers h ON h.order_code = p.order_code
WHERE h.order_status IN ('PENDING', 'CONFIRMED', 'AWAITING_PICKUP', 'SHIPPING', 'DELIVERED')
GROUP BY 1, 2;

CREATE TEMP TABLE sobie_seed_restock_receipts ON COMMIT DROP AS
SELECT m.month_local, row_number() OVER (ORDER BY m.month_local) AS receipt_no
FROM (SELECT DISTINCT month_local FROM sobie_seed_restock) m;

INSERT INTO sobie_seed_receipts (receipt_id, supplier_id, status, created_at)
SELECT 'PN-' || lpad((rr.receipt_no + 1)::text, 4, '0'),
       CASE WHEN rr.receipt_no % 3 = 0 THEN 'NCC-0001' ELSE 'NCC-0002' END, 'CONFIRMED',
       (rr.month_local + interval '8 hours') AT TIME ZONE 'Asia/Ho_Chi_Minh'
FROM sobie_seed_restock_receipts rr;

INSERT INTO sobie_seed_receipt_lines (receipt_id, variant_key, quantity, unit_price)
SELECT 'PN-' || lpad((rr.receipt_no + 1)::text, 4, '0'), rs.variant_key, rs.quantity, v.variant_cost_price
FROM sobie_seed_restock rs
JOIN sobie_seed_restock_receipts rr ON rr.month_local = rs.month_local
JOIN catalog.variant v ON v.variant_key = rs.variant_key;

-- Phiếu nháp và phiếu đã hủy không làm đổi tồn kho.
INSERT INTO sobie_seed_receipts (receipt_id, supplier_id, status, created_at)
SELECT 'PN-' || lpad((m.receipt_count + x.k)::text, 4, '0'), x.supplier_id, x.status, now() - x.age
FROM (SELECT count(*) AS receipt_count FROM sobie_seed_receipts) m
CROSS JOIN (VALUES
  (1, 'NCC-0002', 'DRAFT',     interval '2 days'),
  (2, 'NCC-0001', 'CANCELLED', interval '7 days')
) AS x (k, supplier_id, status, age);

INSERT INTO sobie_seed_receipt_lines (receipt_id, variant_key, quantity, unit_price)
SELECT r.receipt_id, v.variant_key, x.quantity, round(v.variant_sell_price * 0.60, -3)
FROM (VALUES ('DRAFT', 'SP-0006-S', 6), ('DRAFT', 'SP-0007-S', 6), ('CANCELLED', 'SP-0008-S', 7))
  AS x (status, variant_id, quantity)
JOIN sobie_seed_receipts r ON r.status = x.status
JOIN catalog.variant v ON v.variant_id = x.variant_id;

INSERT INTO inventory.goods_receipt (
  goods_receipt_id, goods_receipt_final_price, goods_receipt_status, goods_receipt_created_date,
  goods_receipt_supplier_key, goods_receipt_account_key
)
SELECT r.receipt_id, totals.amount, r.status, r.created_at, s.supplier_key, a.account_key
FROM sobie_seed_receipts r
JOIN inventory.supplier s ON s.supplier_id = r.supplier_id
JOIN identity.account a ON a.account_email = 'nhanvien123@gmail.com'
CROSS JOIN LATERAL (
  SELECT sum(li.quantity * li.unit_price) AS amount
  FROM sobie_seed_receipt_lines li WHERE li.receipt_id = r.receipt_id
) totals
ORDER BY r.receipt_id;

INSERT INTO inventory.goods_receipt_detail (
  goods_receipt_detail_goods_receipt_key, goods_receipt_detail_variant_key,
  goods_receipt_detail_quantity, goods_receipt_detail_unit_price, goods_receipt_detail_total_price
)
SELECT r.goods_receipt_key, li.variant_key, li.quantity, li.unit_price, li.quantity * li.unit_price
FROM sobie_seed_receipt_lines li
JOIN inventory.goods_receipt r ON r.goods_receipt_id = li.receipt_id;

-- Tồn kho = tổng phiếu nhập đã xác nhận; giá vốn bình quân làm tròn theo UC-34.
WITH received AS (
  SELECT li.variant_key, sum(li.quantity) AS quantity,
         round(sum(li.quantity * li.unit_price) / sum(li.quantity)) AS cost_price
  FROM sobie_seed_receipt_lines li
  JOIN sobie_seed_receipts r ON r.receipt_id = li.receipt_id
  WHERE r.status = 'CONFIRMED'
  GROUP BY li.variant_key
)
UPDATE catalog.variant v
SET variant_quantity = received.quantity, variant_cost_price = received.cost_price
FROM received WHERE v.variant_key = received.variant_key;

CREATE TEMP TABLE sobie_seed_order_totals ON COMMIT DROP AS
WITH subtotals AS (
  SELECT order_code, sum(line_subtotal) AS subtotal
  FROM sobie_seed_order_prices GROUP BY order_code
)
SELECT h.order_code, h.created_at, s.subtotal,
       applied.code_key, applied.order_promotion_key, coalesce(applied.discount_amount, 0) AS discount_amount
FROM sobie_seed_order_headers h
JOIN subtotals s ON s.order_code = h.order_code
LEFT JOIN LATERAL (
  SELECT cp.promotion_key AS code_key, op.promotion_key AS order_promotion_key,
         round(s.subtotal * coalesce(cp.code_promotion_discount_percentage, op.order_promotion_discount_percentage) / 100)
           AS discount_amount
  FROM promotion.promotion pr
  JOIN promotion.campaign c ON c.campaign_key = pr.promotion_campaign_key
  LEFT JOIN promotion.code_promotion cp ON cp.promotion_key = pr.promotion_key
  LEFT JOIN promotion.order_promotion op ON op.promotion_key = pr.promotion_key
  WHERE (cp.code_promotion_code = h.voucher_code
         OR (op.promotion_key IS NOT NULL AND pr.promotion_id = h.order_promotion_id))
    AND pr.promotion_status = 'ENABLED'
    AND c.campaign_status = 'ENABLED'
    AND h.created_at >= c.campaign_start_date AND h.created_at < c.campaign_end_date
    AND s.subtotal >= coalesce(cp.code_promotion_thresh_price, op.order_promotion_thresh_price)
) applied ON true;

CREATE TEMP TABLE sobie_seed_order_history ON COMMIT DROP AS
SELECT h.order_code, x.from_status, x.to_status, x.source, x.note,
       CASE x.source WHEN 'CUSTOMER' THEN customer.account_key WHEN 'EMPLOYEE' THEN employee.account_key END AS actor_key,
       h.created_at + x.offset_hours * interval '1 hour' AS changed_at
FROM sobie_seed_order_headers h
JOIN identity.account customer ON customer.account_email = h.account_email
JOIN identity.account employee ON employee.account_email = h.employee_email
CROSS JOIN LATERAL (VALUES
  (NULL,              'PENDING',         'CUSTOMER',           NULL, 0::numeric, true),
  ('PENDING',         'CONFIRMED',       'EMPLOYEE',           NULL, h.confirm_h,
    h.order_status NOT IN ('PENDING', 'CANCELLED') OR h.cancellation_source = 'EMPLOYEE'),
  ('CONFIRMED',       'AWAITING_PICKUP', 'EMPLOYEE',           NULL, h.pickup_h,
    h.order_status IN ('AWAITING_PICKUP', 'SHIPPING', 'DELIVERED', 'DELIVERY_FAILED')),
  ('AWAITING_PICKUP', 'SHIPPING',        'SHIPPING_SIMULATOR', NULL, h.ship_h,
    h.order_status IN ('SHIPPING', 'DELIVERED', 'DELIVERY_FAILED')),
  ('SHIPPING',        h.order_status,    'SHIPPING_SIMULATOR', NULL, h.finish_h,
    h.order_status IN ('DELIVERED', 'DELIVERY_FAILED')),
  (CASE WHEN h.cancellation_source = 'EMPLOYEE' THEN 'CONFIRMED' ELSE 'PENDING' END,
    'CANCELLED', h.cancellation_source, h.cancellation_note, h.cancel_h,
    h.order_status = 'CANCELLED')
) AS x (from_status, to_status, source, note, offset_hours, recorded)
WHERE x.recorded;

INSERT INTO ordering."order" (
  order_code, order_account_key, order_payment_key, order_order_promotion_key, order_code_promotion_key,
  order_customer_name, order_customer_phone_number, order_customer_house_number, order_customer_ward,
  order_customer_city, order_discount_amount, order_shipping_fee, order_total_price,
  order_payment_status, order_status, order_created_date, order_updated_date
)
SELECT h.order_code, a.account_key, pay.payment_key, t.order_promotion_key, t.code_key,
       a.account_name, a.account_phone_number, a.account_house_number, a.account_ward, a.account_city,
       t.discount_amount, 12000, t.subtotal - t.discount_amount + 12000,
       CASE WHEN h.order_status = 'DELIVERED' THEN 'PAID' ELSE 'UNPAID' END,
       h.order_status, t.created_at, last_transition.changed_at
FROM sobie_seed_order_headers h
JOIN sobie_seed_order_totals t ON t.order_code = h.order_code
JOIN identity.account a ON a.account_email = h.account_email
JOIN ordering.payment pay ON pay.payment_name = h.payment_method
JOIN (
  SELECT order_code, max(changed_at) AS changed_at FROM sobie_seed_order_history GROUP BY order_code
) last_transition ON last_transition.order_code = h.order_code
ORDER BY t.created_at;

-- _allocate_net_amounts: chia nguyên trước, bù từng đồng theo phần dư giảm dần và variant_key.
WITH shares AS (
  SELECT p.*, t.discount_amount,
         div(p.line_subtotal * t.discount_amount, t.subtotal) AS integer_share,
         mod(p.line_subtotal * t.discount_amount, t.subtotal) AS remainder
  FROM sobie_seed_order_prices p
  JOIN sobie_seed_order_totals t ON t.order_code = p.order_code
), ranked AS (
  SELECT shares.*,
         sum(integer_share) OVER (PARTITION BY order_code) AS allocated,
         row_number() OVER (PARTITION BY order_code ORDER BY remainder DESC, variant_key) AS share_rank
  FROM shares
)
INSERT INTO ordering.order_detail (
  order_detail_order_key, order_detail_variant_key, order_detail_quantity, order_detail_unit_price,
  order_detail_cost_price, order_detail_product_promotion_key, order_detail_net_amount
)
SELECT o.order_key, r.variant_key, r.quantity, r.unit_price, r.cost_price, r.product_promotion_key,
       r.line_subtotal - r.integer_share - CASE WHEN r.share_rank <= r.discount_amount - r.allocated THEN 1 ELSE 0 END
FROM ranked r
JOIN ordering."order" o ON o.order_code = r.order_code;

-- Đơn hủy và giao thất bại đã hoàn tồn, nên chỉ trừ đơn đang giữ hàng hoặc đã giao.
WITH reserved AS (
  SELECT d.order_detail_variant_key AS variant_key, sum(d.order_detail_quantity) AS quantity
  FROM ordering.order_detail d
  JOIN ordering."order" o ON o.order_key = d.order_detail_order_key
  WHERE o.order_status IN ('PENDING', 'CONFIRMED', 'AWAITING_PICKUP', 'SHIPPING', 'DELIVERED')
  GROUP BY d.order_detail_variant_key
)
UPDATE catalog.variant v
SET variant_quantity = v.variant_quantity - r.quantity
FROM reserved r WHERE r.variant_key = v.variant_key;

-- Đơn hủy trả lượt; KM theo sản phẩm không có lượt sử dụng riêng, nhưng cả giảm SP + HĐ/Voucher đều tính vào hạn mức chiến dịch.
WITH used AS (
  SELECT coalesce(order_code_promotion_key, order_order_promotion_key) AS promotion_key, count(*) AS amount
  FROM ordering."order"
  WHERE order_status <> 'CANCELLED'
    AND coalesce(order_code_promotion_key, order_order_promotion_key) IS NOT NULL
  GROUP BY coalesce(order_code_promotion_key, order_order_promotion_key)
)
UPDATE promotion.promotion pr SET promotion_used_amount = used.amount
FROM used WHERE used.promotion_key = pr.promotion_key;

WITH campaign_spends AS (
  SELECT pr.promotion_campaign_key AS campaign_key, sum(o.order_discount_amount) AS spend
  FROM ordering."order" o
  JOIN promotion.promotion pr
    ON pr.promotion_key = coalesce(o.order_code_promotion_key, o.order_order_promotion_key)
  WHERE o.order_status <> 'CANCELLED' AND o.order_discount_amount > 0
  GROUP BY pr.promotion_campaign_key
  UNION ALL
  SELECT pr.promotion_campaign_key AS campaign_key,
         sum(
           (d.order_detail_unit_price
            - round(d.order_detail_unit_price * (100 - pp.product_promotion_discount_percentage) / 100))
           * d.order_detail_quantity
         ) AS spend
  FROM ordering.order_detail d
  JOIN ordering."order" o ON o.order_key = d.order_detail_order_key
  JOIN promotion.product_promotion pp ON pp.promotion_key = d.order_detail_product_promotion_key
  JOIN promotion.promotion pr ON pr.promotion_key = pp.promotion_key
  WHERE o.order_status <> 'CANCELLED'
  GROUP BY pr.promotion_campaign_key
), campaign_totals AS (
  SELECT campaign_key, sum(spend) AS total_used
  FROM campaign_spends
  GROUP BY campaign_key
)
UPDATE promotion.campaign c
SET campaign_used_amount = ct.total_used
FROM campaign_totals ct
WHERE ct.campaign_key = c.campaign_key;

INSERT INTO ordering.order_status_history (
  order_status_history_order_key, order_status_history_from_value, order_status_history_to_value,
  order_status_history_source, order_status_history_note, order_status_history_changed_by_key,
  order_status_history_changed_time
)
SELECT o.order_key, h.from_status, h.to_status, h.source, h.note, h.actor_key, h.changed_at
FROM sobie_seed_order_history h
JOIN ordering."order" o ON o.order_code = h.order_code;

INSERT INTO payment.bank_transaction (
  bank_transaction_provider_id, bank_transaction_amount, bank_transaction_content,
  bank_transaction_time, bank_transaction_received_time, bank_transaction_match_status, bank_transaction_order_key
)
SELECT 'SEED-' || o.order_code, o.order_total_price, 'SOBIE' || o.order_code,
       o.order_created_date + interval '15 minutes', o.order_created_date + interval '15 minutes', 'MATCHED', o.order_key
FROM ordering."order" o WHERE o.order_code = 'S5D00011';

-- Cập nhật thống kê sau khi chèn hàng loạt để planner không chọn nested loop cho hàng nghìn đơn.
ANALYZE ordering."order";
ANALYZE ordering.order_detail;
ANALYZE catalog.gallery;

-- Snapshot theo ordering.service cho mọi đơn DELIVERED.
WITH invoice_items AS (
  SELECT d.order_detail_order_key AS order_key, d.order_detail_variant_key AS variant_key,
         p.product_name, v.variant_id, s.size_name, d.order_detail_quantity AS quantity,
         (SELECT g.gallery_url FROM catalog.gallery g WHERE g.gallery_product_key = p.product_key
          ORDER BY g.gallery_order_no, g.gallery_key LIMIT 1) AS image_url,
         d.order_detail_unit_price AS unit_price,
         round(d.order_detail_unit_price * (100 - coalesce(pp.product_promotion_discount_percentage, 0)) / 100)
           AS discounted_unit_price
  FROM ordering.order_detail d
  JOIN catalog.variant v ON v.variant_key = d.order_detail_variant_key
  JOIN catalog.product p ON p.product_key = v.variant_product_key
  JOIN catalog.size s ON s.size_key = v.variant_size_key
  LEFT JOIN promotion.product_promotion pp ON pp.promotion_key = d.order_detail_product_promotion_key
), invoice_totals AS (
  SELECT order_key, sum(unit_price * quantity) AS subtotal,
         sum((unit_price - discounted_unit_price) * quantity) AS product_discount,
         jsonb_agg(jsonb_build_object(
           'product_name', product_name, 'variant_id', variant_id, 'color', NULL, 'size', size_name,
           'image_url', image_url, 'unit_price', unit_price, 'discounted_unit_price', discounted_unit_price,
           'quantity', quantity, 'discount_amount', (unit_price - discounted_unit_price) * quantity
         ) ORDER BY variant_key) AS items
  FROM invoice_items GROUP BY order_key
)
INSERT INTO ordering.invoice (invoice_id, invoice_order_key, invoice_created_date, invoice_snapshot_json)
SELECT 'HD-' || o.order_code, o.order_key, o.order_updated_date,
       jsonb_build_object(
         'order_code', o.order_code,
         'created_at', to_char(o.order_updated_date AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS.US') || '+00:00',
         'items', t.items, 'subtotal', t.subtotal, 'product_discount', t.product_discount,
         'order_discount', o.order_discount_amount, 'shipping_fee', o.order_shipping_fee,
         'total_payment', o.order_total_price, 'payment_method', pay.payment_name,
         'payment_status', CASE
           WHEN pay.payment_name = 'COD' OR o.order_payment_status = 'PAID' THEN 'PAID'
           ELSE o.order_payment_status
         END,
         'customer', jsonb_build_object(
           'name', o.order_customer_name, 'phone', o.order_customer_phone_number, 'email', a.account_email,
           'address', concat_ws(', ', o.order_customer_house_number, o.order_customer_ward, o.order_customer_city)
         )
       )
FROM ordering."order" o
JOIN invoice_totals t ON t.order_key = o.order_key
JOIN identity.account a ON a.account_key = o.order_account_key
JOIN ordering.payment pay ON pay.payment_key = o.order_payment_key
WHERE o.order_status = 'DELIVERED';

INSERT INTO catalog.collection
  (collection_name, collection_banner_image_url, collection_banner_description, collection_home_order_no)
VALUES
  ('Seaside Holidays', '/static/images/collections/seaside-holidays.webp',
    'Đồ bơi kín đáo, chống nắng cho những ngày nghỉ dưỡng bên biển.', 1),
  ('So Hot', '/static/images/collections/so-hot.jpg',
    'Bikini và monokini họa tiết caro rực rỡ cho mùa hè sôi động.', 2),
  ('LANE', '/static/images/collections/lane.jpg',
    'Đồ bơi tập luyện chuyên nghiệp, ôm gọn và bền màu trong hồ bơi.', 3),
  ('Ocean', '/static/images/collections/ocean.jpg',
    'Wetsuit giữ nhiệt cho lặn biển và chèo SUP ngày gió lạnh.', 4),
  ('Sibling', '/static/images/collections/sibling.png',
    'Đồ bơi cho bé và cả nhà cùng vui đùa dưới nước.', 5),
  ('Chubby', '/static/images/collections/chubby.png',
    'Thiết kế tôn dáng, thoải mái cho mọi vóc người.', NULL),
  ('Phụ kiện đi biển', '/static/images/collections/phu-kien-di-bien.png',
    'Kính bơi, nón bơi và phụ kiện cần có cho mỗi chuyến đi biển.', NULL);

INSERT INTO catalog.product_collection (product_collection_product_key, product_collection_collection_key)
SELECT p.product_key, c.collection_key
FROM catalog.product p
JOIN catalog.gender g ON g.gender_key = p.product_gender_key
JOIN catalog.category cat ON cat.category_key = p.product_category_key
JOIN catalog.collection c ON CASE c.collection_name
  WHEN 'Seaside Holidays' THEN g.gender_name IN ('Nữ', 'Nam') AND p.product_name ILIKE '% Sea %'
  WHEN 'So Hot' THEN p.product_name ILIKE '%Hot%'
  WHEN 'LANE' THEN p.product_name ILIKE '%LANE%'
  WHEN 'Ocean' THEN cat.category_name = 'Wetsuit' AND g.gender_name IN ('Nữ', 'Nam') AND p.product_name ILIKE '%Ocean%'
  WHEN 'Sibling' THEN p.product_id IN (
    'SP-0073', 'SP-0074', 'SP-0075', 'SP-0076', 'SP-0077', 'SP-0078', 'SP-0079',
    'SP-0080', 'SP-0081', 'SP-0082', 'SP-0083', 'SP-0084', 'SP-0085', 'SP-0087',
    'SP-0088', 'SP-0089', 'SP-0090', 'SP-0091', 'SP-0092', 'SP-0093', 'SP-0094',
    'SP-0095', 'SP-0096', 'SP-0097', 'SP-0098', 'SP-0099', 'SP-0100', 'SP-0101',
    'SP-0102'
  )
  WHEN 'Phụ kiện đi biển' THEN cat.category_name IN ('Nón bơi', 'Nón chống nắng', 'Kính bơi', 'Túi & balo')
    AND p.product_name ILIKE ANY (ARRAY['%nón%', '%kính%', '%túi%'])
  WHEN 'Hè 2026' THEN g.gender_name = 'Nữ'
    AND p.product_name ILIKE ANY (ARRAY['%bikini%', '%monokini%'])
  WHEN 'Demo' THEN p.product_id IN ('SP-0045', 'SP-0046', 'SP-0047', 'SP-0048', 'SP-0049', 'SP-0054', 'SP-0059')
  ELSE false
END
WHERE p.product_status = 'ACTIVE'
ON CONFLICT DO NOTHING;

-- Kiểm tra size seed theo cùng tập bất biến trong catalog/_hard_code_value.py.
DO $$
BEGIN
  IF EXISTS (
    SELECT 1
    FROM catalog.variant v
    JOIN catalog.size s ON s.size_key = v.variant_size_key
    JOIN catalog.product p ON p.product_key = v.variant_product_key
    JOIN catalog.category c ON c.category_key = p.product_category_key
    WHERE NOT CASE c.category_size_type
      WHEN 'APPAREL' THEN s.size_name IN ('XS', 'S', 'M', 'L', 'XL', '2XL', '3XL', '4XL')
      WHEN 'SHOES' THEN s.size_name IN ('36', '37', '38', '39', '40', '41', '42', '43', '44')
      WHEN 'FREE' THEN s.size_name = 'Free size'
      ELSE false
    END
  ) THEN
    RAISE EXCEPTION 'Seed có biến thể với size không thuộc loại size của danh mục';
  END IF;
END;
$$;

COMMIT;
