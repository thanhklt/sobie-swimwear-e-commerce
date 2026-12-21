"use strict";

const element = id => document.getElementById(id);
const product = JSON.parse(element("product-data").textContent);
const formatter = new Intl.NumberFormat("vi-VN");
const formatPrice = price => formatter.format(price) + "₫";
const formatSize = label => label === "OSFA" ? "Một cỡ (OSFA)" : label;
const thumbnailButtons = element("thumbs");
const sizeButtons = element("sizes");
const quantityControl = element("quantity");
const addButton = element("add");
const addLabel = element("add-label");
const notice = element("notice");
const stickyPurchase = element("sticky-purchase");
const stickySizeButtons = element("sticky-sizes");
const stickyAddButton = element("sticky-add");
const { readGuestCart, guestQuantity, totalQuantity, setCount: setCartCount, storeGuestQuantity,
  canAddGuestLine, guestCartFullMessage } = window.SobieCart;
const soldOutText = "Tạm hết hàng";
let selected = null;
let currentPhoto = 0;
let busy = false;

function button(label) {
  const item = document.createElement("button");
  item.type = "button";
  item.textContent = label;
  item.setAttribute("aria-pressed", "false");
  return item;
}

function showPhoto(index) {
  currentPhoto = index;
  element("hero").src = product.images[index];
  element("sticky-photo").src = product.images[index];
  element("hero").alt = product.name + " · ảnh " + (index + 1);
  element("photo-count").textContent = (index + 1) + " / " + product.images.length;
  Array.from(thumbnailButtons.children).forEach((thumb, i) => {
    thumb.setAttribute("aria-pressed", String(i === index));
  });
}

function quantity() {
  const value = Number(quantityControl.value);
  return Number.isSafeInteger(value) && value > 0 ? value : 1;
}

function stockForSelection() {
  const variant = product.variants[selected];
  if (!variant) return 0;
  return Math.max(0, variant.stockQuantity - (variant.inCart ?? 0));
}

function changeQuantity(value) {
  const available = stockForSelection();
  const requested = Number.isSafeInteger(value) ? value : 1;
  quantityControl.value = available > 0 ? Math.max(1, Math.min(requested, available)) : 1;
  if (!quantityControl.disabled) {
    quantityControl.max = String(available);
    element("less").disabled = quantity() === 1;
    element("more").disabled = quantity() >= available;
  }
}

