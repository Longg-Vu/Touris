import os
from PIL import Image, ImageDraw, ImageFont

OUT_DIR = r"d:\DoAnTotNghiep\Tourism\bieu_do_bao_cao"
os.makedirs(OUT_DIR, exist_ok=True)

FONT_SEGOE = "C:/Windows/Fonts/segoeui.ttf"
FONT_SEGOE_BOLD = "C:/Windows/Fonts/segoeuib.ttf"
FONT_ARIAL = "C:/Windows/Fonts/arial.ttf"
FONT_ARIAL_BOLD = "C:/Windows/Fonts/arialbd.ttf"

# 2x supersampled high-res rendering for ultra-sharp text & icons
S = 2


def sc(v):
    return int(round(v * S))


def get_font(size, bold=False):
    sz = max(1, sc(size))
    if bold:
        path = FONT_SEGOE_BOLD if os.path.exists(FONT_SEGOE_BOLD) else FONT_ARIAL_BOLD
    else:
        path = FONT_SEGOE if os.path.exists(FONT_SEGOE) else FONT_ARIAL
    return ImageFont.truetype(path, sz)


def draw_chevron(draw, cx, cy, expanded=False, color="#d4d4d4"):
    if expanded:
        draw.line([(sc(cx - 7), sc(cy - 4)), (sc(cx), sc(cy + 4)), (sc(cx + 7), sc(cy - 4))], fill=color, width=sc(2.4))
    else:
        draw.line([(sc(cx - 4), sc(cy - 7)), (sc(cx + 4), sc(cy)), (sc(cx - 4), sc(cy + 7))], fill=color, width=sc(2.4))


def draw_folder_icon(draw, x, y, expanded=False):
    color = "#c89b54"
    tab_color = "#dcb06c"
    draw.polygon([(sc(x), sc(y + 3)), (sc(x + 10), sc(y + 3)), (sc(x + 13), sc(y + 7)), (sc(x), sc(y + 7))], fill=tab_color)
    draw.rounded_rectangle([sc(x), sc(y + 6), sc(x + 25), sc(y + 22)], radius=sc(2.5), fill=color)
    if expanded:
        draw.polygon([(sc(x + 1), sc(y + 10)), (sc(x + 25), sc(y + 10)), (sc(x + 23), sc(y + 22)), (sc(x - 1), sc(y + 22))], fill="#dfb26a")


