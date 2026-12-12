"""Exception nghiệp vụ của module shopping.

Router bắt `errors.X`; service ném `errors.X`.
"""


# UC-18: giỏ hàng.
class CartMergeConflict(Exception):
    """A merge key was already used with a different cart."""


class CartItemRejected(Exception):
    """Biến thể không còn bán hoặc số lượng cộng dồn vượt tồn kho."""

    def __init__(self, message: str, available: int | None = None, in_cart: int = 0):
        super().__init__(message)
        self.available = available
        self.in_cart = in_cart


# UC-38: danh sách yêu thích.
class WishlistProductNotFound(Exception):
    """Sản phẩm không tồn tại hoặc đã ngừng bán."""
