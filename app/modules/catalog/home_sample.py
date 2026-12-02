"""Dữ liệu demo cho trang chủ, lấy sản phẩm và ảnh đại diện từ seed catalog."""

from app.modules.catalog.schemas import (
    HomeCategoryTile,
    HomeCollectionBanner,
    HomeCoupon,
    HomePage,
    HomeProductCard,
)

_HOME_IMAGES = "/static/images/home"
_R2_PUBLIC_BASE = "https://pub-dd722514e9f641778e68b653300a7d74.r2.dev"
_R2_PRODUCT_IMAGES = f"{_R2_PUBLIC_BASE}/sobie-seed"
_R2_CATEGORY_IMAGES = f"{_R2_PUBLIC_BASE}/sobie-hinh-danh-muc"


def _product_card(product_id: str, name: str, price: int, gallery_path: str) -> HomeProductCard:
    return HomeProductCard(
        product_id=product_id,
        name=name,
        image_url=f"{_R2_PRODUCT_IMAGES}/{gallery_path}",
        price=price,
        sale_price=None,
        discount_percent=None,
        colors=(),
        out_of_stock=False,
        detail_url=f"/products/{product_id}",
    )


HOME_PAGE = HomePage(
    # Thứ tự ứng với doanh số 168 giờ trong seed demo.
    best_sellers=(
        _product_card(
            "SP-0024",
            "Set bikini 2 mảnh SOBIE hoạ tiết caro Hot Pearl",
            470_000,
            "set-bikini-2-mang-sobie-hoa-tiet-caro-hot-pearl/01-0eb998be052aada0995f.jpg",
        ),
        _product_card(
            "SP-0048",
            "Wetsuit Nam SOBIE tay ngắn Half Body giữ nhiệt 1.5mm Ocean Tube",
            990_000,
            "wetsuit-nam-sobie-tay-ngan-half-body-giu-nhiet-1-5mm-ocean-tube/01-bf73829991f6cb866077.jpg",
        ),
        _product_card(
            "SP-0102",
            "Wetsuit KID giữ nhiệt màu xanh Warmy Baby Blue",
            690_000,
            "wetsuit-be-gai-sobie-lien-than-tay-dai-giu-nhiet-mau-xanh-warmy-baby-blue/01-46e4e2c26662ce37fde7.jpg",
        ),
        _product_card(
            "SP-0056",
            "Áo bơi nam SOBIE tay ngắn kín đáo Sea Lion",
            480_000,
            "ao-boi-nam-sobie-tay-ngan-kin-dao-sea-lion/01-6fd25a25231d6ad96de1.jpg",
        ),
    ),
    new_arrivals=(
        _product_card(
            "SP-0004",
            "Đồ bơi nữ SOBIE liền thân váy sát nách Annabella",
            590_000,
            "do-boi-nu-sobie-lien-than-vay-sat-nach-annabella/01-fefe40b18687561ad1ae.png",
        ),
        _product_card(
            "SP-0011",
            "Đồ bơi nữ liền thân chuyên tập luyện Performance LANE Open-back Sotek™Red",
            550_000,
            "do-boi-nu-lien-than-chuyen-tap-luyen-performance-lane-open-back-sotek-red/01-52404cf3239702c5601b.jpg",
        ),
        _product_card(
            "SP-0057",
            "Áo bơi nam SOBIE tay dài khóa kéo kín đáo chống nắng Sea Halin",
            396_000,
            "ao-boi-nam-sobie-tay-dai-kin-dao-chong-nang-sea-halin/01-f82fa74da22fc73966a1.jpg",
        ),
        _product_card(
            "SP-0080",
            "Áo bơi bé trai SOBIE tay dài kín đáo Sea Zale",
            330_000,
            "ao-boi-be-trai-sobie-tay-dai-kin-dao-sea-zale-1/01-bcee18638f6606aa5659.jpg",
        ),
    ),
    categories=(
        HomeCategoryTile(
            ("Đồ bơi", "nữ"),
            f"{_R2_CATEGORY_IMAGES}/do-boi-nu.jpg",
            "Người mẫu mặc bikini hoa nhí đỏ bên biển",
            "#",
            gender_name="Nữ",
        ),
        HomeCategoryTile(
            ("Đồ bơi", "nam"),
            f"{_R2_CATEGORY_IMAGES}/do-boi-nam.jpg",
            "Người mẫu mặc quần đùi bơi bên biển",
            "#",
            gender_name="Nam",
        ),
        HomeCategoryTile(
            ("Đồ bơi", "trẻ em"),
            f"{_R2_CATEGORY_IMAGES}/do-boi-tre-em.jpg",
            "Bé gái mặc đồ bơi Sibling Sunny đỏ và trắng",
            "#",
            gender_name="Trẻ em",
        ),
        HomeCategoryTile(
            ("Phụ kiện",),
            f"{_R2_CATEGORY_IMAGES}/phu-kien.jpg",
            "Người mẫu chỉnh kính bơi",
            "/api/v1/catalog/accessories",
        ),
    ),
    collection=HomeCollectionBanner(
        name="Resort Essentials",
        description="Những thiết kế linh hoạt cho kỳ nghỉ và mọi chuyến đi bên làn nước.",
        image_url=f"{_HOME_IMAGES}/collection-resort.jpg",
        image_alt="Người mẫu đeo kính râm mặc đồ bơi olive bên hồ bơi",
        url="#",
    ),
    coupon=HomeCoupon(code="HE2026", discount_percent=15, minimum_order=300_000),
)
