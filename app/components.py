"""HTML dựng ở phía server cho giao diện Gradio; mọi nội dung động đều đi qua e().

Bố cục tham khảo bảng điều khiển Voice-of-Customer: thanh bên cố định + trang, thẻ trắng bo góc,
khung trắng đen (nút và mục đang chọn màu đen), thẻ tóm tắt nền đen, thẻ KPI, biểu đồ thanh, bảng review có phân trang.
Biểu đồ vẽ bằng HTML/CSS thuần, tuân theo quy tắc dataviz: thanh mảnh (≤ 24 px), đầu thanh bo 4 px,
lưới hairline, mỗi thanh có nhãn chữ trực tiếp, màu chủ đề chỉ gắn với dữ liệu (chữ không mang màu chủ đề).
"""
import base64
import math
from html import escape
from pathlib import Path
from app.constants import LABELS, COLORS, SEQ_RAMP, ORDINAL, MIN_GROUP_N, REVIEW_NEAR_MARGIN, REVIEW_SHORT_WORDS
from app.review_flags import REASON_ORDER, REASON_TEXT, departments_of
from app.constants import CATEGORIES, SOURCES, UNKNOWN
from app.importer import FIELD_LABELS, SUPPORTED_TEXT

# Thứ tự thanh bên theo luồng làm việc: nạp file, xem so sánh 4 mô hình, chọn mô hình, đọc Tổng quan rồi Danh sách review.
PAGES = (("import", "Nhập dữ liệu", "import"),
         ("compare", "So sánh mô hình", "chart"),
         ("overview", "Tổng quan", "overview"),
         ("reviews", "Danh sách review", "reviews"))


# ------------------------------------------------------------------ định dạng
def e(value):
    return escape(str(value), quote=True)


def num(value, digits=0):
    """Định dạng số kiểu Việt Nam: 2.937 và 81,3."""
    text = f"{value:,.{digits}f}"
    return text.replace(",", "\0").replace(".", ",").replace("\0", ".")


def percent(value):
    return f"{num(value, 1)}%"


def score(value):
    return num(value, 3)


def _rgb(color):
    h = color.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _luminance(color):
    def lin(c):
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(c) for c in _rgb(color))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    hi, lo = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def text_on(background):
    """Chữ trắng hoặc đen, chọn bên có tương phản cao hơn với màu nền (luôn đạt ít nhất 4,58:1 trên mọi màu nền)."""
    return "#ffffff" if contrast(background, "#ffffff") >= contrast(background, "#000000") else "#000000"


def seq_color(value, lo=0.0, hi=100.0):
    """Màu trên gam xám một sắc độ; thang cố định nên so sánh được giữa các ô."""
    t = min(max((value - lo) / (hi - lo), 0.0), 1.0) * (len(SEQ_RAMP) - 1)
    i = min(int(t), len(SEQ_RAMP) - 2)
    f = t - i
    a, b = _rgb(SEQ_RAMP[i]), _rgb(SEQ_RAMP[i + 1])
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * f) for x, y in zip(a, b))


# ------------------------------------------------------------------ biểu tượng (nét 1,7 px, không cần tệp ngoài)
_ICONS = {
    "overview": '<rect x="3" y="3" width="7" height="9" rx="1.5"/><rect x="14" y="3" width="7" height="5" rx="1.5"/>'
                '<rect x="14" y="12" width="7" height="9" rx="1.5"/><rect x="3" y="16" width="7" height="5" rx="1.5"/>',
    "reviews": '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/><path d="M8 8h8M8 12h5"/>',
    "import": '<path d="M12 16V4M7 9l5-5 5 5"/><path d="M4 16v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3"/>',
    "collapse": '<path d="M15 6l-6 6 6 6"/>',
    "layers": '<path d="M12 3l9 5-9 5-9-5 9-5z"/><path d="M3 13l9 5 9-5"/>',
    "undo": '<path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5"/>',
    "trash": '<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13"/>',
    "file": '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/>',
    "spark": '<path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z"/>',
    "alert": '<circle cx="12" cy="12" r="9"/><path d="M12 7.5v5.5M12 16.5h.01"/>',
    "check": '<circle cx="12" cy="12" r="9"/><path d="M8 12.5l2.7 2.7L16 9.5"/>',
    "arrow": '<path d="M5 12h14M13 6l6 6-6 6"/>',
    "chart": '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
    "star": '<path d="M12 3.5l2.6 5.3 5.9.9-4.3 4.1 1 5.8L12 16.9 6.8 19.6l1-5.8L3.5 9.7l5.9-.9z"/>',
    "cpu": '<rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 2v3M15 2v3M9 19v3M15 19v3M2 9h3M2 15h3M19 9h3M19 15h3"/>',
    "sliders": '<path d="M4 7h10M18 7h2M4 17h2M10 17h10"/><circle cx="16" cy="7" r="2"/><circle cx="8" cy="17" r="2"/>',
    "flag": '<path d="M5 21V4"/><path d="M5 4h11l-2.5 4 2.5 4H5"/>',
}


def icon(name, size=20):
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" '
            f'focusable="false">{_ICONS[name]}</svg>')