function updateSelection() {
  const variant = product.variants[selected];
  const price = variant?.price ?? product.minimumPrice;
  const salePrice = variant ? variant.salePrice : product.minimumSalePrice;
  const onSale = salePrice !== null;
  const currentPrice = onSale ? salePrice : price;
  const formattedPrice = formatPriceRange(
    currentPrice, variant ? currentPrice : onSale ? product.maximumSalePrice : product.maximumPrice
  );
  if (currentPrice !== null) {
    element("current-price").textContent = formattedPrice;
    const original = element("original-price");
    original.hidden = !onSale;
    original.textContent = onSale ? formatPriceRange(price, variant ? price : product.maximumPrice) : "";
    const badge = element("discount-badge");
    badge.hidden = !product.discountPercent || (Boolean(variant) && (!onSale || variant.stockQuantity <= 0));
    badge.textContent = onSale ? `-${product.discountPercent}%` : "Giảm theo size";
  }
  [sizeButtons, stickySizeButtons].forEach(group => {
    Array.from(group.children).forEach((size, index) => {
      size.setAttribute("aria-pressed", String(selected === index));
    });
  });

  const hasPrice = product.minimumPrice !== null;
  const soldOut = variant
    ? variant.stockQuantity === 0
    : hasPrice && !product.variants.some(item => item.price !== null && item.stockQuantity > 0);
  const cartFull = !!variant && !soldOut && stockForSelection() === 0;
  const canBuy = !!variant && !soldOut && !cartFull && !busy;
  quantityControl.disabled = !canBuy;
  element("less").disabled = !canBuy;
  element("more").disabled = !canBuy;
  addButton.disabled = !hasPrice || soldOut || cartFull || busy;
  addLabel.textContent = busy ? "Đang thêm…" : soldOut ? soldOutText : "Thêm vào giỏ hàng";
  addButton.setAttribute("aria-busy", String(busy));
  stickyAddButton.disabled = addButton.disabled;
  stickyAddButton.textContent = busy ? "Đang thêm…" : soldOut ? soldOutText : "Thêm vào giỏ →";
  stickyAddButton.setAttribute("aria-busy", String(busy));
  element("sticky-price").textContent = formattedPrice;
  const stockLabel = element("sticky-stock");
  stockLabel.textContent = !hasPrice ? "Tạm ngừng kinh doanh" : soldOut ? soldOutText : variant ? "Còn hàng" : "Chọn size";
  stockLabel.dataset.stock = !hasPrice || soldOut ? "sold-out" : variant ? "available" : "unselected";
  notice.toggleAttribute("data-sold-out", !!soldOut);
  if (!hasPrice) setPurchaseNotice("Sản phẩm tạm ngừng kinh doanh");
  else if (soldOut) setPurchaseNotice(variant ? "Size " + formatSize(variant.label) + " · " + soldOutText : soldOutText);
  else if (cartFull) setPurchaseNotice("Chỉ còn " + variant.stockQuantity + " sản phẩm");
  else {
    setPurchaseNotice(variant ? "Còn hàng" : "");
    if (!variant) notice.textContent = "Chọn size để xem tồn kho.";
  }

  const previous = quantity();
  changeQuantity(previous);
  if (previous > quantity() && canBuy) {
    setPurchaseNotice("Số lượng đã được điều chỉnh về mức tồn kho tối đa (" + quantity() + ")");
  }
}

function formatPriceRange(minimum, maximum) {
  if (minimum === null) return "";
  return formatPrice(minimum) + (minimum === maximum ? "" : " – " + formatPrice(maximum));
}

function setPurchaseNotice(message) {
  notice.textContent = message;
  element("sticky-notice").textContent = message === "Còn hàng" ? "" : message;
}

async function addToCart() {
  const variant = product.variants[selected];
  if (!variant) {
    setPurchaseNotice("Vui lòng chọn size");
    return;
  }
  if (busy || stockForSelection() === 0 || variant.price === null) return;
  const items = product.isCustomer ? [] : readGuestCart();
  if (!product.isCustomer && !canAddGuestLine(items, variant.key)) {
    setPurchaseNotice(guestCartFullMessage);
    return;
  }

  busy = true;
  const count = quantity();
  updateSelection();
  const previous = guestQuantity(items, variant.key);
  let message;
  try {
    const response = await fetch(product.cartUrl, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "same-origin",
      body: JSON.stringify({ variant_key: variant.key, quantity: count, guest_quantity: previous })
    });
    const result = await response.json();
    if (!response.ok) {
      message = result.message || "Vui lòng thử lại.";
      if (typeof result.available === "number") {
        variant.stockQuantity = result.available;
        variant.inCart = result.in_cart;
        renderSizes();
      }
    } else if (result.cart_count !== null) {
      if (variant.inCart !== undefined) variant.inCart = result.quantity;
      setCartCount(result.cart_count);
      message = "Đã thêm vào giỏ hàng";
      window.dispatchEvent(new Event("sobie:open-cart"));
    } else if (product.isCustomer) {
      message = "Phiên đăng nhập đã hết hạn. Vui lòng tải lại trang.";
    } else {
      message = storeGuestQuantity(variant.key, result.quantity, previous)
        ? "Đã thêm vào giỏ hàng"
        : "Giỏ hàng vừa thay đổi. Vui lòng thử lại.";
      if (variant.inCart !== undefined) {
        variant.inCart = guestQuantity(readGuestCart(), variant.key);
      }
      window.dispatchEvent(new Event("sobie:open-cart"));
    }
  } catch {
    message = "Không thể cập nhật giỏ hàng. Vui lòng thử lại.";
  } finally {
    busy = false;
    updateSelection();
    if (product.variants[selected] === variant) setPurchaseNotice(message);
  }
}

