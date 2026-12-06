import os
import math
from PIL import Image, ImageDraw, ImageFont

OUT_DIR = r"d:\DoAnTotNghiep\Tourism\bieu_do_bao_cao"
os.makedirs(OUT_DIR, exist_ok=True)

FONT_REG_PATH = "C:/Windows/Fonts/arial.ttf"
FONT_BOLD_PATH = "C:/Windows/Fonts/arialbd.ttf"
FONT_ITALIC_PATH = "C:/Windows/Fonts/arialbi.ttf"

# 3x supersampling -> exact 2:1 LANCZOS downsample to 1.5x logical size (~2100px wide = 345 DPI on A4)
S = 3


def sc(v):
    return int(round(v * S))


def get_font(size, bold=False, italic=False):
    sz = max(1, sc(size))
    if italic:
        return ImageFont.truetype(FONT_ITALIC_PATH, sz)
    if bold:
        return ImageFont.truetype(FONT_BOLD_PATH, sz)
    return ImageFont.truetype(FONT_REG_PATH, sz)


def wrap_text(draw, text, font, max_width_px):
    words = text.split()
    lines = []
    current = ""
    for w in words:
        test = (current + " " + w).strip()
        bbox = draw.textbbox((0, 0), test, font=font)
        if bbox[2] - bbox[0] <= max_width_px or not current:
            current = test
        else:
            lines.append(current)
            current = w
    if current:
        lines.append(current)
    return lines


def save_supersampled(img, path):
    final_w = int(round(img.width / 2))
    final_h = int(round(img.height / 2))
    out = img.resize((final_w, final_h), Image.Resampling.LANCZOS)
    out.save(path, "PNG", dpi=(300, 300))
    return path


def draw_actor(draw, cx, cy, label, font_size=28, max_label_w=172):
    """Draw standard UML Stick Figure Actor with large bold label."""
    r = 25
    head_cy = cy - 58
    lw = sc(4)
    draw.ellipse([sc(cx - r), sc(head_cy - r), sc(cx + r), sc(head_cy + r)],
                 fill="#ffffff", outline="#0f172a", width=lw)
    body_top = head_cy + r
    body_bot = cy + 18
    draw.line([sc(cx), sc(body_top), sc(cx), sc(body_bot)], fill="#0f172a", width=lw)
    arm_y = body_top + 22
    draw.line([sc(cx - 38), sc(arm_y), sc(cx + 38), sc(arm_y)], fill="#0f172a", width=lw)
    leg_bot = cy + 68
    draw.line([sc(cx), sc(body_bot), sc(cx - 32), sc(leg_bot)], fill="#0f172a", width=lw)
    draw.line([sc(cx), sc(body_bot), sc(cx + 32), sc(leg_bot)], fill="#0f172a", width=lw)

    font = get_font(font_size, bold=True)
    lines = wrap_text(draw, label, font, sc(max_label_w))
    ty = sc(leg_bot + 14)
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        draw.rectangle([sc(cx) - tw / 2 - sc(6), ty - sc(3), sc(cx) + tw / 2 + sc(6), ty + th + sc(5)], fill="#ffffff")
        draw.text((sc(cx) - tw / 2, ty), line, font=font, fill="#0f172a")
        ty += th + sc(8)


def draw_usecase(draw, cx, cy, rx, ry, text, fill="#f8fafc", outline="#1e293b", font_size=27):
    """Draw a standard UML Use Case ellipse with large bold wrapped text."""
    draw.ellipse([sc(cx - rx), sc(cy - ry), sc(cx + rx), sc(cy + ry)],
                 fill=fill, outline=outline, width=sc(3.2))
    # Auto-fit slightly if wrapped text exceeds 3 lines or ellipse height
    cur_size = font_size
    while cur_size >= 21:
        font = get_font(cur_size, bold=True)
        lines = wrap_text(draw, text, font, sc(rx * 1.66))
        line_heights = []
        line_widths = []
        for line in lines:
            bbox = draw.textbbox((0, 0), line, font=font)
            line_widths.append(bbox[2] - bbox[0])
            line_heights.append(bbox[3] - bbox[1])
        total_h = sum(line_heights) + (len(lines) - 1) * sc(7)
        if total_h <= sc(ry * 1.56) and max(line_widths) <= sc(rx * 1.78):
            break
        cur_size -= 1

    cur_y = sc(cy) - total_h / 2 - sc(2)
    for i, line in enumerate(lines):
        draw.text((sc(cx) - line_widths[i] / 2, cur_y), line, font=font, fill="#0f172a")
        cur_y += line_heights[i] + sc(7)


