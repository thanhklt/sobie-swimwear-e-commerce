# Kế hoạch triển khai Frontend (theo website mẫu)

> Phụ thuộc: `docs/ui-analysis.md`, `docs/frontend-structure.md`  
> **Không viết source code Frontend mới cho đến khi developer xác nhận.**

## 1. Mục tiêu giai đoạn sau duyệt

Tái tạo giao diện storefront **giống mẫu** `booth-nag-starlet.ngrok-free.dev` (và mockup nội bộ nếu còn lệch), dùng mock data, không làm Backend nghiệp vụ UC-09 đầy đủ, không thêm chức năng ngoài phạm vi.

Phạm vi ưu tiên đề xuất cho lần triển khai đầu: **layout storefront + trang chủ (+ giữ/khớp auth đã có)**.

## 2. Giả định chờ duyệt `[GD]`

Trước khi code, cần developer chốt:

| ID | Câu hỏi | Gợi ý mặc định |
|---|---|---|
| GD-FE-01 | Stack: SSR Jinja (A) hay SPA riêng (B)? | **A** — khớp mẫu & BR |
| GD-FE-02 | Tiêu đề khối sản phẩm 2: “Khám phá thêm” (live) hay “Hàng mới/Mới cập bến” (UC-09)? | Bám **live mẫu** khi tái tạo UI; map data “new arrivals” bên dưới |
| GD-FE-03 | Nhãn 4 ô danh mục theo live hay theo mockup cũ? | Bám **live** |
| GD-FE-04 | Giữ hero / Resort Essentials / HE2026 tĩnh trên UI? | Có (nội dung marketing tĩnh), không coi là “banner CMS” |
| GD-FE-05 | Chấm màu trên ProductCard? | Có — theo mẫu |
| GD-FE-06 | Có cần `GET /api/v1/catalog/home` JSON song song HTML ngay không? | Chưa — chỉ HTML + mock service; JSON khi cần SPA/UC-09 API |
| GD-FE-07 | Font Google CDN hay tự host? | Giữ CDN như mẫu |
| GD-FE-08 | Ảnh: chỉ dùng file đã có trên mẫu/repo? | Có |
| GD-FE-09 | Branch/workspace hiện tại chưa có đủ file catalog home — lấy từ nhánh/commit mẫu (`feature/identity` / commit trang chủ) hay viết lại từ CSS? | Ưu tiên **đồng bộ từ mã mẫu đã khớp visual**, tránh viết lại lệch |

## 3. Thứ tự triển khai đề xuất

### Phase 0 — Chốt & chuẩn bị (không code UI)

1. Developer duyệt 3 docs + bảng `[GD]`.
2. Xác nhận phạm vi: chỉ Home (+ auth nếu cần chỉnh), hay cả category/detail.
3. Inventories ảnh được phép; liệt kê path `/static/images/...`.

### Phase 1 — Design system & layout dùng chung

**Thứ tự:**

1. `storefront.css` tokens + utilities (wrap, icon, button, logo) — **copy trung thành từ mẫu**.
2. Partials: `icons.html`, `header.html`, `footer.html`.
3. `storefront.html` layout (fonts + CSS + header/footer slots).
4. `config/store.py` + filter `vnd` (int VND, dấu `.`, ký hiệu `₫`, không `float`).

**Done when:** trang skeleton (header/footer trống giữa) khớp mẫu ở 1440px và 390px.

### Phase 2 — Trang chủ (mock)

1. Schemas `HomePage` / `HomeProductCard` / …
2. `home_sample.py` (hoặc sync data live hiện tại làm mock cố định).
3. `service.get_home_page()` → sample.
4. `home.html` + `product_card.html` theo đúng thứ tự khối trong `ui-analysis.md`.
5. Router `GET /` HTML + `Cache-Control: private, no-cache`; giữ nhánh JSON welcome nếu vẫn cần cho API client.
6. Sequence: `docs/sequence/catalog/get-home.md` (đã có / cập nhật nếu lệch).