const wishlistButton = element("wishlist-button");
wishlistButton.addEventListener("click", async () => {
  if (!product.isCustomer) {
    location.assign(product.loginUrl);
    return;
  }

  const status = element("wishlist-notice");
  status.textContent = "";
  wishlistButton.disabled = true;
  wishlistButton.setAttribute("aria-busy", "true");
  try {
    const response = await fetch(product.wishlistUrl, {
      method: wishlistButton.getAttribute("aria-pressed") === "true" ? "DELETE" : "PUT",
      credentials: "same-origin"
    });
    if (response.status === 401) {
      location.assign(product.loginUrl);
      return;
    }
    const result = await response.json();
    if (!response.ok) {
      status.textContent = result.message || "Không thể cập nhật yêu thích. Vui lòng thử lại.";
      return;
    }
    wishlistButton.setAttribute("aria-pressed", String(result.liked));
    wishlistButton.setAttribute("aria-label", result.liked ? "Bỏ khỏi yêu thích" : "Thêm vào yêu thích");
    if (window.SobieWishlist && typeof result.wishlist_count === "number") {
      window.SobieWishlist.setCount(result.wishlist_count);
    }
  } catch {
    status.textContent = "Không thể cập nhật yêu thích. Vui lòng thử lại.";
  } finally {
    wishlistButton.disabled = false;
    wishlistButton.removeAttribute("aria-busy");
  }
});

function renderSizes() {
  [sizeButtons, stickySizeButtons].forEach(group => group.replaceChildren(...product.variants.map((variant, index) => {
    const compact = group === stickySizeButtons;
    const size = button(formatSize(variant.label));
    size.className = compact ? "sticky-size" : "size";
    size.disabled = variant.price === null;
    if (variant.price !== null && variant.stockQuantity === 0) {
      size.setAttribute("data-sold-out", "");
      size.setAttribute("aria-label", "Size " + formatSize(variant.label) + " · " + soldOutText);
      size.title = soldOutText;
    }
    size.addEventListener("click", () => {
      selected = selected === index ? null : index;
      updateSelection();
    });
    return size;
  })));
}

function setupTabs() {
  const tabList = element("product-tabs");
  const sizeTab = element("size-tab");
  const guide = element("huong-dan-size");
  const sizeLinks = document.querySelectorAll("[data-size-tab]");
  const tabs = Array.from(tabList.querySelectorAll('[role="tab"]'));
  function activateTab(active) {
    tabs.forEach(tab => {
      const selected = tab === active;
      tab.setAttribute("aria-selected", String(selected));
      tab.tabIndex = selected ? 0 : -1;
      element(tab.getAttribute("aria-controls")).hidden = !selected;
    });
  }

  tabs.forEach((tab, index) => {
    tab.addEventListener("click", () => activateTab(tab));
    tab.addEventListener("keydown", event => {
      const targetIndex = {
        ArrowLeft: (index + tabs.length - 1) % tabs.length,
        ArrowRight: (index + 1) % tabs.length,
        Home: 0,
        End: tabs.length - 1
      }[event.key];
      if (targetIndex === undefined) return;
      event.preventDefault();
      const target = tabs[targetIndex];
      activateTab(target);
      target.focus();
    });
  });
  if (sizeTab && guide) {
    sizeLinks.forEach(link => link.addEventListener("click", event => {
      event.preventDefault();
      guide.querySelector("details").open = true;
      activateTab(sizeTab);
      tabList.scrollIntoView({ block: "start" });
      sizeTab.focus();
    }));
  }
  activateTab(tabs[0]);
  tabList.hidden = false;
}

