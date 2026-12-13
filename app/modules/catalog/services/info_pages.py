from app.modules.catalog import _hard_code_value as size_data
from app.modules.catalog import schemas
from app.modules.catalog.schemas import SizeGuide


# UC-13 Xem trang giới thiệu, chính sách, FAQ — Main 3, 6 (specs/use-cases/catalog/UC-13-view-info-pages.md)
async def get_info_page(slug: schemas.InfoPageSlug) -> dict[str, str | tuple[SizeGuide, ...]]:
    if slug == "size-guide":
        return {
            "title": "Bảng size SOBIE",
            "apparel_guides": tuple(size_data.APPAREL_GUIDES.values()),
            "accessory_guides": (size_data.FIN_GUIDE, size_data.SHOE_GUIDE),
        }
    titles = {"about": "Giới thiệu", "policy": "Chính sách", "faq": "Câu hỏi thường gặp"}
    return {"title": titles[slug]}