def draw_dashed_arrow(draw, x1, y1, x2, y2, label="", color="#0f172a"):
    dx = x2 - x1
    dy = y2 - y1
    dist = math.hypot(dx, dy)
    if dist == 0:
        return
    ux = dx / dist
    uy = dy / dist

    dash_len, gap_len = 11, 7
    pos = 0
    while pos < dist - 14:
        end_pos = min(pos + dash_len, dist - 14)
        draw.line([sc(x1 + ux * pos), sc(y1 + uy * pos), sc(x1 + ux * end_pos), sc(y1 + uy * end_pos)],
                  fill=color, width=sc(3.2))
        pos += dash_len + gap_len

    arrow_len = 18
    arrow_angle = math.radians(28)
    angle = math.atan2(dy, dx)
    ax1 = x2 - arrow_len * math.cos(angle - arrow_angle)
    ay1 = y2 - arrow_len * math.sin(angle - arrow_angle)
    ax2 = x2 - arrow_len * math.cos(angle + arrow_angle)
    ay2 = y2 - arrow_len * math.sin(angle + arrow_angle)
    draw.line([sc(x2), sc(y2), sc(ax1), sc(ay1)], fill=color, width=sc(3.2))
    draw.line([sc(x2), sc(y2), sc(ax2), sc(ay2)], fill=color, width=sc(3.2))

    if label:
        font = get_font(23, italic=True)
        mx = sc((x1 + x2) / 2)
        bbox = draw.textbbox((0, 0), label, font=font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        my = sc((y1 + y2) / 2) - th - sc(11)
        draw.rectangle([mx - tw / 2 - sc(5), my - sc(3), mx + tw / 2 + sc(5), my + th + sc(4)], fill="#ffffff")
        draw.text((mx - tw / 2, my), label, font=font, fill="#0f172a")


def draw_system_boundary(draw, x1, y1, x2, y2, title):
    draw.rectangle([sc(x1), sc(y1), sc(x2), sc(y2)], fill="#ffffff", outline="#0f172a", width=sc(3.5))
    font = get_font(30, bold=True)
    bbox = draw.textbbox((0, 0), title, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    cx = sc((x1 + x2) / 2)
    draw.rectangle([cx - tw / 2 - sc(24), sc(y1 + 12), cx + tw / 2 + sc(24), sc(y1 + 12) + th + sc(22)],
                   fill="#e2e8f0", outline="#475569", width=sc(2.5))
    draw.text((cx - tw / 2, sc(y1 + 21)), title, font=font, fill="#0f172a")


def generate_overall_usecase():
    """2.4.1. Biểu đồ Use Case tổng quát toàn hệ thống (Chữ cực to đậm, siêu nét)"""
    W, H = 1440, 1450
    img = Image.new("RGB", (sc(W), sc(H)), "#ffffff")
    draw = ImageDraw.Draw(img)

    bx1, by1, bx2, by2 = 192, 16, 1248, 1434
    draw_system_boundary(draw, bx1, by1, bx2, by2, "Hệ thống Quản lý và Đặt Tour Du lịch Tourism")

    kh_x, kh_y = 94, 710
    hdv_x, hdv_y = 1346, 405
    adm_x, adm_y = 1346, 1085

    left_ucs = [
        (456, 152, "Tìm kiếm và lọc tour đa tiêu chí"),
        (456, 298, "Xem thông tin chi tiết tour"),
        (456, 444, "Quản lý danh sách tour yêu thích"),
        (456, 590, "Đăng ký / Đăng nhập & Hồ sơ"),
        (456, 736, "Đặt tour & Thanh toán (VNPay / Tiền mặt)"),
        (456, 882, "Tra cứu, hủy đơn & hoàn tiền"),
        (456, 1028, "Gửi yêu cầu gọi lại tư vấn"),
        (456, 1174, "Đánh giá và nhận xét tour"),
        (456, 1324, "Trò chuyện trực tuyến (Live Chat & Bot)"),
    ]

    right_top_ucs = [
        (984, 162, "Theo dõi thống kê công việc cá nhân"),
        (984, 314, "Quản lý tour & Kiểm tra danh sách đoàn"),
        (984, 466, "Gửi cảnh báo thiếu khách gom đoàn"),
        (984, 618, "Xử lý đơn đặt tour được phân công"),
        (984, 770, "Tiếp nhận tư vấn & Trả lời Live Chat"),
    ]

    right_bot_ucs = [
        (984, 922, "Theo dõi Dashboard & Doanh thu"),
        (984, 1062, "Quản lý Tour, Điểm đến & Danh mục"),
        (984, 1202, "Kích hoạt Flash Sale & Điều phối HDV"),
        (984, 1342, "Quản lý tài khoản & Phân quyền"),
    ]

    rx, ry = 248, 59

    for ux, uy, _ in left_ucs:
        draw.line([sc(kh_x + 42), sc(kh_y - 10), sc(ux - rx), sc(uy)], fill="#1e293b", width=sc(3))

    for ux, uy, _ in right_top_ucs:
        draw.line([sc(hdv_x - 42), sc(hdv_y - 10), sc(ux + rx), sc(uy)], fill="#1e293b", width=sc(3))

    for ux, uy, _ in right_bot_ucs:
        draw.line([sc(adm_x - 42), sc(adm_y - 10), sc(ux + rx), sc(uy)], fill="#1e293b", width=sc(3))
    draw.line([sc(adm_x - 42), sc(adm_y - 25), sc(984 + rx), sc(770)], fill="#1e293b", width=sc(3))

    draw_actor(draw, kh_x, kh_y, "Khách hàng", font_size=28, max_label_w=172)
    draw_actor(draw, hdv_x, hdv_y, "Hướng dẫn viên du lịch", font_size=26, max_label_w=172)
    draw_actor(draw, adm_x, adm_y, "Quản trị viên", font_size=26, max_label_w=172)

    for ux, uy, label in left_ucs:
        draw_usecase(draw, ux, uy, rx, ry, label, fill="#f8fafc", outline="#1e293b", font_size=27)
    for ux, uy, label in right_top_ucs:
        draw_usecase(draw, ux, uy, rx, ry, label, fill="#f8fafc", outline="#1e293b", font_size=27)
    for ux, uy, label in right_bot_ucs:
        draw_usecase(draw, ux, uy, rx, ry, label, fill="#f8fafc", outline="#1e293b", font_size=27)

    path = os.path.join(OUT_DIR, "Hinh_2_1_UseCase_TongQuat.png")
    return save_supersampled(img, path)


def generate_sub_usecase(filename, system_title, actor_name, items):
    n = len(items)
    row_gap = 148
    top_margin = 152
    H = top_margin + (n - 1) * row_gap + 95
    W = 1380

    img = Image.new("RGB", (sc(W), sc(H)), "#ffffff")
    draw = ImageDraw.Draw(img)

    bx1, by1, bx2, by2 = 192, 16, W - 16, H - 16
    draw_system_boundary(draw, bx1, by1, bx2, by2, system_title)

    actor_x = 95
    actor_y = H // 2 - 25

    main_x = 458
    sub_x = 1102
    rx_main, ry_main = 248, 60
    rx_sub, ry_sub = 248, 60

    for idx in range(n):
        cy = top_margin + idx * row_gap
        draw.line([sc(actor_x + 42), sc(actor_y - 10), sc(main_x - rx_main), sc(cy)], fill="#1e293b", width=sc(3))

    draw_actor(draw, actor_x, actor_y, actor_name, font_size=27, max_label_w=172)

    for idx, item in enumerate(items):
        cy = top_margin + idx * row_gap
        draw_usecase(draw, main_x, cy, rx_main, ry_main, item["main"], fill="#f8fafc", outline="#1e293b", font_size=27)

        if item.get("rel"):
            rel_type, sub_label = item["rel"]
            draw_usecase(draw, sub_x, cy, rx_sub, ry_sub, sub_label, fill="#f8fafc", outline="#1e293b", font_size=26)
            if rel_type == "include":
                draw_dashed_arrow(draw, main_x + rx_main, cy, sub_x - rx_sub, cy, label="<<include>>")
            else:
                draw_dashed_arrow(draw, sub_x - rx_sub, cy, main_x + rx_main, cy, label="<<extend>>")

    path = os.path.join(OUT_DIR, filename)
    return save_supersampled(img, path)


if __name__ == "__main__":
    p1 = generate_overall_usecase()
    p2 = generate_sub_usecase(
        "Hinh_2_2_UseCase_KhachHang.png",
        "Phân hệ Khách hàng – Hệ thống Tourism",
        "Khách hàng",
        [
            {"main": "Tìm kiếm và xem chi tiết tour", "rel": ("extend", "Lọc tour đa tiêu chí (Điểm đến, Danh mục, Ngày, Sale)")},
            {"main": "Quản lý danh sách tour yêu thích", "rel": ("extend", "Đồng bộ danh sách yêu thích theo tài khoản")},
            {"main": "Đăng ký / Đăng nhập & Quản lý hồ sơ", "rel": ("extend", "Đăng nhập nhanh qua Google OAuth 2.0")},
            {"main": "Đặt tour trực tuyến", "rel": ("include", "Nhập thông tin liên hệ & Tạo mã giữ chỗ BK...")},
            {"main": "Thanh toán đơn đặt tour", "rel": ("extend", "Thanh toán cổng VNPay hoặc Tiền mặt tại VP")},
            {"main": "Tra cứu và quản lý đơn đặt tour", "rel": ("extend", "Hủy đơn trực tuyến & Yêu cầu hoàn tiền")},
            {"main": "Gửi yêu cầu gọi lại tư vấn", "rel": ("include", "Tự động phân công Hướng dẫn viên phụ trách")},
            {"main": "Trò chuyện trực tuyến 24/7 (Live Chat)", "rel": ("extend", "Chuyển tiếp gặp Hướng dẫn viên du lịch")},
            {"main": "Đánh giá và nhận xét tour", "rel": ("include", "Kiểm tra điều kiện đã tham gia chuyến đi")},
        ],
    )
    p3 = generate_sub_usecase(
        "Hinh_2_3_UseCase_HuongDanVien.png",
        "Phân hệ Hướng dẫn viên du lịch – Hệ thống Tourism",
        "Hướng dẫn viên du lịch",
        [
            {"main": "Đăng nhập cổng điều hành nội bộ", "rel": ("include", "Xác thực quyền truy cập theo tuyến phụ trách")},
            {"main": "Theo dõi thống kê công việc cá nhân", "rel": ("include", "Tổng hợp số khách & số chuyến trong tháng")},
            {"main": "Quản lý thông tin tour phụ trách", "rel": ("extend", "Cập nhật lịch trình, điểm nổi bật & chỉ tiêu đoàn")},
            {"main": "Kiểm tra danh sách đoàn (Manifest)", "rel": ("include", "Tính tỷ lệ lấp đầy & số lượng khách còn thiếu")},
            {"main": "Gửi cảnh báo thiếu khách gom đoàn", "rel": ("include", "Gắn cờ ưu tiên Sale & gửi thông báo chuông")},
            {"main": "Xử lý đơn đặt tour được phân công", "rel": ("extend", "Xác nhận đơn / Hoàn thành / Hủy đơn đặt")},
            {"main": "Tiếp nhận và xử lý yêu cầu gọi lại tư vấn", "rel": ("extend", "Nhận ca tư vấn (Claim) & lưu ghi chú kết quả")},
            {"main": "Trả lời khách hàng qua Live Chat", "rel": ("extend", "Đóng hoàn tất phiên hỗ trợ trực tuyến")},
            {"main": "Kiểm duyệt đánh giá trên tour phụ trách", "rel": ("extend", "Xóa đánh giá vi phạm quy chuẩn nội dung")},
        ],
    )
    p4 = generate_sub_usecase(
        "Hinh_2_4_UseCase_QuanTriVien.png",
        "Phân hệ Quản trị viên – Hệ thống Tourism",
        "Quản trị viên",
        [
            {"main": "Theo dõi Dashboard & Thống kê doanh thu", "rel": ("include", "Tổng hợp biểu đồ doanh thu 12 tháng & Top tour")},
            {"main": "Quản lý Tour, Điểm đến và Danh mục", "rel": ("extend", "Chỉ định Hướng dẫn viên du lịch phụ trách tour")},
            {"main": "Xử lý cảnh báo thiếu khách gom đoàn", "rel": ("extend", "Kích hoạt / Tắt chương trình Flash Sale (%)")},
            {"main": "Quản lý toàn bộ đơn đặt tour", "rel": ("extend", "Duyệt thu tiền mặt / Xác nhận hoàn tiền / Hủy")},
            {"main": "Điều phối nhân sự phụ trách đơn đặt", "rel": ("include", "Chuyển giao đơn sang Hướng dẫn viên du lịch khác")},
            {"main": "Quản lý tài khoản người dùng & Phân quyền", "rel": ("extend", "Khóa hoặc mở khóa tài khoản người dùng")},
            {"main": "Đặt lại mật khẩu tài khoản người dùng", "rel": ("include", "Gửi Email thông báo mật khẩu mới qua SMTP")},
            {"main": "Giám sát tư vấn, Live Chat & Đánh giá", "rel": ("extend", "Trực tiếp phản hồi hoặc phân công xử lý")},
        ],
    )
    print("Generated:", p1, p2, p3, p4)
