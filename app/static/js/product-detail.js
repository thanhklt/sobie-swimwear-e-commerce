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
const notice = element("notice");
const stickyPurchase = element("sticky-purchase");
const stickySizeButtons = element("sticky-sizes");
const stickyAddButton = element("sticky-add");
const cartStorageKey = "sobie.guest-cart";
const soldOutText = "Tạm hết hàng";
let selected = null;
let busy = false;

const profiles = [
  { match: /^Chân vịt/i, label: "Chân vịt", kind: "fins",
    lead: "Chân vịt silicone ngắn dành cho tập luyện bơi.",
    story: "Dáng ôm vừa chân hỗ trợ lực đẩy khi đạp chân.",
    highlight: "Chọn size ôm vừa để hạn chế tuột khi quẫy.",
    material: "Silicone.",
    wash: "Xả bằng nước ngọt ngay sau khi dùng để loại bỏ clo, muối và cát.",
    care: "Tránh vật sắc nhọn như móng tay, kẹp tóc và đồ trang sức." },
  { match: /^Kính bơi/i, label: "Kính bơi", kind: "goggles", showSizeGuide: false,
    lead: "Kính dùng cho các buổi bơi và tập luyện dưới nước.",
    story: "Đặt kính vừa quanh mắt rồi chỉnh dây đeo cho thoải mái.",
    highlight: "Tên mẫu cho biết phiên bản và nhóm người dùng nếu có.",
    wash: "Xả kính nhẹ nhàng bằng nước sạch sau khi bơi.",
    care: "Tránh chạm hoặc chà mặt trong tròng kính. Để kính khô tự nhiên trước khi cất." },
  { match: /^Nón bơi/i, label: "Nón bơi", kind: "head",
    lead: "Nón silicone giúp giữ tóc gọn khi bơi.",
    story: "Chọn mẫu theo dáng đầu và lượng tóc cần gom bên trong nón.",
    highlight: "Các mẫu dành cho tóc dài hoặc trẻ em được ghi rõ trong tên sản phẩm.",
    material: "Silicone.",
    wash: "Xả nón bằng nước sạch, mát sau khi dùng.",
    care: "Để nón khô tự nhiên. Dùng đầu ngón tay khi đội và tháo nón để tránh móng tay làm rách silicone." },
  { match: /^Nón chống nắng/i, label: "Nón chống nắng", kind: "head", showSizeGuide: false,
    lead: "Nón vành che nắng khi đi biển hoặc tham gia hoạt động ngoài trời.",
    story: "Chọn mẫu người lớn hoặc trẻ em theo tên sản phẩm.",
    highlight: "Có thể đối chiếu vòng đầu với khoảng số đo nếu size ghi theo cm.",
    wash: "Vệ sinh theo nhãn chăm sóc của từng mẫu, sau đó phơi thoáng.",
    care: "Giữ đúng dáng vành và để nón khô trước khi cất." },
  { match: /^Giày đi biển/i, label: "Giày đi biển", kind: "shoes",
    lead: "Giày SOBIE Ocean dùng khi đi biển và tham gia hoạt động dưới nước.",
    story: "Thân giày thoát nước và đế có thể cuộn gọn khi mang theo.",
    highlight: "Chọn theo cỡ EU của mẫu. Thử giày nếu phân vân giữa hai cỡ.",
    wash: "Rửa giày bằng nước ngọt sau khi đi biển để loại bỏ cát, muối và clo.",
    care: "Để giày khô hoàn toàn ở nơi thoáng trước khi cuộn hoặc cất." },
  { match: /^SET Mặt nạ lặn biển/i, label: "Mặt nạ & ống thở", kind: "mask", showSizeGuide: false,
    lead: "Bộ phụ kiện gồm mặt nạ lặn biển và ống thở.",
    story: "Mỗi mẫu trong danh mục là một phiên bản màu của bộ sản phẩm.",
    highlight: "Thử mặt nạ và điều chỉnh dây để kiểm tra độ vừa với khuôn mặt.",
    wash: "Xả mặt nạ và ống thở bằng nước sạch sau khi sử dụng.",
    care: "Để các bộ phận ráo trước khi cất. Tránh đặt mặt kính chung với vật sắc cạnh." },
  { match: /^Khăn bơi/i, label: "Khăn bơi", kind: "dimensions",
    lead: "Khăn microfiber dùng để lau khô sau khi bơi.",
    story: "Có thể gấp khăn gọn để mang trong túi bơi hoặc balo.",
    highlight: "Thông số rộng × dài được ghi trong tên và kích cỡ của mẫu.",
    material: "Microfiber.",
    wash: "Giặt theo nhãn chăm sóc của khăn và phơi thoáng.",
    care: "Để khăn khô trước khi gấp hoặc cất cùng đồ bơi." },
  { match: /Poncho/i, label: "Áo choàng tắm", kind: "dimensions",
    lead: "Áo choàng dùng để khoác sau khi bơi hoặc tắm biển.",
    story: "Danh mục có mẫu cho trẻ em và người lớn. Tên sản phẩm cho biết nhóm người dùng.",
    highlight: "Đối chiếu kích thước ghi trên mẫu trước khi chọn.",
    wash: "Giặt theo nhãn chăm sóc của áo choàng và phơi thoáng.",
    care: "Chờ áo choàng khô rồi mới gấp để cất." },
  { match: /^(Túi khô|Balo)/i, label: "Túi & balo chống nước", kind: "capacity", showSizeGuide: false,
    lead: "Phụ kiện chứa đồ cá nhân khi đi bơi hoặc đi biển.",
    story: "Dung tích của mẫu được ghi trong tên hoặc trong lựa chọn kích cỡ.",
    highlight: "Đối chiếu dung tích với lượng đồ cần mang.",
    wash: "Xả cát, muối và bụi bằng nước sạch sau khi sử dụng.",
    care: "Để túi khô hẳn cả trong lẫn ngoài trước khi cất." },
  { match: /^Túi đi biển/i, label: "Túi đi biển", kind: "bag",
    lead: "Túi dây rút để mang đồ cá nhân khi đi biển.",
    story: "Miệng túi được đóng bằng dây rút.",
    highlight: "Mẫu này có một lựa chọn kích cỡ.",
    wash: "Làm sạch cát và vết bẩn trên túi bằng khăn mềm.",
    care: "Phơi thoáng trước khi gấp hoặc cất." },
  { match: /^Mút (nâng )?ngực/i, label: "Mút ngực", kind: "pads",
    lead: "Miếng mút dùng cùng áo bơi có ngăn chứa mút.",
    story: "Danh mục có mẫu tam giác và mẫu mút mềm.",
    highlight: "Đối chiếu lựa chọn màu của mẫu với áo bơi.",
    wash: "Vệ sinh nhẹ nhàng theo nhãn chăm sóc của sản phẩm.",
    care: "Để miếng mút khô tự nhiên và giữ phẳng khi cất." }
];
const sizeNotes = {
  head: ["Đối chiếu vòng đầu khi kích cỡ ghi theo cm.", "Quấn thước ngang trán, vòng qua phần rộng nhất của đầu, rồi đọc số đo."],
  shoes: ["Đo chiều dài bàn chân (cm) từ gót đến đầu ngón dài nhất. Nên đo vào buổi chiều. Mẫu dùng được cho cả nam và nữ.", "Đặt bàn chân lên mặt phẳng, giữ bàn chân ở tư thế tự nhiên và đo từ gót đến đầu ngón dài nhất."],
  dimensions: ["Đối chiếu kích cỡ và kích thước công bố của mẫu.", "Trải sản phẩm phẳng trước khi đo chiều ngang và chiều dọc."],
  bag: ["Kích cỡ tương ứng với mẫu túi đang xem.", "Trải túi phẳng để kiểm tra chiều ngang và chiều cao, rồi đối chiếu với đồ cần mang."],
  pads: ["Kích cỡ và lựa chọn của mẫu được liệt kê bên dưới.", "Đối chiếu hình dáng và kích thước ngăn mút trên áo bơi."]
};
const shoeRows = [
  ["36", "22.0 – 23.0 cm", "Trẻ em lớn / Nữ chân nhỏ"],
  ["38", "23.5 – 24.0 cm", "Nữ (Women)"],
  ["40", "24.5 – 25.5 cm", "Nữ / Nam chân nhỏ"],
  ["42", "26.0 – 27.0 cm", "Nam (Men)"],
  ["44", "27.5 – 28.0 cm", "Nam (Men)"]
];
const finRows = [
  ["XS", "35–36", "210", "278.5"],
  ["S", "37–38.5", "220–230", "305.2"],
  ["M", "39–41", "230–240", "321"],
  ["L", "41–43", "250", "338"]
];

