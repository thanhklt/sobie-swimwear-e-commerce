import re
from collections.abc import Callable

from sqlmodel.ext.asyncio.session import AsyncSession

from app.modules.catalog import cache, schemas
from app.modules.catalog.repository import products as product_repository
from app.modules.catalog.repository import storefront as storefront_repository
from app.modules.catalog.repository import taxonomy as taxonomy_repository
from app.modules.catalog.schemas import CatalogGroup
from app.modules.catalog.services import _common
from app.modules.catalog.services import home as home_service


_STOREFRONT_FILTERS = {
    "category": "categories",
    "collection": "collections",
    "gender": "genders",
    "size": "sizes",
}


# UC-10 Xem sản phẩm theo danh mục — Bước 1, tải mọi danh mục theo tên cho menu (specs/use-cases/catalog/UC-10-browse-category.md)
async def get_navigation_groups(session_factory: Callable[[], AsyncSession]) -> tuple[CatalogGroup, ...]:
    async with session_factory() as db:
        return (await _common._storefront_taxa(db)).navigation


# UC-11 Tìm kiếm sản phẩm — Bước 4 và 5d, ưu tiên còn hàng trước tiêu chí sắp xếp và phân trang (specs/use-cases/catalog/UC-11-search-products.md)
# UC-10 Xem sản phẩm theo danh mục — Bước 4, ưu tiên còn hàng trước tiêu chí sắp xếp (specs/use-cases/catalog/UC-10-browse-category.md)
# UC-18 Quản lý giỏ hàng — Main 1a (specs/use-cases/shopping/UC-18-manage-cart.md)
async def search_products(session_factory: Callable[[], AsyncSession], query: schemas.SearchQuery) -> dict:
    filters = {}
    product_filters = {"sort": query.sort or "newest"}
    if query.q:
        product_filters["q"] = query.q

    async with _common._read_session(session_factory) as db:
        if query.best_sellers:
            from app.modules.reporting import facade as reporting

            ranked = await reporting.get_top_sellers(db)
            eligible = await storefront_repository.read_products_for_home(
                db, 10, product_ids=[seller.product_id for seller in ranked[:15]],
            )
            product_filters["product_ids"] = [row.product_id for row in eligible]
            filters["best_sellers"] = query.best_sellers

        if query.best_sellers:
            taxa = await _common._taxonomies(db)
        else:
            snapshot = await _common._storefront_taxa(db)
            taxa = {
                kind: [{"key": item.key, "name": item.name} for item in getattr(snapshot, kind)]
                for kind in _common._TAXONOMY_TABLES
            }
        for field, kind in _STOREFRONT_FILTERS.items():
            value = getattr(query, field)
            if not value:
                continue
            names = [value] if isinstance(value, str) else list(dict.fromkeys(value))
            matches = (
                await taxonomy_repository.read_taxonomies_by_names(db, kind, names)
                if query.best_sellers else _match_taxa(taxa[kind], names)
            )
            if not matches:
                continue
            if isinstance(value, list):
                filters[field] = [row["name"] for row in matches]
                product_filters[f"{field}_keys"] = [row["key"] for row in matches]
            else:
                filters[field] = matches[0]["name"]
                product_filters[f"{field}_key"] = matches[0]["key"]

        if query.best_sellers:
            cards = await home_service._home_cards(session_factory, db, eligible)
            cards_by_id = {card.product_id: card for card in cards.values()}
            rows = await product_repository.read_products(db, product_filters)
            items = [cards_by_id[row["product_id"]] for row in rows if row["product_id"] in cards_by_id]
            if query.sort is None:
                rank = {product_id: index for index, product_id in enumerate(product_filters["product_ids"])}
                items.sort(key=lambda item: rank[item.product_id])
            elif query.sort in ("price_asc", "price_desc"):
                items = sorted(
                    sorted(items, key=lambda item: item.product_id),
                    key=_common._card_price, reverse=query.sort == "price_desc",
                )
            items.sort(key=lambda item: item.out_of_stock)
        else:
            products = await _common._storefront_products(db)
            items = [
                _common._listing_card(row)
                for row in _filter_products(products, product_filters)
            ]

    lower, upper = query.min_price, query.max_price
    domain = [_common._card_price(item) for item in items]
    domain.extend(bound for bound in (lower, upper) if bound is not None)
    if lower is not None or upper is not None:
        items = [
            item for item in items
            if (lower is None or _common._card_price(item) >= lower)
            and (upper is None or _common._card_price(item) <= upper)
        ]
    page, pages, window = _common._pagination(len(items), query.page, page_size=12)
    pagination_filters = [
        (field, name)
        for field, value in filters.items()
        for name in (value if isinstance(value, list) else [value])
    ]
    if query.q:
        pagination_filters.append(("q", query.q))
    if query.sort:
        pagination_filters.append(("sort", query.sort))
    if lower is not None:
        pagination_filters.append(("min_price", lower))
    if upper is not None:
        pagination_filters.append(("max_price", upper))
    return {
        "items": tuple(items[window]),
        "filters": {
            **filters,
            "q": query.q,
            "sort": query.sort or ("" if query.best_sellers else "newest"),
            "min_price": lower if lower is not None else "",
            "max_price": upper if upper is not None else "",
        },
        "pagination_filters": pagination_filters,
        "taxa": taxa,
        "total": len(items),
        "pages": pages,
        "page": page,
        "staff": False,
        "price_filter": {"min": min(domain, default=0), "max": max(domain, default=0)},
    }


def _match_taxa(taxa, names):
    def normalize(name: str) -> str:
        return re.sub(r"\s+", " ", name.strip(" ")).lower()

    normalized = {normalize(name) for name in names}
    return [item for item in taxa if normalize(item["name"]) in normalized]


def _filter_products(products: list[cache.Product], filters: dict) -> list[cache.Product]:
    keyword = _common._fold_accents(filters.get("q", ""))
    category = filters.get("category_key")
    categories = set(filters.get("category_keys", ()))
    gender = filters.get("gender_key")
    size = filters.get("size_key")
    collections = set(filters.get("collection_keys", ()))

    matched = []
    for row in products:
        category_keys = {item.key for item in row.categories}
        if (category and category not in category_keys) or (categories and categories.isdisjoint(category_keys)):
            continue
        if (
            (not gender or row.gender.key == gender)
            and (not size or size in row.size_keys)
            and (not collections or any(item.key in collections for item in row.collections))
            and (not keyword or keyword in _common._fold_accents(row.product_name)
                 or keyword in _common._fold_accents(row.product_description or ""))
        ):
            matched.append(row)
    return _common._sort_products(matched, filters["sort"])
