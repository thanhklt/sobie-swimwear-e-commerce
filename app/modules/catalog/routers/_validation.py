from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError


_FIELD_MESSAGES = {
    "name": "Tên bắt buộc, tối đa 255 ký tự",
    "description": "Mô tả không hợp lệ",
    "category_key": "Vui lòng chọn danh mục hợp lệ",
    "size_type": "Vui lòng chọn loại size hợp lệ",
    "status": "Trạng thái không hợp lệ",
    "confirm": "Cần xác nhận xóa",
    "order_no": "Thứ tự ảnh phải là số nguyên dương",
    "upload_order_no": "Mỗi ảnh cần một thứ tự dương và không trùng",
    "sell_price": "Giá bán phải là số nguyên lớn hơn 0",
    "sort": "Sắp xếp không hợp lệ",
    "page": "Trang phải là số nguyên",
    "min_price": "Khoảng giá phải là số nguyên VND từ 0 đến 999999999999",
    "max_price": "Khoảng giá phải là số nguyên VND từ 0 đến 999999999999",
    "kind": "Không tìm thấy loại phân loại",
    "slug": "Không tìm thấy trang",
}


def _field_errors(exc: ValidationError | RequestValidationError) -> dict[str, str]:
    errors = {}
    for error in exc.errors():
        loc = error["loc"]
        if loc and loc[0] in {"query", "path", "body"}:
            loc = loc[1:]
        field = str(loc[0]) if loc else "form"
        product_price = field == "sell_prices" and len(loc) > 1
        if product_price:
            field = "sell_price"
        code = error["type"]
        if code.startswith("catalog_"):
            field = error.get("ctx", {}).get("field", field)
            message = error["msg"]
        elif field == "page" and code == "greater_than_equal":
            message = "Trang phải là số nguyên dương"
        elif field == "banner_image" and code == "missing":
            message = "Vui lòng chọn ảnh banner"
        elif field == "collection_key" and code == "too_long":
            message = "Chỉ chọn tối đa 5 bộ sưu tập"
        elif field == "size_key" and code in {"missing", "too_short"}:
            message = "Vui lòng chọn size"
        elif field == "sell_price" and code == "less_than_equal":
            message = "Giá vượt giới hạn cho phép"
        elif field in _FIELD_MESSAGES:
            message = _FIELD_MESSAGES[field]
        elif field == "key" or field.endswith("_key"):
            message = "Khóa không hợp lệ"
        else:
            message = "Dữ liệu không hợp lệ"
        if product_price:
            field = f"sell_price_{loc[1]}"
        elif field == "sell_price" and len(loc) > 1 and isinstance(loc[1], int):
            field = f"{field}.{loc[1]}"
        errors.setdefault(field, message)
    return errors