const womensWatersportRows = [
  ["S", "78–85", "60–67", "85–92", "155–160", "40–45"],
  ["M", "86–90", "68–72", "92–96", ">160", "46–52"],
  ["L", "90–94", "73–78", "96–100", ">160", "53–58"],
  ["XL", "94–98", "79–84", "100–105", ">160", "59–64"],
  ["2XL", "98–101", "84–88", "105–110", ">160", "65–70"]
];

// Bảng tham khảo SOBIE Watersport Nam, nguồn /products/ao-boi-nam-black.
const mensWatersportRows = [
  ["S", "60–65", "163–168", "90–94", "75–79"],
  ["M", "65–70", "168–173", "95–99", "80–85"],
  ["L", "70–75", "173–178", "99–102", "85–90"],
  ["XL", "75–80", "179–183", "103–107", "90–95"]
];

// Nguồn SOBIE: Sea Zale, Sea Mako BABY, Sibling Alan và Warmy Pink.
const kidsWatersportRows = [
  ["S", "95–105", "15–18"],
  ["M", "100–110", "18–21"],
  ["L", "110–120", "22–25"],
  ["XL", "121–130", "26–30"],
  ["2XL", "130–132", "28–32"]
];
const babyWatersportRows = [
  ["S (2Y)", "72–82", "8–10"],
  ["M (3Y)", "82–90", "10–12"],
  ["L (4Y)", "88–98", "12–14"],
  ["XL (5Y)", "98–105", "14–16"]
];
const teenWatersportRows = [
  ["2XL", "132–140", "28–32"],
  ["3XL", "140–155", "32–38"],
  ["4XL", "155–160", "38–42"]
];
const kidsWetsuitRows = [
  ["S", "95–105", "15–17"],
  ["M", "100–110", "18–21"],
  ["L", "110–120", "22–25"],
  ["XL", "121–130", "26–30"]
];

