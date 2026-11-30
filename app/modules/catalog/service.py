"""Tầng Service của module catalog: nghiệp vụ và điều phối transaction.

<<<<<<< HEAD
Service công khai cho module khác:
- Lấy thông tin biến thể và giá bán hiện tại (cho shopping, ordering, reporting).
- Lấy ảnh đại diện của sản phẩm (cho reporting).
=======
Facade cung cấp cho module khác:
- Lấy thông tin biến thể và khả năng bán cho shopping.
>>>>>>> 3bd3ecb0a42cdb2b5a9d0e24f1bec09aa393b8e3
- Kiểm tra sản phẩm / biến thể đang bán.

Chỉ gọi repository của chính module này; dữ liệu module khác lấy qua service của module đó.
"""

<<<<<<< HEAD
from collections.abc import Awaitable
from typing import Protocol
=======
import re
from collections.abc import Callable, Iterable
>>>>>>> 3bd3ecb0a42cdb2b5a9d0e24f1bec09aa393b8e3
from uuid import UUID

from sqlmodel.ext.asyncio.session import AsyncSession

<<<<<<< HEAD
from app.modules.catalog import repository
from app.modules.catalog.home_sample import HOME_PAGE
from app.modules.catalog.schemas import HomePage, VariantSummary


class CatalogVersionCache(Protocol):
    def incr(self, key: str) -> Awaitable[int]: ...


# UC-34 — Khóa sản phẩm cha trước rồi khóa biến thể trong transaction xác nhận phiếu.
async def lock_products_and_variants(db: AsyncSession, variant_keys: set[UUID]) -> None:
    if await repository.lock_products_and_variants(db, variant_keys) != variant_keys:
        raise ValueError("Có biến thể trong phiếu nhập không còn tồn tại.")


async def bump_catalog_version(cache: CatalogVersionCache) -> None:
    await cache.incr("catalog_version")


# UC-18–UC-20 — Tra thông tin biến thể và giá bán hiện tại cho giỏ hàng và đặt hàng.
# UC-37 Xem dashboard — AC-3, AC-4 và AC-6 (specs/use-cases/reporting/UC-37-view-dashboard.md)
async def get_variants(
    db: AsyncSession, variant_keys: set[UUID]
) -> dict[UUID, VariantSummary]:
    """Tra cứu theo ID, bao gồm biến thể đã ngừng bán."""
    if not variant_keys:
        return {}
    return await repository.get_variants(db, variant_keys)


# UC-37 AC-3 và AC-4 — Tra ảnh đại diện cho sản phẩm bán chạy và các SKU tồn thấp.
async def get_product_thumbnails(
    db: AsyncSession, product_codes: set[str]
) -> dict[str, str]:
    if not product_codes:
        return {}
    return await repository.get_product_thumbnails(db, product_codes)
=======
from app.modules.catalog.accessory_groups import AccessoryGroup
from app.modules.catalog.home_sample import HOME_PAGE
from app.modules.catalog.repository import CatalogRepository
from app.modules.catalog.schemas import (
    AccessoryEditorial,
    CatalogGroup,
    CatalogGroupKind,
    CatalogProductCard,
    HomePage,
    ProductDetail,
    ProductLink,
    ProductVariant,
    SizeGuide,
)
from app.modules.inventory.service import get_stock

_APPAREL_FEATURES = (
    (("tay dài",), "Tay dài"),
    (("tay ngắn",), "Tay ngắn"),
    (("sát nách",), "Sát nách"),
    (("khóa kéo", "khoá kéo"), "Khóa kéo"),
    (("xỏ ngón",), "Tay áo xỏ ngón"),
    (("liền thân", "monokini"), "Kiểu liền thân"),
    (("2 mảnh", "hai mảnh"), "Kiểu hai mảnh"),
)
>>>>>>> 3bd3ecb0a42cdb2b5a9d0e24f1bec09aa393b8e3