LOGO = ('<svg width="36" height="36" viewBox="0 0 36 36" aria-hidden="true"><rect width="36" height="36" rx="10" '
        'fill="#0a0a0a"/><path d="M10 12h16v10.5h-8.5L13 26v-3.5h-3z" fill="none" stroke="#fff" stroke-width="2.2" '
        'stroke-linejoin="round"/><circle cx="14.5" cy="17.2" r="1.35" fill="#fff"/><circle cx="18" cy="17.2" r="1.35" '
        'fill="#fff"/><circle cx="21.5" cy="17.2" r="1.35" fill="#fff"/></svg>')


# ------------------------------------------------------------------ logo do nhóm cung cấp
ASSETS = Path(__file__).resolve().parent / "assets"
_LOGO_TYPES = ((".svg", "image/svg+xml"), (".png", "image/png"), (".webp", "image/webp"),
               (".jpg", "image/jpeg"), (".jpeg", "image/jpeg"))
_LOGO_MAX_BYTES = 512 * 1024


def brand_logo_uri(assets_dir=None):
    """Data URI của file logo.(svg|png|webp|jpg) do nhóm đặt trong app/assets; None nếu chưa có hoặc quá 512 KB.

    Nhúng thẳng vào HTML nên không cần cấu hình đường dẫn file tĩnh của Gradio; ảnh SVG nạp qua <img> không chạy được script."""
    folder = Path(assets_dir) if assets_dir else ASSETS
    for ext, mime in _LOGO_TYPES:
        path = folder / f"logo{ext}"
        if path.is_file() and path.stat().st_size <= _LOGO_MAX_BYTES:
            return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode("ascii")
    return None


# ------------------------------------------------------------------ khung trang
def sidebar(service, model_name, threshold, assets_dir=None):
    items = "".join(
        f'<button type="button" class="lk-nav-item" data-page="{k}" title="{e(label)}">'
        f'<span class="lk-nav-ico">{icon(ico)}</span><span class="lk-nav-label">{e(label)}</span></button>'
        for k, label, ico in PAGES)
    mode = "" if service.is_mock else f'<div class="lk-mode ok"><strong>Mô hình nghiên cứu</strong><span>{e(model_name)}</span></div>'
    uri = brand_logo_uri(assets_dir)
    if uri:   # có logo: hiện logo + dòng phụ; khi thanh bên thu gọn thì quay về biểu tượng chung
        brand = (f'<div class="lk-brand has-logo"><img class="lk-brand-img" src="{uri}" alt="Lock&amp;Lock">'
                 f'<small class="lk-brand-sub">Review Topic Explorer</small><span class="lk-brand-mark">{LOGO}</span></div>')
    else:
        brand = (f'<div class="lk-brand">{LOGO}'
                 '<div class="lk-brand-text"><b>Lock&amp;Lock</b><small>Review Topic Explorer</small></div></div>')
    return (f'<aside class="lk-side" aria-label="Điều hướng">{brand}'
            f'<nav class="lk-nav" aria-label="Các trang">{items}</nav>'
            f'<div class="lk-side-foot">{mode}'
            f'<p class="lk-side-note">Ngưỡng {num(threshold, 2)} · 5 chủ đề · đa nhãn</p>'
            f'<button type="button" class="lk-collapse" data-action="collapse" title="Thu gọn thanh bên">'
            f'{icon("collapse", 18)}<span>Thu gọn</span></button></div></aside>')




def page_head(title, subtitle=""):
    sub = f"<p>{e(subtitle)}</p>" if subtitle else ""
    return f'<div class="lk-head"><h1>{e(title)}</h1>{sub}</div>'


def empty_state(text, kind="info", title="", actions=""):
    glyph = icon("alert", 30) if kind == "error" else icon("chart", 30)
    heading = f"<h3>{e(title)}</h3>" if title else ""
    return f'<div class="lk-empty {e(kind)}">{glyph}{heading}<p>{e(text)}</p>{actions}</div>'


def nav_button(page, label, primary=False):
    cls = "lk-btn primary" if primary else "lk-btn ghost"
    return f'<button type="button" class="{cls}" data-page="{e(page)}">{e(label)}</button>'


def pill(key):
    return f'<span class="lk-pill" style="--topic:{COLORS[key]}"><i></i>{e(LABELS[key])}</span>'


def _tag_fallback():
    return (f'<span class="lk-tag warn" title="Không chủ đề nào đạt ngưỡng; hệ thống chọn chủ đề có điểm cao nhất (quy tắc 6.4)">'
            f'{icon("undo", 13)}Fallback</span>')


def _card(title, sub="", right="", body="", span=12, cls=""):
    sub_html = f"<p>{e(sub)}</p>" if sub else ""
    head = (f'<header class="lk-card-head"><div><h3>{e(title)}</h3>{sub_html}</div>'
            f'<div class="lk-card-right">{right}</div></header>')
    return f'<section class="lk-card span-{span} {cls}">{head}{body}</section>'


