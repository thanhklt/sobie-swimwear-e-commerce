"""Số đo hardcode theo quyết định dev 03/12/2026, gồm 3 bảng theo giới tính."""

from app.modules.catalog.schemas import SizeGuide


ACCESSORY_SIZE_NOTES = {
    "head": (
        "Đối chiếu vòng đầu khi kích cỡ ghi theo cm.",
        "Quấn thước ngang trán, vòng qua phần rộng nhất của đầu, rồi đọc số đo.",
    ),
    "shoes": (
        "Đo chiều dài bàn chân (cm) từ gót đến đầu ngón dài nhất. Nên đo vào buổi chiều. Mẫu dùng được cho cả nam và nữ.",
        "Đặt bàn chân lên mặt phẳng, giữ bàn chân ở tư thế tự nhiên và đo từ gót đến đầu ngón dài nhất.",
    ),
    "dimensions": (
        "Đối chiếu kích cỡ và kích thước công bố của mẫu.",
        "Trải sản phẩm phẳng trước khi đo chiều ngang và chiều dọc.",
    ),
    "bag": (
        "Kích cỡ tương ứng với mẫu túi đang xem.",
        "Trải túi phẳng để kiểm tra chiều ngang và chiều cao, rồi đối chiếu với đồ cần mang.",
    ),
    "pads": (
        "Kích cỡ và lựa chọn của mẫu được liệt kê bên dưới.",
        "Đối chiếu hình dáng và kích thước ngăn mút trên áo bơi.",
    ),
}
ACCESSORY_SELECTION_NOTES = {
    "head": "Thử độ ôm quanh đầu; chọn mẫu theo nhóm người dùng và lượng tóc.",
    "dimensions": "Đối chiếu kích thước trên nhãn với nhu cầu sử dụng.",
    "bag": "Đối chiếu kích thước túi với lượng đồ cần mang.",
    "pads": "Đối chiếu dáng miếng mút với ngăn chứa mút trên áo bơi.",
}

SHOE_ROWS = (
    ("36", "22.0 – 23.0 cm", "Trẻ em lớn / Nữ chân nhỏ"),
    ("38", "23.5 – 24.0 cm", "Nữ (Women)"),
    ("40", "24.5 – 25.5 cm", "Nữ / Nam chân nhỏ"),
    ("42", "26.0 – 27.0 cm", "Nam (Men)"),
    ("44", "27.5 – 28.0 cm", "Nam (Men)"),
)

FIN_ROWS = (
    ("XS", "35–36", "210", "278.5"),
    ("S", "37–38.5", "220–230", "305.2"),
    ("M", "39–41", "230–240", "321"),
    ("L", "41–43", "250", "338"),
)

WOMENS_WATERSPORT_ROWS = (
    ("S", "78–85", "60–67", "85–92", "155–160", "40–45"),
    ("M", "86–90", "68–72", "92–96", ">160", "46–52"),
    ("L", "90–94", "73–78", "96–100", ">160", "53–58"),
    ("XL", "94–98", "79–84", "100–105", ">160", "59–64"),
    ("2XL", "98–101", "84–88", "105–110", ">160", "65–70"),
)

# Bảng tham khảo SOBIE Watersport Nam, nguồn /products/ao-boi-nam-black.
MENS_WATERSPORT_ROWS = (
    ("S", "60–65", "163–168", "90–94", "75–79"),
    ("M", "65–70", "168–173", "95–99", "80–85"),
    ("L", "70–75", "173–178", "99–102", "85–90"),
    ("XL", "75–80", "179–183", "103–107", "90–95"),
)

# Nguồn SOBIE: Sea Zale, Sea Mako BABY, Sibling Alan và Warmy Pink.
KIDS_WATERSPORT_ROWS = (
    ("S (2Y)", "72–82", "8–10"),
    ("M (3Y)", "82–90", "10–12"),
    ("L (4Y)", "88–98", "12–14"),
    ("XL (5Y)", "98–105", "14–16"),
    ("S", "95–105", "15–18"),
    ("M", "100–110", "18–21"),
    ("L", "110–120", "22–25"),
    ("XL", "121–130", "26–30"),
    ("2XL", "132–140", "28–32"),
    ("3XL", "140–155", "32–38"),
    ("4XL", "155–160", "38–42"),
)

