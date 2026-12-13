"""Exception nghiệp vụ của module promotion.

Router bắt `errors.X`; service ném `errors.X`.
"""


# UC-28, UC-29, UC-30: kiểm tra form tạo khuyến mãi và thứ tự voucher trên trang chủ.
class PromotionValidationError(ValueError):
    """A field-specific validation error safe to show beside an input."""

    def __init__(self, field: str, message: str):
        super().__init__(message)
        self.field = field


class ProductConflicts(PromotionValidationError):
    def __init__(self, conflicts: dict[str, str]):
        super().__init__("product_id", "Sản phẩm không còn áp dụng được: " + ", ".join(conflicts))
        self.conflicts = conflicts


class PromotionValidationErrors(PromotionValidationError):
    """Nhiều lỗi kiểm tra theo từng trường trên form tạo khuyến mãi."""

    def __init__(self, errors: dict[str, str]):
        first_field, first_message = next(iter(errors.items()))
        super().__init__(first_field, first_message)
        self.errors = dict(errors)
