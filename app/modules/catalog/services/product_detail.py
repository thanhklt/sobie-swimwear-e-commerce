import re
from collections.abc import Callable
from decimal import Decimal

from sqlmodel.ext.asyncio.session import AsyncSession

from app.modules.catalog import _hard_code_value as size_data
from app.modules.catalog.repository import products as product_repository
from app.modules.catalog.repository import storefront as storefront_repository
from app.modules.catalog.repository import variants as variant_repository
from app.modules.catalog.schemas import AccessoryEditorial, ProductDetail, ProductVariant, SizeGuide
from app.modules.catalog.services import _common
from app.modules.catalog.services import stock as stock_service


_APPAREL_FEATURES = (
    (("tay dài",), "Tay dài"),
    (("tay ngắn",), "Tay ngắn"),
    (("sát nách",), "Sát nách"),
    (("khóa kéo", "khoá kéo"), "Khóa kéo"),
    (("xỏ ngón",), "Tay áo xỏ ngón"),
    (("liền thân", "monokini"), "Kiểu liền thân"),
    (("2 mảnh", "hai mảnh"), "Kiểu hai mảnh"),
)


# Nhận diện phụ kiện và chọn nội dung bảo quản, bảng size tương ứng.
_ACCESSORY_PROFILES = (
    (
        re.compile(r"^Chân vịt", re.IGNORECASE), "fins",
        AccessoryEditorial(
            label="Chân vịt",
            wash="Xả bằng nước ngọt ngay sau khi dùng để loại bỏ clo, muối và cát.",
            care="Tránh vật sắc nhọn như móng tay, kẹp tóc và đồ trang sức.",
        ),
    ),
    (
        re.compile(r"^Kính bơi", re.IGNORECASE), None,
        AccessoryEditorial(
            label="Kính bơi",
            wash="Xả kính nhẹ nhàng bằng nước sạch sau khi bơi.",
            care="Tránh chạm hoặc chà mặt trong tròng kính. Để kính khô tự nhiên trước khi cất.",
        ),
    ),
    (
        re.compile(r"^Nón bơi", re.IGNORECASE), "head",
        AccessoryEditorial(
            label="Nón bơi",
            wash="Xả nón bằng nước sạch, mát sau khi dùng.",
            care="Để nón khô tự nhiên. Dùng đầu ngón tay khi đội và tháo nón để tránh móng tay làm rách silicone.",
        ),
    ),
    (
        re.compile(r"^Nón chống nắng", re.IGNORECASE), None,
        AccessoryEditorial(
            label="Nón chống nắng",
            wash="Vệ sinh theo nhãn chăm sóc của từng mẫu, sau đó phơi thoáng.",
            care="Giữ đúng dáng vành và để nón khô trước khi cất.",
        ),
    ),
    (
        re.compile(r"^Giày đi biển", re.IGNORECASE), "shoes",
        AccessoryEditorial(
            label="Giày đi biển",
            wash="Rửa giày bằng nước ngọt sau khi đi biển để loại bỏ cát, muối và clo.",
            care="Để giày khô hoàn toàn ở nơi thoáng trước khi cuộn hoặc cất.",
        ),
    ),
    (
        re.compile(r"^SET Mặt nạ lặn biển", re.IGNORECASE), None,
        AccessoryEditorial(
            label="Mặt nạ & ống thở",
            wash="Xả mặt nạ và ống thở bằng nước sạch sau khi sử dụng.",
            care="Để các bộ phận ráo trước khi cất. Tránh đặt mặt kính chung với vật sắc cạnh.",
        ),
    ),
    (
        re.compile(r"^Khăn bơi", re.IGNORECASE), "dimensions",
        AccessoryEditorial(
            label="Khăn bơi",
            wash="Giặt theo nhãn chăm sóc của khăn và phơi thoáng.",
            care="Để khăn khô trước khi gấp hoặc cất cùng đồ bơi.",
        ),
    ),
    (
        re.compile(r"Poncho", re.IGNORECASE), "dimensions",
        AccessoryEditorial(
            label="Áo choàng tắm",
            wash="Giặt theo nhãn chăm sóc của áo choàng và phơi thoáng.",
            care="Chờ áo choàng khô rồi mới gấp để cất.",
        ),
    ),
    (
        re.compile(r"^(Túi khô|Balo)", re.IGNORECASE), None,
        AccessoryEditorial(
            label="Túi & balo chống nước",
            wash="Xả cát, muối và bụi bằng nước sạch sau khi sử dụng.",
            care="Để túi khô hẳn cả trong lẫn ngoài trước khi cất.",
        ),
    ),
    (
        re.compile(r"^Túi đi biển", re.IGNORECASE), "bag",
        AccessoryEditorial(
            label="Túi đi biển",
            wash="Làm sạch cát và vết bẩn trên túi bằng khăn mềm.",
            care="Phơi thoáng trước khi gấp hoặc cất.",
        ),
    ),
    (
        re.compile(r"^Mút (nâng )?ngực", re.IGNORECASE), "pads",
        AccessoryEditorial(
            label="Mút ngực",
            wash="Vệ sinh nhẹ nhàng theo nhãn chăm sóc của sản phẩm.",
            care="Để miếng mút khô tự nhiên và giữ phẳng khi cất.",
        ),
    ),
)