function fillGuideTable(columns, rows) {
  const table = element("guide-table");
  table.replaceChildren();
  const headings = table.createTHead().insertRow();
  columns.forEach(label => {
    const heading = document.createElement("th");
    heading.scope = "col";
    heading.textContent = label;
    headings.append(heading);
  });
  const body = table.createTBody();
  rows.forEach(([label, ...values]) => {
    const row = body.insertRow();
    const heading = document.createElement("th");
    heading.scope = "row";
    heading.textContent = label;
    row.append(heading);
    values.forEach(value => {
      const cell = row.insertCell();
      cell.textContent = value;
      if (values.length === 1) cell.colSpan = columns.length - 1;
    });
  });
}

function fillGuide(profile) {
  const isFin = profile.kind === "fins";
  const isShoe = profile.kind === "shoes";
  const [intro, measure] = isFin
    ? ["Bảng size dành cho chân vịt ngắn silicone. Đo chiều dài bàn chân (sai số ±3 mm). Chân vịt cần ôm vừa để hạn chế tuột khi quẫy.", "Đặt bàn chân trên mặt phẳng rồi đo từ gót đến đầu ngón chân dài nhất."]
    : sizeNotes[profile.kind];
  element("guide-intro").textContent = intro;
  element("guide-measure-label").textContent = profile.kind === "pads" ? "Cách chọn:" : "Cách đo:";
  element("guide-measure-text").textContent = measure;
  element("guide-measure").hidden = !measure;
  element("guide-product").textContent = isShoe ? "Water Shoe" : profile.label;
  const tag = isFin ? "FIT-FIN · SHORT SILICONE FIN" : isShoe ? "FIT-SHOE · GIÀY & DÉP NƯỚC" : "";
  const tip = isFin
    ? "Nếu chân bạn giữa hai size, chọn cỡ nhỏ hơn để chân vịt bám chắc."
    : isShoe ? "Nếu chân rộng hoặc có mu bàn chân cao, chọn lớn hơn một cỡ để thoải mái." : "";
  element("guide-tag").hidden = !tag;
  element("guide-tag").textContent = tag;
  element("guide-tip").hidden = !tip;
  element("guide-tip").textContent = tip;
  if (isFin) {
    fillGuideTable(["Size", "EU", "Chiều dài chân (mm)", "Chiều dài chân vịt (mm)"], finRows);
    return;
  }

  const variants = product.variants;
  if (isShoe) {
    const sizes = new Set(variants.map(variant => variant.label));
    const rows = shoeRows.filter(([size]) => sizes.has(size));
    fillGuideTable(["Size (EU)", "Chiều dài bàn chân", "Đối tượng tương ứng"], rows);
    return;
  }

  const firstSize = variants[0]?.label ?? "";
  const dimensions = product.name.match(/\b(\d+)\s*[x×]\s*(\d+)\b/i) || firstSize.match(/^(\d+)X(\d+)$/i);
  const headRange = firstSize.match(/^(\d+)-(\d+)CM$/i);
  const specs = {
    dimensions: dimensions ? ["Kích thước", dimensions[1] + " × " + dimensions[2]] : null,
    head: headRange ? ["Vòng đầu", headRange[1] + "–" + headRange[2] + " cm"] : null
  };
  const spec = specs[profile.kind];
  const selectionNotes = {
    head: "Thử độ ôm quanh đầu; chọn mẫu theo nhóm người dùng và lượng tóc.",
    dimensions: "Đối chiếu kích thước trên nhãn với nhu cầu sử dụng.",
    bag: "Đối chiếu kích thước túi với lượng đồ cần mang.",
    pads: "Đối chiếu dáng miếng mút với ngăn chứa mút trên áo bơi."
  };
  const headings = ["Kích cỡ", spec ? spec[0] : "Cách chọn"];
  const rows = variants.map(variant => {
    return [formatSize(variant.label), spec ? spec[1] : selectionNotes[profile.kind]];
  });
  fillGuideTable(headings, rows);
}

