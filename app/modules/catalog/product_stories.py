"""Câu chuyện và nội dung giới thiệu mẫu, ổn định theo mã sản phẩm."""

from hashlib import sha256
from random import Random


_HIGHLIGHT_COPY = {
    "fins": (
        "Một điểm nhấn thể thao cho hành trang tập bơi, cùng bạn bắt đầu những buổi làm quen với nhịp nước.",
        "Dễ kết hợp cùng đồ bơi và các phụ kiện yêu thích để tạo nên một bộ đồ tập mang dấu ấn riêng.",
        "Gợi cảm hứng dành thêm thời gian bên hồ, từ những bài tập đầu tiên đến cuộc hẹn bơi cuối tuần.",
        "Một lựa chọn để hoàn thiện góc phụ kiện bơi và làm mới tinh thần trước mỗi buổi tập.",
    ),
    "goggles": (
        "Điểm nhấn cho diện mạo bên hồ, dễ phối cùng nón bơi và bộ đồ tập bạn yêu thích.",
        "Một phần quen thuộc trong nghi thức chuẩn bị trước khi xuống nước, giúp buổi bơi thêm trọn vẹn.",
        "Gợi cảm hứng khám phá phong cách thể thao riêng qua cách kết hợp những phụ kiện nhỏ.",
        "Dành cho những cuộc hẹn với làn nước, từ buổi tập thường ngày đến chuyến đi cùng bạn bè.",
    ),
    "swim_cap": (
        "Hoàn thiện diện mạo thể thao bằng một điểm nhấn nhỏ, dễ kết hợp cùng kính và trang phục bơi.",
        "Thêm cá tính cho bộ đồ tập để mỗi lần đến hồ đều có một chút mới mẻ.",
        "Một món phụ kiện quen thuộc trong túi bơi, đồng hành cùng thói quen dành thời gian cho bản thân.",
        "Tạo cảm hứng phối đồ theo sắc màu yêu thích, từ phong cách tối giản đến những tổ hợp nổi bật.",
    ),
    "sun_hat": (
        "Tạo điểm nhấn cho trang phục đi biển, từ bộ đồ bơi bên hồ đến chiếc áo khoác dạo phố ven biển.",
        "Gợi phong cách nghỉ dưỡng thư thả, hợp với những buổi ngắm biển và dừng chân chụp ảnh.",
        "Dễ kết hợp cùng túi đi biển và các phụ kiện yêu thích để hoàn thiện diện mạo của chuyến đi.",
        "Một chi tiết để thể hiện cá tính, mang tinh thần mùa hè vào những ngày ra ngoài.",
    ),
    "shoes": (
        "Hoàn thiện bộ đồ đi biển bằng nét thể thao, dễ kết hợp cùng quần short và trang phục bơi.",
        "Gợi tinh thần khám phá những điểm đến mới, từ cuộc hẹn bên hồ đến kỳ nghỉ cùng bạn bè.",
        "Một lựa chọn để chăm chút hành trang và tạo sự đồng điệu giữa trang phục với phụ kiện.",
        "Mang cảm hứng năng động vào cách phối đồ cho những ngày dành riêng cho biển.",
    ),
    "mask": (
        "Một điểm nhấn cho bộ phụ kiện khám phá biển, gợi hứng thú làm quen với những trải nghiệm mới.",
        "Dễ kết hợp cùng trang phục bơi để tạo nên diện mạo đậm tinh thần thể thao nước.",
        "Làm phong phú hành trang cho kỳ nghỉ, bên cạnh những món đồ quen thuộc của buổi đi biển.",
        "Gợi cảm hứng tìm hiểu thế giới dưới mặt nước và chuẩn bị kỹ hơn cho từng chuyến đi.",
    ),
    "towel": (
        "Một điểm nhấn màu sắc trong túi bơi, dễ kết hợp cùng đồ bơi và phụ kiện theo phong cách riêng.",
        "Gắn với những phút nghỉ bên hồ, khi bạn dành thời gian trò chuyện và tận hưởng nhịp ngày chậm lại.",
        "Hoàn thiện hành trang của buổi bơi thường ngày và những chuyến đi biển đã được mong chờ.",
        "Mang tinh thần mùa hè vào những chi tiết nhỏ, để góc nghỉ bên hồ cũng có dấu ấn của bạn.",
    ),
    "poncho": (
        "Gợi cảm giác thư thả trong những phút nghỉ sau buổi bơi, khi cả nhà cùng ngồi lại bên hồ.",
        "Tạo điểm nhấn cho diện mạo nghỉ dưỡng, dễ kết hợp cùng các phụ kiện đi biển yêu thích.",
        "Một phần của hành trang cho những ngày vui bên nước, từ buổi đi bơi đến kỳ nghỉ gia đình.",
        "Thêm sắc màu cho những khoảnh khắc thường ngày và những bức ảnh lưu lại sau chuyến đi.",
    ),
    "bag": (
        "Hoàn thiện bộ phụ kiện đi biển với một điểm nhấn riêng, dễ kết hợp cùng trang phục mùa hè.",
        "Gợi cảm hứng chuẩn bị hành trang có chủ đích, chọn những món đồ thật sự cần cho cuộc hẹn bên nước.",
        "Một phần của nhịp chuẩn bị trước chuyến đi, từ buổi bơi cuối tuần đến kỳ nghỉ cùng bạn bè.",
        "Thêm cá tính cho hành trang để những món phụ kiện quen thuộc cũng góp phần kể câu chuyện của bạn.",
    ),
    "pads": (
        "Một chi tiết để chăm chút tổng thể trang phục bơi theo sở thích và cách phối đồ riêng.",
        "Gợi cảm hứng hoàn thiện bộ đồ từ những phụ kiện nhỏ trước cuộc hẹn với làn nước.",
        "Dành cho việc làm mới góc phụ kiện và chuẩn bị trang phục cho những ngày đi bơi, đi biển.",
        "Kết hợp cùng mẫu áo bơi có ngăn mút phù hợp để hoàn thiện diện mạo bạn yêu thích.",
    ),
    "wetsuit": (
        "Diện mạo đậm tinh thần thể thao nước, dành cho những ai yêu thích phong cách năng động bên biển.",
        "Dễ tạo tổng thể đồng điệu cùng kính bơi và phụ kiện yêu thích trước mỗi chuyến đi.",
        "Gợi cảm hứng thử sức với những trải nghiệm mới và dành thêm thời gian cho cuộc hẹn với làn nước.",
        "Một lựa chọn để làm phong phú tủ đồ thể thao, từ những buổi tập quen thuộc đến hành trình khám phá mới.",
    ),
    "kids": (
        "Mang tinh thần vui tươi vào trang phục bơi, để bé thêm hào hứng trước mỗi cuộc hẹn bên hồ.",
        "Dễ kết hợp cùng nón và kính bơi yêu thích, tạo nên bộ đồ mang dấu ấn riêng của bé.",
        "Gợi cảm hứng cho những ngày vui cùng gia đình, từ buổi đi bơi cuối tuần đến kỳ nghỉ bên biển.",
        "Thêm một điểm nhấn cho những bức ảnh mùa hè và những kỷ niệm lớn lên cùng làn nước.",
    ),
    "teen": (
        "Thể hiện cá tính qua cách phối đồ thể thao, từ bộ đồ tập quen thuộc đến diện mạo cho chuyến đi biển.",
        "Dễ kết hợp cùng quần, áo và phụ kiện bơi theo sắc màu bạn yêu thích.",
        "Gợi tinh thần năng động cho những cuộc hẹn cùng bạn bè bên hồ và những ngày khám phá mùa hè.",
        "Một lựa chọn để làm mới tủ đồ và lưu lại những khoảnh khắc mang phong cách của riêng mình.",
    ),
    "bikini": (
        "Tạo điểm nhấn cho phong cách nghỉ dưỡng, từ góc hồ quen thuộc đến những bức ảnh bên bờ biển.",
        "Dễ phối cùng váy choàng, áo khoác và phụ kiện để biến tấu diện mạo theo từng cuộc hẹn.",
        "Gợi cảm hứng thể hiện cá tính và tận hưởng những khoảnh khắc dành riêng cho bản thân.",
        "Mang tinh thần mùa hè vào tủ đồ, phù hợp để lên ý tưởng cho chuyến đi tiếp theo.",
    ),
    "training": (
        "Diện mạo thể thao rõ nét, dễ kết hợp cùng kính và nón bơi để hoàn thiện bộ đồ tập.",
        "Gợi cảm hứng duy trì cuộc hẹn với làn nước và dành thời gian cho thói quen vận động yêu thích.",
        "Một lựa chọn để làm mới tủ đồ bơi, mang tinh thần sẵn sàng vào mỗi buổi tập.",
        "Thêm dấu ấn cá nhân cho trang phục thường ngày bên hồ bằng cách phối phụ kiện theo phong cách riêng.",
    ),
    "apparel": (
        "Tạo điểm nhấn cho phong cách bên hồ, để mỗi lần xuất hiện đều mang dấu ấn riêng của bạn.",
        "Dễ lên ý tưởng phối cùng các phụ kiện bơi và trang phục đi biển yêu thích.",
        "Gợi tinh thần năng động cho những ngày dành riêng cho làn nước, từ buổi bơi cuối tuần đến chuyến nghỉ dưỡng.",
        "Một lựa chọn để làm mới tủ đồ mùa hè và lưu lại những khoảnh khắc đáng nhớ cùng bạn bè.",
    ),
}


