import os
import math
from PIL import Image, ImageDraw, ImageFont

OUT_DIR = r"d:\DoAnTotNghiep\Tourism\bieu_do_bao_cao"
os.makedirs(OUT_DIR, exist_ok=True)

FONT_REG_PATH = "C:/Windows/Fonts/arial.ttf"
FONT_BOLD_PATH = "C:/Windows/Fonts/arialbd.ttf"
FONT_ITALIC_PATH = "C:/Windows/Fonts/arialbi.ttf"

# 3x supersampling -> exact 2:1 LANCZOS downsample to 1.5x logical size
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


def save_supersampled(img, path):
    final_w = int(round(img.width / 2))
    final_h = int(round(img.height / 2))
    out = img.resize((final_w, final_h), Image.Resampling.LANCZOS)
    out.save(path, "PNG", dpi=(300, 300))
    return path


def wrap_text(draw, text, font, max_width_px):
    if "\n" in text:
        out = []
        for para in text.split("\n"):
            out.extend(wrap_text(draw, para, font, max_width_px))
        return out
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


def draw_centered_text(draw, cx, cy, text, font, fill="#0f172a", max_width=380, line_gap=7):
    lines = wrap_text(draw, text, font, sc(max_width))
    heights = []
    widths = []
    for l in lines:
        bbox = draw.textbbox((0, 0), l, font=font)
        widths.append(bbox[2] - bbox[0])
        heights.append(bbox[3] - bbox[1])
    total_h = sum(heights) + (len(lines) - 1) * sc(line_gap)
    cur_y = sc(cy) - total_h / 2 - sc(2)
    for i, l in enumerate(lines):
        draw.text((sc(cx) - widths[i] / 2, cur_y), l, font=font, fill=fill)
        cur_y += heights[i] + sc(line_gap)


def draw_action_box(draw, cx, cy, w, h, text, fill="#f8fafc", outline="#1e293b", font_size=26):
    x1, y1 = cx - w / 2, cy - h / 2
    x2, y2 = cx + w / 2, cy + h / 2
    draw.rounded_rectangle([sc(x1), sc(y1), sc(x2), sc(y2)], radius=sc(20), fill=fill, outline=outline, width=sc(3.2))

    # Auto-fit font slightly only if text overflows vertically
    cur_size = font_size
    while cur_size >= 20:
        font = get_font(cur_size, bold=True)
        lines = wrap_text(draw, text, font, sc(w - 28))
        heights = [draw.textbbox((0, 0), l, font=font)[3] - draw.textbbox((0, 0), l, font=font)[1] for l in lines]
        total_h = sum(heights) + (len(lines) - 1) * sc(6)
        if total_h <= sc(h - 18):
            break
        cur_size -= 1

    draw_centered_text(draw, cx, cy, text, font, fill="#0f172a", max_width=w - 28, line_gap=6)


def draw_diamond(draw, cx, cy, rx, ry, label="", fill="#f8fafc", outline="#1e293b", font_size=23):
    pts = [(sc(cx), sc(cy - ry)), (sc(cx + rx), sc(cy)), (sc(cx), sc(cy + ry)), (sc(cx - rx), sc(cy))]
    draw.polygon(pts, fill=fill, outline=outline)
    draw.line(pts + [pts[0]], fill=outline, width=sc(3.2))
    if label:
        cur_size = font_size
        while cur_size >= 18:
            font = get_font(cur_size, bold=True)
            lines = wrap_text(draw, label, font, sc(rx * 1.38))
            heights = [draw.textbbox((0, 0), l, font=font)[3] - draw.textbbox((0, 0), l, font=font)[1] for l in lines]
            total_h = sum(heights) + (len(lines) - 1) * sc(5)
            if total_h <= sc(ry * 1.15):
                break
            cur_size -= 1
        draw_centered_text(draw, cx, cy, label, font, fill="#0f172a", max_width=int(rx * 1.38), line_gap=5)


def draw_start_node(draw, cx, cy, r=20):
    draw.ellipse([sc(cx - r), sc(cy - r), sc(cx + r), sc(cy + r)], fill="#0f172a", outline="#0f172a")


def draw_end_node(draw, cx, cy, r=24):
    draw.ellipse([sc(cx - r), sc(cy - r), sc(cx + r), sc(cy + r)], fill="#ffffff", outline="#0f172a", width=sc(4))
    ir = r - 8
    draw.ellipse([sc(cx - ir), sc(cy - ir), sc(cx + ir), sc(cy + ir)], fill="#0f172a", outline="#0f172a")


def draw_label_pill(draw, cx, cy, text, font_size=22, color="#0f172a", pad_x=7, pad_y=4):
    """Draw bold label centered at (cx, cy) with clean white background."""
    font = get_font(font_size, bold=True)
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    x0 = sc(cx) - tw / 2
    y0 = sc(cy) - th / 2
    draw.rectangle([x0 - sc(pad_x), y0 - sc(pad_y), x0 + tw + sc(pad_x), y0 + th + sc(pad_y)], fill="#ffffff")
    draw.text((x0, y0 - sc(1)), text, font=font, fill=color)