# ------------------------------------------------------------------ Tổng quan
def _hero_art():
    return ('<svg viewBox="0 0 230 130" width="230" height="130" aria-hidden="true" focusable="false">'
            '<rect x="6" y="12" width="132" height="40" rx="13" fill="#1a1a1a" stroke="#3a3a3a"/>'
            f'<circle cx="26" cy="32" r="7" fill="{COLORS["giao_hang"]}"/><rect x="42" y="25" width="74" height="6" rx="3" fill="#4a4a4a"/>'
            '<rect x="42" y="36" width="46" height="6" rx="3" fill="#2e2e2e"/>'
            '<rect x="70" y="64" width="150" height="40" rx="13" fill="#1a1a1a" stroke="#3a3a3a"/>'
            f'<circle cx="90" cy="84" r="7" fill="{COLORS["dong_goi"]}"/><rect x="106" y="77" width="80" height="6" rx="3" fill="#4a4a4a"/>'
            '<rect x="106" y="88" width="52" height="6" rx="3" fill="#2e2e2e"/>'
            f'<circle cx="186" cy="26" r="6" fill="{COLORS["chat_luong"]}"/><circle cx="204" cy="40" r="4.5" fill="{COLORS["gia_ca"]}"/>'
            f'<circle cx="40" cy="108" r="5.5" fill="{COLORS["cskh"]}"/><circle cx="58" cy="120" r="3.5" fill="#fff"/></svg>')


def _hero(summary, meta, source):
    n, topics = summary["n"], summary["topics"]
    ranked = sorted(LABELS, key=lambda k: (-topics[k], list(LABELS).index(k)))
    top, second = ranked[0], ranked[1]
    gap = topics[top] - topics[second]
    scope = f" {source}" if source else ""
    compare = (f"ngang {LABELS[second]}" if gap < 0.05
               else f"cao hơn {LABELS[second]} {num(gap, 1)} điểm phần trăm")
    lead = (f"{percent(topics[top])} trong {num(n)} review{scope} nhắc đến chủ đề này, {compare}. "
            f"{percent(summary['multi_label_rate'])} review nhắc từ 2 chủ đề trở lên.")
    chips = [f'<span class="lk-chip">{icon("file", 14)}{e(meta["file"])}</span>',
             f'<span class="lk-chip">{icon("cpu", 14)}{e(meta["model"])}</span>',
             f'<span class="lk-chip">{icon("sliders", 14)}Ngưỡng {num(meta["threshold"], 2)}</span>']
    if source:
        chips.insert(0, f'<span class="lk-chip strong">Nguồn: {e(source)}</span>')
    tag = "TÓM TẮT DỮ LIỆU"
    return (f'<section class="lk-hero"><div class="lk-hero-main"><span class="lk-hero-tag">{icon("spark", 14)}{e(tag)}</span>'
            f'<h2>{e(LABELS[top])} là chủ đề được nhắc nhiều nhất</h2><p>{e(lead)}</p>'
            f'<div class="lk-chips">{"".join(chips)}</div></div><div class="lk-hero-art">{_hero_art()}</div></section>')


def _kpi(ico, label, value, sub, meter=None):
    bar = (f'<div class="lk-meter" role="img" aria-label="{e(label)}: {e(value)}"><i style="width:{min(max(meter, 0), 100):.1f}%"></i></div>'
           if meter is not None else "")
    return (f'<article class="lk-kpi"><div class="lk-kpi-top"><span class="lk-kpi-ico">{icon(ico, 18)}</span>'
            f'<span class="lk-kpi-label">{e(label)}</span></div><strong>{e(value)}</strong>{bar}<small>{e(sub)}</small></article>')


def _kpis(summary, stats, source_total):
    n = summary["n"]
    rv = summary["review"]
    filtered = source_total is not None and n != source_total
    first_sub = (f"trên {num(source_total)} review hợp lệ của cả file" if filtered
                 else f"{num(stats.total)} dòng trong file")
    cards = [
        _kpi("reviews", "Review hợp lệ", num(n), first_sub),
        _kpi("layers", "Review đa chủ đề", percent(summary["multi_label_rate"]),
             "Nhắc từ 2 chủ đề trở lên", summary["multi_label_rate"]),
        _kpi("flag", "Cần xem lại", percent(rv["pct"]),
             f"Gồm {num(rv['reasons']['fallback'])} review dùng fallback (quy tắc 6.4)", rv["pct"]),
        _kpi("trash", "Dòng bị loại", num(stats.empty + stats.duplicate),
             f"{num(stats.empty)} dòng rỗng · {num(stats.duplicate)} dòng trùng (cả file)"),
    ]
    return f'<div class="lk-kpis">{"".join(cards)}</div>'


def _donut_path(cx, cy, r_out, r_in, a0, a1):
    """Một lát vòng tròn từ góc a0 đến a1 (radian, 0 = 12 giờ, chạy theo chiều kim đồng hồ)."""
    def pt(radius, angle):
        return cx + radius * math.sin(angle), cy - radius * math.cos(angle)
    x0, y0 = pt(r_out, a0); x1, y1 = pt(r_out, a1); x2, y2 = pt(r_in, a1); x3, y3 = pt(r_in, a0)
    large = 1 if a1 - a0 > math.pi else 0
    return (f"M{x0:.2f} {y0:.2f}A{r_out} {r_out} 0 {large} 1 {x1:.2f} {y1:.2f}"
            f"L{x2:.2f} {y2:.2f}A{r_in} {r_in} 0 {large} 0 {x3:.2f} {y3:.2f}Z")


