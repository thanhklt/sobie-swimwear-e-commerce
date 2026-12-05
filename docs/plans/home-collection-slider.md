# Plan — Ảnh mới cho bộ sưu tập Demo và tự chuyển slide sau 5 giây (lượt I)

Ngày 04/12/2026. Trạng thái: **dev đã duyệt theo đề xuất (04/12/2026)**: GD-1 đến GD-9 chốt theo phương án đề xuất trong mục "Câu hỏi mở". Riêng phần cập nhật UC-09 trên Drive ở GD-9 chưa chốt ai làm.

## Dev báo

Dev gửi ảnh chụp khối "BỘ SƯU TẬP / DEMO" trên trang chủ: ảnh người mẫu áo bơi xanh rêu bên trái, nền navy bên phải, nút "Khám phá bộ sưu tập", bên dưới có 2 chấm và mũi tên ← →. Dev yêu cầu: "Hãy kêu codex tạo hình khác cho bộ sưu tập Demo và tự động slide sau 5s".

## Đã kiểm tra

1. **Ảnh hiện tại** (`app/static/images/collections/`):
   - `demo.jpg` trùng từng byte với `app/static/images/home/cat-one-piece.jpg`. Ảnh dọc 1086×1448: người mẫu áo một mảnh xanh rêu, đứng cạnh đá ven biển.
   - `he-2026.jpg` trùng từng byte với `app/static/images/home/collection-resort.jpg`. Ảnh ngang 1536×1024: người mẫu áo một mảnh xanh rêu nằm bên hồ bơi.
   - Vì vậy 2 slide trông gần như nhau. Hai ảnh `home/*` còn được dùng ở menu header, trang Giới thiệu, Khuyến mãi và Bàn giao, nên **không được đụng** tới.
   - Theo `docs/plans/home-page-ui.md`, các ảnh này được sinh bằng image generation, không phải ảnh có bản quyền bên ngoài.
2. **Dữ liệu**: `infra/postgres/seed.sql` dòng 77 lưu đường dẫn `/static/images/collections/demo.jpg`. Redis (`catalog:*`) chỉ cache đường dẫn, không cache nội dung ảnh.
3. **Template** `app/modules/catalog/templates/home.html` dòng 80–112:
   - Mọi banner dùng `<img ... width="1536" height="1024">`. Ảnh Demo hiện là ảnh dọc nên không khớp tỉ lệ khai báo.
   - Script `home-carousel.js` chỉ được nạp khi có từ 2 banner.
4. **CSS** `app/static/css/storefront.css` dòng 696–790:
   - Desktop: ô ảnh rộng 56%, cao `clamp(265px, 31vw, 436px)`, `object-fit: cover`. Mép phải bị cắt chéo, ở đáy chỉ còn 81% chiều rộng.
   - Từ ≤ 900px: ảnh xếp trên nội dung, tỉ lệ 3:2.
   - Đổi slide hiện là ẩn/hiện tức thì, không có hiệu ứng.
5. **JS** `app/static/js/home-carousel.js`:
   - Đã có ←/→, chấm, phím mũi tên và vòng lặp (`(index + n) % n`).
   - Vùng `aria-live` đọc tên slide mỗi lần đổi.
   - Chưa có tự chuyển.
6. **Lệch spec**: UC-09 Main 3 chỉ ghi "Từ hai banner trở lên, hiển thị nút trước/sau và chấm vị trí trong khung trượt điều khiển được bằng bàn phím". Spec chưa có tự chuyển slide. AC-16 và AC-26 không đổi.
7. **Codex** (`codex-cli 0.170.0`): tính năng `image_generation` đang bật, có skill hệ thống `imagegen` với công cụ `image_gen` tích hợp. Công cụ này không cần `OPENAI_API_KEY`.
   - Máy không có Pillow, ImageMagick hay ffmpeg. Codex đổi PNG sang JPEG bằng `System.Drawing` của Windows PowerShell 5.1, không cài thêm gì.

## Thiết kế

### 1. Ảnh mới cho bộ sưu tập Demo

- [GD-1] Codex **sinh ảnh mới** bằng `image_gen` tích hợp, theo cách các ảnh hiện có đã được làm. Không lấy ảnh có sẵn trong repo, vì ảnh nào cũng đã dùng ở chỗ khác hoặc giống slide Hè 2026.
- [GD-2] **Ghi đè** `app/static/images/collections/demo.jpg`, giữ nguyên đường dẫn:
  - Không sửa `seed.sql`, không phải tạo lại DB và không xóa Redis.
  - `StaticFiles` trả ETag/Last-Modified nên trình duyệt sẽ tải lại ảnh mới.
  - `home/cat-one-piece.jpg` giữ nguyên.