def draw_arrow(draw, x1, y1, x2, y2, label="", dashed=False, color="#0f172a", label_pos=None, font_size=22):
    dx = x2 - x1
    dy = y2 - y1
    dist = math.hypot(dx, dy)
    if dist == 0:
        return
    ux = dx / dist
    uy = dy / dist
    lw = sc(3.2)

    if dashed:
        dash_len, gap_len = 12, 8
        pos = 0
        while pos < dist - 14:
            end_pos = min(pos + dash_len, dist - 14)
            draw.line([sc(x1 + ux * pos), sc(y1 + uy * pos), sc(x1 + ux * end_pos), sc(y1 + uy * end_pos)],
                      fill=color, width=lw)
            pos += dash_len + gap_len
    else:
        draw.line([sc(x1), sc(y1), sc(x2 - ux * 12), sc(y2 - uy * 12)], fill=color, width=lw)

    arrow_len = 17
    arrow_angle = math.radians(26)
    angle = math.atan2(dy, dx)
    ax1 = x2 - arrow_len * math.cos(angle - arrow_angle)
    ay1 = y2 - arrow_len * math.sin(angle - arrow_angle)
    ax2 = x2 - arrow_len * math.cos(angle + arrow_angle)
    ay2 = y2 - arrow_len * math.sin(angle + arrow_angle)
    if dashed:
        draw.line([sc(x2), sc(y2), sc(ax1), sc(ay1)], fill=color, width=lw)
        draw.line([sc(x2), sc(y2), sc(ax2), sc(ay2)], fill=color, width=lw)
    else:
        draw.polygon([(sc(x2), sc(y2)), (sc(ax1), sc(ay1)), (sc(ax2), sc(ay2))], fill=color)

    if label:
        if label_pos:
            lx, ly = label_pos
        else:
            lx, ly = (x1 + x2) / 2, (y1 + y2) / 2 - 22
        draw_label_pill(draw, lx, ly, label, font_size=font_size, color=color)


def draw_seq_message(draw, x1, x2, y, text, dashed=False, font_size=24, max_w=None, min_x=28, max_x=1452):
    """
    Draw a Sequence Diagram horizontal arrow at y with bold label strictly ABOVE the arrow
    so the white halo NEVER touches or hides the arrow line!
    """
    # 1. Draw the arrow cleanly at y
    draw_arrow(draw, x1, y, x2, y, label="", dashed=dashed, color="#0f172a")

    # 2. Measure and place label strictly above (y - 9)
    font = get_font(font_size, bold=True)
    span = abs(x2 - x1)
    wrap_lim = max_w if max_w else max(span + 150, 480)
    lines = wrap_text(draw, text, font, sc(wrap_lim))
    widths = [draw.textbbox((0, 0), l, font=font)[2] - draw.textbbox((0, 0), l, font=font)[0] for l in lines]
    heights = [draw.textbbox((0, 0), l, font=font)[3] - draw.textbbox((0, 0), l, font=font)[1] for l in lines]
    max_tw = max(widths)
    total_h = sum(heights) + (len(lines) - 1) * sc(5)

    mx = sc((x1 + x2) / 2)
    # Clamp horizontally inside diagram border
    half_w = max_tw / 2 + sc(10)
    if mx - half_w < sc(min_x):
        mx = sc(min_x) + half_w
    if mx + half_w > sc(max_x):
        mx = sc(max_x) - half_w

    bot_y = sc(y - 10)  # Strictly 10 logical px ABOVE the arrow!
    top_y = bot_y - total_h
    draw.rectangle([mx - half_w, top_y - sc(4), mx + half_w, bot_y + sc(3)], fill="#ffffff")

    cur_y = top_y - sc(2)
    for i, l in enumerate(lines):
        draw.text((mx - widths[i] / 2, cur_y), l, font=font, fill="#0f172a")
        cur_y += heights[i] + sc(5)


def draw_polyline_arrow(draw, pts, label="", color="#0f172a", label_pos=None, font_size=22):
    lw = sc(3.2)
    for i in range(len(pts) - 2):
        draw.line([sc(pts[i][0]), sc(pts[i][1]), sc(pts[i + 1][0]), sc(pts[i + 1][1])], fill=color, width=lw)
    x1, y1 = pts[-2]
    x2, y2 = pts[-1]
    draw_arrow(draw, x1, y1, x2, y2, label="", color=color)
    if label and label_pos:
        draw_label_pill(draw, label_pos[0], label_pos[1], label, font_size=font_size, color=color)


def draw_actor_header(draw, cx, top_y, label, font_size=24):
    r = 18
    hcy = top_y + 20
    lw = sc(3.5)
    draw.ellipse([sc(cx - r), sc(hcy - r), sc(cx + r), sc(hcy + r)], fill="#ffffff", outline="#0f172a", width=lw)
    draw.line([sc(cx), sc(hcy + r), sc(cx), sc(hcy + 46)], fill="#0f172a", width=lw)
    draw.line([sc(cx - 26), sc(hcy + 28), sc(cx + 26), sc(hcy + 28)], fill="#0f172a", width=lw)
    draw.line([sc(cx), sc(hcy + 46), sc(cx - 20), sc(hcy + 70)], fill="#0f172a", width=lw)
    draw.line([sc(cx), sc(hcy + 46), sc(cx + 20), sc(hcy + 70)], fill="#0f172a", width=lw)
    font = get_font(font_size, bold=True)
    draw_centered_text(draw, cx, top_y + 118, label, font, fill="#0f172a", max_width=220, line_gap=5)


def draw_lifeline_box(draw, cx, top_y, label, fill="#eff6ff", outline="#1d4ed8", w=274, h=86, font_size=23):
    x1, y1 = cx - w / 2, top_y + 24
    x2, y2 = cx + w / 2, y1 + h
    draw.rectangle([sc(x1), sc(y1), sc(x2), sc(y2)], fill=fill, outline=outline, width=sc(3.5))
    font = get_font(font_size, bold=True)
    draw_centered_text(draw, cx, (y1 + y2) / 2, label, font, fill="#0f172a", max_width=w - 16, line_gap=6)