def _topic_chart(summary):
    """Biểu đồ tròn (vòng) chia tổng lượt nhắc theo chủ đề. Mỗi review có thể nhắc nhiều chủ đề, nên tỉ lệ review nhắc
    từng chủ đề cộng lại vượt 100% và KHÔNG vẽ được thành biểu đồ tròn; lát tròn dùng tỷ trọng lượt nhắc (cộng đúng 100%),
    còn % review nhắc vẫn nằm ở bảng đi kèm."""
    topics, counts = summary["topics"], summary["counts"]
    order = sorted(LABELS, key=lambda k: (-counts[k], list(LABELS).index(k)))
    total = sum(counts[k] for k in LABELS)
    cx = cy = 100.0; r_out, r_in = 92.0, 62.0
    slices, rows, angle = [], [], 0.0
    shown = [k for k in order if counts[k] > 0]
    for k in order:
        share = counts[k] / total * 100 if total else 0.0
        tip = (f"{LABELS[k]}: {percent(share)} tổng lượt nhắc · {num(counts[k])} review "
               f"({percent(topics[k])} số review)")
        if counts[k] > 0:
            span = counts[k] / total * 2 * math.pi
            if len(shown) == 1:       # một chủ đề chiếm hết: một cung không vẽ được vòng kín nên dùng vòng tròn
                slices.append(f'<circle cx="{cx}" cy="{cy}" r="{(r_out + r_in) / 2}" fill="none" '
                              f'style="stroke:{COLORS[k]};stroke-width:{r_out - r_in}"><title>{e(tip)}</title></circle>')
            else:
                slices.append(f'<path d="{_donut_path(cx, cy, r_out, r_in, angle, angle + span)}" fill="{COLORS[k]}">'
                              f'<title>{e(tip)}</title></path>')
            angle += span
        rows.append(f'<tr><th scope="row"><span class="lk-keyname"><i style="background:{COLORS[k]}"></i>{e(LABELS[k])}</span></th>'
                    f'<td>{num(counts[k])}</td><td>{percent(topics[k])}</td><td><b>{percent(share)}</b></td></tr>')
    if not total:
        slices = [f'<circle cx="{cx}" cy="{cy}" r="{(r_out + r_in) / 2}" fill="none" style="stroke:#ececec;stroke-width:{r_out - r_in}"/>']
    label = "Tỷ trọng lượt nhắc theo chủ đề: " + "; ".join(f"{LABELS[k]} {percent(counts[k] / total * 100)}" for k in order) if total else "Chưa có lượt nhắc"
    donut = (f'<div class="lk-donut"><svg viewBox="0 0 200 200" role="img" aria-label="{e(label)}">{"".join(slices)}</svg>'
             f'<div class="lk-donut-center"><strong>{num(total)}</strong><span>lượt nhắc</span></div></div>')
    table = ('<table class="lk-mini-table lk-topic-table"><thead><tr><th>Chủ đề</th><th>Review</th><th>% review</th><th>Tỷ trọng</th></tr></thead>'
             f'<tbody>{"".join(rows)}</tbody></table>')
    body = (f'<div class="lk-donut-wrap">{donut}{table}</div>'
            '<p class="lk-note">Biểu đồ tròn chia 100% tổng lượt nhắc: một review nhắc nhiều chủ đề được tính cho từng chủ đề, '
            'nên cột Tỷ trọng cộng đúng 100%. Cột % review là tỉ lệ review nhắc đến chủ đề đó, cộng lại có thể vượt 100%. '
            'Đây là tỉ lệ nhắc đến, không phải tỉ lệ phàn nàn.</p>')
    link = f'<button type="button" class="lk-link" data-page="reviews">Xem danh sách review {icon("arrow", 14)}</button>'
    return _card("Chủ đề được nhắc nhiều nhất", "Mỗi lát là phần của chủ đề trong tổng số lượt nhắc", link, body, span=7)


def _structure_chart(summary):
    s = summary["structure"]
    names = ("1 chủ đề", "2 chủ đề", "Từ 3 chủ đề")
    blocks, legend, rows = [], [], []
    for part, color, name in zip(s["parts"], ORDINAL, names):
        tip = f"{name}: {num(part['n'])} review ({percent(part['pct'])})"
        if part["n"]:
            label = percent(part["pct"]) if part["pct"] >= 12 else ""
            blocks.append(f'<div class="lk-seg-block" tabindex="0" style="flex:{part["n"]};background:{color};color:{text_on(color)}" '
                          f'data-tip="{e(tip)}" aria-label="{e(tip)}">{label}</div>')
        legend.append(f'<span class="lk-legend-item"><i style="background:{color}"></i>{e(name)}</span>')
        rows.append(f'<tr><th scope="row"><span class="lk-keyname"><i style="background:{color}"></i>{e(name)}</span></th>'
                    f'<td>{num(part["n"])}</td><td>{percent(part["pct"])}</td></tr>')
    stat = (f'<div class="lk-stat"><strong>{num(s["mean"], 2)}</strong><span>chủ đề trung bình mỗi review</span></div>')
    body = (f'{stat}<div class="lk-segbar" role="img" aria-label="Phân bố số chủ đề mỗi review">{"".join(blocks)}</div>'
            f'<div class="lk-legend">{"".join(legend)}</div>'
            '<table class="lk-mini-table"><thead><tr><th>Số chủ đề</th><th>Review</th><th>Tỉ lệ</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table>')
    return _card("Mức độ đa chủ đề", "Mỗi review nhắc đến bao nhiêu chủ đề", "", body, span=5)