# UC-12 Xem chi tiết sản phẩm — Main 2; 2c; E1 (specs/use-cases/catalog/UC-12-view-product-detail.md)
# UC-18 Quản lý giỏ hàng — Main 1a (specs/use-cases/shopping/UC-18-manage-cart.md)
async def get_product_detail(
    session_factory: Callable[[], AsyncSession],
    product_id: str,
) -> ProductDetail | None:
    from app.modules.promotion import facade as promotion

    async with session_factory() as db:
        product = await product_repository.read_a_product(db, product_id)
        if product is None:
            return None
        images = await product_repository.read_galleries_for_product(db, product.product_key)
        rows = await variant_repository.read_variants_for_product(db, product.product_key)
        stock = await stock_service.get_stock(db, [row.variant_key for row in rows])
        has_price = any((row.variant_sell_price or 0) > 0 for row in rows)
        discounts = await promotion.product_promotions_for_products(db, [product.product_key]) if has_price else {}
        discount = discounts.get(product.product_key)
        percent = Decimal(discount["discount_percentage"]) if discount else None
        variants = []
        for row in rows:
            price = (
                int(row.variant_sell_price)
                if (row.variant_sell_price or 0) > 0
                else None
            )
            variants.append(ProductVariant(
                key=row.variant_key,
                size=row.size_name,
                price=price,
                stock=stock.get(row.variant_key, 0),
                sale_price=(
                    promotion.affordable_sale_price(price, discount)
                    if price is not None else None
                ),
            ))
        variants = tuple(variants)
        prices = [variant.price for variant in variants if variant.price is not None]
        sale_prices = [variant.sale_price for variant in variants if variant.sale_price is not None]
        # Chỉ gạch giá cả khoảng nếu mọi size có giá đều được giảm.
        full_range = len(sale_prices) == len(prices)
        show_badge = any(v.sale_price is not None and v.stock > 0 for v in variants)
        traits = ()
        accessory_editorial = None
        size_guide = None
        for pattern, guide_kind, editorial in _ACCESSORY_PROFILES:
            if pattern.search(product.product_name):
                accessory_editorial = editorial
                if guide_kind is not None:
                    size_guide = _accessory_size_guide(guide_kind, editorial.label, product.product_name, variants)
                break
        else:
            name = product.product_name.casefold()
            traits = tuple(
                label for keywords, label in _APPAREL_FEATURES
                if any(keyword in name for keyword in keywords)
            )
            size_guide = _apparel_size_guide(product.gender_name, variants)
        related = await storefront_repository.read_products_related(
            db, product.product_key, gender_key=product.product_gender_key, category_key=product.product_category_key,
        )
        related_ids = {row.product_id for row in related}
        listed = await _common._storefront_products(db) if related_ids else ()
        cards = {row.product_id: _common._listing_card(row) for row in listed if row.product_id in related_ids}
        return ProductDetail(
            key=product.product_key,
            product_id=product.product_id,
            name=product.product_name,
            description=product.product_description,
            category_key=product.product_category_key,
            category=product.category_name,
            gender=product.gender_name,
            traits=traits,
            images=images,
            variants=variants,
            minimum_price=min(prices, default=None),
            maximum_price=max(prices, default=None),
            minimum_sale_price=min(sale_prices, default=None) if full_range else None,
            maximum_sale_price=max(sale_prices, default=None) if full_range else None,
            discount_percent=percent if show_badge else None,
            related=tuple(cards[row.product_id] for row in related if row.product_id in cards),
            size_guide=size_guide,
            accessory_editorial=accessory_editorial,
        )


def _accessory_size_guide(
    kind: str, label: str, name: str, variants: tuple[ProductVariant, ...],
) -> SizeGuide:
    if kind == "fins":
        return size_data.FIN_GUIDE.model_copy(update={"title": label})

    if kind == "shoes":
        sizes = {variant.size for variant in variants}
        return size_data.SHOE_GUIDE.model_copy(update={
            "title": "Water Shoe",
            "rows": tuple(row for row in size_data.SHOE_ROWS if row[0] in sizes),
        })

    intro, measure = size_data.ACCESSORY_SIZE_NOTES[kind]
    heading = "Cách chọn"
    note = size_data.ACCESSORY_SELECTION_NOTES[kind]
    if kind == "dimensions":
        dimensions = re.search(r"\b(\d+)\s*[x×]\s*(\d+)\b", name, re.IGNORECASE | re.ASCII)
        if dimensions:
            heading = "Kích thước"
            note = f"{dimensions[1]} × {dimensions[2]}"
    return SizeGuide(
        title=label,
        intro=intro,
        columns=("Kích cỡ", heading),
        rows=tuple((variant.size, note) for variant in variants),
        measure_label="Cách chọn:" if kind == "pads" else "Cách đo:",
        measure=measure,
    )


def _apparel_size_guide(gender: str, variants: tuple[ProductVariant, ...]) -> SizeGuide:
    guide = size_data.APPAREL_GUIDES.get(gender, size_data.WOMENS_GUIDE)

    # XXL và 2XL cùng một nhãn quy đổi; không suy diễn số đo cho size chưa có nguồn.
    def normalize(size: str) -> str:
        name = size.upper()
        return "2XL" if name == "XXL" else name

    available = {normalize(variant.size): variant.size for variant in variants}
    covered = {normalize(row[0]) for row in guide.rows}
    missing = tuple(
        (size, "Chưa có số đo tham khảo. Vui lòng liên hệ SOBIE để được tư vấn.")
        for key, size in available.items() if key not in covered
    )
    reference = tuple(
        (available.get(normalize(size), size), *measurements) for size, *measurements in guide.rows
    )
    return guide.model_copy(update={"rows": missing + reference})