def generate_activity_booking_vnpay():
    """2.5.1. Biểu đồ hoạt động luồng Đặt tour và thanh toán qua cổng VNPay / Tiền mặt (Chữ cực to đậm, siêu nét)"""
    W, H = 1360, 1560
    img = Image.new("RGB", (sc(W), sc(H)), "#ffffff")
    draw = ImageDraw.Draw(img)

    left_x, top_y, right_x, bot_y = 14, 14, W - 14, H - 14
    mid_x = W // 2
    header_h = 76

    draw.rectangle([sc(left_x), sc(top_y), sc(right_x), sc(bot_y)], fill="#ffffff", outline="#0f172a", width=sc(3.5))
    draw.rectangle([sc(left_x), sc(top_y), sc(right_x), sc(top_y + header_h)], fill="#e2e8f0", outline="#0f172a", width=sc(3.5))
    draw.line([sc(mid_x), sc(top_y), sc(mid_x), sc(bot_y)], fill="#0f172a", width=sc(3.5))

    font_header = get_font(30, bold=True)
    draw_centered_text(draw, (left_x + mid_x) / 2, top_y + header_h / 2, "Khách hàng", font_header, max_width=600)
    draw_centered_text(draw, (mid_x + right_x) / 2, top_y + header_h / 2, "Hệ thống Tourism & Cổng VNPay", font_header, max_width=620)

    c_kh = (left_x + mid_x) // 2       # 347
    c_sys = (mid_x + right_x) // 2     # 1013
    bw, bh = 540, 92

    y_start = 132
    y_step1 = 236
    y_step2 = 236
    y_step3 = 408
    y_dec1 = 408
    y_step4 = 572
    y_step5 = 708
    y_step6 = 844
    y_dec2 = 975
    y_pay_branch = 1170
    y_sys_confirm = 1170
    y_sys_hold = 1335
    y_end = 1472

    draw_start_node(draw, c_kh, y_start)
    draw_action_box(draw, c_kh, y_step1, bw, bh, "Chọn ngày khởi hành, số lượng người lớn và trẻ em", font_size=26)
    draw_action_box(draw, c_sys, y_step2, bw, bh, "Áp dụng đơn giá (Flash Sale nếu có) và tính tổng tiền", font_size=26)
    draw_action_box(draw, c_kh, y_step3, bw, bh, "Nhập Họ tên, SĐT, Email, Yêu cầu đặc biệt & Gửi đơn", font_size=26)
    draw_diamond(draw, c_sys, y_dec1, 162, 58, "Dữ liệu hợp lệ?", font_size=24)

    draw_action_box(draw, c_sys, y_step4, bw + 30, bh, "Tạo đơn (Chờ xác nhận - Chưa TT), sinh mã BK... & gán HDV", font_size=25)
    draw_action_box(draw, c_sys, y_step5, bw + 30, bh, "Tạo tài khoản tự động (nếu email mới) & Gửi Email SMTP", font_size=25)
    draw_action_box(draw, c_sys, y_step6, bw + 30, bh, "Mở bước chọn phương thức thanh toán & đặt hạn giữ chỗ", font_size=25)

    draw_diamond(draw, c_kh, y_dec2, 152, 58, "Chọn phương thức?", font_size=22)

    c_kh_left = left_x + 162
    c_kh_right = mid_x - 162
    draw_action_box(draw, c_kh_left, y_pay_branch, 298, 108, "Chọn Tiền mặt tại văn phòng (Giữ chỗ 24 giờ)", font_size=24)
    draw_action_box(draw, c_kh_right, y_pay_branch, 298, 108, "Chọn Cổng VNPay & Thanh toán trực tuyến (15 phút)", font_size=24)

    draw_action_box(draw, c_sys, y_sys_confirm, bw + 20, bh + 12, "Đối chiếu chữ ký HMAC-SHA512, tự động duyệt đơn & lưu Paid", font_size=25)
    draw_action_box(draw, c_sys, y_sys_hold, bw + 20, bh + 12, "Lưu trạng thái Chờ thu tiền mặt (24h) & hiển thị biên lai BK...", font_size=25)

    draw_end_node(draw, c_sys, y_end)

    # Arrows
    draw_arrow(draw, c_kh, y_start + 20, c_kh, y_step1 - bh / 2)
    draw_arrow(draw, c_kh + bw / 2, y_step1, c_sys - bw / 2, y_step2)
    draw_polyline_arrow(draw, [(c_sys, y_step2 + bh / 2), (c_sys, 304), (c_kh - 45, 304), (c_kh - 45, y_step3 - bh / 2)])
    draw_arrow(draw, c_kh + bw / 2, y_step3, c_sys - 162, y_dec1)

    draw_polyline_arrow(
        draw,
        [(c_sys, y_dec1 - 58), (c_sys, 336), (c_kh + 95, 336), (c_kh + 95, y_step3 - bh / 2)],
        label="[Không hợp lệ - Báo lỗi]",
        label_pos=((c_sys + c_kh) / 2 + 58, 336),
        font_size=22,
    )

    draw_arrow(draw, c_sys, y_dec1 + 58, c_sys, y_step4 - bh / 2, label="[Hợp lệ]", label_pos=(c_sys + 70, (y_dec1 + 58 + y_step4 - bh / 2) / 2), font_size=23)
    draw_arrow(draw, c_sys, y_step4 + bh / 2, c_sys, y_step5 - bh / 2)
    draw_arrow(draw, c_sys, y_step5 + bh / 2, c_sys, y_step6 - bh / 2)

    draw_polyline_arrow(
        draw,
        [(c_sys - (bw + 30) / 2, y_step6), (c_kh, y_step6), (c_kh, y_dec2 - 58)],
    )

    draw_polyline_arrow(
        draw,
        [(c_kh - 152, y_dec2), (c_kh_left, y_dec2), (c_kh_left, y_pay_branch - 54)],
        label="[Tiền mặt tại VP]",
        label_pos=(c_kh_left + 8, y_dec2 + 64),
        font_size=22,
    )
    draw_polyline_arrow(
        draw,
        [(c_kh + 152, y_dec2), (c_kh_right, y_dec2), (c_kh_right, y_pay_branch - 54)],
        label="[Thanh toán VNPay]",
        label_pos=(c_kh_right - 12, y_dec2 + 64),
        font_size=22,
    )

    draw_arrow(draw, c_kh_right + 298 / 2, y_pay_branch, c_sys - (bw + 20) / 2, y_sys_confirm)
    draw_polyline_arrow(
        draw,
        [(c_kh_left, y_pay_branch + 54), (c_kh_left, y_sys_hold), (c_sys - (bw + 20) / 2, y_sys_hold)],
    )

    draw_polyline_arrow(
        draw,
        [(c_sys + (bw + 20) / 2, y_sys_confirm), (right_x - 24, y_sys_confirm), (right_x - 24, y_end), (c_sys + 24, y_end)],
    )
    draw_arrow(draw, c_sys, y_sys_hold + (bh + 12) / 2, c_sys, y_end - 24)

    path = os.path.join(OUT_DIR, "Hinh_2_5_Activity_DatTour_VietQR.png")
    save_supersampled(img, path)
    path_vnpay = os.path.join(OUT_DIR, "Hinh_2_5_Activity_DatTour_VNPay.png")
    save_supersampled(img, path_vnpay)
    return path_vnpay