WOMENS_GUIDE = SizeGuide(
    title="Bảng size",
    accent="Nữ",
    tag="FIT-WOMAN",
    intro="Bảng số đo nữ tham khảo cho áo bơi, bikini, monokini, váy, quần bơi và wetsuit. Đối chiếu thêm hướng dẫn của từng mẫu khi chọn đồ chuyên tập hoặc giữ nhiệt.",
    tip="Chọn size ôm vừa khi bơi và ưu tiên số đo ba vòng.",
    columns=("Size", "Vòng 1 (cm)", "Vòng 2 (cm)", "Vòng 3 (cm)", "Chiều cao (cm)", "Cân nặng (kg)"),
    rows=WOMENS_WATERSPORT_ROWS,
    measure="Dùng thước dây đo quanh ngực, eo và hông. Giữ thước ngang và tránh siết chặt.",
    show_fit_note=True,
)
MENS_GUIDE = SizeGuide(
    title="Bảng size",
    accent="Nam",
    tag="FIT-MAN",
    intro="Bảng số đo nam tham khảo cho áo và quần bơi. Với đồ bơi chuyên tập hoặc wetsuit, cần đối chiếu thêm hướng dẫn của từng mẫu.",
    tip="Ưu tiên vòng ngực khi chọn áo, vòng eo khi chọn quần. Đối chiếu thêm chiều cao và cân nặng.",
    columns=("Size", "Cân nặng (kg)", "Chiều cao (cm)", "Vòng ngực (cm)", "Vòng eo (cm)"),
    rows=MENS_WATERSPORT_ROWS,
    measure="Đo vòng ngực qua phần đầy nhất, vòng eo quanh eo tự nhiên. Giữ thước ngang, sát cơ thể và không kéo căng. Đo chiều cao khi đứng thẳng, không mang giày.",
    show_fit_note=True,
)
KIDS_GUIDE = SizeGuide(
    title="Bảng size",
    accent="Trẻ em",
    tag="FIT-KIDS",
    intro="Đối chiếu chiều cao và cân nặng thực tế của bé để chọn size tham khảo.",
    tip="Ưu tiên số đo hiện tại của bé. Độ tuổi chỉ mang tính tham khảo; kiểm tra độ vừa khi bé vận động.",
    columns=("Size", "Chiều cao (cm)", "Cân nặng (kg)"),
    rows=KIDS_WATERSPORT_ROWS,
    measure="Cho bé đứng thẳng, không mang giày để đo chiều cao. Cân khi mặc đồ nhẹ; đối chiếu cả chiều cao và cân nặng trong cùng một hàng.",
    show_fit_note=True,
)
APPAREL_GUIDES = {
    guide.accent: guide for guide in (WOMENS_GUIDE, MENS_GUIDE, KIDS_GUIDE)
}

FIN_GUIDE = SizeGuide(
    title="Chân vịt",
    tag="FIT-FIN · SHORT SILICONE FIN",
    intro="Bảng size dành cho chân vịt ngắn silicone. Đo chiều dài bàn chân (sai số ±3 mm). Chân vịt cần ôm vừa để hạn chế tuột khi quẫy.",
    tip="Nếu chân bạn giữa hai size, chọn cỡ nhỏ hơn để chân vịt bám chắc.",
    columns=("Size", "EU", "Chiều dài chân (mm)", "Chiều dài chân vịt (mm)"),
    rows=FIN_ROWS,
    measure="Đặt bàn chân trên mặt phẳng rồi đo từ gót đến đầu ngón chân dài nhất.",
)
SHOE_GUIDE = SizeGuide(
    title="Giày đi biển",
    tag="FIT-SHOE · GIÀY & DÉP NƯỚC",
    intro=ACCESSORY_SIZE_NOTES["shoes"][0],
    tip="Nếu chân rộng hoặc có mu bàn chân cao, chọn lớn hơn một cỡ để thoải mái.",
    columns=("Size (EU)", "Chiều dài bàn chân", "Đối tượng tương ứng"),
    rows=SHOE_ROWS,
    measure=ACCESSORY_SIZE_NOTES["shoes"][1],
)

SIZE_TYPES = ("APPAREL", "SHOES", "FREE")
SIZE_TYPE_LABELS = {
    "APPAREL": "Quần áo (XS–4XL)",
    "SHOES": "Giày (36–44)",
    "FREE": "Free size",
}
SIZES_BY_TYPE = {
    "APPAREL": ("XS", "S", "M", "L", "XL", "2XL", "3XL", "4XL"),
    "SHOES": tuple(str(size) for size in range(36, 45)),
    "FREE": ("Free size",),
}