def _rating_chart(summary, span=6):
    rating = summary.get("rating")
    if not rating:
        return ""
    lo, hi = 1.0, 5.0

    def pos(v):
        return (v - lo) / (hi - lo) * 100
    overall = rating["overall"]
    rows = []
    for k in LABELS:
        t = rating["topics"][k]
        if t["mean"] is None:
            continue
        a, b = sorted((pos(t["mean"]), pos(overall)))
        tip = f"{LABELS[k]}: {num(t['mean'], 2)} sao trung bình ({num(t['n'])} review)"
        rows.append(
            f'<div class="lk-dot-row" tabindex="0" data-tip="{e(tip)}" aria-label="{e(tip)}">'
            f'<span class="lk-bar-name"><i style="background:{COLORS[k]}"></i>{e(LABELS[k])}</span>'
            f'<span class="lk-dot-track"><span class="lk-mean-line" style="left:{pos(overall):.2f}%"></span>'
            f'<span class="lk-dot-stem" style="left:{a:.2f}%;width:{b - a:.2f}%;background:{COLORS[k]}"></span>'
            f'<span class="lk-dot" style="left:{pos(t["mean"]):.2f}%;background:{COLORS[k]}"></span></span>'
            f'<b class="lk-dot-val">{num(t["mean"], 2)}</b></div>')
    ticks = "".join(f'<span style="left:{i * 25}%">{i + 1}</span>' for i in range(5))
    body = (f'<p class="lk-mean-note"><i></i>Trung bình chung {num(overall, 2)} sao ({num(rating["n"])} review có số sao)</p>'
            f'<div class="lk-dots">{"".join(rows)}<div class="lk-dot-axis"><span></span><div class="lk-axis-ticks">{ticks}</div><span></span></div></div>'
            '<p class="lk-note">Số sao lấy từ cột rating của file; chỉ để so sánh chủ đề với mức trung bình chung.</p>')
    return _card("Số sao theo chủ đề", "Vị trí so với số sao trung bình chung", "", body, span=span)


def _dept_card(summary):
    rows = []
    for d in summary["departments"]:
        dots = "".join(f'<i style="background:{COLORS[k]}"></i>' for k in d["keys"])
        flagged = (f'{num(d["flagged"])} <span class="lk-sub">({percent(d["flagged"] / d["n"] * 100)})</span>'
                   if d["n"] else "0")
        rows.append(f'<tr><th scope="row"><span class="lk-keyname"><span class="lk-dept-dots">{dots}</span>'
                    f'<span class="lk-dept-name">{e(d["name"])}<small>{e(" · ".join(d["topics"]))}</small></span></span></th>'
                    f'<td>{num(d["n"])}</td><td>{percent(d["pct"])}</td><td>{flagged}</td></tr>')
    body = ('<table class="lk-mini-table"><thead><tr><th>Bộ phận</th><th>Review</th><th>Tỉ lệ</th><th>Cần xem lại</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table>'
            '<p class="lk-note">Review nhắc nhiều chủ đề được tính cho mọi bộ phận liên quan nên tổng có thể vượt số review. '
            'Việc ghép chủ đề với bộ phận là giả định của nhóm (sửa trong app/constants.py), không phải kết quả mô hình.</p>')
    link = f'<button type="button" class="lk-link" data-page="reviews">Mở danh sách review {icon("arrow", 14)}</button>'
    return _card("Bộ phận cần xử lý", "Số review liên quan tới từng bộ phận", link, body, span=7)


def _flag_card(summary, meta):
    rv, n = summary["review"], summary["n"]
    thr = float(meta["threshold"])
    detail = {
        "fallback": f"Không chủ đề nào đạt ngưỡng {num(thr, 2)}; hệ thống lấy chủ đề cao nhất (quy tắc 6.4)",
        "near": f"Có chủ đề lệch ngưỡng dưới {num(REVIEW_NEAR_MARGIN, 2)}, tức từ {num(thr - REVIEW_NEAR_MARGIN, 2)} "
                f"đến dưới {num(thr + REVIEW_NEAR_MARGIN, 2)}, nên quyết định dễ đổi",
        "short": f"Chỉ có {REVIEW_SHORT_WORDS} từ trở xuống nên mô hình có rất ít thông tin",
    }
    rows = []
    for k in REASON_ORDER:
        count = rv["reasons"][k]
        rows.append(f'<tr><th scope="row"><span class="lk-dept-name">{e(REASON_TEXT[k])}<small>{e(detail[k])}</small></span></th>'
                    f'<td>{num(count)}</td><td>{percent(count / n * 100 if n else 0.0)}</td></tr>')
    stat = f'<div class="lk-stat"><strong>{num(rv["n"])}</strong><span>review cần xem lại ({percent(rv["pct"])})</span></div>'
    body = (stat + '<table class="lk-mini-table"><thead><tr><th>Lý do</th><th>Review</th><th>Tỉ lệ</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table>'
            '<p class="lk-note">Một review có thể có nhiều lý do nên tổng các dòng có thể vượt số review cần xem lại. '
            'Các mốc là tham số của giao diện (app/constants.py), không phải kết quả nghiên cứu, và không đổi nhãn đã chọn. '
            'Điểm mô hình chưa hiệu chỉnh nên không đọc là xác suất.</p>')
    return _card("Review cần xem lại", "Nên đọc trước khi dùng kết quả", "", body, span=5)


