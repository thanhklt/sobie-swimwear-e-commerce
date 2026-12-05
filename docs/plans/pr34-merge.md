# Plan: Sửa và merge PR #34 (Tổng quan nhân viên, bảng thống kê, seed Top 10) [GD]

> Trạng thái: **dev đã duyệt 05/12/2026 (chat)**: S1 + T1, sau lượt Codex 1 **dev đổi T1 → T2** ("Đổi sang T2, giữ 200") vì T1 trái
> hợp đồng API v2.5 mục I21; Q3 → (c) giao Codex thực thi (chạy Fast mode
> `service_tier="priority"`) và Codex chạy cả phần test; Q5 → Claude đã seed lại `sobieDB` từ `main` ngày 05/12/2026 (bản sao lưu
> `.artifact/db-backup/sobieDB-2026-12-05-before-reseed.dump`, đã xóa 4 khóa cache Redis cũ). Q4 hỏi lại lúc merge.
> Mọi commit, push, merge vẫn chờ dev cho phép từng bước.
> PR: https://github.com/thanhklt/sobie-swimwear-e-commerce/pull/34, nhánh `feature/tong_quan_nhan_vien` (cùng repo, tác giả BonM2),
> 1 commit `202131b`. Review đã đăng: https://github.com/thanhklt/sobie-swimwear-e-commerce/pull/34#pullrequestreview-6202147276

## Goal

1. PR #34 merge vào `main` mà không làm hỏng UC-09 (khối "Bán chạy trong tuần") và UC-37 (dashboard kỳ mặc định).
2. Nhân viên đăng nhập portal vào thẳng tab Tổng quan bán hàng (UC-02 AC-3), không có màn "Đang tải…", skip link không chết.
3. Giữ phần sửa bảng `statistics.css` của PR.
4. Test UC-02 kiểm đúng AC-3 và pass trên DB `uc01test`.

## Hiện trạng (05/12/2026)

- Nhánh PR gốc `8abc207`, chậm `main` 7 commit. `git merge-tree` **không có conflict**. Sau merge, seed dùng email mới
  `nhanvien123@gmail.com` / `khachhang123@gmail.com` của `main` (mô tả PR còn ghi `employee@gmail.com`).
- GitHub: `MERGEABLE`, `CLEAN`, không có CI. Tác giả chưa phản hồi review.
- Pytest UC-02 chưa ai chạy: máy dev không có DB `uc01test` (container `postgres` cổng 5433 chỉ có `sobieDB`).

| # | Mức | File | Vấn đề |
|---|---|---|---|
| P1 | chặn | `infra/postgres/seed.sql` | Neo ngày cứng `TIMESTAMPTZ '2026-11-30 14:00:00+07'` (đơn mẫu + phiếu nhập `PN-0002`): từ ~06/12/2026 seed lại thì khối bán chạy 168 giờ của trang chủ rỗng; dashboard kỳ mặc định (tháng hiện tại) rỗng; đơn/phiếu nhập có ngày trước ngày tạo tài khoản (`now() - 240h`); ghi chú "Dùng mốc tương đối…" sai. |
| P2 | nên sửa | `identity/templates/admin/overview.html` | Chép lặp 2 CSS + 2 JS của `reporting/_layout.html`; nạp dashboard bằng request HTMX thứ hai. |
| P3 | nên sửa | như trên | Skip link trỏ `#portal-content`, mất sau khi swap. |
| P4 | nên sửa | `tests/identity/test_uc02_login.py` | Chỉ kiểm chữ tạm "Tổng quan Nhân viên". |
| P5 | nhỏ | như P2 | Request nạp lỗi → "Đang tải…" đứng mãi. |
| P6 | nhỏ | `docs/sequence/identity/get-admin.md` | Chưa thể hiện bước nạp dashboard. |

## Câu hỏi cần dev chốt