- Thông số file: JPEG ngang **1536×1024** (3:2), khớp `width`/`height` trong template và tỉ lệ ô ảnh trên mobile. Dung lượng < 400KB, như quy ước ở `home-page-ui.md`.
- [GD-3] Nội dung ảnh, phải khác rõ ảnh Hè 2026 (áo xanh rêu, bể bơi):
  - Ảnh chụp thật, ánh sáng tự nhiên, cùng phong cách biên tập thời trang với các ảnh hiện có.
  - Một người mẫu nữ trưởng thành mặc **đồ bơi hai mảnh màu san hô/cam đất**, đứng trên bãi cát gần mép sóng biển, trời xanh, nắng chiều.
  - Không có chữ, logo hay hình mờ. Không giống người nổi tiếng hay người thật cụ thể. Trang phục kín đáo như các ảnh hiện có.
  - Bố cục: người mẫu nằm trong khoảng 15–60% bề ngang, tính từ trái. Phần phải ảnh là nền biển/cát, vì góc dưới bên phải bị cắt chéo. Đầu không sát mép trên, vì khung desktop cắt bớt chiều cao do `cover`.
- Mô tả `alt` giữ nguyên tên bộ sưu tập ("Demo"), lấy từ `service.py` dòng 297. Không đổi.
- Nếu `image_gen` tích hợp lỗi hoặc không có, Codex **dừng phần ảnh và báo lại**. Codex không chuyển sang CLI dùng `OPENAI_API_KEY`, không lấy ảnh từ Internet.

### 2. Tự chuyển slide sau 5 giây (`app/static/js/home-carousel.js`)

Chỉ sửa file này. Template, CSS và server không đổi.

- Cứ 5000 ms thì chuyển sang slide kế tiếp. Hết slide cuối thì quay về slide đầu, dùng `show(current + 1)` sẵn có.
- [GD-4] **Tạm dừng** khi:
  - con trỏ chuột nằm trên khung trượt (`pointerenter`/`pointerleave`, chỉ với `pointerType === 'mouse'`);
  - focus nằm trong khung trượt (`focusin`/`focusout`, kiểm `relatedTarget`);
  - tab bị ẩn (`visibilitychange`).

  Hết các lý do trên thì chạy lại đủ 5 giây.
- [GD-5] Khi bấm ←/→, bấm chấm hoặc dùng phím mũi tên: đếm lại 5 giây từ đầu.
- [GD-6] Tôn trọng `prefers-reduced-motion: reduce`: không tự chuyển, các nút vẫn hoạt động. Theo dõi `change` của `matchMedia` để bật/tắt ngay khi người dùng đổi cài đặt.
- [GD-7] Tự chuyển **không cập nhật** vùng `aria-live`, để trình đọc màn hình không đọc tên slide mỗi 5 giây. Chuyển bằng tay vẫn đọc như hiện tại. Tự chuyển cũng không di chuyển focus.
- [GD-8] Không thêm nút Tạm dừng/Phát, giữ đúng giao diện trong ảnh dev gửi. WCAG 2.2.2 yêu cầu có cách tạm dừng nội dung tự chuyển dài hơn 5 giây; ở đây chỉ có cách dừng bằng hover/focus và giảm chuyển động. Xem câu hỏi mở.
- Đổi slide vẫn tức thì như hiện tại, không thêm hiệu ứng trượt.
- Dùng một `setTimeout` đặt lại sau mỗi lần đổi slide, không dùng `setInterval`, để khi bấm tay không bị nhảy 2 slide liền.

### 3. Tài liệu

- [GD-9] UC-09 Main 3: thêm "tự chuyển sang banner kế tiếp sau mỗi 5 giây, tạm dừng khi rê chuột hoặc focus vào khung trượt, không tự chuyển khi người dùng bật giảm chuyển động". Thêm một dòng History ngày 04/12/2026. Không thêm AC mới.
- Sequence `docs/sequence/catalog/get-home.md` **không đổi**, vì endpoint không đổi logic. Việc tự chuyển chạy hoàn toàn trên trình duyệt.

## Test

- Không thêm test pytest. Tự chuyển là hành vi JS phía trình duyệt, và UC-09 không thêm AC mới (GD-9).
- Hồi quy: `poetry run pytest -q tests`, mốc 118 passed, 0 failed, 208 lỗi do thiếu `UC01_TEST_DATABASE_URL`. Kèm `poetry run python -c "import app.main"`.
- Claude kiểm tay trên trình duyệt, server worktree chạy ở cổng 8001, desktop 1280px và mobile 375px:
  - Ảnh Demo mới hiện đúng, không méo, người mẫu không bị cắt chéo.
  - Khoảng 5 giây thì tự sang Hè 2026, rồi vòng lại Demo.
  - ←/→ và chấm vẫn chạy, và bộ đếm được đặt lại sau mỗi lần bấm.
  - Rê chuột hoặc focus vào khung thì dừng.
  - Bật giảm chuyển động (giả lập `prefers-reduced-motion`) thì không tự chuyển.
  - Console không có lỗi.

## Ràng buộc cho Codex