def generate_sequence_consultation():
    """2.5.2. Biểu đồ tuần tự luồng Gửi yêu cầu tư vấn gọi lại (Chữ cực to, mũi tên hoàn toàn rõ nét)"""
    W, H = 1480, 1620
    img = Image.new("RGB", (sc(W), sc(H)), "#ffffff")
    draw = ImageDraw.Draw(img)

    draw.rectangle([sc(14), sc(14), sc(W - 14), sc(H - 14)], fill="#ffffff", outline="#0f172a", width=sc(3.5))

    cols = [
        (115, "actor", "Khách hàng"),
        (420, "box", "Giao diện ReactJS\n(TourDetailPage)"),
        (740, "box", "Backend API\n(ConsultationViewSet)"),
        (1065, "box", "CSDL PostgreSQL\n& Gmail SMTP"),
        (1365, "actor", "Hướng dẫn viên du lịch"),
    ]

    top_y = 26
    line_start_y = 186
    line_end_y = H - 30

    for cx, kind, label in cols:
        if kind == "actor":
            draw_actor_header(draw, cx, top_y, label, font_size=24)
        else:
            draw_lifeline_box(draw, cx, top_y, label, w=274, h=86, font_size=23)
        pos = line_start_y
        while pos < line_end_y:
            draw.line([sc(cx), sc(pos), sc(cx), sc(min(pos + 13, line_end_y))], fill="#64748b", width=sc(3))
            pos += 22

    # Activation bars
    act_bars = [
        (420, 232, 922),
        (740, 316, 838),
        (1065, 400, 754),
        (1365, 1002, 1538),
        (740, 1020, 1528),
        (1065, 1245, 1455),
    ]
    for cx, y1, y2 in act_bars:
        draw.rectangle([sc(cx - 10), sc(y1), sc(cx + 10), sc(y2)], fill="#dbeafe", outline="#1e40af", width=sc(3))

    msgs = [
        (115, 410, 250, "1: Nhập Họ tên, SĐT, Email & Nội dung tư vấn", False),
        (430, 730, 336, "2: POST /api/bookings/consultations/ (tour_id, thông tin)", False),
        (750, 1055, 422, "3: Kiểm tra tour & tìm/tạo tài khoản theo Email", False),
        (1055, 750, 508, "4: Trả về User & Hướng dẫn viên phụ trách tour", True),
        (750, 1055, 594, "5: Lưu phiếu tư vấn (pending, gán HDV của tour)", False),
        (750, 1055, 680, "6: Gửi Email xác nhận tiếp nhận (#TV...) qua SMTP", False),
        (1055, 750, 766, "7: Xác nhận lưu CSDL & gửi Email thành công", True),
        (730, 430, 848, "8: Trả về JSON (201 Created - Phiếu tư vấn)", True),
        (410, 115, 932, "9: Hiển thị thông báo gửi yêu cầu thành công", True),
        (1355, 750, 1032, "10: GET /api/bookings/admin/consultations/ (Lọc theo HDV)", False),
        (750, 1355, 1118, "11: Trả về danh sách phiếu tư vấn được phân công", True),
        (1355, 750, 1206, "12: POST .../claim/ (Nhận ca -> chuyển sang Đã liên hệ)", False),
        (750, 1055, 1294, "13: Cập nhật trạng thái contacted & người phụ trách", False),
        (1355, 750, 1390, "14: PATCH .../ (Ghi chú cuộc gọi & chốt Đã giải quyết)", False),
        (750, 1355, 1492, "15: Xác nhận hoàn tất xử lý ca tư vấn", True),
    ]

    for x1, x2, y, text, is_dashed in msgs:
        draw_seq_message(draw, x1, x2, y, text, dashed=is_dashed, font_size=24, max_w=820, min_x=28, max_x=W - 28)

    path = os.path.join(OUT_DIR, "Hinh_2_6_Sequence_TuVanGoiLai.png")
    return save_supersampled(img, path)