def heatmap(rows, title, group_label, subtitle="", span=12, cls=""):
    head = "".join(f'<th class="c"><span class="lk-th-in"><i style="background:{COLORS[k]}"></i>{e(v)}</span></th>'
                   for k, v in LABELS.items())
    body = []
    for row in rows:
        cells = []
        for k in LABELS:
            value = row["values"][k]
            bg = seq_color(value)
            tip = f"{row['name']} · {LABELS[k]}: {percent(value)} (n = {num(row['n'])})"
            cells.append(f'<td><span class="lk-cell" tabindex="0" style="background:{bg};color:{text_on(bg)}" '
                         f'data-tip="{e(tip)}" aria-label="{e(tip)}">{percent(value)}</span></td>')
        flag = '<span class="lk-tag">ít mẫu</span>' if row["small"] else ""
        body.append(f'<tr class="{"low-n" if row["small"] else ""}"><th scope="row" title="{e(row["name"])}">'
                    f'<span class="lk-rowname">{e(row["name"])}</span>{flag}</th>'
                    f'<td class="n">{num(row["n"])}</td>{"".join(cells)}</tr>')
    scale = (f'<span class="lk-scale"><span>0%</span><i style="background:linear-gradient(90deg,{",".join(SEQ_RAMP)})"></i>'
             '<span>100%</span></span>')
    table = (f'<div class="lk-table-scroll"><table class="lk-heat"><thead><tr><th>{e(group_label)}</th><th class="n">n</th>{head}</tr></thead>'
             f'<tbody>{"".join(body)}</tbody></table></div>'
             f'<p class="lk-note">Thang màu cố định 0–100% nên so sánh được giữa các ô. Nhóm có n &lt; {MIN_GROUP_N} bị làm mờ vì cỡ mẫu nhỏ.</p>'
             '<p class="lk-note lk-swipe">Vuốt ngang bảng để xem đủ các cột.</p>')
    return _card(title, subtitle, scale, table, span=span, cls=cls)


def overview(stats, summary, meta, source="", source_total=None):
    """Toàn bộ trang Tổng quan cho một lát cắt dữ liệu (cả file hoặc một nguồn)."""
    if not summary["n"]:
        return empty_state("Không có review nào trong nguồn đã chọn.", title="Chưa có dữ liệu để hiển thị")
    cards = [_topic_chart(summary), _structure_chart(summary), _dept_card(summary), _flag_card(summary, meta)]
    if summary["category"]:
        cards.append(heatmap(summary["category"], "Chủ đề theo nhóm sản phẩm", "Nhóm sản phẩm",
                             "Tỉ lệ review nhắc đến từng chủ đề trong mỗi nhóm"))
    show_source = not source and len(summary["source"]) > 1
    show_rating = bool(summary.get("rating"))
    both = show_source and show_rating
    if show_source:
        cards.append(heatmap(summary["source"], "Chủ đề theo nguồn", "Nguồn", "So sánh giữa các sàn", span=7 if both else 12,
                             cls="fit" if both else ""))
    if show_rating:
        cards.append(_rating_chart(summary, span=5 if both else 12))
    return (f'<div class="lk-stack">{_hero(summary, meta, source)}{_kpis(summary, stats, source_total)}'
            f'<div class="lk-grid">{"".join(cards)}</div>'
            f'<p class="lk-note">Quy tắc loại trùng: {e(stats.dedupe_note)}</p></div>')


def overview_empty():
    actions = '<div class="lk-actions">' + nav_button("import", "Nhập dữ liệu", True) + "</div>"
    return empty_state("Nhập file CSV review (cột bắt buộc: text) để xem tỉ lệ chủ đề, mức độ đa chủ đề "
                       "và so sánh giữa các sàn, các nhóm sản phẩm.",
                       title="Chưa có dữ liệu để hiển thị", actions=actions)


# ------------------------------------------------------------------ Danh sách review
def _rating_cell(row):
    """Ô Điểm đánh giá: số sao khách chấm (1 đến 5). Thiếu hoặc ngoài khoảng thì hiện dấu gạch."""
    try:
        value = float(row.get("rating", ""))
    except (TypeError, ValueError):
        value = None
    if value is None or not 1 <= value <= 5:
        body = '<span class="lk-muted">—</span>'
    else:
        body = f'<span class="lk-stars">{icon("star", 14)}{num(value, 0 if value.is_integer() else 1)}</span>'
    return f'<td class="lk-c-rate" data-label="Điểm đánh giá">{body}</td>'


def _flag_line(reasons):
    if not reasons:
        return ""
    whys = "".join(f'<span class="lk-flag-why">{e(REASON_TEXT[k])}</span>' for k in reasons)   # mỗi lý do một dòng, không cắt ngang câu
    return f'<div class="lk-flag">{icon("flag", 13)}<span><b>Cần xem lại</b>{whys}</span></div>'