- **Q1 `[GD]` Cách sửa seed (P1).**
  - **S1 (đề xuất):** bỏ mốc cứng, trả về `now()` ở cả 2 chỗ; giữ 6 đơn mới nhưng đổi `age_hours` của D3M00015 từ 180 → 150 để cả 10
    sản phẩm có đơn giao thành công trong 168 giờ. Kết quả: trang chủ luôn có khối bán chạy; dashboard kỳ "7 ngày trước" luôn đủ Top 10;
    kỳ mặc định (tháng hiện tại) đủ Top 10 khi seed sau ngày 7 của tháng, đầu tháng thì một phần đơn rơi sang tháng trước.
  - **S2:** giữ nhóm đơn hiện có theo `now()`, thêm một nhóm đơn riêng neo theo đầu tháng trước
    (`date_trunc('month', now() AT TIME ZONE 'Asia/Ho_Chi_Minh') AT TIME ZONE 'Asia/Ho_Chi_Minh' - <giờ>`) đủ 10 sản phẩm, để kỳ
    "Tháng trước" luôn đủ Top 10. Phải lùi ngày tạo tài khoản mẫu (`now() - 240h` → ví dụ `now() - interval '60 days'`) và kiểm lại
    tồn kho (`24` đơn vị/biến thể) cho đủ số bán của cả hai nhóm. Nhiều dữ liệu và nhiều chỗ sửa hơn.
- **Q2 `[GD]` Cách mở Tổng quan cho nhân viên (P2–P5).**
  - **T1 (đề xuất):** `portal_home` trả `303` sang `reporting_dashboard` khi vai trò là Nhân viên; `overview.html` trả về đúng bản của
    `main`. Bỏ được request thứ hai, màn "Đang tải…", skip link chết và chuyện chép lặp CSS/JS. URL sau đăng nhập thành
    `/api/v1/reporting/staff/dashboard` (trùng link "Tổng quan" ở sidebar). Phải sửa test UC-02 và sequence.
  - **T2:** giữ cách nạp HTMX của PR nhưng cho nhánh `employee` extends `reporting/reporting/_layout.html` (bỏ block `head`,
    `portal_scripts`), thêm `{% set report_navigation = portal_role == 'employee' %}`, thêm `hx-on::response-error` hiện thông báo lỗi
    (`[GD]` câu chữ "Không tải được tổng quan bán hàng. Vui lòng tải lại trang."), sửa test UC-02 kiểm `hx-get` tới dashboard.
- **Q3 `[GD]` Ai sửa:** (a) Claude sửa thẳng trên nhánh PR (cùng repo, push được) — đề xuất vì thay đổi nhỏ; (b) nhờ tác giả BonM2 sửa
  theo review; (c) giao Codex theo plan này (prompt phải ghi rõ **không dùng skill superpowers và gitnexus**).
- **Q4 `[GD]` Cách merge:** `gh pr merge 34 --merge` (merge commit, giống các PR trước) — đề xuất; xóa nhánh sau merge hay không.
- **Q5 `[GD]` DB dev:** sau merge có seed lại `sobieDB` (mất dữ liệu đang có) hay để dev tự làm.

## Các bước (S1 + T2, Codex thực thi)

### Phase 0 — Chuẩn bị (Claude đã làm 05/12/2026)
1. Worktree `D:/Workspace/sobie-pr34` trên nhánh `feature/tong_quan_nhan_vien` (`202131b`).
2. `git merge --no-ff --no-commit origin/main` (`6bf6523`): không conflict, **đang ở trạng thái merge chưa commit**. Kết quả merge
   nằm trong index; phần sửa của Phase 1–2 để ở working tree, **không `git add`**, để lúc commit tách được commit merge và commit sửa.
3. DB test `uc01test` trong container `postgres` (cổng 5433) tạo từ `infra/postgres/init.sql`. `UC01_TEST_DATABASE_URL` chỉ đặt
   trong biến môi trường phiên chạy (không ghi vào file trong repo). Đã cài nhóm `test` của Poetry vào `.venv` của checkout chính.
4. Baseline trên nhánh sau merge, trước khi sửa (chạy bằng `D:/Workspace/soobin-swimwear-e-commerce/.venv/Scripts/python.exe -m pytest`):
   - `tests/identity/test_uc02_login.py`: **27 passed, 3 failed** (`test_uc02_ac7_checkout_merges_cart_once[password|google|link]`).
   - `tests`: **330 passed, 21 failed, 31 skipped**. Chưa so với `main` (Codex làm ở Phase 3).

### Phase 1 — Seed (S1)
| File | Thay đổi |
|---|---|
| `infra/postgres/seed.sql` (khối "Doanh số demo cho UC-09 và UC-37") | 2 chỗ `TIMESTAMPTZ '2026-11-30 14:00:00+07'` → `now()` (phiếu nhập `PN-0002` và `CROSS JOIN LATERAL ... created_at`). `D3M00015` `age_hours` 180 → 150. Ghi chú bảng tồn "10 sản phẩm bán chạy tháng 11/2026" → "10 sản phẩm bán chạy demo". Giữ ghi chú "Dùng mốc tương đối…". |

