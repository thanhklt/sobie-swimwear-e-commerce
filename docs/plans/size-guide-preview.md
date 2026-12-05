# Xem trước nội dung trang "Bảng size" (D6) [GD]

> Bản nháp để dev duyệt nội dung trước khi làm trang `/api/v1/size-guide`.
> Mọi số liệu lấy nguyên từ các bảng size đang hiển thị ở trang chi tiết sản phẩm
> (`app/modules/catalog/service.py`: `_WOMENS_WATERSPORT_ROWS`, `_MENS_WATERSPORT_ROWS`, `_KIDS_*`, `_BABY_*`, `_TEEN_*`,
> `_SHOE_ROWS`, `_FIN_ROWS`, `_ACCESSORY_SIZE_NOTES`). Không thêm số đo mới.
>
> Bố cục đề xuất: tiêu đề + đoạn mở đầu, thanh tab **Nữ · Nam · Trẻ em · Phụ kiện**, mỗi tab gồm bảng số đo, mẹo chọn size và "Cách đo".
>
> **Dev chốt 03/12/2026:** hardcode số đo trong file mới `app/modules/catalog/_hard_code_value.py`, service import từ đó.
> Chỉ có **3 bảng size theo giới tính** (Nữ, Nam, Trẻ em); mọi sản phẩm cùng giới tính dùng chung một bảng, không tách theo
> danh mục / bộ sưu tập / wetsuit. Trang chi tiết sản phẩm (UC-12) cũng dùng đúng 3 bảng này. Phụ kiện giữ hướng dẫn riêng.

---

## Mở đầu

**Bảng size SOBIE**

Số đo dưới đây là bảng tham khảo chung của SOBIE. Mỗi sản phẩm có thể có ghi chú riêng ở trang chi tiết; nếu số đo của bạn nằm giữa hai size hoặc chưa chắc chắn, hãy nhắn SOBIE qua Zalo để được tư vấn.

---

## Tab 1 — Nữ (FIT-WOMAN · Watersport & Wetsuit)

Bảng số đo nữ tham khảo cho áo bơi, bikini, monokini, váy, quần bơi và wetsuit. Đối chiếu thêm hướng dẫn của từng mẫu khi chọn đồ chuyên tập hoặc giữ nhiệt.

| Size | Vòng 1 (cm) | Vòng 2 (cm) | Vòng 3 (cm) | Chiều cao (cm) | Cân nặng (kg) |
|---|---|---|---|---|---|
| S | 78–85 | 60–67 | 85–92 | 155–160 | 40–45 |
| M | 86–90 | 68–72 | 92–96 | >160 | 46–52 |
| L | 90–94 | 73–78 | 96–100 | >160 | 53–58 |
| XL | 94–98 | 79–84 | 100–105 | >160 | 59–64 |
| 2XL | 98–101 | 84–88 | 105–110 | >160 | 65–70 |

**Mẹo:** Chọn size ôm vừa khi bơi và ưu tiên số đo ba vòng.

**Cách đo:** Dùng thước dây đo quanh ngực, eo và hông. Giữ thước ngang và tránh siết chặt.

---

## Tab 2 — Nam (FIT-MAN · Watersport & Wetsuit)

Bảng số đo nam tham khảo cho áo và quần bơi. Với đồ bơi chuyên tập hoặc wetsuit, cần đối chiếu thêm hướng dẫn của từng mẫu.

| Size | Cân nặng (kg) | Chiều cao (cm) | Vòng ngực (cm) | Vòng eo (cm) |
|---|---|---|---|---|
| S | 60–65 | 163–168 | 90–94 | 75–79 |
| M | 65–70 | 168–173 | 95–99 | 80–85 |
| L | 70–75 | 173–178 | 99–102 | 85–90 |
| XL | 75–80 | 179–183 | 103–107 | 90–95 |

**Mẹo:** Ưu tiên vòng ngực khi chọn áo, vòng eo khi chọn quần. Đối chiếu thêm chiều cao và cân nặng.

**Cách đo:** Đo vòng ngực qua phần đầy nhất, vòng eo quanh eo tự nhiên. Giữ thước ngang, sát cơ thể và không kéo căng. Đo chiều cao khi đứng thẳng, không mang giày.

---

## Tab 3 — Trẻ em (một bảng duy nhất, FIT-KIDS)

Đối chiếu chiều cao và cân nặng thực tế của bé để chọn size tham khảo.

Gộp từ 4 bảng cũ (Baby, Kids watersport, Kids wetsuit, Teen) thành một bảng, phủ đủ mọi size trẻ em đang có trong DB.
Bỏ bảng Kids wetsuit (gần trùng Kids watersport, chỉ khác S 15–17 kg).

| Size | Chiều cao (cm) | Cân nặng (kg) |
|---|---|---|
| S (2Y) | 72–82 | 8–10 |
| M (3Y) | 82–90 | 10–12 |
| L (4Y) | 88–98 | 12–14 |
| XL (5Y) | 98–105 | 14–16 |
| S | 95–105 | 15–18 |
| M | 100–110 | 18–21 |
| L | 110–120 | 22–25 |
| XL | 121–130 | 26–30 |
| 2XL | 132–140 | 28–32 |
| 3XL | 140–155 | 32–38 |
| 4XL | 155–160 | 38–42 |

