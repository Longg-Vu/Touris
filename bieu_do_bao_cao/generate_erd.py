import os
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


def draw_table_box(
    draw, x, y, w, table_name, subtitle, fields,
    row_h=44, header_h=74, title_size=26, sub_size=18, badge_size=17, field_size=22, type_size=18
):
    """Draw an ERD table box with large bold anti-aliased fonts."""
    total_h = header_h + len(fields) * row_h + 8
    draw.rectangle([sc(x), sc(y), sc(x + w), sc(y + total_h)], fill="#ffffff", outline="#1e3a8a", width=sc(3.2))
    draw.rectangle([sc(x), sc(y), sc(x + w), sc(y + header_h)], fill="#1e3a8a", outline="#1e3a8a", width=sc(3.2))

    font_title = get_font(title_size, bold=True)
    font_sub = get_font(sub_size, italic=True)
    font_badge = get_font(badge_size, bold=True)
    font_field = get_font(field_size, bold=True)
    font_type = get_font(type_size, bold=True)

    tb = draw.textbbox((0, 0), table_name, font=font_title)
    tw = tb[2] - tb[0]
    draw.text((sc(x) + (sc(w) - tw) / 2, sc(y + 7)), table_name, font=font_title, fill="#ffffff")

    # Auto-fit subtitle slightly if needed
    cur_sub_sz = sub_size
    while cur_sub_sz >= 13:
        font_sub = get_font(cur_sub_sz, italic=True)
        sb = draw.textbbox((0, 0), subtitle, font=font_sub)
        if sb[2] - sb[0] <= sc(w - 18):
            break
        cur_sub_sz -= 1
    sw = sb[2] - sb[0]
    draw.text((sc(x) + (sc(w) - sw) / 2, sc(y + header_h - cur_sub_sz - 11)), subtitle, font=font_sub, fill="#dbeafe")

    anchors = {}
    cur_y = y + header_h + 4
    badge_w = 42 if badge_size >= 17 else 38
    field_x = x + badge_w + 15

    for i, (badge, fname, ftype) in enumerate(fields):
        ry = cur_y + row_h / 2
        if i % 2 == 1:
            draw.rectangle([sc(x + 3), sc(cur_y), sc(x + w - 3), sc(cur_y + row_h)], fill="#f1f5f9")

        if badge == "PK":
            draw.rounded_rectangle(
                [sc(x + 8), sc(cur_y + 4), sc(x + 8 + badge_w), sc(cur_y + row_h - 4)],
                radius=sc(5), fill="#fef3c7", outline="#d97706", width=sc(2),
            )
            bb = draw.textbbox((0, 0), "PK", font=font_badge)
            bw_px, bh_px = bb[2] - bb[0], bb[3] - bb[1]
            draw.text(
                (sc(x + 8 + badge_w / 2) - bw_px / 2, sc(ry) - bh_px / 2 - sc(2)),
                "PK", font=font_badge, fill="#b45309",
            )
        elif badge == "FK":
            draw.rounded_rectangle(
                [sc(x + 8), sc(cur_y + 4), sc(x + 8 + badge_w), sc(cur_y + row_h - 4)],
                radius=sc(5), fill="#e0e7ff", outline="#4338ca", width=sc(2),
            )
            bb = draw.textbbox((0, 0), "FK", font=font_badge)
            bw_px, bh_px = bb[2] - bb[0], bb[3] - bb[1]
            draw.text(
                (sc(x + 8 + badge_w / 2) - bw_px / 2, sc(ry) - bh_px / 2 - sc(2)),
                "FK", font=font_badge, fill="#3730a3",
            )

        f_color = "#0f172a" if badge != "PK" else "#92400e"
        fb = draw.textbbox((0, 0), fname, font=font_field)
        fh_px = fb[3] - fb[1]
        draw.text((sc(field_x), sc(ry) - fh_px / 2 - sc(2)), fname, font=font_field, fill=f_color)

        tb_type = draw.textbbox((0, 0), ftype, font=font_type)
        type_w = tb_type[2] - tb_type[0]
        type_h = tb_type[3] - tb_type[1]
        draw.text((sc(x + w - 10) - type_w, sc(ry) - type_h / 2 - sc(2)), ftype, font=font_type, fill="#1e293b")

        anchors[fname] = (x, x + w, ry)
        cur_y += row_h

    return anchors, y + total_h


