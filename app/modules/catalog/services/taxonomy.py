import asyncio
import re
from collections.abc import Callable
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import UploadFile
from sqlalchemy.exc import IntegrityError
from sqlmodel.ext.asyncio.session import AsyncSession

from app.modules.catalog import cache, schemas
from app.modules.catalog._hard_code_value import SIZE_TYPE_LABELS, SIZE_TYPES
from app.modules.catalog.errors import CatalogError
from app.modules.catalog.repository import products as product_repository
from app.modules.catalog.repository import taxonomy as taxonomy_repository
from app.modules.catalog.repository import variants as variant_repository
from app.modules.catalog.services import _common


_BANNER_DIR = Path(__file__).resolve().parents[3] / "static" / "images" / "collections"
_BANNER_PREFIX = "/static/images/collections/"
_MAX_BANNER_BYTES = 5 * 1024 * 1024
_BANNER_FILENAME = re.compile(r"[a-zA-Z0-9_-]+\.(?:jpe?g|png|webp)")
_COLLECTION_PAGE_SIZE = 7


# UC-17 Quản lý danh mục và bộ sưu tập — Bước 2 và luồng 2a/2c, lọc hai khung danh mục và bộ sưu tập (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
async def get_taxonomy_page(
    session_factory: Callable[[], AsyncSession],
    kind: schemas.TaxonomyKind, query: schemas.TaxonomyListQuery | None = None,
    *, required_key: UUID | None = None,
) -> dict:
    query = query if query is not None else schemas.TaxonomyListQuery()
    q = query.q
    sort = query.sort or "count_desc"
    async with _common._read_session(session_factory) as db:
        home_collections = []
        if kind == "collections":
            home_collections = await taxonomy_repository.read_collections_for_staff(db)
            items = _match_collection_names(home_collections, await _collection_name_keys(db, q))
        else:
            items = await taxonomy_repository.read_taxonomies(db, kind, q)
        if required_key is not None:
            await _common._require_taxonomy_item(db, kind, required_key)
        categories = items if kind == "categories" and not q else await taxonomy_repository.read_taxonomies(db, "categories")
        creation_products = []
        if kind == "collections":
            creation_products = await product_repository.read_products(db, {"sort": "name_asc"}, staff=True)
            memberships = await taxonomy_repository.read_products_taxonomies(
                db, "collections", [product["product_key"] for product in creation_products],
            ) if creation_products else {}
            for product in creation_products:
                product["collections"] = memberships.get(product["product_key"], [])
        items = await _sort_taxonomy_items(db, kind, items, sort)
        context = {
            "kind": kind, "q": q, "sort": sort, "home_collections": home_collections,
            "categories": categories,
            "size_types": SIZE_TYPES, "size_type_labels": SIZE_TYPE_LABELS,
            "creation_products": creation_products,
            "creation_categories": categories if kind == "collections" else [],
            "creation_collections": home_collections,
        }
        context.update(await _taxonomy_panels(db, kind, items, query))
        return context


async def _collection_name_keys(db: AsyncSession, q: str) -> set[UUID] | None:
    if q:
        return {row["key"] for row in await taxonomy_repository.read_taxonomies(db, "collections", q)}
    return None


def _match_collection_names(items: list[dict], keys: set[UUID] | None) -> list[dict]:
    return items if keys is None else [item for item in items if item["key"] in keys]


async def _sort_taxonomy_items(
    db: AsyncSession, kind: schemas.TaxonomyKind, items: list[dict], sort: schemas.TaxonomySort,
) -> list[dict]:
    counts = await taxonomy_repository.read_product_counts_by_taxonomy(db, kind)
    items = [{**item, "product_count": counts.get(item["key"], 0)} for item in items]
    items.sort(key=lambda item: (_common._fold_accents(item["name"]), item["key"]))
    if sort == "name_desc":
        items.sort(key=lambda item: _common._fold_accents(item["name"]), reverse=True)
    elif sort in ("count_asc", "count_desc"):
        items.sort(key=lambda item: item["product_count"], reverse=sort == "count_desc")
    return items