### Phase 2 — Trang đích nhân viên (T2, dev chốt 05/12/2026 sau lượt Codex 1)

> Lý do đổi: hợp đồng API v2.5 mục I21 quy định `GET /api/v1/identity/portal` trả `200` cho Nhân viên / Admin (UC-02, UC-37).
> Bảng T1 cũ (redirect `303`) bỏ, các thay đổi T1 trong working tree phải gỡ.

| File | Thay đổi |
|---|---|
| `app/modules/identity/router/admin.py` `portal_home` | Gỡ nhánh redirect của T1: file trở về đúng nội dung trong index (bản merge). |
| `app/modules/identity/templates/admin/overview.html` | Lấy bản PR (`202131b`) làm nền, rồi: (1) map `extends` cho `'employee'` dùng `'reporting/reporting/_layout.html'`; bỏ hai block `head` và `portal_scripts` (layout reporting đã nạp CSS/JS). (2) Thêm `{% set report_navigation = portal_role == 'employee' %}` để skip link trỏ `#main-content` và sidebar điều hướng bằng HTMX. (3) Khung chờ trong `#main-content`: giữ `<h1 id="identity-title">Tổng quan Nhân viên</h1>` và dòng "Đang tải tổng quan bán hàng..."; thêm một đoạn thông báo lỗi ẩn sẵn `role="alert"` với câu `[GD]` "Không tải được tổng quan bán hàng. Vui lòng tải lại trang.", hiện ra (và ẩn dòng "Đang tải…") khi request nạp lỗi, dùng `hx-on::response-error` và `hx-on::send-error` trên `#main-content` (htmx 2.0.11, không có CSP). Bỏ `style` inline của dòng "Đang tải…" nếu dùng được class có sẵn trong `portal.css`/`dashboard.css`; không có thì giữ. Nhánh Admin/Khách hàng giữ nguyên. |
| `tests/identity/test_uc02_login.py` (AC-3, nhánh `portal`) | Trả về đúng bản trong index (bản merge); chỉ thêm cho Nhân viên: `'hx-get="/api/v1/reporting/staff/dashboard"' in overview.text`. |
| `docs/sequence/identity/get-admin.md` | Nhánh "Phiên Nhân viên hợp lệ": `200` khung trang Tổng quan (sidebar, liên kết khách hàng); sau đó `Browser->>Route: GET /api/v1/reporting/staff/dashboard` (HTMX, `HX-Target: main-content`) → `200` nội dung Tổng quan bán hàng kèm sidebar OOB; lỗi → hiện thông báo "Không tải được…". |

### Phase 3 — Kiểm chứng
1. Test (Codex chạy, Claude chạy lại để kiểm):
   - `tests/identity/test_uc02_login.py`: test AC-3 (có tham số `portal`) pass; 3 test `ac7` chỉ được phép fail nếu cũng fail trên `main`.
   - Toàn bộ `tests` trên worktree; rồi toàn bộ `tests` trên checkout chính (`main`, `D:/Workspace/soobin-swimwear-e-commerce`), so
     danh sách test fail: worktree không được có test fail nào mà `main` không fail. Hai lượt chạy **tuần tự** vì cùng dùng DB `uc01test`.
2. DB tạm `pr34check` trong container `postgres`: chạy `init.sql` + `seed.sql` của nhánh → truy vấn: số sản phẩm khác nhau có đơn
   `DELIVERED` giao trong 168 giờ = 10; không có đơn/phiếu nhập nào trước ngày tạo tài khoản tương ứng. Xóa DB tạm sau khi xong.
3. Chạy app (`.claude/launch.json` `sobie-web`, `DATABASE_URL` trỏ `pr34check`) và kiểm trên trình duyệt:
   - Đăng nhập portal bằng tài khoản nhân viên mẫu → `200` ở `/api/v1/identity/portal`, tự nạp "Tổng quan bán hàng", tab "Tổng quan" active, skip link tới `#main-content`; chuyển sang "Thống kê" rồi quay lại vẫn đúng; giả lập request nạp lỗi → hiện thông báo.
   - Kỳ "7 ngày trước" có 10 sản phẩm ở tab "Sản phẩm bán chạy".
   - Trang Thống kê: bảng "Thu, chi và lợi nhuận" và "Top 10 sản phẩm theo doanh thu" không cuộn ngang ở 1440 và 1200 px.
   - Trang chủ có khối "Bán chạy trong tuần".
   - Đăng nhập Admin vẫn ra "Tổng quan Admin".