def draw_file_icon(draw, x, y, icon_type):
    if icon_type == "env":
        draw.rounded_rectangle([sc(x + 1), sc(y + 1), sc(x + 23), sc(y + 23)], radius=sc(2.5), fill="#ebd54b")
        f = get_font(8, bold=True)
        draw.text((sc(x + 2), sc(y + 12)), ".ENV", font=f, fill="#181818")
    elif icon_type == "py":
        draw.rounded_rectangle([sc(x + 7), sc(y + 1), sc(x + 17), sc(y + 11)], radius=sc(3.5), fill="#3776ab")
        draw.rounded_rectangle([sc(x + 2), sc(y + 6), sc(x + 17), sc(y + 13)], radius=sc(3.5), fill="#3776ab")
        draw.rounded_rectangle([sc(x + 7), sc(y + 11), sc(x + 22), sc(y + 18)], radius=sc(3.5), fill="#ffd343")
        draw.rounded_rectangle([sc(x + 7), sc(y + 13), sc(x + 17), sc(y + 23)], radius=sc(3.5), fill="#ffd343")
    elif icon_type == "txt":
        draw.rounded_rectangle([sc(x + 3), sc(y + 1), sc(x + 21), sc(y + 23)], radius=sc(2.5), fill="#2b2b2b", outline="#aeb6c4", width=sc(2))
        for ly in (y + 7, y + 12, y + 17):
            draw.line([sc(x + 7), sc(ly), sc(x + 17), sc(ly)], fill="#aeb6c4", width=sc(2))
    elif icon_type == "jsx":
        cx, cy = x + 12, y + 12
        draw.ellipse([sc(cx - 10), sc(cy - 4.5), sc(cx + 10), sc(cy + 4.5)], outline="#61dafb", width=sc(2))
        draw.ellipse([sc(cx - 4.5), sc(cy - 10), sc(cx + 4.5), sc(cy + 10)], outline="#61dafb", width=sc(2))
        draw.ellipse([sc(cx - 2.5), sc(cy - 2.5), sc(cx + 2.5), sc(cy + 2.5)], fill="#61dafb")
    elif icon_type == "js":
        draw.rounded_rectangle([sc(x + 1), sc(y + 1), sc(x + 23), sc(y + 23)], radius=sc(2.5), fill="#f7df1e")
        f = get_font(13, bold=True)
        draw.text((sc(x + 5), sc(y + 4)), "JS", font=f, fill="#181818")
    elif icon_type == "css":
        draw.rounded_rectangle([sc(x + 1), sc(y + 1), sc(x + 23), sc(y + 23)], radius=sc(2.5), fill="#42a5f5")
        f = get_font(15, bold=True)
        draw.text((sc(x + 7), sc(y + 2)), "#", font=f, fill="#ffffff")
    elif icon_type == "html":
        draw.rounded_rectangle([sc(x + 1), sc(y + 1), sc(x + 23), sc(y + 23)], radius=sc(2.5), fill="#e44d26")
        f = get_font(12, bold=True)
        draw.text((sc(x + 4), sc(y + 4)), "<>", font=f, fill="#ffffff")
    elif icon_type == "json":
        f = get_font(18, bold=True)
        draw.text((sc(x + 3), sc(y)), "{ }", font=f, fill="#fbc02d")
    elif icon_type == "git":
        draw.ellipse([sc(x + 3), sc(y + 3), sc(x + 21), sc(y + 21)], fill="#f05032")
        draw.line([sc(x + 8), sc(y + 12), sc(x + 16), sc(y + 12)], fill="#ffffff", width=sc(2.5))
    elif icon_type == "md":
        draw.rounded_rectangle([sc(x + 1), sc(y + 3), sc(x + 23), sc(y + 21)], radius=sc(2.5), fill="#42a5f5")
        f = get_font(11, bold=True)
        draw.text((sc(x + 4), sc(y + 5)), "M↓", font=f, fill="#ffffff")


def render_vscode_tree(filename, items, width=520):
    row_h = 44
    pad_top = 16
    pad_bot = 18
    H = pad_top + len(items) * row_h + pad_bot
    W = width

    img = Image.new("RGB", (sc(W), sc(H)), "#181818")
    draw = ImageDraw.Draw(img)

    font = get_font(24, bold=False)
    font_root = get_font(25, bold=True)

    for idx, item in enumerate(items):
        y_top = pad_top + idx * row_h
        cy = y_top + row_h / 2
        lvl = item["level"]

        for g_lvl in range(1, lvl + 1):
            gx = 20 + (g_lvl - 1) * 28
            draw.line([sc(gx), sc(y_top), sc(gx), sc(y_top + row_h)], fill="#3d3d3d", width=sc(1.2))

        base_x = 20 + lvl * 28
        text_color = "#8c8c8c" if item.get("dim") else "#ececec"

        if item["kind"] == "root":
            draw_chevron(draw, base_x, cy, expanded=True, color="#e0e0e0")
            draw.text((sc(base_x + 18), sc(y_top + 6)), item["name"], font=font_root, fill="#f0f0f0")
        elif item["kind"] == "folder":
            draw_chevron(draw, base_x, cy, expanded=item.get("expanded", False), color="#d4d4d4")
            draw_folder_icon(draw, base_x + 17, cy - 12, expanded=item.get("expanded", False))
            draw.text((sc(base_x + 52), sc(y_top + 6)), item["name"], font=font, fill=text_color)
        else:
            draw_file_icon(draw, base_x + 16, cy - 12, item["icon"])
            draw.text((sc(base_x + 52), sc(y_top + 6)), item["name"], font=font, fill=text_color)

    path = os.path.join(OUT_DIR, filename)
    img.save(path, "PNG", dpi=(300, 300))
    return path