function fillEditorial(profile) {
  element("product-story").hidden = false;
  element("product-care").hidden = false;
  element("story-category").textContent = profile.label;
  element("story-name").textContent = product.name;
  element("story-lead").textContent = profile.lead;
  element("story-copy").textContent = profile.story;
  element("story-highlight").textContent = profile.highlight;
  element("story-material").hidden = !profile.material;
  element("story-material-name").textContent = profile.material || "";
  const storyImage = element("story-image");
  storyImage.closest("figure").hidden = !product.images.length;
  if (product.images.length) storyImage.src = product.images[1] || product.images[0];
  element("story-image").alt = product.name;
  element("care-intro").textContent = "Vệ sinh và cất giữ " + profile.label.toLocaleLowerCase("vi") + " sau khi sử dụng.";
  element("care-wash").textContent = profile.wash;
  element("care-handling").textContent = profile.care;
  document.querySelector("#product-care details").open = true;

  const hasGuide = profile.showSizeGuide !== false;
  document.querySelector(".guide-link").hidden = !hasGuide;
  element("huong-dan-size").hidden = !hasGuide;
  if (hasGuide) {
    document.querySelector("#huong-dan-size details").open = true;
    fillGuide(profile);
  } else {
    element("guide-table").replaceChildren();
  }
}