def _filter_taxonomy_items(kind: schemas.TaxonomyKind, items: list[dict], query: schemas.TaxonomyListQuery) -> list[dict]:
    if query.availability != "all":
        with_products = query.availability == "with_products"
        items = [item for item in items if bool(item["product_count"]) == with_products]
    if kind == "collections" and query.home != "all":
        shown = query.home == "shown"
        items = [item for item in items if (item["home_order_no"] is not None) == shown]
    return items


async def _taxonomy_panels(
    db: AsyncSession, kind: schemas.TaxonomyKind, items: list[dict], query: schemas.TaxonomyListQuery,
) -> dict:
    items = _filter_taxonomy_items(kind, items, query)
    selected_key = query.collection_key if kind == "collections" else query.category_key
    selected_position = next((position for position, item in enumerate(items) if item["key"] == selected_key), None)
    collection_context = {}
    if kind == "collections":
        requested = query.collection_page if selected_position is None else selected_position // _COLLECTION_PAGE_SIZE + 1
        collection_page, collection_pages, window = _common._pagination(len(items), requested, page_size=_COLLECTION_PAGE_SIZE)
        collection_context = {
            "home": query.home, "collection_page": collection_page, "collection_pages": collection_pages,
            "collection_total": len(items), "collection_start": window.start + 1 if items else 0,
            "collection_end": min(window.stop, len(items)),
        }
        selected = items[selected_position] if selected_position is not None else next(iter(items[window]), None)
        items = items[window]
    else:
        selected = items[selected_position] if selected_position is not None else next(iter(items), None)
    products, total = [], 0
    requested_page = query.page if selected_position is not None else 1
    page_size = 10
    if selected:
        products, total = await taxonomy_repository.read_products_by_taxonomy(
            db, kind, selected["key"], q=query.product_q, page=requested_page, limit=page_size,
            status=None if query.product_status == "all" else query.product_status.upper(),
        )
    page, pages, window = _common._pagination(total, requested_page, page_size=page_size)
    return {
        **collection_context, "items": items, "selected_item": selected,
        "selected_category": selected if kind == "categories" else None,
        "products": products, "product_total": total,
        "availability": query.availability, "product_q": query.product_q, "product_status": query.product_status,
        "page": page, "pages": pages, "page_start": window.start + 1 if total else 0,
        "page_end": min(window.stop, total),
    }


# UC-17 Quản lý danh mục và bộ sưu tập — Luồng 2c, chuyển trạng thái chi tiết cũ sang hai khung (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
def get_taxonomy_detail(
    kind: schemas.TaxonomyKind, item_key: UUID, query: schemas.TaxonomyListQuery,
) -> schemas.TaxonomyListQuery:
    selection = "category_key" if kind == "categories" else "collection_key"
    return query.model_copy(update={selection: item_key, "q": "", "product_q": query.product_q or query.q})