def generate_backend_vscode():
    items = [
        {"level": 0, "kind": "root", "name": "Tourism"},
        {"level": 1, "kind": "folder", "expanded": True, "name": "backend"},
        {"level": 2, "kind": "folder", "expanded": False, "name": "accounts"},
        {"level": 2, "kind": "folder", "expanded": False, "name": "bookings"},
        {"level": 2, "kind": "folder", "expanded": False, "name": "chat"},
        {"level": 2, "kind": "folder", "expanded": False, "name": "reviews"},
        {"level": 2, "kind": "folder", "expanded": False, "name": "tourism_backend"},
        {"level": 2, "kind": "folder", "expanded": False, "name": "tours"},
        {"level": 2, "kind": "folder", "expanded": False, "name": "venv", "dim": True},
        {"level": 2, "kind": "file", "icon": "env", "name": ".env", "dim": True},
        {"level": 2, "kind": "file", "icon": "env", "name": ".env.example"},
        {"level": 2, "kind": "file", "icon": "py", "name": "manage.py"},
        {"level": 2, "kind": "file", "icon": "txt", "name": "requirements.txt"},
        {"level": 2, "kind": "file", "icon": "py", "name": "seed_guides.py"},
    ]
    return render_vscode_tree("Hinh_3_1_CauTruc_Backend.png", items, width=520)


def generate_frontend_vscode():
    items = [
        {"level": 0, "kind": "root", "name": "Tourism"},
        {"level": 1, "kind": "folder", "expanded": True, "name": "frontend"},
        {"level": 2, "kind": "folder", "expanded": False, "name": "dist", "dim": True},
        {"level": 2, "kind": "folder", "expanded": False, "name": "node_modules", "dim": True},
        {"level": 2, "kind": "folder", "expanded": False, "name": "public"},
        {"level": 2, "kind": "folder", "expanded": True, "name": "src"},
        {"level": 3, "kind": "folder", "expanded": False, "name": "api"},
        {"level": 3, "kind": "folder", "expanded": False, "name": "assets"},
        {"level": 3, "kind": "folder", "expanded": False, "name": "components"},
        {"level": 3, "kind": "folder", "expanded": False, "name": "context"},
        {"level": 3, "kind": "folder", "expanded": False, "name": "pages"},
        {"level": 3, "kind": "folder", "expanded": False, "name": "utils"},
        {"level": 3, "kind": "file", "icon": "css", "name": "App.css"},
        {"level": 3, "kind": "file", "icon": "jsx", "name": "App.jsx"},
        {"level": 3, "kind": "file", "icon": "css", "name": "index.css"},
        {"level": 3, "kind": "file", "icon": "jsx", "name": "main.jsx"},
        {"level": 2, "kind": "file", "icon": "env", "name": ".env.example"},
        {"level": 2, "kind": "file", "icon": "git", "name": ".gitignore"},
        {"level": 2, "kind": "file", "icon": "html", "name": "index.html"},
        {"level": 2, "kind": "file", "icon": "json", "name": "package-lock.json"},
        {"level": 2, "kind": "file", "icon": "json", "name": "package.json"},
        {"level": 2, "kind": "file", "icon": "md", "name": "README.md"},
        {"level": 2, "kind": "file", "icon": "js", "name": "vite.config.js"},
    ]
    return render_vscode_tree("Hinh_3_2_CauTruc_Frontend.png", items, width=520)


if __name__ == "__main__":
    p1 = generate_backend_vscode()
    p2 = generate_frontend_vscode()
    print("Generated:", p1, p2)