function fillApparelGuide() {
  document.querySelector(".guide-link").hidden = false;
  element("huong-dan-size").hidden = false;
  element("guide-accent").hidden = false;
  element("guide-tag").hidden = false;
  element("guide-tip").hidden = false;
  element("guide-measure").hidden = false;
  element("watersport-fit-note").hidden = false;
  element("guide-measure-label").textContent = "Cách đo:";

  const isWetsuit = /wetsuit/i.test(product.category + " " + product.name);
  let rows;
  let columns;
  if (product.gender === "Trẻ em") {
    const isBaby = product.variants.some(variant => /\(\d+Y\)/i.test(variant.label));
    const isTeen = /\bteen\b/i.test(product.name)
      || product.variants.some(variant => /^(3XL|4XL)$/i.test(variant.label));
    rows = isBaby ? babyWatersportRows : isTeen ? teenWatersportRows
      : isWetsuit ? kidsWetsuitRows : kidsWatersportRows;
    columns = ["Size", "Chiều cao (cm)", "Cân nặng (kg)"];
    element("guide-product").textContent = isWetsuit ? "Wetsuit" : "Watersport";
    element("guide-accent").textContent = isBaby ? "Baby (2–5 tuổi)" : isTeen ? "Teen (12–16 tuổi)" : "Trẻ em";
    element("guide-tag").textContent = (isBaby ? "FIT-BABY" : isTeen ? "FIT-TEEN" : "FIT-KIDS")
      + (isWetsuit ? " · WETSUIT" : " · WATERSPORT");
    element("guide-intro").textContent = "Đối chiếu chiều cao và cân nặng thực tế của bé để chọn size tham khảo cho mẫu đang xem.";
    element("guide-tip").textContent = "Ưu tiên số đo hiện tại của bé. Độ tuổi chỉ mang tính tham khảo; kiểm tra độ vừa khi bé vận động.";
    element("guide-measure-text").textContent = "Cho bé đứng thẳng, không mang giày để đo chiều cao. Cân khi mặc đồ nhẹ; đối chiếu cả chiều cao và cân nặng trong cùng một hàng.";
  } else if (product.gender === "Nam") {
    rows = mensWatersportRows;
    columns = ["Size", "Cân nặng (kg)", "Chiều cao (cm)", "Vòng ngực (cm)", "Vòng eo (cm)"];
    element("guide-product").textContent = isWetsuit ? "Wetsuit" : "Watersport";
    element("guide-accent").textContent = "Nam";
    element("guide-tag").textContent = "FIT-MAN · " + (isWetsuit ? "WETSUIT" : "WATERSPORT");
    element("guide-intro").textContent = "Bảng số đo nam tham khảo cho áo và quần bơi. Với đồ bơi chuyên tập hoặc wetsuit, cần đối chiếu thêm hướng dẫn của từng mẫu.";
    element("guide-tip").textContent = "Ưu tiên vòng ngực khi chọn áo, vòng eo khi chọn quần. Đối chiếu thêm chiều cao và cân nặng.";
    element("guide-measure-text").textContent = "Đo vòng ngực qua phần đầy nhất, vòng eo quanh eo tự nhiên. Giữ thước ngang, sát cơ thể và không kéo căng. Đo chiều cao khi đứng thẳng, không mang giày.";
  } else {
    rows = womensWatersportRows;
    columns = ["Size", "Vòng 1 (cm)", "Vòng 2 (cm)", "Vòng 3 (cm)", "Chiều cao (cm)", "Cân nặng (kg)"];
    element("guide-product").textContent = isWetsuit ? "Wetsuit" : "Watersport";
    element("guide-accent").textContent = "Nữ";
    element("guide-tag").textContent = "FIT-WOMAN · " + (isWetsuit ? "WETSUIT" : "WATERSPORT");
    element("guide-intro").textContent = "Bảng số đo nữ tham khảo cho áo bơi, bikini, monokini, váy, quần bơi và wetsuit. Đối chiếu thêm hướng dẫn của từng mẫu khi chọn đồ chuyên tập hoặc giữ nhiệt.";
    element("guide-tip").textContent = "Chọn size ôm vừa khi bơi và ưu tiên số đo ba vòng.";
    element("guide-measure-text").textContent = "Dùng thước dây đo quanh ngực, eo và hông. Giữ thước ngang và tránh siết chặt.";
  }

  // XXL và 2XL cùng một nhãn quy đổi; không suy diễn số đo cho size chưa có nguồn.
  const normalize = size => size.toUpperCase() === "XXL" ? "2XL" : size.toUpperCase();
  const availableSizes = new Map(product.variants.map(variant => [normalize(variant.label), variant.label]));
  const coveredSizes = new Set(rows.map(([size]) => normalize(size)));
  const missingRows = [...availableSizes].filter(([size]) => !coveredSizes.has(size))
    .map(([, label]) => [label, "Chưa có số đo tham khảo. Vui lòng liên hệ SOBIE để được tư vấn."]);
  const referenceRows = rows.map(([size, ...measurements]) => [availableSizes.get(normalize(size)) || size, ...measurements]);
  fillGuideTable(columns, [...missingRows, ...referenceRows]);
}