def generate_sequence_livechat():
    """2.5.3. Biểu đồ tuần tự luồng Trò chuyện trực tuyến (Live Chat & Bot - Chữ cực to, mũi tên hoàn toàn rõ nét)"""
    W, H = 1480, 1840
    img = Image.new("RGB", (sc(W), sc(H)), "#ffffff")
    draw = ImageDraw.Draw(img)

    draw.rectangle([sc(14), sc(14), sc(W - 14), sc(H - 14)], fill="#ffffff", outline="#0f172a", width=sc(3.5))

    cols = [
        (115, "actor", "Khách hàng"),
        (420, "box", "MiniChatWidget\n(ReactJS)"),
        (740, "box", "Chat API & Bot Engine\n(Django DRF)"),
        (1065, "box", "CSDL PostgreSQL\n(Session & Message)"),
        (1365, "actor", "Hướng dẫn viên du lịch"),
    ]

    top_y = 26
    line_start_y = 186
    line_end_y = H - 30

    for cx, kind, label in cols:
        if kind == "actor":
            draw_actor_header(draw, cx, top_y, label, font_size=24)
        else:
            draw_lifeline_box(draw, cx, top_y, label, w=274, h=86, font_size=23)
        pos = line_start_y
        while pos < line_end_y:
            draw.line([sc(cx), sc(pos), sc(cx), sc(min(pos + 13, line_end_y))], fill="#64748b", width=sc(3))
            pos += 22

    act_bars = [
        (420, 232, 1690),
        (740, 290, 1770),
        (1065, 365, 1510),
        (1365, 1340, 1770),
    ]
    for cx, y1, y2 in act_bars:
        draw.rectangle([sc(cx - 10), sc(y1), sc(cx + 10), sc(y2)], fill="#dbeafe", outline="#1e40af", width=sc(3))

    # ALT combined fragment frame
    alt_x1, alt_y1, alt_x2, alt_y2 = 36, 705, W - 36, H - 34
    draw.rectangle([sc(alt_x1), sc(alt_y1), sc(alt_x2), sc(alt_y2)], outline="#1e3a8a", width=sc(3.5))
    draw.polygon(
        [
            (sc(alt_x1), sc(alt_y1)),
            (sc(alt_x1 + 92), sc(alt_y1)),
            (sc(alt_x1 + 112), sc(alt_y1 + 24)),
            (sc(alt_x1 + 92), sc(alt_y1 + 48)),
            (sc(alt_x1), sc(alt_y1 + 48)),
        ],
        fill="#dbeafe",
        outline="#1e3a8a",
    )
    font_alt = get_font(24, bold=True)
    draw.text((sc(alt_x1 + 24), sc(alt_y1 + 9)), "alt", font=font_alt, fill="#1e3a8a")

    g1_text = "[Trường hợp 1: Khách hỏi theo từ khóa kịch bản (Sale, Vé trẻ em, Thanh toán, Hoàn hủy)]"
    g1_bbox = draw.textbbox((0, 0), g1_text, font=font_alt)
    g1_w = g1_bbox[2] - g1_bbox[0]
    g1_h = g1_bbox[3] - g1_bbox[1]
    g1_x, g1_y = sc(alt_x1 + 126), sc(alt_y1 + 10)
    draw.rectangle([g1_x - sc(6), g1_y - sc(3), g1_x + g1_w + sc(8), g1_y + g1_h + sc(6)], fill="#ffffff")
    draw.text((g1_x, g1_y), g1_text, font=font_alt, fill="#1e3a8a")

    div_y = 1135
    pos = alt_x1
    while pos < alt_x2:
        draw.line([sc(pos), sc(div_y), sc(min(pos + 16, alt_x2)), sc(div_y)], fill="#1e3a8a", width=sc(3.5))
        pos += 24

    g2_text = "[Trường hợp 2: Khách yêu cầu gặp tư vấn viên hoặc hỏi chuyên sâu ngoài kịch bản]"
    g2_bbox = draw.textbbox((0, 0), g2_text, font=font_alt)
    g2_w = g2_bbox[2] - g2_bbox[0]
    g2_h = g2_bbox[3] - g2_bbox[1]
    g2_x, g2_y = sc(alt_x1 + 126), sc(div_y + 14)
    draw.rectangle([g2_x - sc(6), g2_y - sc(3), g2_x + g2_w + sc(8), g2_y + g2_h + sc(6)], fill="#ffffff")
    draw.text((g2_x, g2_y), g2_text, font=font_alt, fill="#1e3a8a")

    msgs = [
        (115, 410, 248, "1: Mở khung chat nổi tại trang chi tiết tour", False),
        (430, 730, 326, "2: POST /api/chat/init/ (session_id, tour_id)", False),
        (750, 1055, 404, "3: Khởi tạo ChatSession & gán HDV của tour", False),
        (730, 430, 482, "4: Trả về lời chào của Chatbot & nút gợi ý nhanh", True),
        (115, 410, 562, "5: Gửi câu hỏi tư vấn vào khung chat", False),
        (430, 730, 648, "6: POST /api/chat/messages/ (session_id, message)", False),

        (750, 1055, 835, "7a: Lưu tin nhắn khách & Truy vấn tour Sale / chính sách", False),
        (1055, 750, 922, "8a: Trả về danh sách tour đang Sale & lưu phản hồi Bot", True),
        (730, 430, 1010, "9a: Trả về JSON tin nhắn Bot (kèm thẻ tours_carousel)", True),
        (410, 115, 1094, "10a: Hiển thị câu trả lời tự động trên khung chat", True),

        (750, 1055, 1255, "7b: Chuyển phiên sang Chờ nhân viên (waiting_staff)", False),
        (730, 430, 1342, "8b: Bot thông báo đã kết nối Hướng dẫn viên phụ trách", True),
        (1355, 750, 1430, "9b: Hướng dẫn viên gửi câu trả lời (POST .../reply/)", False),
        (750, 1055, 1515, "10b: Lưu tin nhắn nhân sự & chuyển về Đang trò chuyện", False),
        (430, 730, 1602, "11b: GET /api/chat/messages/poll/ (Đồng bộ tin nhắn mới)", False),
        (730, 115, 1686, "12b: Hiển thị phản hồi trực tiếp của Hướng dẫn viên du lịch", True),
        (1355, 750, 1768, "13b: POST .../resolve/ (Đóng hoàn tất phiên hỗ trợ)", False),
    ]

    for x1, x2, y, text, is_dashed in msgs:
        draw_seq_message(draw, x1, x2, y, text, dashed=is_dashed, font_size=24, max_w=820, min_x=44, max_x=W - 44)

    path = os.path.join(OUT_DIR, "Hinh_2_7_Sequence_LiveChat_Bot.png")
    return save_supersampled(img, path)


