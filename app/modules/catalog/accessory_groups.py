"""Nhóm điều hướng cho danh mục Phụ kiện của storefront."""

from dataclasses import dataclass


ACCESSORY_CATEGORY_NAME = "Phụ kiện"


@dataclass(frozen=True)
class AccessoryGroup:
    slug: str
    name: str
    name_patterns: tuple[str, ...]


# Catalog lưu chung danh mục Phụ kiện. Các nhóm điều hướng dùng tên sản phẩm.
ACCESSORY_GROUPS = {
    group.slug: group
    for group in (
        AccessoryGroup("tui-balo", "Túi & balo", ("Túi đi biển%", "Balo%")),
        AccessoryGroup("kinh-boi", "Kính bơi", ("Kính bơi%",)),
        AccessoryGroup("non-boi", "Nón bơi", ("Nón bơi%",)),
        AccessoryGroup("chan-vit", "Chân vịt", ("Chân vịt%",)),
        AccessoryGroup("khan-boi", "Khăn bơi", ("Khăn bơi%",)),
        AccessoryGroup("mat-na-ong-tho", "Mặt nạ & ống thở", ("SET Mặt nạ lặn biển%",)),
        AccessoryGroup("tui-kho", "Túi khô", ("Túi khô%",)),
        AccessoryGroup("giay-di-bien", "Giày đi biển", ("Giày đi biển%",)),
        AccessoryGroup("non-chong-nang", "Nón chống nắng", ("Nón chống nắng%",)),
        AccessoryGroup("ao-choang-tam", "Áo choàng tắm", ("Poncho%",)),
        AccessoryGroup("mut-nguc", "Mút ngực", ("Mút%",)),
    )
}

# Ảnh chân vịt Blue CoreFins có sẵn trong gallery của seed catalog.
ACCESSORY_MENU_IMAGE = (
    "https://cdn.hstatic.net/products/1000040071/"
    "ch_n_v_t_t_p_b_i_sobie_silicone_blue_corefins__1__22c9b81ea06d4d88bf4e93bcbe4b7642.jpg"
)