**Done when:** so khớp từng khối với screenshot mẫu (hero → benefits → categories → 2 product grids → collection → coupon → footer).

### Phase 3 — Auth visual (nếu còn lệch)

1. Đảm bảo login/register dùng cùng header/footer + `storefront-auth.css`.
2. Không thêm luồng quên mật khẩu thật (BR: nút no-op).
3. Giữ stepper đăng ký 3 bước như mẫu.

### Phase 4 — Trang tiếp theo (sau Home, khi dev yêu cầu)

Thứ tự gợi ý theo dependency UC + tái sử dụng ProductCard:

1. Category / search listing (UC-10, UC-11)  
2. Product detail (UC-12)  
3. Info pages (UC-13)  
4. Cart / wishlist chrome (UC-18, UC-38) — nối link header  
5. Checkout / orders (ordering) — **không** làm Backend mới trong task UI thuần  

Mỗi trang: mock service → template → sequence docs.

### Phase 5 — Chỗ gắn REST / dữ liệu thật (không làm trong “UI thuần”)

1. Thay `home_sample` bằng UC-09 service thật (reporting/promotion/inventory + Redis).
2. (Tuỳ chọn) Expose JSON cùng DTO.
3. Test AC map `tests/catalog/test_uc09_...`.

## 4. Checklist tái tạo visual (Home)

- [ ] Hotline + Zalo top bar  
- [ ] Logo SOBIE + nav 5 mục + underline lime active  
- [ ] Search pill + 3 icon actions + account dropdown  
- [ ] Hero ảnh, H1 italic, CTA lime  
- [ ] Benefits 3 cột nền lime  
- [ ] 4 category tiles  
- [ ] Section bán chạy + ProductCard (badge/giá/chấm màu/CTA)  
- [ ] Section thứ 2 + card small  
- [ ] Collection clip-path + eyebrow + H2 lime  
- [ ] Coupon HE2026  
- [ ] Footer navy + payments COD/QR  
- [ ] Responsive ≤1023 / ≤639 không tràn ngang  
- [ ] Chỉ dùng ảnh được phép  

## 5. Mock data

- Nguồn tạm: `home_sample` (hoặc snapshot từ live hiện tại).
- Tiền: `int` VND; KM tính `Decimal` + `ROUND_HALF_UP`.
- Link chưa có trang: `#` hoặc path dự kiến (`/search`, …) — không bịa Backend.
- Ẩn khối khi list rỗng (`{% if %}`) — khớp UC-09 AC ẩn khối.

## 6. Kiểm chứng trước khi xin commit

1. So screenshot 1440px & 390px với mẫu (từng section).  
2. CSS/fonts/ảnh local 200.  
3. Không thêm dependency UI lạ.  
4. Không commit/push trừ khi developer yêu cầu.  
5. Test AC UC chỉ khi phạm vi là UC đầy đủ; kiểm code UI tạm để `.artifact/` nếu cần.

## 7. Rủi ro & lệch thông tin

| Rủi ro | Xử lý |
|---|---|
| Ngrok tắt / Accept JSON nhầm tưởng “không có UI” | Luôn mở bằng trình duyệt hoặc `Accept: text/html` |
| Branch hiện tại thiếu file home | Đồng bộ từ nhánh/commit mẫu — hỏi GD-FE-09 |
| Spec UC-09 ≠ bố cục mẫu (banner, chấm màu, tên section) | Báo lệch; UI bám mẫu cho đến khi spec cập nhật |
| Tự “cải tiến” UI | Cấm — chỉ clone |

## 8. Kết quả chờ developer

Sau khi duyệt docs này, bước tiếp theo:

1. Trả lời bảng `[GD]` (mục 2).  
2. Xác nhận phạm vi Phase 1–2 (hay rộng hơn).  
3. Agent mới được phép viết/chỉnh source Frontend theo plan.

**Không triển khai code ở turn này.**