4. Báo kết quả cho dev kèm ảnh chụp, **dừng chờ dev duyệt**.

### Phase 4 — Đưa lên và merge (từng bước chờ dev cho phép)
1. Commit trên nhánh PR. Message đề xuất:
   `fix(portal,seed): nhân viên chuyển thẳng tới Tổng quan bán hàng, seed doanh số demo tính theo thời điểm seed`
2. `git push origin feature/tong_quan_nhan_vien`.
3. Cập nhật mô tả PR (email tài khoản mẫu, cách mở Tổng quan, kết quả test) và trả lời review.
4. `gh pr merge 34 --merge` (Q4); xóa nhánh nếu dev đồng ý.
5. `git pull` `main` ở checkout chính; seed lại `sobieDB` nếu dev chốt Q5.

## Ngoài phạm vi

- Lỗi HTMX theo sau redirect 303 về trang đăng nhập khi phiên hết hạn (có sẵn từ trước ở mọi link `report_navigation`).
- Refactor facade (§6 AGENTS.md).

## Kết quả lượt Codex 05/12/2026 (Claude đã kiểm)

- Codex (Fast mode) sửa đúng 5 file của Phase 1–2; index merge giữ nguyên, không `git add`.
- Seed (DB tạm `pr34check`, đã xóa): 15 đơn mẫu; 10 sản phẩm có đơn giao thành công trong 168 giờ; 0 đơn/phiếu nhập trước ngày tạo
  tài khoản; 0 dòng tồn âm. **Đạt.**
- Test: UC-02 27 passed / 3 failed (3 ca `ac7` fail cả trên `main`). Toàn bộ: worktree 328 passed / 23 failed; `main` 330 / 21.
  Hai ca chỉ fail trên worktree: `test_uc03_ac1_ac2_ac4_logout_revokes_only_current_session[customer|employee]` (dòng 202–203 kỳ vọng
  `GET /api/v1/identity/portal` của Nhân viên trả `200`).
- **Lệch nguồn sự thật:** hợp đồng API v2.5 trên Drive, mục I21: `GET /api/v1/identity/portal` | Nhân viên / Admin | "200 trang Tổng
  quan với liên kết theo vai trò" | UC-02, UC-37. Phương án T1 (`303` cho Nhân viên) trái với hợp đồng. Plan đề xuất T1 khi chưa đối
  chiếu hợp đồng. **Dừng, chờ dev chọn:** (A) đổi sang T2 (giữ `200`, khớp hợp đồng, test UC-03 không phải sửa) hoặc (B) giữ T1, dev
  cập nhật I21 trong hợp đồng và sửa 2 assert UC-03.

## Kết quả lượt Codex 2 (T2) 05/12/2026 (Claude đã kiểm)

- Codex sửa 4 file Phase 2 theo T2; `admin.py` về đúng bản merge; thêm `hx-on::before-swap` để dashboard trả 404 vẫn báo lỗi thay vì
  bị `htmx-setup.js` swap vào `#main-content`. Claude đổi comment trong `overview.html` sang tiếng Việt.
- Test (Claude chạy lại): UC-02 + UC-03 33 passed / 3 failed (3 ca `ac7`). Toàn bộ: worktree 330 / 21 / 31 skipped; `main` 330 / 21 /
  31 skipped; danh sách 21 ca fail **giống hệt** `main`. **Đạt.**
- Trình duyệt (app từ worktree, cổng 8001, `sobieDB` seed lại): đăng nhập nhân viên → `200` ở `/api/v1/identity/portal`, tự nạp
  "Tổng quan bán hàng", tab "Tổng quan" active, skip link `#main-content`; sang "Thống kê" và quay lại đúng tab active; console không lỗi.
  Bảng "Thu, chi" và "Top 10" vừa khung ở 1440 px. **Ở 1200 px bảng "Top 10" vẫn cuộn ngang** (591 px trong khung 464 px) — không tệ hơn
  `main` (bản cũ `min-width: 580px`), chờ dev quyết có xử lý trong PR này không `[GD]`.
- Chưa commit. Đề xuất 2 commit: (1) commit merge `origin/main` (chỉ index hiện tại); (2) commit sửa (seed, overview, test, sequence, plan).