def generate_activity_admin_booking():
    """2.5.4. Biểu đồ hoạt động luồng Quản trị viên duyệt đơn, thu tiền, hoàn tiền & phân công HDV (Chữ cực to đậm)"""
    W, H = 1460, 1520
    img = Image.new("RGB", (sc(W), sc(H)), "#ffffff")
    draw = ImageDraw.Draw(img)

    left_x, top_y, right_x, bot_y = 14, 14, W - 14, H - 14
    lane_w = (right_x - left_x) // 3
    x_l1 = left_x + lane_w
    x_l2 = left_x + 2 * lane_w
    header_h = 74

    draw.rectangle([sc(left_x), sc(top_y), sc(right_x), sc(bot_y)], fill="#ffffff", outline="#0f172a", width=sc(3.5))
    draw.rectangle([sc(left_x), sc(top_y), sc(right_x), sc(top_y + header_h)], fill="#e2e8f0", outline="#0f172a", width=sc(3.5))
    draw.line([sc(x_l1), sc(top_y), sc(x_l1), sc(bot_y)], fill="#0f172a", width=sc(3.5))
    draw.line([sc(x_l2), sc(top_y), sc(x_l2), sc(bot_y)], fill="#0f172a", width=sc(3.5))

    font_header = get_font(29, bold=True)
    c_adm = (left_x + x_l1) // 2
    c_sys = (x_l1 + x_l2) // 2
    c_hdv = (x_l2 + right_x) // 2

    draw_centered_text(draw, c_adm, top_y + header_h / 2, "Quản trị viên", font_header, max_width=440)
    draw_centered_text(draw, c_sys, top_y + header_h / 2, "Hệ thống Tourism", font_header, max_width=440)
    draw_centered_text(draw, c_hdv, top_y + header_h / 2, "Hướng dẫn viên du lịch", font_header, max_width=450)

    bw, bh = 424, 96

    y_start = 132
    y_step1 = 248
    y_step2 = 248
    y_dec_reassign = 430
    y_adm_reassign = 620
    y_sys_reassign = 620
    y_hdv_receive = 620
    y_dec_action = 815
    y_sys_cancel = 815
    y_sys_confirm = 995
    y_hdv_lead = 995
    y_adm_complete = 1190
    y_sys_complete = 1190
    y_end = 1405

    draw_start_node(draw, c_adm, y_start)
    draw_action_box(draw, c_adm, y_step1, bw, bh, "Mở trang Quản lý đơn đặt tour & lọc/tìm kiếm đơn", font_size=25)
    draw_action_box(draw, c_sys, y_step2, bw, bh, "Truy vấn danh sách đơn, bộ đếm trạng thái & HDV phụ trách", font_size=25)

    draw_diamond(draw, c_adm, y_dec_reassign, 165, 58, "Đổi HDV phụ trách?", font_size=23)
    draw_action_box(draw, c_adm, y_adm_reassign, bw, bh, "Chọn Hướng dẫn viên du lịch mới từ danh sách", font_size=25)
    draw_action_box(draw, c_sys, y_sys_reassign, bw, bh, "Cập nhật người phụ trách đơn (assigned_guide)", font_size=25)
    draw_action_box(draw, c_hdv, y_hdv_receive, bw, bh, "Nhận đơn đặt tour mới trong danh sách công việc", font_size=25)

    draw_diamond(draw, c_adm, y_dec_action, 165, 58, "Xác nhận hay Hủy?", font_size=23)
    draw_action_box(draw, c_sys, y_sys_cancel, bw, bh, "Cập nhật Đã hủy / Xác nhận Đã hoàn tiền (nếu đã TT)", font_size=24)
    draw_action_box(draw, c_sys, y_sys_confirm, bw, bh, "Duyệt thu tiền mặt & Cập nhật Đã xác nhận (confirmed)", font_size=24)
    draw_action_box(draw, c_hdv, y_hdv_lead, bw, bh, "Kiểm tra danh sách đoàn (Manifest) & tổ chức dẫn tour", font_size=25)

    draw_action_box(draw, c_adm, y_adm_complete, bw, bh, "Bấm Hoàn thành đơn sau khi kết thúc chuyến đi", font_size=25)
    draw_action_box(draw, c_sys, y_sys_complete, bw + 10, bh, "Chuyển sang Hoàn thành, cộng doanh thu & mở đánh giá", font_size=25)

    draw_end_node(draw, c_sys, y_end)

    draw_arrow(draw, c_adm, y_start + 20, c_adm, y_step1 - bh / 2)
    draw_arrow(draw, c_adm + bw / 2, y_step1, c_sys - bw / 2, y_step2)
    draw_polyline_arrow(draw, [(c_sys, y_step2 + bh / 2), (c_sys, 336), (c_adm, 336), (c_adm, y_dec_reassign - 58)])

    draw_arrow(draw, c_adm, y_dec_reassign + 58, c_adm, y_adm_reassign - bh / 2,
               label="[Có điều chuyển]", label_pos=(c_adm + 102, (y_dec_reassign + 58 + y_adm_reassign - bh / 2) / 2), font_size=22)
    draw_arrow(draw, c_adm + bw / 2, y_adm_reassign, c_sys - bw / 2, y_sys_reassign)
    draw_arrow(draw, c_sys + bw / 2, y_sys_reassign, c_hdv - bw / 2, y_hdv_receive)
    draw_polyline_arrow(draw, [(c_sys, y_sys_reassign + bh / 2), (c_sys, 712), (c_adm, 712), (c_adm, y_dec_action - 58)])

    draw_polyline_arrow(
        draw,
        [(c_adm - 165, y_dec_reassign), (left_x + 24, y_dec_reassign), (left_x + 24, y_dec_action), (c_adm - 165, y_dec_action)],
        label="[Giữ nguyên HDV]",
        label_pos=(left_x + 120, 522),
        font_size=22,
    )

    draw_arrow(draw, c_adm + 165, y_dec_action, c_sys - bw / 2, y_sys_cancel,
               label="[Hủy đơn]", label_pos=((c_adm + 165 + c_sys - bw / 2) / 2, y_dec_action - 26), font_size=22)

    draw_polyline_arrow(
        draw,
        [(c_adm, y_dec_action + 58), (c_adm, y_sys_confirm), (c_sys - bw / 2, y_sys_confirm)],
        label="[Duyệt xác nhận]",
        label_pos=(c_adm + 105, y_dec_action + 102),
        font_size=22,
    )
    draw_arrow(draw, c_sys + bw / 2, y_sys_confirm, c_hdv - bw / 2, y_hdv_lead)

    draw_polyline_arrow(
        draw,
        [(c_hdv, y_hdv_lead + bh / 2), (c_hdv, 1094), (c_adm, 1094), (c_adm, y_adm_complete - bh / 2)],
    )
    draw_arrow(draw, c_adm + bw / 2, y_adm_complete, c_sys - (bw + 10) / 2, y_sys_complete)

    draw_arrow(draw, c_sys, y_sys_complete + bh / 2, c_sys, y_end - 24)
    draw_polyline_arrow(
        draw,
        [(c_sys + bw / 2, y_sys_cancel), (x_l2 - 14, y_sys_cancel), (x_l2 - 14, y_end), (c_sys + 24, y_end)],
    )

    path = os.path.join(OUT_DIR, "Hinh_2_8_Activity_DuyetDon_PhanCongHDV.png")
    return save_supersampled(img, path)