setupTabs();
element("picker")?.addEventListener("change", event => { location.href = event.target.value; });
if (!product.isCustomer) {
  setCartCount(totalQuantity());
}
thumbnailButtons.replaceChildren(...product.images.map((url, index) => {
  const thumb = button("");
  thumb.className = "thumb";
  thumb.setAttribute("aria-label", "Xem ảnh " + (index + 1));
  const image = document.createElement("img");
  image.src = url;
  image.alt = "";
  image.loading = "lazy";
  image.referrerPolicy = "no-referrer";
  thumb.append(image);
  thumb.addEventListener("click", () => showPhoto(index));
  return thumb;
}));
if (product.images.length) {
  thumbnailButtons.hidden = false;
  showPhoto(0);
}
if (product.images.length > 1) {
  const galleryControls = [[element("photo-previous"), -1], [element("photo-next"), 1]];
  for (const [control, direction] of galleryControls) {
    control.hidden = false;
    control.addEventListener("click", () => {
      const index = (currentPhoto + direction + product.images.length) % product.images.length;
      showPhoto(index);
      const thumb = thumbnailButtons.children[index].getBoundingClientRect();
      const strip = thumbnailButtons.getBoundingClientRect();
      thumbnailButtons.scrollBy({
        left: Math.min(0, thumb.left - strip.left) + Math.max(0, thumb.right - strip.right),
        top: Math.min(0, thumb.top - strip.top) + Math.max(0, thumb.bottom - strip.bottom)
      });
    });
  }
}
renderSizes();
updateSelection();
element("less").addEventListener("click", () => changeQuantity(quantity() - 1));
element("more").addEventListener("click", () => changeQuantity(quantity() + 1));
quantityControl.addEventListener("change", () => {
  const requested = quantity();
  changeQuantity(requested);
  if (requested > quantity()) setPurchaseNotice("Số lượng mua tối đa là " + quantity());
});
addButton.addEventListener("click", addToCart);
stickyAddButton.addEventListener("click", addToCart);

let stickyVisibilityQueued = false;
const controls = document.querySelector(".controls");
const productObserver = new ResizeObserver(scheduleStickyVisibility);
const stickyObserver = new ResizeObserver(() => {
  document.body.style.setProperty("--sticky-purchase-height", stickyPurchase.getBoundingClientRect().height + "px");
});

function detachStickyPurchase() {
  window.removeEventListener("scroll", scheduleStickyVisibility);
  window.removeEventListener("resize", scheduleStickyVisibility);
  document.body.removeEventListener("htmx:beforeCleanupElement", cleanupStickyPurchase);
  productObserver.disconnect();
  stickyObserver.disconnect();
  document.body.classList.remove("has-sticky-purchase");
  document.body.style.removeProperty("--sticky-purchase-height");
}

function cleanupStickyPurchase(event) {
  if (event.target === controls) detachStickyPurchase();
}

function scheduleStickyVisibility() {
  if (stickyVisibilityQueued) return;
  stickyVisibilityQueued = true;
  requestAnimationFrame(() => {
    stickyVisibilityQueued = false;
    if (!controls.isConnected) {
      detachStickyPurchase();
      return;
    }
    const visible = controls.getBoundingClientRect().bottom <= 0;
    stickyPurchase.hidden = !visible;
    document.body.classList.toggle("has-sticky-purchase", visible);
  });
}

window.addEventListener("scroll", scheduleStickyVisibility, { passive: true });
window.addEventListener("resize", scheduleStickyVisibility);
document.body.addEventListener("htmx:beforeCleanupElement", cleanupStickyPurchase);
document.fonts.ready.then(scheduleStickyVisibility);
productObserver.observe(document.querySelector(".product"));
stickyObserver.observe(stickyPurchase);
scheduleStickyVisibility();