async def get_created_collection_query(
    session_factory: Callable[[], AsyncSession],
    key: UUID, query: schemas.TaxonomyListQuery,
) -> schemas.TaxonomyListQuery:
    query = query.model_copy(update={"collection_key": key, "collection_page": 1, "page": 1})
    try:
        async with _common._read_session(session_factory) as db:
            collections = await taxonomy_repository.read_collections_for_staff(db)
            items = await _sort_taxonomy_items(db, "collections", collections, query.sort or "count_desc")
            matched = await _collection_name_keys(db, query.q)
    except CatalogError:
        # The create has committed. Use a view that can show the new collection on reload.
        return query.model_copy(update={"q": "", "availability": "all", "home": "all"})

    created = next((item for item in items if item["key"] == key), None)
    if created is None:
        return query
    if matched is not None and key not in matched:
        query = query.model_copy(update={"q": ""})
        matched = None
    if query.availability != "all" and bool(created["product_count"]) != (query.availability == "with_products"):
        query = query.model_copy(update={"availability": "all"})
    if query.home != "all" and (created["home_order_no"] is not None) != (query.home == "shown"):
        query = query.model_copy(update={"home": "all"})
    filtered = _filter_taxonomy_items("collections", _match_collection_names(items, matched), query)
    position = next(position for position, item in enumerate(filtered) if item["key"] == key)
    return query.model_copy(update={"collection_page": position // _COLLECTION_PAGE_SIZE + 1})


async def get_taxonomy_candidates(
    session_factory: Callable[[], AsyncSession],
    kind: schemas.TaxonomyKind, item_key: UUID, query: schemas.TaxonomyCandidatesQuery,
) -> dict:
    async with _common._read_session(session_factory) as db:
        item = await _common._require_taxonomy_item(db, kind, item_key)
        items, _ = await taxonomy_repository.read_products_by_taxonomy(
            db, kind, item_key, q=query.q, candidates=True, category_key=query.category_key, limit=50,
            size_type=item.category_size_type if kind == "categories" else None,
        )
    return {"kind": kind, "items": items}


# UC-17 Quản lý danh mục và bộ sưu tập — Luồng 2d, chuyển danh mục hoặc thêm sản phẩm vào bộ sưu tập (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
async def add_taxonomy_products(
    session_factory: Callable[[], AsyncSession],
    kind: schemas.TaxonomyKind, item_key: UUID, body: schemas.TaxonomyProductsForm,
) -> int:
    async with _common._write_transaction(session_factory) as db:
        if kind == "categories":
            await _common._lock_category_sizes(db)
        item = await _common._require_taxonomy_item(db, kind, item_key, key_share=kind == "collections")
        keys = await _require_taxonomy_products(db, body)
        try:
            if kind == "categories":
                added = await _move_category_products(db, item_key, item.category_size_type, keys)
            else:
                added = await taxonomy_repository.create_product_collections(db, item_key, keys)
        except IntegrityError as exc:
            if getattr(exc.orig, "sqlstate", None) == "23503":
                raise CatalogError("Có sản phẩm không còn tồn tại, vui lòng tải lại danh sách", 404) from exc
            raise
    await cache.invalidate(cache.TAXA, cache.PRODUCTS)
    return added


# UC-17 Quản lý danh mục và bộ sưu tập — Luồng 2e, gỡ sản phẩm khỏi bộ sưu tập (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
async def remove_taxonomy_products(
    session_factory: Callable[[], AsyncSession], item_key: UUID, body: schemas.TaxonomyProductsRemoveForm,
) -> int:
    async with _common._write_transaction(session_factory) as db:
        await _common._require_taxonomy_item(db, "collections", item_key, key_share=True)
        keys = await _require_taxonomy_products(db, body)
        removed = await taxonomy_repository.delete_product_collections(db, item_key, keys)
    await cache.invalidate(cache.TAXA, cache.PRODUCTS)
    return removed


async def _require_taxonomy_products(
    db: AsyncSession, body: schemas.TaxonomyProductsForm | schemas.CollectionCreateForm,
) -> list[UUID]:
    keys = sorted(set(body.product_key))
    if await taxonomy_repository.read_a_product_count_by_keys(db, keys) != len(keys):
        raise CatalogError("Có sản phẩm không còn tồn tại, vui lòng tải lại danh sách", 404)
    return keys


async def _require_unique_taxonomy_name(
    db: AsyncSession, kind: schemas.TaxonomyKind, name: str, *, exclude_key: UUID | None = None,
) -> None:
    if await taxonomy_repository.read_a_taxonomy_by_name(db, kind, name, exclude_key=exclude_key) is not None:
        raise CatalogError("Tên đã tồn tại", 409)


@asynccontextmanager
async def _taxonomy_write(
    session_factory: Callable[[], AsyncSession],
    kind: schemas.TaxonomyKind, body: schemas.TaxonomyNameForm,
):
    _validate_taxonomy_name(body.name)
    image_url = None
    if kind == "collections" and isinstance(body, schemas.CollectionForm) and body.banner_image:
        image_url = await _store_banner(body.banner_image)
    try:
        async with _common._write_transaction(session_factory) as db:
            await taxonomy_repository.create_a_catalog_lock(db, f"catalog.name.{_common._TAXONOMY_TABLES[kind]}")
            yield db, image_url
    except BaseException:
        await _unlink_banner(image_url)
        raise


async def _remove_unused_banner(session_factory: Callable[[], AsyncSession], image_url: str | None) -> None:
    if not image_url or not image_url.startswith(_BANNER_PREFIX):
        return
    try:
        async with _common._read_session(session_factory) as db:
            if await taxonomy_repository.read_a_collection_banner_exists(db, image_url):
                return
    except CatalogError:
        _common._logger.warning("Could not check references before removing a collection banner")
        return
    await _unlink_banner(image_url)


# UC-17 Quản lý danh mục và bộ sưu tập — Bước 3–5, tạo danh mục rỗng hoặc tạo bộ sưu tập (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
async def create_taxonomy(
    session_factory: Callable[[], AsyncSession],
    kind: schemas.TaxonomyKind, body: schemas.TaxonomyNameForm,
) -> UUID:
    if kind == "collections" and (not isinstance(body, schemas.CollectionForm) or body.banner_image is None):
        raise CatalogError("Vui lòng chọn ảnh banner")
    async with _taxonomy_write(session_factory, kind, body) as (db, image_url):
        await _require_unique_taxonomy_name(db, kind, body.name)
        if kind == "categories":
            assert isinstance(body, schemas.CategoryCreateForm)
            key = await taxonomy_repository.create_a_category(db, body.name, body.size_type)
        else:
            assert isinstance(body, schemas.CollectionForm)
            keys = []
            if isinstance(body, schemas.CollectionCreateForm) and body.product_key:
                keys = await _require_taxonomy_products(db, body)
            key = await taxonomy_repository.create_a_collection(db, body.name, image_url, body.banner_description)
            if keys:
                try:
                    await taxonomy_repository.create_product_collections(db, key, keys)
                except IntegrityError as exc:
                    if getattr(exc.orig, "sqlstate", None) == "23503":
                        raise CatalogError("Có sản phẩm không còn tồn tại, vui lòng tải lại danh sách", 404) from exc
                    raise
    await cache.invalidate(cache.TAXA, cache.PRODUCTS)
    return key


# UC-17 Quản lý danh mục và bộ sưu tập — Luồng 3a, kiểm tra loại size khi sửa danh mục hoặc cập nhật bộ sưu tập (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
async def rename_taxonomy(
    session_factory: Callable[[], AsyncSession],
    kind: schemas.TaxonomyKind, item_key: UUID, body: schemas.TaxonomyNameForm,
) -> None:
    unused_image = None
    async with _taxonomy_write(session_factory, kind, body) as (db, image_url):
        item = await _common._require_taxonomy_item(db, kind, item_key, lock=True)
        await _require_unique_taxonomy_name(db, kind, body.name, exclude_key=item_key)
        if kind == "collections" and isinstance(body, schemas.CollectionForm):
            old_image = item.collection_banner_image_url
            description = item.collection_banner_description
            if "banner_description" in body.model_fields_set:
                description = body.banner_description
            image_url = image_url or old_image
            await taxonomy_repository.update_a_collection(db, item, body.name, image_url, description)
            if old_image != image_url:
                unused_image = old_image
        else:
            assert isinstance(body, schemas.CategoryEditForm)
            if item.category_size_type != body.size_type:
                names = await variant_repository.read_sizes_for_variants(db, category_key=item_key)
                _common._check_size_type(body.size_type, names, field="size_type")
            await taxonomy_repository.update_a_category(db, item, body.name, body.size_type)
    await cache.invalidate(cache.TAXA, cache.PRODUCTS)
    await _remove_unused_banner(session_factory, unused_image)


# UC-17 Quản lý danh mục và bộ sưu tập — Luồng 2b, khóa và lưu toàn bộ thứ tự trang chủ (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
async def set_collection_home_order(session_factory: Callable[[], AsyncSession], keys: list[UUID]) -> None:
    if len(keys) > 5 or len(keys) != len(set(keys)):
        raise CatalogError("Chỉ chọn tối đa 5 bộ sưu tập khác nhau")
    async with _common._write_transaction(session_factory) as db:
        await taxonomy_repository.create_a_catalog_lock(db, f"catalog.name.{_common._TAXONOMY_TABLES['collections']}")
        collections = await taxonomy_repository.read_collections_for_update(db, keys)
        by_key = {item.collection_key: item for item in collections}
        if any(key not in by_key for key in keys):
            raise CatalogError("Không tìm thấy bộ sưu tập đã chọn", 404)
        await taxonomy_repository.update_collections_home_order(db, collections, [by_key[key] for key in keys])
    await cache.invalidate(cache.TAXA, cache.PRODUCTS)


# UC-17 Quản lý danh mục và bộ sưu tập — Luồng 3b, chặn xóa danh mục đang có sản phẩm hoặc xóa bộ sưu tập (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
async def delete_taxonomy(
    session_factory: Callable[[], AsyncSession],
    kind: schemas.TaxonomyKind, item_key: UUID, body: schemas.ConfirmForm,
) -> None:
    unused_image = None
    async with _common._write_transaction(session_factory) as db:
        await taxonomy_repository.create_a_catalog_lock(db, f"catalog.name.{_common._TAXONOMY_TABLES[kind]}")
        item = await _common._require_taxonomy_item(db, kind, item_key, lock=True)
        if kind == "collections":
            unused_image = item.collection_banner_image_url
        else:
            counts = await taxonomy_repository.read_product_counts_by_taxonomy(db, kind)
            if counts.get(item_key, 0):
                raise CatalogError("Chỉ có thể xóa danh mục không có sản phẩm", 409)
        await taxonomy_repository.delete_a_taxonomy(db, kind, item_key)
    await cache.invalidate(cache.TAXA, cache.PRODUCTS)
    await _remove_unused_banner(session_factory, unused_image)


async def _move_category_products(
    db: AsyncSession, category_key: UUID, size_type: schemas.SizeType, keys: list[UUID],
) -> int:
    source_size_types = await taxonomy_repository.read_categories_size_types(db, keys)
    if source_size_types - {size_type}:
        message = "Chỉ chuyển được sản phẩm thuộc danh mục cùng loại size"
        raise CatalogError(message, 409, errors={"product_key": message})
    names = await variant_repository.read_sizes_for_variants(db, product_keys=keys)
    _common._check_size_type(size_type, names, field="product_key")
    return await taxonomy_repository.update_products_category(db, category_key, keys)


def _banner_extension(data: bytes) -> str:
    if len(data) > _MAX_BANNER_BYTES:
        raise CatalogError("Ảnh banner tối đa 5 MB")
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return "webp"
    raise CatalogError("Ảnh banner phải là JPEG, PNG hoặc WebP")


def _write_banner(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    target = path.open("xb")
    try:
        with target:
            target.write(data)
    except OSError:
        path.unlink(missing_ok=True)
        raise


async def _store_banner(upload: UploadFile) -> str:
    data = await upload.read(_MAX_BANNER_BYTES + 1)
    extension = _banner_extension(data)
    filename = f"{uuid4()}.{extension}"
    image_url = _BANNER_PREFIX + filename
    write = asyncio.create_task(asyncio.to_thread(_write_banner, _BANNER_DIR / filename, data))
    try:
        await asyncio.shield(write)
    except asyncio.CancelledError:
        try:
            await write
        except OSError:
            _common._logger.exception("Could not write collection banner")
        else:
            await _unlink_banner(image_url)
        raise
    except OSError:
        _common._logger.exception("Could not write collection banner")
        raise CatalogError("Không thể lưu ảnh banner, vui lòng thử lại", 503) from None
    return image_url


async def _unlink_banner(image_url: str | None) -> None:
    if not image_url or not image_url.startswith(_BANNER_PREFIX):
        return
    filename = image_url.removeprefix(_BANNER_PREFIX)
    if not _BANNER_FILENAME.fullmatch(filename):
        return
    try:
        await asyncio.to_thread((_BANNER_DIR / filename).unlink, missing_ok=True)
    except OSError:
        _common._logger.exception("Could not remove collection banner %s", filename)


def _validate_taxonomy_name(name: str) -> None:
    if len(name) > 255:
        raise CatalogError("Tên vượt quá độ dài cho phép")