def generate_activity_flash_sale():
    """2.5.5. Biểu đồ hoạt động luồng Cảnh báo thiếu khách và kích hoạt Flash Sale (Chữ cực to đậm)"""
    W, H = 1460, 1580
    img = Image.new("RGB", (sc(W), sc(H)), "#ffffff")
    draw = ImageDraw.Draw(img)

    left_x, top_y, right_x, bot_y = 14, 14, W - 14, H - 14
    lane_w = (right_x - left_x) // 3
    x_l1 = left_x + lane_w
    x_l2 = left_x + 2 * lane_w
    header_h = 74

    draw.rectangle([sc(left_x), sc(top_y), sc(right_x), sc(bot_y)], fill="#ffffff", outline="#0f172a", width=sc(3.5))
    draw.rectangle([sc(left_x), sc(top_y), sc(right_x), sc(top_y + header_h)], fill="#e2e8f0", outline="#0f172a", width=sc(3.5))
    draw.line([sc(x_l1), sc(top_y), sc(x_l1), sc(bot_y)], fill="#0f172a", width=sc(3.5))
    draw.line([sc(x_l2), sc(top_y), sc(x_l2), sc(bot_y)], fill="#0f172a", width=sc(3.5))

    font_header = get_font(29, bold=True)
    c_hdv = (left_x + x_l1) // 2
    c_sys = (x_l1 + x_l2) // 2
    c_adm = (x_l2 + right_x) // 2

    draw_centered_text(draw, c_hdv, top_y + header_h / 2, "Hướng dẫn viên du lịch", font_header, max_width=450)
    draw_centered_text(draw, c_sys, top_y + header_h / 2, "Hệ thống Tourism", font_header, max_width=440)
    draw_centered_text(draw, c_adm, top_y + header_h / 2, "Quản trị viên", font_header, max_width=440)

    bw, bh = 424, 96

    y_start = 132
    y_step1 = 248
    y_step2 = 248
    y_dec_short = 432
    y_hdv_alert = 622
    y_sys_alert = 622
    y_adm_notify = 622
    y_adm_act = 796
    y_sys_sale = 796
    y_sys_push = 968
    y_hdv_ready = 968
    y_dec_full = 1148
    y_adm_deact = 1328
    y_sys_restore = 1328
    y_end = 1488

    draw_start_node(draw, c_hdv, y_start)
    draw_action_box(draw, c_hdv, y_step1, bw, bh, "Mở bảng kê danh sách đoàn (Manifest) của tour phụ trách", font_size=25)
    draw_action_box(draw, c_sys, y_step2, bw + 10, bh, "Tổng hợp số khách đã đặt, tính tỷ lệ lấp đầy (%) & số khách thiếu", font_size=24)

    draw_diamond(draw, c_hdv, y_dec_short, 165, 58, "Đủ chỉ tiêu khách?", font_size=23)
    draw_action_box(draw, c_hdv, y_hdv_ready, bw, bh, "Đảm bảo sĩ số khởi hành, giữ nguyên giá gốc & chuẩn bị đón đoàn", font_size=24)

    draw_action_box(draw, c_hdv, y_hdv_alert, bw, bh, "Bấm Gửi cảnh báo thiếu khách kèm ghi chú cho Quản trị viên", font_size=25)
    draw_action_box(draw, c_sys, y_sys_alert, bw + 10, bh, "Lưu bản ghi SaleAlert, gắn cờ Cần đẩy Sale gấp & phát chuông báo", font_size=24)
    draw_action_box(draw, c_adm, y_adm_notify, bw, bh, "Nhận thông báo chuông & kiểm tra số chỗ trống cần gom thêm", font_size=25)

    draw_action_box(draw, c_adm, y_adm_act, bw, bh, "Nhập mức phần trăm giảm giá & Bấm Kích hoạt Flash Sale", font_size=25)
    draw_action_box(draw, c_sys, y_sys_sale, bw + 10, bh, "Áp dụng sale_percent, tính giá ưu đãi (final_price) & xử lý cảnh báo", font_size=24)
    draw_action_box(draw, c_sys, y_sys_push, bw + 10, bh, "Đẩy nhãn Flash Sale lên giao diện Khách hàng & thẻ gợi ý Chatbot", font_size=25)

    draw_diamond(draw, c_adm, y_dec_full, 165, 58, "Đã gom đủ đoàn?", font_size=23)
    draw_action_box(draw, c_adm, y_adm_deact, bw, bh, "Bấm Tắt chương trình Flash Sale chốt đoàn", font_size=25)
    draw_action_box(draw, c_sys, y_sys_restore, bw + 10, bh, "Gỡ cờ ưu tiên (is_priority_sale=False) & khôi phục giá gốc ban đầu", font_size=24)

    draw_end_node(draw, c_sys, y_end)

    draw_arrow(draw, c_hdv, y_start + 20, c_hdv, y_step1 - bh / 2)
    draw_arrow(draw, c_hdv + bw / 2, y_step1, c_sys - (bw + 10) / 2, y_step2)
    draw_polyline_arrow(draw, [(c_sys, y_step2 + bh / 2), (c_sys, 336), (c_hdv, 336), (c_hdv, y_dec_short - 58)])

    draw_polyline_arrow(
        draw,
        [(c_hdv - 165, y_dec_short), (left_x + 22, y_dec_short), (left_x + 22, y_hdv_ready), (c_hdv - bw / 2, y_hdv_ready)],
        label="[Đã đủ khách]",
        label_pos=(left_x + 110, 522),
        font_size=22,
    )
    draw_polyline_arrow(
        draw,
        [(c_hdv, y_hdv_ready + bh / 2), (c_hdv, y_end), (c_sys - 24, y_end)],
    )

    draw_arrow(draw, c_hdv, y_dec_short + 58, c_hdv, y_hdv_alert - bh / 2,
               label="[Thiếu khách]", label_pos=(c_hdv + 88, (y_dec_short + 58 + y_hdv_alert - bh / 2) / 2), font_size=22)
    draw_arrow(draw, c_hdv + bw / 2, y_hdv_alert, c_sys - (bw + 10) / 2, y_sys_alert)
    draw_arrow(draw, c_sys + (bw + 10) / 2, y_sys_alert, c_adm - bw / 2, y_adm_notify)

    draw_arrow(draw, c_adm, y_adm_notify + bh / 2, c_adm, y_adm_act - bh / 2)
    draw_arrow(draw, c_adm - bw / 2, y_adm_act, c_sys + (bw + 10) / 2, y_sys_sale)
    draw_arrow(draw, c_sys, y_sys_sale + bh / 2, c_sys, y_sys_push - bh / 2)

    draw_polyline_arrow(
        draw,
        [(c_sys + (bw + 10) / 2, y_sys_push), (c_adm, y_sys_push), (c_adm, y_dec_full - 58)],
    )

    draw_polyline_arrow(
        draw,
        [(c_adm - 165, y_dec_full), (c_sys, y_dec_full), (c_sys, y_sys_push + bh / 2)],
        label="[Chưa đủ - Tiếp tục đẩy Sale]",
        label_pos=((c_adm - 165 + c_sys) / 2 + 12, y_dec_full - 28),
        font_size=22,
    )

    draw_arrow(draw, c_adm, y_dec_full + 58, c_adm, y_adm_deact - bh / 2,
               label="[Đã đủ khách]", label_pos=(c_adm + 92, (y_dec_full + 58 + y_adm_deact - bh / 2) / 2), font_size=22)
    draw_arrow(draw, c_adm - bw / 2, y_adm_deact, c_sys + (bw + 10) / 2, y_sys_restore)
    draw_arrow(draw, c_sys, y_sys_restore + bh / 2, c_sys, y_end - 24)

    path = os.path.join(OUT_DIR, "Hinh_2_9_Activity_CanhBaoSale_FlashSale.png")
    return save_supersampled(img, path)


if __name__ == "__main__":
    p5 = generate_activity_booking_vnpay()
    p6 = generate_sequence_consultation()
    p7 = generate_sequence_livechat()
    p8 = generate_activity_admin_booking()
    p9 = generate_activity_flash_sale()
    print("Generated:", p5, p6, p7, p8, p9)