Dev chốt 03/12/2026: không thêm giới tính Teen, bảng `catalog.gender` giữ Nam / Nữ / Trẻ em / Unisex. Size 2XL lấy số
Teen (132–140 cm) vì trong DB chỉ sản phẩm Teen (SP-0087 → SP-0099) có 2XL; sản phẩm Kids chỉ có S–XL.

**Mẹo:** Ưu tiên số đo hiện tại của bé. Độ tuổi chỉ mang tính tham khảo; kiểm tra độ vừa khi bé vận động.

**Cách đo:** Cho bé đứng thẳng, không mang giày để đo chiều cao. Cân khi mặc đồ nhẹ; đối chiếu cả chiều cao và cân nặng trong cùng một hàng.

---

## Tab 4 — Phụ kiện

### Chân vịt — FIT-FIN · Short silicone fin

Bảng size dành cho chân vịt ngắn silicone. Đo chiều dài bàn chân (sai số ±3 mm). Chân vịt cần ôm vừa để hạn chế tuột khi quẫy.

| Size | EU | Chiều dài chân (mm) | Chiều dài chân vịt (mm) |
|---|---|---|---|
| XS | 35–36 | 210 | 278.5 |
| S | 37–38.5 | 220–230 | 305.2 |
| M | 39–41 | 230–240 | 321 |
| L | 41–43 | 250 | 338 |

**Mẹo:** Nếu chân bạn giữa hai size, chọn cỡ nhỏ hơn để chân vịt bám chắc.

**Cách đo:** Đặt bàn chân trên mặt phẳng rồi đo từ gót đến đầu ngón chân dài nhất.

### Giày đi biển — FIT-SHOE · Giày & dép nước

Đo chiều dài bàn chân (cm) từ gót đến đầu ngón dài nhất. Nên đo vào buổi chiều. Mẫu dùng được cho cả nam và nữ.

| Size (EU) | Chiều dài bàn chân | Đối tượng tương ứng |
|---|---|---|
| 36 | 22.0 – 23.0 cm | Trẻ em lớn / Nữ chân nhỏ |
| 38 | 23.5 – 24.0 cm | Nữ (Women) |
| 40 | 24.5 – 25.5 cm | Nữ / Nam chân nhỏ |
| 42 | 26.0 – 27.0 cm | Nam (Men) |
| 44 | 27.5 – 28.0 cm | Nam (Men) |

**Mẹo:** Nếu chân rộng hoặc có mu bàn chân cao, chọn lớn hơn một cỡ để thoải mái.

**Cách đo:** Đặt bàn chân lên mặt phẳng, giữ bàn chân ở tư thế tự nhiên và đo từ gót đến đầu ngón dài nhất.

### Nón bơi, nón chống nắng (theo vòng đầu)

Đối chiếu vòng đầu khi kích cỡ ghi theo cm. Kích cỡ cụ thể ghi ở trang chi tiết từng mẫu.

**Cách đo:** Quấn thước ngang trán, vòng qua phần rộng nhất của đầu, rồi đọc số đo.

### Khăn bơi, áo choàng tắm (poncho)

Đối chiếu kích cỡ và kích thước công bố của mẫu (ghi ở trang chi tiết).

**Cách đo:** Trải sản phẩm phẳng trước khi đo chiều ngang và chiều dọc.

### Túi đi biển

Kích cỡ tương ứng với mẫu túi đang xem.

**Cách đo:** Trải túi phẳng để kiểm tra chiều ngang và chiều cao, rồi đối chiếu với đồ cần mang.

### Mút ngực

Đối chiếu dáng miếng mút với ngăn chứa mút trên áo bơi.

**Cách chọn:** Đối chiếu hình dáng và kích thước ngăn mút trên áo bơi.

### Không có bảng size

Kính bơi, mặt nạ & ống thở, túi khô và balo chống nước dùng một cỡ, không có bảng size (UC-12, chốt 29/11/2026).

---

## Điểm cần dev xem

1. ~~Wetsuit người lớn~~ — đã chốt: dùng chung bảng theo giới tính.
2. ~~Bảng Nam thiếu 2XL~~ — sản phẩm nam trong DB chỉ có S–XL, bảng nam đã phủ đủ.
3. ~~Size XS nữ~~ — đã chốt: giữ "Chưa có số đo tham khảo" như hiện tại.
4. ~~Size 2XL trẻ em~~ — đã chốt: 132–140 cm (không thêm giới tính Teen).
5. ~~Tab Phụ kiện~~ — đã chốt: trang chung chỉ giữ bảng chân vịt + giày đi biển (và dòng "không có bảng size");
   hướng dẫn nón/khăn/túi/mút vẫn hiện ở trang chi tiết từng mẫu như hiện tại.
6. Đoạn **Mở đầu** là câu em viết mới — dev sửa câu chữ nếu cần.
