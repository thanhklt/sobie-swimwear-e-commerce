"""Bốn ô điều hướng cố định trên trang chủ."""

from urllib.parse import urlencode

from app.modules.catalog.schemas import HomeCategoryTile

_R2_CATEGORY_IMAGES = "https://pub-dd722514e9f641778e68b653300a7d74.r2.dev/sobie-hinh-danh-muc"

HOME_CATEGORY_TILES = (
    HomeCategoryTile(
        ("Đồ bơi", "nữ"),
        f"{_R2_CATEGORY_IMAGES}/do-boi-nu.jpg",
        "Người mẫu mặc bikini hoa nhí đỏ bên biển",
        f"/api/v1/catalog/search?{urlencode({'gender': 'Nữ'})}",
    ),
    HomeCategoryTile(
        ("Đồ bơi", "nam"),
        f"{_R2_CATEGORY_IMAGES}/do-boi-nam.jpg",
        "Người mẫu mặc quần đùi bơi bên biển",
        f"/api/v1/catalog/search?{urlencode({'gender': 'Nam'})}",
    ),
    HomeCategoryTile(
        ("Đồ bơi", "trẻ em"),
        f"{_R2_CATEGORY_IMAGES}/do-boi-tre-em.jpg",
        "Bé gái mặc đồ bơi Sibling Sunny đỏ và trắng",
        f"/api/v1/catalog/search?{urlencode({'gender': 'Trẻ em'})}",
    ),
    HomeCategoryTile(
        ("Danh mục",),
        f"{_R2_CATEGORY_IMAGES}/phu-kien.jpg",
        "Người mẫu chỉnh kính bơi",
        "/api/v1/catalog/search",
    ),
)