def draw_orth_relation(draw, p_start, p_end, channel_x, card_start="n", card_end="1", color="#1e40af", card_size=18):
    x1, y1 = p_start
    x2, y2 = p_end
    pts = [(sc(x1), sc(y1)), (sc(channel_x), sc(y1)), (sc(channel_x), sc(y2)), (sc(x2), sc(y2))]
    for i in range(len(pts) - 1):
        draw.line([pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1]], fill=color, width=sc(3))

    r = 5.5
    draw.ellipse([sc(x1 - r), sc(y1 - r), sc(x1 + r), sc(y1 + r)], fill=color, outline=color)
    draw.ellipse([sc(x2 - r), sc(y2 - r), sc(x2 + r), sc(y2 + r)], fill="#ffffff", outline=color, width=sc(3))

    font_card = get_font(card_size, bold=True)
    dx1 = 8 if channel_x > x1 else -20
    dx2 = 8 if channel_x > x2 else -20
    draw.text((sc(x1 + dx1), sc(y1 - card_size - 4)), card_start, font=font_card, fill=color)
    draw.text((sc(x2 + dx2), sc(y2 - card_size - 4)), card_end, font=font_card, fill=color)


def generate_compact_erd():
    """Hinh_2_10_ERD_RutGon.png - Chữ cực to đậm, siêu nét cho trang Word A4 (12 bảng)"""
    W, H = 1480, 1490
    img = Image.new("RGB", (sc(W), sc(H)), "#ffffff")
    draw = ImageDraw.Draw(img)

    draw.rectangle([sc(10), sc(10), sc(W - 10), sc(H - 10)], fill="#ffffff", outline="#0f172a", width=sc(3.5))
    draw.rectangle([sc(10), sc(10), sc(W - 10), sc(78)], fill="#e2e8f0", outline="#0f172a", width=sc(3.5))
    font_banner = get_font(26, bold=True)
    banner_text = "SƠ ĐỒ QUAN HỆ THỰC THỂ RÚT GỌN (ERD) - HỆ THỐNG TOURISM (12 BẢNG)"
    bb = draw.textbbox((0, 0), banner_text, font=font_banner)
    draw.text(((sc(W) - (bb[2] - bb[0])) / 2, sc(28)), banner_text, font=font_banner, fill="#0f172a")

    w_box = 415
    x_left = 22
    x_center = 524
    x_right = 1024

    box_kw = dict(row_h=44, header_h=74, title_size=26, sub_size=18, badge_size=17, field_size=22, type_size=18)

    cat_a, _ = draw_table_box(
        draw, x_left, 98, w_box, "categories", "Bảng Danh mục loại hình tour",
        [("PK", "id", "BIGINT")], **box_kw
    )
    dest_a, _ = draw_table_box(
        draw, x_left, 260, w_box, "destinations", "Bảng Điểm đến du lịch",
        [("PK", "id", "BIGINT")], **box_kw
    )
    alert_a, _ = draw_table_box(
        draw, x_left, 424, w_box, "tour_sale_alerts", "Cảnh báo Sale / Hủy / Hoàn tiền",
        [("PK", "id", "BIGINT"), ("FK", "tour_id", "-> tours"), ("FK", "sender_id", "-> users")], **box_kw
    )
    fav_a, _ = draw_table_box(
        draw, x_left, 682, w_box, "favorites", "Bảng Danh sách tour yêu thích",
        [("PK", "id", "BIGINT"), ("FK", "tour_id", "-> tours"), ("FK", "user_id", "-> users")], **box_kw
    )
    rev_a, _ = draw_table_box(
        draw, x_left, 940, w_box, "reviews", "Bảng Đánh giá & Nhận xét tour",
        [("PK", "id", "BIGINT"), ("FK", "tour_id", "-> tours"), ("FK", "user_id", "-> users")], **box_kw
    )

    tour_a, y_t_bot = draw_table_box(
        draw, x_center, 110, w_box, "tours", "Bảng Chương trình tour (Trung tâm)",
        [
            ("PK", "id", "BIGINT"),
            ("FK", "category_id", "-> categories"),
            ("FK", "destination_id", "-> destinations"),
            ("FK", "guide_id", "-> users"),
        ], **box_kw
    )
    user_a, _ = draw_table_box(
        draw, x_center, 466, w_box, "users", "Tài khoản (KH / HDV / QTV)",
        [("PK", "id", "BIGINT")], **box_kw
    )
    pay_a, _ = draw_table_box(
        draw, x_center, 668, w_box, "payment_transactions", "Giao dịch thanh toán (VNPay / Tiền mặt)",
        [
            ("PK", "id", "BIGINT"),
            ("FK", "booking_id", "-> bookings"),
        ], **box_kw
    )

    book_a, _ = draw_table_box(
        draw, x_right, 98, w_box, "bookings", "Bảng Đơn đặt tour trực tuyến",
        [
            ("PK", "id", "BIGINT"),
            ("FK", "tour_id", "-> tours"),
            ("FK", "user_id", "-> users"),
            ("FK", "assigned_guide_id", "-> users"),
        ], **box_kw
    )
    cons_a, _ = draw_table_box(
        draw, x_right, 412, w_box, "consultation_requests", "Bảng Yêu cầu tư vấn gọi lại",
        [
            ("PK", "id", "BIGINT"),
            ("FK", "tour_id", "-> tours"),
            ("FK", "user_id", "-> users"),
            ("FK", "assigned_to_id", "-> users"),
        ], **box_kw
    )
    sess_a, _ = draw_table_box(
        draw, x_right, 728, w_box, "chat_sessions", "Phiên trò chuyện trực tuyến",
        [
            ("PK", "id", "BIGINT"),
            ("FK", "current_tour_id", "-> tours"),
            ("FK", "user_id", "-> users"),
            ("FK", "assigned_to_id", "-> users"),
        ], **box_kw
    )
    msg_a, _ = draw_table_box(
        draw, x_right, 1046, w_box, "chat_messages", "Tin nhắn trò chuyện (Bot / HDV / KH)",
        [
            ("PK", "id", "BIGINT"),
            ("FK", "session_id", "-> chat_sessions"),
            ("FK", "sender_user_id", "-> users"),
        ], **box_kw
    )

    # Left Channel (x between 439 and 532)
    draw_orth_relation(draw, (tour_a["category_id"][0], tour_a["category_id"][2]), (cat_a["id"][1], cat_a["id"][2]), 488, "n", "1", "#1d4ed8")
    draw_orth_relation(draw, (tour_a["destination_id"][0], tour_a["destination_id"][2]), (dest_a["id"][1], dest_a["id"][2]), 476, "n", "1", "#1d4ed8")

    draw_orth_relation(draw, (alert_a["tour_id"][1], alert_a["tour_id"][2]), (tour_a["id"][0], tour_a["id"][2]), 465, "n", "1", "#0f766e")
    draw_orth_relation(draw, (fav_a["tour_id"][1], fav_a["tour_id"][2]), (tour_a["id"][0], tour_a["id"][2]), 455, "n", "1", "#0f766e")
    draw_orth_relation(draw, (rev_a["tour_id"][1], rev_a["tour_id"][2]), (tour_a["id"][0], tour_a["id"][2]), 446, "n", "1", "#0f766e")

    draw_orth_relation(draw, (alert_a["sender_id"][1], alert_a["sender_id"][2]), (user_a["id"][0], user_a["id"][2]), 500, "n", "1", "#b45309")
    draw_orth_relation(draw, (fav_a["user_id"][1], fav_a["user_id"][2]), (user_a["id"][0], user_a["id"][2]), 510, "n", "1", "#b45309")
    draw_orth_relation(draw, (rev_a["user_id"][1], rev_a["user_id"][2]), (user_a["id"][0], user_a["id"][2]), 520, "n", "1", "#b45309")

    # Center vertical relation
    gx = x_center + w_box // 2
    draw.line([sc(gx), sc(y_t_bot), sc(gx), sc(466)], fill="#7c3aed", width=sc(3.5))
    draw.text((sc(gx + 10), sc(404)), "n (guide_id) -> 1", font=get_font(20, bold=True), fill="#7c3aed")

    # Right Channel (x between 939 and 1024)
    draw_orth_relation(draw, (pay_a["booking_id"][1], pay_a["booking_id"][2]), (book_a["id"][0], book_a["id"][2]), 947, "n", "1", "#1d4ed8")
    draw_orth_relation(draw, (book_a["tour_id"][0], book_a["tour_id"][2]), (tour_a["id"][1], tour_a["id"][2]), 954, "n", "1", "#0f766e")
    draw_orth_relation(draw, (cons_a["tour_id"][0], cons_a["tour_id"][2]), (tour_a["id"][1], tour_a["id"][2]), 962, "n", "1", "#0f766e")
    draw_orth_relation(draw, (sess_a["current_tour_id"][0], sess_a["current_tour_id"][2]), (tour_a["id"][1], tour_a["id"][2]), 970, "n", "1", "#0f766e")

    draw_orth_relation(draw, (book_a["user_id"][0], book_a["user_id"][2]), (user_a["id"][1], user_a["id"][2]), 978, "n", "1", "#b45309")
    draw_orth_relation(draw, (book_a["assigned_guide_id"][0], book_a["assigned_guide_id"][2]), (user_a["id"][1], user_a["id"][2]), 985, "n", "1", "#b45309")
    draw_orth_relation(draw, (cons_a["user_id"][0], cons_a["user_id"][2]), (user_a["id"][1], user_a["id"][2]), 992, "n", "1", "#b45309")
    draw_orth_relation(draw, (cons_a["assigned_to_id"][0], cons_a["assigned_to_id"][2]), (user_a["id"][1], user_a["id"][2]), 999, "n", "1", "#b45309")
    draw_orth_relation(draw, (sess_a["user_id"][0], sess_a["user_id"][2]), (user_a["id"][1], user_a["id"][2]), 1006, "n", "1", "#b45309")
    draw_orth_relation(draw, (sess_a["assigned_to_id"][0], sess_a["assigned_to_id"][2]), (user_a["id"][1], user_a["id"][2]), 1012, "n", "1", "#b45309")
    draw_orth_relation(draw, (msg_a["sender_user_id"][0], msg_a["sender_user_id"][2]), (user_a["id"][1], user_a["id"][2]), 1018, "n", "1", "#b45309")

    draw_orth_relation(draw, (msg_a["session_id"][1], msg_a["session_id"][2]), (sess_a["id"][1], sess_a["id"][2]), 1460, "n", "1", "#1d4ed8")

    # Legend at bottom center
    leg_x, leg_y = x_center - 30, 910
    leg_w, leg_h = 468, 305
    draw.rounded_rectangle([sc(leg_x), sc(leg_y), sc(leg_x + leg_w), sc(leg_y + leg_h)], radius=sc(14), fill="#f8fafc", outline="#475569", width=sc(3))
    draw.text((sc(leg_x + 18), sc(leg_y + 18)), "CHÚ GIẢI KÝ HIỆU SƠ ĐỒ ERD (12 BẢNG):", font=get_font(20, bold=True), fill="#0f172a")
    draw.text((sc(leg_x + 18), sc(leg_y + 62)), "• PK (Primary Key): Khóa chính định danh", font=get_font(20, bold=True), fill="#92400e")
    draw.text((sc(leg_x + 18), sc(leg_y + 106)), "• FK (Foreign Key): Khóa ngoại liên kết", font=get_font(20, bold=True), fill="#3730a3")
    draw.text((sc(leg_x + 18), sc(leg_y + 150)), "• 1 — n : Quan hệ Một - Nhiều giữa bảng", font=get_font(20, bold=True), fill="#0f172a")
    draw.text((sc(leg_x + 18), sc(leg_y + 194)), "• Ràng buộc duy nhất (Unique):", font=get_font(20, bold=True), fill="#0f172a")
    draw.text((sc(leg_x + 30), sc(leg_y + 228)), "cặp (user_id, tour_id); mã booking_code", font=get_font(19, bold=True), fill="#0f172a")
    draw.text((sc(leg_x + 30), sc(leg_y + 260)), "và mã giao dịch txn_ref", font=get_font(19, bold=True), fill="#0f172a")

    path = os.path.join(OUT_DIR, "Hinh_2_10_ERD_RutGon.png")
    return save_supersampled(img, path)