def make_product_highlights(
    product_id: str, name: str, category: str, gender: str,
) -> tuple[str, ...]:
    """Viết ba điểm nhấn quảng bá mẫu; không tự gán thông số hay chứng nhận."""
    normalized = name.casefold()
    group = "apparel"
    if category == "Phụ kiện":
        accessory_groups = (
            (("chân vịt",), "fins"),
            (("kính bơi",), "goggles"),
            (("nón bơi",), "swim_cap"),
            (("nón chống nắng",), "sun_hat"),
            (("giày đi biển",), "shoes"),
            (("mặt nạ", "ống thở"), "mask"),
            (("khăn bơi",), "towel"),
            (("poncho", "áo choàng"), "poncho"),
            (("túi", "balo"), "bag"),
            (("mút",), "pads"),
        )
        for keywords, candidate in accessory_groups:
            if any(keyword in normalized for keyword in keywords):
                group = candidate
                break
    elif gender == "Trẻ em":
        group = "teen" if "teen" in normalized else "kids"
    elif "wetsuit" in normalized:
        group = "wetsuit"
    elif any(keyword in normalized for keyword in ("bikini", "monokini", "chân váy")):
        group = "bikini"
    elif category.startswith("Swim"):
        group = "training"

    seed = sha256((product_id + ":highlights").encode()).digest()
    return tuple(Random(seed).sample(_HIGHLIGHT_COPY[group], 3))