def review_table(page_df):
    if page_df.empty:
        return empty_state("Không có review nào khớp bộ lọc hiện tại. Hãy đổi từ khóa hoặc bỏ bớt bộ lọc.",
                           title="Không tìm thấy review")
    rows = []
    for _, row in page_df.iterrows():
        picked = sorted((k for k in LABELS if row["pred_" + k]), key=lambda k: -float(row["prob_" + k]))
        pills = "".join(pill(k) for k in picked) + (_tag_fallback() if row["fallback"] else "")
        flag = _flag_line([k for k in REASON_ORDER if row.get("_flag_" + k)])
        depts = departments_of(picked)
        dept_html = " ".join(f'<span class="lk-nb">{e(d)}{"," if i < len(depts) - 1 else ""}</span>' for i, d in enumerate(depts))
        dept_line = f'<div class="lk-dept">Bộ phận: {dept_html}</div>' if depts else ""   # xuống dòng giữa các bộ phận, không giữa tên
        text = row["text"]
        shown = text if len(text) <= 1500 else text[:1500].rstrip() + "…"
        rid = next((str(row[c]).strip() for c in ("review_id", "id") if c in row and str(row[c]).strip()), "")
        rid_html = f'<small class="lk-id">#{e(rid)}</small>' if rid else ""
        top = max(LABELS, key=lambda k: float(row["prob_" + k]))
        best = float(row["prob_" + top])
        rows.append(
            f'<tr><td class="lk-c-review"><div class="lk-clamp" tabindex="0" title="Nhấn để mở rộng hoặc thu gọn">{e(shown)}</div>{rid_html}</td>'
            f'<td class="lk-c-topics" data-label="Chủ đề dự đoán"><div class="lk-pills">{pills}</div>{flag}{dept_line}</td>'
            f'<td data-label="Nhóm sản phẩm"><span class="lk-group">{e(row["category"])}</span></td>'
            f'<td data-label="Nguồn"><b>{e(row["source"])}</b></td>'
            f'{_rating_cell(row)}'
            f'<td class="lk-c-score" data-label="Điểm mô hình"><span class="lk-score">{score(best)}</span>'
            f'<span class="lk-mini-bar" title="{e(LABELS[top])}"><i style="width:{best * 100:.1f}%;background:{COLORS[top]}"></i></span></td></tr>')
    return ('<div class="lk-table-wrap"><table class="lk-table"><thead><tr><th>Review</th><th>Chủ đề dự đoán</th>'
            '<th>Nhóm sản phẩm</th><th>Nguồn</th><th>Điểm đánh giá</th><th>Điểm mô hình</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>')


def count_pill(start, end, total):
    if not total:
        return '<span class="lk-count">0 review</span>'
    return f'<span class="lk-count">{num(start + 1)}–{num(end)} / {num(total)} review</span>'


def page_label(page, pages):
    return f'<span class="lk-page-label">Trang <b>{num(page)}</b> / {num(pages)}</span>'


def reviews_empty():
    return empty_state("Nhập file CSV để xem, tìm kiếm và lọc từng review cùng chủ đề dự đoán.",
                       title="Chưa có review nào", actions='<div class="lk-actions">' + nav_button("import", "Nhập dữ liệu", True) + "</div>")


# ------------------------------------------------------------------ Nhập dữ liệu
# Luồng dùng: người dùng chỉ tải file lên; app tự nhận cột, chuẩn hóa, phân tích rồi chuyển sang Tổng quan.
# Hàng ô chọn sàn (Shopee, TikTok Shop, Lazada, Tiki) ở đầu trang. Chọn sàn là tùy chọn: dùng khi file không có cột nguồn.
# Ô là gr.Radio nên nhãn chỉ là chữ: dòng 1 là tên sàn, dòng 2 là "Lần nhập gần nhất". Logo (nếu nhóm đặt file) được CSS chèn bằng ::before.
_PLATFORM_LOGO_MAX_BYTES = 256 * 1024


def platform_head():
    return ('<div class="lk-plat-head"><strong>Sàn bán hàng</strong>'
            '<span>Không bắt buộc. Chọn sàn khi file không có cột nguồn; nếu không chọn, app tự nhận sàn từ file.</span></div>')


def platform_choices(history=None):
    """[(nhãn, giá trị)] cho 4 ô sàn; history = {tên sàn: {"n": số review, "when": "15:31 21/12"}} của các lần nhập trong phiên."""
    history = history or {}
    out = []
    for name in SOURCES.values():
        last = history.get(name)
        status = f'{last["when"]} · {num(last["n"])} review' if last else "Chưa có"
        out.append((f"{name}\nLần nhập gần nhất: {status}", name))
    return out


def platform_logo_css(assets_dir=None):
    """CSS chèn logo sàn vào ô chọn sàn khi nhóm đặt file app/assets/platforms/<shopee|tiktok|lazada|tiki>.(svg|png|webp|jpg).

    Logo sàn là nhãn hiệu của từng sàn nên app không tự vẽ hay tải về. Logo nhóm đưa vào đã có chữ tên sàn nên ô không in lại tên; chưa có file thì ô hiện tên sàn dạng chữ."""
    folder = (Path(assets_dir) if assets_dir else ASSETS) / "platforms"
    rules = []
    for i, key in enumerate(SOURCES, start=1):
        for ext, mime in _LOGO_TYPES:
            path = folder / f"{key}{ext}"
            if path.is_file() and path.stat().st_size <= _PLATFORM_LOGO_MAX_BYTES:
                uri = f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode("ascii")
                tile = f".lk-platforms label:nth-of-type({i})"
                rules.append(f'{tile}{{justify-content:space-between !important}}'
                             f'{tile}::before{{content:"";display:block;width:100%;height:72px;margin:0 0 8px;'
                             f'background:url("{uri}") center/contain no-repeat}}')
                rules.append(f'{tile} > span::first-line{{font-size:0;line-height:0}}')   # logo đã có chữ tên sàn: không in lại tên
                break
    return "\n".join(rules)