- KHÔNG dùng skill superpowers và gitnexus (kể cả MCP gitnexus).
- KHÔNG git commit, push, đổi nhánh, reset hay stash.
- KHÔNG reset DB/Docker. KHÔNG sửa `pyproject.toml`/`poetry.lock`, không thêm thư viện.
- Phạm vi tối thiểu: chỉ `app/static/images/collections/demo.jpg`, `app/static/js/home-carousel.js` và `specs/use-cases/catalog/UC-09-view-home-page.md`. Giữ kiểu xuống dòng của file.
- File tạm (PNG gốc, script đổi định dạng) để ngoài repo.

## Kết quả (04/12/2026)

- Codex sinh ảnh 1 lần: hai mảnh san hô, bãi biển, người mẫu lệch trái. JPEG 1536×1024, 145KB, ghi đè `demo.jpg`.
- Codex sửa `home-carousel.js` (+37/−2) và UC-09 (Main 3, History v14). Giữ CRLF.
- `import app.main` chạy được. `pytest -q tests`: 118 passed, 0 failed, 31 skipped, 208 lỗi do thiếu `UC01_TEST_DATABASE_URL` (đúng mốc).
- Claude kiểm trên trình duyệt ở cổng 8001, desktop 1280px và mobile 375px. Các mục sau đều đạt:
  - Ảnh mới hiện đúng, không méo, không tràn ngang.
  - Tự chuyển sau khoảng 5 giây và quay vòng.
  - ←/→ và chấm hoạt động, bộ đếm đặt lại về 5 giây.
  - Rê chuột hoặc focus bằng bàn phím thì dừng, rời ra thì chạy lại.
  - Giả lập `reduced-motion` thì không tự chuyển, các nút vẫn chạy.
  - Tự chuyển không cập nhật `aria-live`.
  - Console chỉ có lỗi `favicon.ico` 404, có từ trước.
- **Phát sinh (GD-10)**: bấm chuột (hoặc chạm trên mobile) vào ←/→ hoặc chấm thì nút giữ focus. Khung trượt vì vậy dừng hẳn, cho tới khi người dùng bấm ra ngoài.
  - Đề xuất: chỉ dừng khi focus đến từ bàn phím. Trong `focusin`, bỏ qua nếu `event.target` không khớp `:focus-visible`. Sửa 1 dòng trong `home-carousel.js`.

## Câu hỏi mở

- [GD-10] **Dev chốt 04/12/2026: có, sửa theo đề xuất.** Codex đã sửa:
  - `focusin` và giá trị khởi tạo chỉ tính focus `:focus-visible`.
  - UC-09 Main 3 đổi thành "focus bằng bàn phím".

  Pytest vẫn đúng mốc. Claude kiểm lại:
  - Bấm chuột vào ←/→ hoặc chấm rồi rời chuột: tự chuyển sau khoảng 5,04 giây.
  - Phím mũi tên hoặc Tab vào khung: dừng.
  - Blur ra ngoài: chạy lại. Sau khi bấm chuột hoặc chạm vào ←/→ hoặc chấm, khung trượt có tiếp tục tự chuyển sau 5 giây không? Đề xuất: có, chỉ dừng khi focus đến từ bàn phím.

- [GD-1] "Tạo hình khác": Codex sinh ảnh mới bằng AI (đề xuất), hay bạn muốn dùng một ảnh có sẵn / ảnh bạn cung cấp? Ảnh do AI sinh, không lấy từ Internet, nên không vướng bản quyền bên thứ ba.
- [GD-2] Ghi đè `demo.jpg`, giữ đường dẫn, không đụng `seed.sql` và DB (đề xuất)? Hay tạo file mới (ví dụ `demo-v2.jpg`) và sửa `seed.sql`? Cách sau phải tạo lại DB dev, tức là xóa dữ liệu.
- [GD-3] Nội dung ảnh: đồ bơi hai mảnh san hô/cam đất trên bãi biển nắng chiều (đề xuất), hay bạn muốn màu, kiểu đồ bơi hoặc bối cảnh khác?
- [GD-4] Tạm dừng khi rê chuột hoặc focus vào khung trượt và khi tab bị ẩn (đề xuất)?
- [GD-5] Bấm ←/→ hoặc chấm thì đếm lại 5 giây từ đầu (đề xuất)?
- [GD-6] Không tự chuyển khi người dùng bật giảm chuyển động (`prefers-reduced-motion`) (đề xuất)?
- [GD-7] Tự chuyển không đọc tên slide cho trình đọc màn hình (đề xuất)?
- [GD-8] Không thêm nút Tạm dừng (đề xuất, giữ giao diện hiện tại)? Hay thêm nút ⏸ nhỏ vào hàng ← • • → để đáp ứng đủ WCAG 2.2.2?
- [GD-9] Cập nhật UC-09 Main 3 và History cho việc tự chuyển, không thêm AC (đề xuất)? Spec hiện chưa nhắc tới tự chuyển. Nếu bản trên Drive cũng cần đổi, bạn tự cập nhật hay để mình soạn?