def generate_full_erd():
    """Hinh_2_11_ERD_DayDu.png - Hiển thị đầy đủ 12 bảng với chữ to đậm rõ nét, vừa khít trang A4"""
    W, H = 1520, 2180
    img = Image.new("RGB", (sc(W), sc(H)), "#ffffff")
    draw = ImageDraw.Draw(img)

    draw.rectangle([sc(10), sc(10), sc(W - 10), sc(H - 10)], fill="#ffffff", outline="#0f172a", width=sc(3.5))
    draw.rectangle([sc(10), sc(10), sc(W - 10), sc(76)], fill="#e2e8f0", outline="#0f172a", width=sc(3.5))
    font_banner = get_font(25, bold=True)
    banner_text = "SƠ ĐỒ QUAN HỆ THỰC THỂ ĐẦY ĐỦ (FULL ERD - 12 BẢNG) - CSDL POSTGRESQL TOURISM"
    bb = draw.textbbox((0, 0), banner_text, font=font_banner)
    draw.text(((sc(W) - (bb[2] - bb[0])) / 2, sc(27)), banner_text, font=font_banner, fill="#0f172a")

    w_box = 442
    x_left = 20
    x_center = 532
    x_right = 1044

    box_kw = dict(row_h=31, header_h=62, title_size=25, sub_size=16, badge_size=16, field_size=21, type_size=18)

    cat_a, y_end = draw_table_box(
        draw, x_left, 92, w_box, "categories", "Bảng Danh mục tour",
        [
            ("PK", "id", "BIGINT"),
            ("", "name", "VARCHAR(100)"),
            ("", "slug", "VARCHAR(100) UQ"),
        ], **box_kw
    )
    dest_a, y_end = draw_table_box(
        draw, x_left, y_end + 25, w_box, "destinations", "Bảng Điểm đến du lịch",
        [
            ("PK", "id", "BIGINT"),
            ("", "name", "VARCHAR(200)"),
            ("", "slug", "VARCHAR(200) UQ"),
            ("", "image_url", "VARCHAR(500)"),
            ("", "tour_count", "INT"),
            ("", "is_active", "BOOL"),
            ("", "order", "SMALLINT"),
        ], **box_kw
    )
    alert_a, y_end = draw_table_box(
        draw, x_left, y_end + 25, w_box, "tour_sale_alerts", "Cảnh báo Sale / Hủy / Hoàn tiền",
        [
            ("PK", "id", "BIGINT"),
            ("FK", "tour_id", "-> tours.id"),
            ("FK", "sender_id", "-> users.id"),
            ("", "alert_type", "VARCHAR(30)"),
            ("", "title", "VARCHAR(255)"),
            ("", "message", "TEXT"),
            ("", "booking_id", "INT NULL"),
            ("", "booking_code", "VARCHAR(50)"),
            ("", "target_participants", "INT"),
            ("", "current_booked", "INT"),
            ("", "shortage_count", "INT"),
            ("", "is_read", "BOOL"),
            ("", "created_at", "TIMESTAMPTZ"),
        ], **box_kw
    )
    fav_a, y_end = draw_table_box(
        draw, x_left, y_end + 25, w_box, "favorites", "Tour yêu thích (UQ: user_id, tour_id)",
        [
            ("PK", "id", "BIGINT"),
            ("FK", "user_id", "-> users.id"),
            ("FK", "tour_id", "-> tours.id"),
            ("", "created_at", "TIMESTAMPTZ"),
        ], **box_kw
    )
    rev_a, y_end = draw_table_box(
        draw, x_left, y_end + 25, w_box, "reviews", "Đánh giá & Nhận xét (UQ: tour, user)",
        [
            ("PK", "id", "BIGINT"),
            ("FK", "tour_id", "-> tours.id"),
            ("FK", "user_id", "-> users.id"),
            ("", "rating", "SMALLINT (1..5)"),
            ("", "comment", "TEXT"),
            ("", "created_at", "TIMESTAMPTZ"),
            ("", "updated_at", "TIMESTAMPTZ"),
        ], **box_kw
    )

    tour_a, y_c_end = draw_table_box(
        draw, x_center, 92, w_box, "tours", "Bảng Chương trình tour du lịch",
        [
            ("PK", "id", "BIGINT"),
            ("FK", "category_id", "-> categories.id"),
            ("FK", "destination_id", "-> destinations.id"),
            ("FK", "guide_id", "-> users.id"),
            ("", "name", "VARCHAR(500)"),
            ("", "price_adult", "NUMERIC(12,0)"),
            ("", "thumbnail", "VARCHAR(500)"),
            ("", "rating", "NUMERIC(3,1)"),
            ("", "review_count", "INT"),
            ("", "booked_count", "VARCHAR(20)"),
            ("", "target_participants", "INT"),
            ("", "tags", "JSONB"),
            ("", "highlights", "JSONB"),
            ("", "itinerary", "JSONB"),
            ("", "gallery", "JSONB"),
            ("", "promo", "VARCHAR(200)"),
            ("", "is_hot", "BOOL"),
            ("", "is_featured", "BOOL"),
            ("", "is_active", "BOOL"),
            ("", "is_priority_sale", "BOOL"),
            ("", "sale_percent", "SMALLINT"),
            ("", "last_sale_alert_at", "TIMESTAMPTZ"),
            ("", "created_at", "TIMESTAMPTZ"),
            ("", "updated_at", "TIMESTAMPTZ"),
        ], **box_kw
    )

    user_a, y_u_end = draw_table_box(
        draw, x_center, y_c_end + 66, w_box, "users", "Người dùng (Kế thừa AbstractUser)",
        [
            ("PK", "id", "BIGINT"),
            ("", "username", "VARCHAR(150) UQ"),
            ("", "password", "VARCHAR(128)"),
            ("", "email", "VARCHAR(254)"),
            ("", "first_name", "VARCHAR(150)"),
            ("", "last_name", "VARCHAR(150)"),
            ("", "phone", "VARCHAR(20)"),
            ("", "avatar", "TEXT NULL"),
            ("", "is_superuser", "BOOL (QTV)"),
            ("", "is_staff", "BOOL (HDV)"),
            ("", "is_active", "BOOL"),
            ("", "last_login", "TIMESTAMPTZ"),
            ("", "date_joined", "TIMESTAMPTZ"),
        ], **box_kw
    )

    pay_a, y_p_end = draw_table_box(
        draw, x_center, y_u_end + 28, w_box, "payment_transactions", "Lịch sử giao dịch (VNPay / Tiền mặt)",
        [
            ("PK", "id", "BIGINT"),
            ("FK", "booking_id", "-> bookings.id"),
            ("", "provider", "VARCHAR(20)"),
            ("", "txn_ref", "VARCHAR(64) UQ"),
            ("", "provider_txn_no", "VARCHAR(64)"),
            ("", "bank_code", "VARCHAR(32)"),
            ("", "card_type", "VARCHAR(32)"),
            ("", "amount", "NUMERIC(14,0)"),
            ("", "status", "VARCHAR(20)"),
            ("", "response_code", "VARCHAR(16)"),
            ("", "order_info", "VARCHAR(255)"),
            ("", "payment_url", "TEXT"),
            ("", "raw_response", "JSONB"),
            ("", "paid_at", "TIMESTAMPTZ"),
            ("", "created_at", "TIMESTAMPTZ"),
            ("", "updated_at", "TIMESTAMPTZ"),
        ], **box_kw
    )

    book_a, y_r_end = draw_table_box(
        draw, x_right, 92, w_box, "bookings", "Bảng Đơn đặt tour trực tuyến",
        [
            ("PK", "id", "BIGINT"),
            ("FK", "user_id", "-> users.id"),
            ("FK", "tour_id", "-> tours.id"),
            ("FK", "assigned_guide_id", "-> users.id"),
            ("", "booking_code", "VARCHAR(50) UQ"),
            ("", "travel_date", "DATE"),
            ("", "num_adults", "SMALLINT"),
            ("", "num_children", "SMALLINT"),
            ("", "price_adult", "NUMERIC(12,0)"),
            ("", "price_child", "NUMERIC(12,0)"),
            ("", "total_price", "NUMERIC(14,0)"),
            ("", "contact_name", "VARCHAR(200)"),
            ("", "contact_phone", "VARCHAR(20)"),
            ("", "contact_email", "VARCHAR(254)"),
            ("", "special_request", "TEXT"),
            ("", "status", "VARCHAR(20)"),
            ("", "payment_status", "VARCHAR(20)"),
            ("", "payment_method", "VARCHAR(20)"),
            ("", "paid_at", "TIMESTAMPTZ"),
            ("", "expires_at", "TIMESTAMPTZ"),
            ("", "created_at", "TIMESTAMPTZ"),
            ("", "updated_at", "TIMESTAMPTZ"),
        ], **box_kw
    )
    cons_a, y_r_end = draw_table_box(
        draw, x_right, y_r_end + 24, w_box, "consultation_requests", "Bảng Yêu cầu tư vấn gọi lại",
        [
            ("PK", "id", "BIGINT"),
            ("FK", "tour_id", "-> tours.id"),
            ("FK", "user_id", "-> users.id"),
            ("FK", "assigned_to_id", "-> users.id"),
            ("", "customer_name", "VARCHAR(150)"),
            ("", "phone", "VARCHAR(20)"),
            ("", "email", "VARCHAR(254)"),
            ("", "note", "TEXT"),
            ("", "status", "VARCHAR(20)"),
            ("", "admin_note", "TEXT"),
            ("", "created_at", "TIMESTAMPTZ"),
            ("", "updated_at", "TIMESTAMPTZ"),
        ], **box_kw
    )
    sess_a, y_r_end = draw_table_box(
        draw, x_right, y_r_end + 24, w_box, "chat_sessions", "Bảng Phiên trò chuyện trực tuyến",
        [
            ("PK", "id", "BIGINT"),
            ("", "session_id", "VARCHAR(64) UQ"),
            ("FK", "user_id", "-> users.id"),
            ("FK", "current_tour_id", "-> tours.id"),
            ("FK", "assigned_to_id", "-> users.id"),
            ("", "customer_name", "VARCHAR(150)"),
            ("", "customer_phone", "VARCHAR(20)"),
            ("", "customer_email", "VARCHAR(254)"),
            ("", "status", "VARCHAR(20)"),
            ("", "unread_staff_count", "INT"),
            ("", "unread_customer_count", "INT"),
            ("", "created_at", "TIMESTAMPTZ"),
            ("", "updated_at", "TIMESTAMPTZ"),
        ], **box_kw
    )
    msg_a, y_r_end = draw_table_box(
        draw, x_right, y_r_end + 24, w_box, "chat_messages", "Bảng Tin nhắn trò chuyện",
        [
            ("PK", "id", "BIGINT"),
            ("FK", "session_id", "-> chat_sessions.id"),
            ("FK", "sender_user_id", "-> users.id"),
            ("", "sender_type", "VARCHAR(10)"),
            ("", "message", "TEXT"),
            ("", "message_type", "VARCHAR(30)"),
            ("", "metadata", "JSONB"),
            ("", "created_at", "TIMESTAMPTZ"),
        ], **box_kw
    )

    # Left Channel (x between 462 and 532)
    draw_orth_relation(draw, (tour_a["category_id"][0], tour_a["category_id"][2]), (cat_a["id"][1], cat_a["id"][2]), 496, "n", "1", "#1d4ed8", card_size=16)
    draw_orth_relation(draw, (tour_a["destination_id"][0], tour_a["destination_id"][2]), (dest_a["id"][1], dest_a["id"][2]), 488, "n", "1", "#1d4ed8", card_size=16)

    draw_orth_relation(draw, (alert_a["tour_id"][1], alert_a["tour_id"][2]), (tour_a["id"][0], tour_a["id"][2]), 480, "n", "1", "#0f766e", card_size=16)
    draw_orth_relation(draw, (fav_a["tour_id"][1], fav_a["tour_id"][2]), (tour_a["id"][0], tour_a["id"][2]), 474, "n", "1", "#0f766e", card_size=16)
    draw_orth_relation(draw, (rev_a["tour_id"][1], rev_a["tour_id"][2]), (tour_a["id"][0], tour_a["id"][2]), 468, "n", "1", "#0f766e", card_size=16)

    draw_orth_relation(draw, (alert_a["sender_id"][1], alert_a["sender_id"][2]), (user_a["id"][0], user_a["id"][2]), 506, "n", "1", "#b45309", card_size=16)
    draw_orth_relation(draw, (fav_a["user_id"][1], fav_a["user_id"][2]), (user_a["id"][0], user_a["id"][2]), 514, "n", "1", "#b45309", card_size=16)
    draw_orth_relation(draw, (rev_a["user_id"][1], rev_a["user_id"][2]), (user_a["id"][0], user_a["id"][2]), 522, "n", "1", "#b45309", card_size=16)

    # Center vertical relation
    gx = x_center + w_box // 2
    draw.line([sc(gx), sc(y_c_end), sc(gx), sc(y_c_end + 66)], fill="#7c3aed", width=sc(3.5))
    draw.text((sc(gx + 10), sc(y_c_end + 22)), "n (guide_id) -> 1", font=get_font(19, bold=True), fill="#7c3aed")

    # Right Channel (x between 974 and 1044)
    draw_orth_relation(draw, (pay_a["booking_id"][1], pay_a["booking_id"][2]), (book_a["id"][0], book_a["id"][2]), 980, "n", "1", "#1d4ed8", card_size=16)
    draw_orth_relation(draw, (book_a["tour_id"][0], book_a["tour_id"][2]), (tour_a["id"][1], tour_a["id"][2]), 986, "n", "1", "#0f766e", card_size=16)
    draw_orth_relation(draw, (cons_a["tour_id"][0], cons_a["tour_id"][2]), (tour_a["id"][1], tour_a["id"][2]), 993, "n", "1", "#0f766e", card_size=16)
    draw_orth_relation(draw, (sess_a["current_tour_id"][0], sess_a["current_tour_id"][2]), (tour_a["id"][1], tour_a["id"][2]), 1000, "n", "1", "#0f766e", card_size=16)

    draw_orth_relation(draw, (book_a["user_id"][0], book_a["user_id"][2]), (user_a["id"][1], user_a["id"][2]), 1007, "n", "1", "#b45309", card_size=16)
    draw_orth_relation(draw, (book_a["assigned_guide_id"][0], book_a["assigned_guide_id"][2]), (user_a["id"][1], user_a["id"][2]), 1013, "n", "1", "#b45309", card_size=16)
    draw_orth_relation(draw, (cons_a["user_id"][0], cons_a["user_id"][2]), (user_a["id"][1], user_a["id"][2]), 1019, "n", "1", "#b45309", card_size=16)
    draw_orth_relation(draw, (cons_a["assigned_to_id"][0], cons_a["assigned_to_id"][2]), (user_a["id"][1], user_a["id"][2]), 1025, "n", "1", "#b45309", card_size=16)
    draw_orth_relation(draw, (sess_a["user_id"][0], sess_a["user_id"][2]), (user_a["id"][1], user_a["id"][2]), 1030, "n", "1", "#b45309", card_size=16)
    draw_orth_relation(draw, (sess_a["assigned_to_id"][0], sess_a["assigned_to_id"][2]), (user_a["id"][1], user_a["id"][2]), 1035, "n", "1", "#b45309", card_size=16)
    draw_orth_relation(draw, (msg_a["sender_user_id"][0], msg_a["sender_user_id"][2]), (user_a["id"][1], user_a["id"][2]), 1040, "n", "1", "#b45309", card_size=16)

    draw_orth_relation(draw, (msg_a["session_id"][1], msg_a["session_id"][2]), (sess_a["id"][1], sess_a["id"][2]), 1500, "n", "1", "#1d4ed8", card_size=16)

    # Legend at bottom left
    leg_x, leg_y = x_left, y_end + 40
    draw.rounded_rectangle([sc(leg_x), sc(leg_y), sc(leg_x + w_box), sc(leg_y + 330)], radius=sc(14), fill="#f8fafc", outline="#475569", width=sc(3))
    draw.text((sc(leg_x + 18), sc(leg_y + 18)), "CHÚ GIẢI SƠ ĐỒ ERD (12 BẢNG):", font=get_font(20, bold=True), fill="#0f172a")
    draw.text((sc(leg_x + 18), sc(leg_y + 62)), "• PK: Khóa chính định danh bảng", font=get_font(20, bold=True), fill="#92400e")
    draw.text((sc(leg_x + 18), sc(leg_y + 106)), "• FK: Khóa ngoại liên kết bảng", font=get_font(20, bold=True), fill="#3730a3")
    draw.text((sc(leg_x + 18), sc(leg_y + 150)), "• UQ: Ràng buộc giá trị duy nhất", font=get_font(20, bold=True), fill="#0f172a")
    draw.text((sc(leg_x + 18), sc(leg_y + 194)), "• 1 — n : Quan hệ Một - Nhiều", font=get_font(20, bold=True), fill="#0f172a")
    draw.text((sc(leg_x + 18), sc(leg_y + 238)), "• Unique kép: (user_id, tour_id)", font=get_font(19, bold=True), fill="#0f172a")
    draw.text((sc(leg_x + 30), sc(leg_y + 272)), "trên favorites và reviews", font=get_font(19, bold=True), fill="#0f172a")

    path = os.path.join(OUT_DIR, "Hinh_2_11_ERD_DayDu.png")
    return save_supersampled(img, path)


if __name__ == "__main__":
    p10 = generate_compact_erd()
    p11 = generate_full_erd()
    print("Generated:", p10, p11)