# Dữ liệu bảng size và nội dung phụ kiện dùng khi render trang, kể cả khi tắt JavaScript.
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
_ACCESSORY_SIZE_NOTES = {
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
_ACCESSORY_SELECTION_NOTES = {
    "head": "Thử độ ôm quanh đầu; chọn mẫu theo nhóm người dùng và lượng tóc.",
    "dimensions": "Đối chiếu kích thước trên nhãn với nhu cầu sử dụng.",
    "bag": "Đối chiếu kích thước túi với lượng đồ cần mang.",
    "pads": "Đối chiếu dáng miếng mút với ngăn chứa mút trên áo bơi.",
}

_SHOE_ROWS = (
    ("36", "22.0 – 23.0 cm", "Trẻ em lớn / Nữ chân nhỏ"),
    ("38", "23.5 – 24.0 cm", "Nữ (Women)"),
    ("40", "24.5 – 25.5 cm", "Nữ / Nam chân nhỏ"),
    ("42", "26.0 – 27.0 cm", "Nam (Men)"),
    ("44", "27.5 – 28.0 cm", "Nam (Men)"),
)

_FIN_ROWS = (
    ("XS", "35–36", "210", "278.5"),
    ("S", "37–38.5", "220–230", "305.2"),
    ("M", "39–41", "230–240", "321"),
    ("L", "41–43", "250", "338"),
)

_WOMENS_WATERSPORT_ROWS = (
    ("S", "78–85", "60–67", "85–92", "155–160", "40–45"),
    ("M", "86–90", "68–72", "92–96", ">160", "46–52"),
    ("L", "90–94", "73–78", "96–100", ">160", "53–58"),
    ("XL", "94–98", "79–84", "100–105", ">160", "59–64"),
    ("2XL", "98–101", "84–88", "105–110", ">160", "65–70"),
)

# Bảng tham khảo SOBIE Watersport Nam, nguồn /products/ao-boi-nam-black.
_MENS_WATERSPORT_ROWS = (
    ("S", "60–65", "163–168", "90–94", "75–79"),
    ("M", "65–70", "168–173", "95–99", "80–85"),
    ("L", "70–75", "173–178", "99–102", "85–90"),
    ("XL", "75–80", "179–183", "103–107", "90–95"),
)

# Nguồn SOBIE: Sea Zale, Sea Mako BABY, Sibling Alan và Warmy Pink.
_KIDS_WATERSPORT_ROWS = (
    ("S", "95–105", "15–18"),
    ("M", "100–110", "18–21"),
    ("L", "110–120", "22–25"),
    ("XL", "121–130", "26–30"),
    ("2XL", "130–132", "28–32"),
)

_BABY_WATERSPORT_ROWS = (
    ("S (2Y)", "72–82", "8–10"),
    ("M (3Y)", "82–90", "10–12"),
    ("L (4Y)", "88–98", "12–14"),
    ("XL (5Y)", "98–105", "14–16"),
)

_TEEN_WATERSPORT_ROWS = (
    ("2XL", "132–140", "28–32"),
    ("3XL", "140–155", "32–38"),
    ("4XL", "155–160", "38–42"),
)

_KIDS_WETSUIT_ROWS = (
    ("S", "95–105", "15–17"),
    ("M", "100–110", "18–21"),
    ("L", "110–120", "22–25"),
    ("XL", "121–130", "26–30"),
)


class CatalogService:
    def __init__(
        self,
        session_factory: Callable[[], AsyncSession] | None = None,
        repository: CatalogRepository | None = None,
    ) -> None:
        self._session_factory = session_factory
        self._repository = repository if repository is not None else CatalogRepository()

    def _open_session(self) -> AsyncSession:
        if self._session_factory is None:
            raise RuntimeError("CatalogService requires a session factory for storefront reads")
        return self._session_factory()

    async def get_cart_variants(self, db: AsyncSession, variant_keys: Iterable[UUID]):
        return await self._repository.find_cart_variants(db, variant_keys)

    async def get_product_key(self, db: AsyncSession, product_id: str, *, include_inactive: bool = False) -> UUID | None:
        return await self._repository.find_product_key(db, product_id, include_inactive=include_inactive)

    def get_home_page(self) -> HomePage:
        return HOME_PAGE

    async def get_accessory_index(self) -> tuple[CatalogProductCard, ...]:
        async with self._open_session() as db:
            return _product_cards(await self._repository.list_accessory_cards(db))

    async def get_accessories_by_group(self, group: AccessoryGroup) -> tuple[CatalogProductCard, ...]:
        async with self._open_session() as db:
            return _product_cards(await self._repository.list_accessories_by_group(db, group.name_patterns))

    async def get_navigation_groups(self) -> tuple[CatalogGroup, ...]:
        async with self._open_session() as db:
            return tuple(
                CatalogGroup(row.group_key, row.name, row.kind)
                for row in await self._repository.list_navigation_groups(db)
            )

    async def get_catalog_group(
        self, kind: CatalogGroupKind, group_key: UUID,
    ) -> tuple[str, tuple[CatalogProductCard, ...]] | None:
        async with self._open_session() as db:
            group_name = await self._repository.find_group_name(db, kind, group_key)
            if group_name is None:
                return None
            return group_name, _product_cards(await self._repository.list_group_products(db, kind, group_key))

    # UC-12 Xem chi tiết sản phẩm — Main 2; 2c; E1 (specs/use-cases/catalog/UC-12-view-product-detail.md)
    async def get_product_detail(self, product_id: str) -> ProductDetail | None:
        async with self._open_session() as db:
            product = await self._repository.find_product(db, product_id)
            if product is None:
                return None
            images = await self._repository.find_product_images(db, product.product_key)
            rows = await self._repository.find_product_variants(db, product.product_key)
            stock = await get_stock(db, [row.variant_key for row in rows])
            variants = tuple(
                ProductVariant(
                    key=row.variant_key,
                    size=row.size_name,
                    price=int(row.variant_sell_price)
                    if row.variant_status == "ACTIVE" and row.variant_sell_price
                    else None,
                    stock=stock.get(row.variant_key, 0),
                )
                for row in rows
            )
            prices = [variant.price for variant in variants if variant.price is not None]
            accessories = ()
            traits = ()
            accessory_editorial = None
            size_guide = None
            if product.category_name == "Phụ kiện":
                accessories = tuple(
                    ProductLink(row.product_id, row.product_name)
                    for row in await self._repository.list_accessories(db)
                )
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
                size_guide = _apparel_size_guide(product.category_name, product.product_name, product.gender_name, variants)
            related = await self._repository.list_related_products(
                db, product.product_key, category_key=product.category_key, gender_key=product.product_gender_key,
            )
            return ProductDetail(
                key=product.product_key,
                product_id=product.product_id,
                name=product.product_name,
                description=product.product_description,
                category_key=product.category_key,
                category=product.category_name,
                gender=product.gender_name,
                traits=traits,
                images=images,
                variants=variants,
                minimum_price=min(prices, default=None),
                maximum_price=max(prices, default=None),
                accessories=accessories,
                related=_product_cards(related),
                size_guide=size_guide,
                accessory_editorial=accessory_editorial,
            )


def _accessory_size_guide(
    kind: str, label: str, name: str, variants: tuple[ProductVariant, ...],
) -> SizeGuide:
    if kind == "fins":
        return SizeGuide(
            title=label,
            tag="FIT-FIN · SHORT SILICONE FIN",
            intro="Bảng size dành cho chân vịt ngắn silicone. Đo chiều dài bàn chân (sai số ±3 mm). Chân vịt cần ôm vừa để hạn chế tuột khi quẫy.",
            tip="Nếu chân bạn giữa hai size, chọn cỡ nhỏ hơn để chân vịt bám chắc.",
            columns=("Size", "EU", "Chiều dài chân (mm)", "Chiều dài chân vịt (mm)"),
            rows=_FIN_ROWS,
            measure="Đặt bàn chân trên mặt phẳng rồi đo từ gót đến đầu ngón chân dài nhất.",
        )

    intro, measure = _ACCESSORY_SIZE_NOTES[kind]
    if kind == "shoes":
        sizes = {variant.size for variant in variants}
        return SizeGuide(
            title="Water Shoe",
            tag="FIT-SHOE · GIÀY & DÉP NƯỚC",
            intro=intro,
            tip="Nếu chân rộng hoặc có mu bàn chân cao, chọn lớn hơn một cỡ để thoải mái.",
            columns=("Size (EU)", "Chiều dài bàn chân", "Đối tượng tương ứng"),
            rows=tuple(row for row in _SHOE_ROWS if row[0] in sizes),
            measure=measure,
        )

    first_size = variants[0].size if variants else ""
    heading = "Cách chọn"
    note = _ACCESSORY_SELECTION_NOTES[kind]
    if kind == "dimensions":
        dimensions = re.search(r"\b(\d+)\s*[x×]\s*(\d+)\b", name, re.IGNORECASE | re.ASCII)
        dimensions = dimensions or re.fullmatch(r"(\d+)X(\d+)", first_size, re.IGNORECASE | re.ASCII)
        if dimensions:
            heading = "Kích thước"
            note = f"{dimensions[1]} × {dimensions[2]}"
    if kind == "head":
        head_range = re.fullmatch(r"(\d+)-(\d+)CM", first_size, re.IGNORECASE | re.ASCII)
        if head_range:
            heading = "Vòng đầu"
            note = f"{head_range[1]}–{head_range[2]} cm"
    return SizeGuide(
        title=label,
        intro=intro,
        columns=("Kích cỡ", heading),
        rows=tuple(("Một cỡ (OSFA)" if variant.size == "OSFA" else variant.size, note) for variant in variants),
        measure_label="Cách chọn:" if kind == "pads" else "Cách đo:",
        measure=measure,
    )


def _apparel_size_guide(
    category: str, name: str, gender: str, variants: tuple[ProductVariant, ...],
) -> SizeGuide:
    is_wetsuit = "wetsuit" in f"{category} {name}".casefold()
    title = "Wetsuit" if is_wetsuit else "Watersport"
    label = title.upper()
    if gender == "Trẻ em":
        is_baby = any(re.search(r"\(\d+Y\)", variant.size, re.IGNORECASE | re.ASCII) for variant in variants)
        is_teen = re.search(r"\bteen\b", name, re.IGNORECASE | re.ASCII) or any(
            variant.size.upper() in {"3XL", "4XL"} for variant in variants
        )
        if is_baby:
            rows, accent, fit = _BABY_WATERSPORT_ROWS, "Baby (2–5 tuổi)", "FIT-BABY"
        elif is_teen:
            rows, accent, fit = _TEEN_WATERSPORT_ROWS, "Teen (12–16 tuổi)", "FIT-TEEN"
        else:
            rows = _KIDS_WETSUIT_ROWS if is_wetsuit else _KIDS_WATERSPORT_ROWS
            accent, fit = "Trẻ em", "FIT-KIDS"
        columns = ("Size", "Chiều cao (cm)", "Cân nặng (kg)")
        intro = "Đối chiếu chiều cao và cân nặng thực tế của bé để chọn size tham khảo cho mẫu đang xem."
        tip = "Ưu tiên số đo hiện tại của bé. Độ tuổi chỉ mang tính tham khảo; kiểm tra độ vừa khi bé vận động."
        measure = "Cho bé đứng thẳng, không mang giày để đo chiều cao. Cân khi mặc đồ nhẹ; đối chiếu cả chiều cao và cân nặng trong cùng một hàng."
    elif gender == "Nam":
        rows, accent, fit = _MENS_WATERSPORT_ROWS, "Nam", "FIT-MAN"
        columns = ("Size", "Cân nặng (kg)", "Chiều cao (cm)", "Vòng ngực (cm)", "Vòng eo (cm)")
        intro = "Bảng số đo nam tham khảo cho áo và quần bơi. Với đồ bơi chuyên tập hoặc wetsuit, cần đối chiếu thêm hướng dẫn của từng mẫu."
        tip = "Ưu tiên vòng ngực khi chọn áo, vòng eo khi chọn quần. Đối chiếu thêm chiều cao và cân nặng."
        measure = "Đo vòng ngực qua phần đầy nhất, vòng eo quanh eo tự nhiên. Giữ thước ngang, sát cơ thể và không kéo căng. Đo chiều cao khi đứng thẳng, không mang giày."
    else:
        rows, accent, fit = _WOMENS_WATERSPORT_ROWS, "Nữ", "FIT-WOMAN"
        columns = ("Size", "Vòng 1 (cm)", "Vòng 2 (cm)", "Vòng 3 (cm)", "Chiều cao (cm)", "Cân nặng (kg)")
        intro = "Bảng số đo nữ tham khảo cho áo bơi, bikini, monokini, váy, quần bơi và wetsuit. Đối chiếu thêm hướng dẫn của từng mẫu khi chọn đồ chuyên tập hoặc giữ nhiệt."
        tip = "Chọn size ôm vừa khi bơi và ưu tiên số đo ba vòng."
        measure = "Dùng thước dây đo quanh ngực, eo và hông. Giữ thước ngang và tránh siết chặt."

    # XXL và 2XL cùng một nhãn quy đổi; không suy diễn số đo cho size chưa có nguồn.
    def normalize(size: str) -> str:
        name = size.upper()
        return "2XL" if name == "XXL" else name

    available = {normalize(variant.size): variant.size for variant in variants}
    covered = {normalize(row[0]) for row in rows}
    missing = tuple(
        (size, "Chưa có số đo tham khảo. Vui lòng liên hệ SOBIE để được tư vấn.")
        for key, size in available.items() if key not in covered
    )
    reference = tuple((available.get(normalize(size), size), *measurements) for size, *measurements in rows)
    return SizeGuide(
        title=title,
        accent=accent,
        tag=f"{fit} · {label}",
        intro=intro,
        tip=tip,
        columns=columns,
        rows=missing + reference,
        measure=measure,
        show_fit_note=True,
    )


def _product_cards(rows) -> tuple[CatalogProductCard, ...]:
    return tuple(
        CatalogProductCard(
            product_id=row.product_id,
            name=row.product_name,
            image_url=row.gallery_url,
            minimum_price=int(row.minimum_price) if row.minimum_price is not None else None,
        )
        for row in rows
    )