function button(label) {
  const item = document.createElement("button");
  item.type = "button";
  item.textContent = label;
  item.setAttribute("aria-pressed", "false");
  return item;
}

function showPhoto(index) {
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
  return product.variants[selected]?.stockQuantity ?? 0;
}

function changeQuantity(value) {
  const available = stockForSelection();
  const requested = Number.isSafeInteger(value) ? value : 1;
  quantityControl.value = available > 0 ? Math.max(1, Math.min(requested, available)) : 1;
  if (!quantityControl.disabled) {
    element("less").disabled = quantity() === 1;
    element("more").disabled = quantity() >= available;
  }
}

function updateSelection() {
  const variant = product.variants[selected];
  const price = variant?.price ?? product.minimumPrice;
  const ranged = !variant && price !== product.maximumPrice;
  element("price").textContent = price === null ? "" : formatPrice(price) + (ranged ? " – " + formatPrice(product.maximumPrice) : "");
  [sizeButtons, stickySizeButtons].forEach(group => {
    Array.from(group.children).forEach((size, index) => {
      size.setAttribute("aria-pressed", String(selected === index));
    });
  });

  const hasPrice = product.minimumPrice !== null;
  const soldOut = variant
    ? variant.stockQuantity === 0
    : hasPrice && !product.variants.some(item => item.price !== null && item.stockQuantity > 0);
  const canBuy = !!variant && !soldOut && !busy;
  quantityControl.disabled = !canBuy;
  element("less").disabled = !canBuy;
  element("more").disabled = !canBuy;
  addButton.disabled = !hasPrice || !!soldOut || busy;
  addButton.textContent = busy ? "Đang thêm…" : soldOut ? soldOutText : "Thêm vào giỏ hàng →";
  addButton.setAttribute("aria-busy", String(busy));
  stickyAddButton.disabled = addButton.disabled;
  stickyAddButton.textContent = busy ? "Đang thêm…" : soldOut ? soldOutText : "Thêm vào giỏ →";
  stickyAddButton.setAttribute("aria-busy", String(busy));
  element("sticky-price").textContent = element("price").textContent;
  const stockLabel = element("sticky-stock");
  stockLabel.textContent = !hasPrice ? "Tạm ngừng kinh doanh" : soldOut ? soldOutText : variant ? "Còn hàng" : "Chọn size";
  stockLabel.dataset.stock = !hasPrice || soldOut ? "sold-out" : variant ? "available" : "unselected";
  notice.toggleAttribute("data-sold-out", !!soldOut);
  if (!hasPrice) setPurchaseNotice("Sản phẩm tạm ngừng kinh doanh");
  else if (soldOut) setPurchaseNotice(variant ? "Size " + formatSize(variant.label) + " · " + soldOutText : soldOutText);
  else setPurchaseNotice(variant ? "Còn hàng" : "");

  const previous = quantity();
  changeQuantity(previous);
  if (previous > quantity() && canBuy) {
    setPurchaseNotice("Số lượng đã được điều chỉnh về mức tồn kho tối đa (" + quantity() + ")");
  }
}

function setPurchaseNotice(message) {
  notice.textContent = message;
  element("sticky-notice").textContent = message === "Còn hàng" ? "" : message;
}