def make_product_story(product_id: str, name: str) -> tuple[str, ...]:
    """Viết nội dung hư cấu theo yêu cầu demo, không suy diễn thông số kỹ thuật."""
    seed = int.from_bytes(sha256(product_id.encode()).digest()[:8], "big")
    choice = Random(seed)
    openings = (
        "Một buổi sáng bên hồ, khi mặt nước còn yên và ngày mới vừa bắt đầu.",
        "Một chuyến đi biển được hẹn từ lâu, với tiếng sóng và những cuộc trò chuyện kéo dài.",
        "Một buổi chiều dành riêng cho bản thân, tạm gác lịch trình để trở lại với làn nước.",
        "Một cuối tuần thong thả, bắt đầu bằng chiếc túi quen thuộc và cuộc hẹn bên hồ bơi.",
        "Một hành trình ngắn ra biển, nơi những điều giản dị trở thành kỷ niệm đáng nhớ.",
    )
    middles = (
        f"{name} xuất hiện trong câu chuyện ấy như một phần của hành trang đã được chuẩn bị từ tối hôm trước. Bên cạnh khăn tắm và chai nước là sự háo hức được bước ra ngoài, gặp bạn bè và tận hưởng thời gian của riêng mình.",
        f"Trong hành trang của chuyến đi, {name} gợi nhớ đến khoảnh khắc đứng trước mặt nước và chờ mọi người cùng bắt đầu. Không cần một kế hoạch thật dài, chỉ một khoảng thời gian đủ để chậm lại và cảm nhận ngày đang trôi.",
        f"Câu chuyện của {name} bắt đầu từ những lựa chọn nhỏ trước mỗi lần ra khỏi nhà. Chuẩn bị hành trang, chọn một bài nhạc quen và mang theo tâm trạng sẵn sàng cho cuộc hẹn với làn nước.",
    )
    endings = (
        "Điều còn đọng lại là tiếng cười sau buổi bơi, bữa ăn cùng bạn bè và mong muốn sớm có thêm một chuyến đi như thế.",
        "Khi chiều xuống, những bức ảnh và câu chuyện nhỏ của ngày hôm ấy trở thành lý do để hẹn nhau vào lần tiếp theo.",
        "Mỗi lần trở lại hồ bơi hay bãi biển là một dịp để viết thêm vào câu chuyện của mình, bằng những trải nghiệm rất riêng.",
    )
    return choice.choice(openings), choice.choice(middles), choice.choice(endings)