# Hiệu ứng khi file thiếu từng trường (để người dùng biết phần nào của app sẽ không dùng được)
MISSING_EFFECT = {
    "category": "Không có nhóm sản phẩm: bộ lọc Nhóm sản phẩm và bảng nhiệt theo nhóm sản phẩm không dùng được.",
    "source": "Không có nguồn (sàn) và tên file không cho biết sàn: bộ lọc nguồn và bảng nhiệt theo nguồn không dùng được. "
              "Lần sau hãy chọn sàn ở hàng ô phía trên trước khi tải file.",
    "rating": "Không có số sao: thẻ số sao, cột Điểm đánh giá và sắp xếp theo điểm đánh giá không dùng được.",
}
MATCH_ORDER = ("text", "review_id", "category", "source", "rating", "product")


def import_notes(imported):
    """Ghi chú và cảnh báo sau khi tự chuẩn hóa: (danh sách ghi chú, danh sách cảnh báo thiếu cột)."""
    notes = list(imported.stats.notes)
    df, mapping = imported.df, imported.mapping
    odd = sorted({c for c in df["category"].unique() if c != UNKNOWN and c not in CATEGORIES})
    if "category" in mapping and odd:
        shown = ", ".join(odd[:3]) + ("..." if len(odd) > 3 else "")
        notes.append(f"Nhóm sản phẩm có {num(len(odd))} giá trị không thuộc 10 nhóm chuẩn của dự án (ví dụ: {shown}). "
                     "Bảng nhiệt theo nhóm sẽ hiện nguyên các giá trị này.")
    missing = imported.report["missing"]
    warns = [MISSING_EFFECT[k] for k in ("category", "source", "rating")
             if k in missing and not (k == "source" and imported.report["source_filled"])]
    return notes, warns


def import_summary(stats, meta, imported=None):
    dropped = stats.empty + stats.duplicate
    parts = [f"{num(stats.kept)} review hợp lệ trên {num(stats.total)} dòng"]
    if dropped:
        parts.append(f"bỏ {num(stats.empty)} dòng rỗng và {num(stats.duplicate)} dòng trùng")
    matched = notes = warns = ""
    if imported is not None:
        chips = "".join(f'<span class="lk-chip">{e(FIELD_LABELS[f])}<i>←</i><code>{e(imported.mapping[f])}</code></span>'
                        for f in MATCH_ORDER if f in imported.mapping)
        matched = f'<div class="lk-matched"><small>App đã tự nhận cột</small><div>{chips}</div></div>'
        note_list, warn_list = import_notes(imported)
        notes = "".join(f'<p class="sub">{e(n)}</p>' for n in note_list)
        warns = "".join(f'<p class="sub warn">{icon("alert", 14)}<span>{e(w)}</span></p>' for w in warn_list)
    else:
        notes = "".join(f'<p class="sub">{e(n)}</p>' for n in getattr(stats, "notes", ()))
    return (f'<div class="lk-status ok"><span class="lk-status-ico">{icon("check", 22)}</span><div><strong>Đã phân tích {e(meta["file"])}</strong>'
            f'<p>{e("; ".join(parts))}.</p>{matched}{notes}{warns}'
            f'<p class="sub">{e(meta["model"])} · ngưỡng {num(meta["threshold"], 2)} · {e(meta["when"])}'
            f'. Loại trùng: {e(stats.dedupe_note)}</p>'
            f'<div class="lk-actions">{nav_button("overview", "Xem tổng quan", True)}{nav_button("reviews", "Xem danh sách review")}</div></div></div>')


def import_error(text):
    return (f'<div class="lk-status error"><span class="lk-status-ico">{icon("alert", 22)}</span><div><strong>Không thể xử lý file</strong>'
            f'<p>{e(text)}</p></div></div>')


DATA_FIELDS = (
    ("text", "Bắt buộc", "Câu khách viết. Đây là phần được phân loại chủ đề."),
    ("category", "Khuyến nghị", "Một trong 10 nhóm, như Bình giữ nhiệt, Nồi chảo, Air Fryer."),
    ("source", "Khuyến nghị", "Sàn bán hàng: Shopee, TikTok Shop, Lazada hoặc Tiki."),
    ("rating", "Tùy chọn", "Số sao khách chấm, từ 1 đến 5."),
    ("product", "Tùy chọn", "Dùng để tìm kiếm review."),
    ("review_id", "Tùy chọn", "Dùng để loại dòng trùng chính xác hơn."),
)


def import_help():
    """Một box gọn mô tả dữ liệu đầu vào gồm những gì; không liệt kê tên cột kỹ thuật."""
    rows = "".join(
        f'<li><div class="lk-field-top"><strong>{e(FIELD_LABELS[f])}</strong>'
        f'<span class="lk-tag{" strong" if kind == "Bắt buộc" else ""}">{e(kind)}</span></div><p>{e(use)}</p></li>'
        for f, kind, use in DATA_FIELDS)
    return ('<div class="lk-help"><h3>Dữ liệu gồm những gì</h3>'
            '<p class="lk-lead-small">Mỗi dòng là một review của khách hàng. Mỗi sàn xuất file một kiểu, '
            'app tự nhận tên cột khác nhau và tự chuẩn hóa nên không cần sửa file trước khi tải.</p>'
            f'<ul class="lk-fields">{rows}</ul>'
            f'<p class="lk-note">Nhận file {e(SUPPORTED_TEXT)}, kể cả file xuất từ Label Studio. '
            'Mỗi lần một file, tối đa 5.000 dòng và 25 MB.</p></div>')