function readGuestCart() {
  try {
    const cart = JSON.parse(localStorage.getItem(cartStorageKey));
    return (Array.isArray(cart?.items) ? cart.items : []).filter(
      item => typeof item?.variant_key === "string" && Number.isSafeInteger(item.quantity) && item.quantity > 0
    );
  } catch {
    return [];
  }
}

function guestQuantity(items, key) {
  return items.find(item => item.variant_key === key)?.quantity ?? 0;
}

function setCartCount(count) {
  const badge = element("cart-count");
  badge.value = count;
  badge.hidden = count === 0;
}

function storeGuestQuantity(key, count, previous) {
  const items = readGuestCart();
  if (guestQuantity(items, key) !== previous) {
    return "Giỏ hàng vừa thay đổi. Vui lòng thử lại.";
  }
  const updated = items.filter(item => item.variant_key !== key);
  updated.push({ variant_key: key, quantity: count });
  localStorage.setItem(cartStorageKey, JSON.stringify({ items: updated }));
  setCartCount(updated.reduce((total, item) => total + item.quantity, 0));
  return "Đã thêm vào giỏ hàng";
}

async function addToCart() {
  const variant = product.variants[selected];
  if (!variant) {
    setPurchaseNotice("Vui lòng chọn size.");
    return;
  }
  if (busy || variant.stockQuantity <= 0 || variant.price === null) return;

  busy = true;
  const count = quantity();
  updateSelection();
  const previous = product.isCustomer ? 0 : guestQuantity(readGuestCart(), variant.key);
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
        renderSizes();
      }
    } else if (result.cart_count !== null) {
      setCartCount(result.cart_count);
      message = "Đã thêm vào giỏ hàng";
    } else if (product.isCustomer) {
      message = "Phiên đăng nhập đã hết hạn. Vui lòng tải lại trang.";
    } else {
      message = storeGuestQuantity(variant.key, result.quantity, previous);
    }
  } catch {
    message = "Không thể cập nhật giỏ hàng. Vui lòng thử lại.";
  } finally {
    busy = false;
    updateSelection();
    if (product.variants[selected] === variant) setPurchaseNotice(message);
  }
}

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
      if (!compact) {
        const status = document.createElement("small");
        status.textContent = soldOutText;
        size.append(status);
      }
    }
    size.addEventListener("click", () => {
      selected = product.variants.length > 1 && selected === index ? null : index;
      updateSelection();
    });
    return size;
  })));
}

if (product.isAccessory) {
  const profile = profiles.find(item => item.match.test(product.name));
  if (profile) fillEditorial(profile);
} else {
  fillApparelGuide();
}
document.querySelector(".guide-link").addEventListener("click", () => {
  document.querySelector("#huong-dan-size details").open = true;
});
element("picker")?.addEventListener("change", event => { location.href = event.target.value; });
if (!product.isCustomer) {
  setCartCount(readGuestCart().reduce((total, item) => total + item.quantity, 0));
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
if (product.images.length) showPhoto(0);
renderSizes();
if (product.variants.length === 1 && product.variants[0].price !== null) selected = 0;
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
function scheduleStickyVisibility() {
  if (stickyVisibilityQueued) return;
  stickyVisibilityQueued = true;
  requestAnimationFrame(() => {
    stickyVisibilityQueued = false;
    const visible = document.querySelector(".controls").getBoundingClientRect().bottom <= 0;
    stickyPurchase.hidden = !visible;
    document.body.classList.toggle("has-sticky-purchase", visible);
  });
}

window.addEventListener("scroll", scheduleStickyVisibility, { passive: true });
window.addEventListener("resize", scheduleStickyVisibility);
document.fonts.ready.then(scheduleStickyVisibility);
new ResizeObserver(scheduleStickyVisibility).observe(document.querySelector(".product"));
scheduleStickyVisibility();

new ResizeObserver(() => {
  document.body.style.setProperty("--sticky-purchase-height", stickyPurchase.getBoundingClientRect().height + "px");
}).observe(stickyPurchase);
