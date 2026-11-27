"""
logo_service.py — Generate a logo using Pillow with 15 distinct style templates.

Pipeline:
1. User selects a style and optional color palette via the UI.
2. If a logo of the SAME style already exists for this business, return it.
3. If no palette provided, sector defaults are used.
4. Claude picks a single visual keyword for icon-based styles.
5. For icon-based styles, fetch one Unsplash image (isolated query) and silhouette it.
6. Compose a 500×500 PNG using the selected style renderer (with random variation).
7. Upload to S3 or save locally.
8. Persist the Logo document.
9. Return the Logo object.
"""
import io
import random
import time
from flask import current_app
from app.models.branding import Logo
from app.models.business import Business
from app.services.ai_client import call_claude
from app.services.image_client import search_photos
from app.services.s3_client import upload_file


# ── Style registry ──────────────────────────────────────────────────────────

STYLES = {
    'wordmark':      'Wordmark',
    'badge':         'Badge',
    'icon_name':     'Icon + Name',
    'lettermark':    'Lettermark',
    'monogram':      'Monogram',
    'kinetic':       'Kinetic Typography Mark',
    'fractured':     'Fractured Icon + Word',
    'echo_monogram': 'Echo Monogram',
    'inverted_seal': 'Inverted Negative Space Seal',
    'morphing':      'Morphing Hybrid Symbol',
    'glitch':        'Glitch Layer Wordmark',
    'symbiosis':     'Symbiosis Mark',
    'wireframe':     'Dimensional Wireframe Monogram',
    'shadow_badge':  'Shadow Echo Badge',
    'origami':       'Unfolding Origami Symbol',
}

# Styles that fetch a silhouette image from Unsplash
_ICON_STYLES = {'badge', 'icon_name', 'fractured', 'shadow_badge'}

# Sector-specific color palettes: (primary, accent, background)
# Slugs match the canonical list in sector_seeder.py
SECTOR_PALETTES = {
    'technology':       ('#0EA5E9', '#38BDF8', '#0F172A'),
    'food_beverage':    ('#2D6A4F', '#95D5B2', '#F0FFF4'),
    'retail':           ('#E63946', '#F4A261', '#1A1A2E'),
    'health_wellness':  ('#0077B6', '#90E0EF', '#F0F9FF'),
    'education':        ('#7C3AED', '#C4B5FD', '#1E1B4B'),
    'finance':          ('#1B4332', '#52B788', '#F0FFF4'),
    'real_estate':      ('#7B2D8B', '#CE93D8', '#FAF5FF'),
    'fitness':          ('#DC2626', '#F87171', '#111827'),
    'consulting':       ('#1E3A5F', '#4A90D9', '#EFF6FF'),
    'fashion':          ('#4B5563', '#D97706', '#F9FAFB'),
    'beauty':           ('#BE185D', '#F9A8D4', '#FFF1F2'),
    'entertainment':    ('#6D28D9', '#FDE68A', '#1E1B4B'),
    'nonprofit':        ('#15803D', '#FEF9C3', '#F0FDF4'),
    'manufacturing':    ('#374151', '#9CA3AF', '#F8FAFC'),
    'construction':     ('#E76F51', '#F4A261', '#1D3557'),
    'agriculture':      ('#3F6212', '#BEF264', '#F7FEE7'),
    'transportation':   ('#0369A1', '#7DD3FC', '#F0F9FF'),
    'energy':           ('#92400E', '#FCD34D', '#1C1917'),
    'hospitality':      ('#BE123C', '#FCA5A5', '#FFF1F2'),
    'other':            ('#3B82F6', '#93C5FD', '#0F172A'),
}

DEFAULT_PALETTE = ('#3B82F6', '#93C5FD', '#0F172A')

SIZE = 500


# ── Utilities ───────────────────────────────────────────────────────────────

def _hex_to_rgb(h: str):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _hex_to_rgba(h: str, a: int = 255):
    r, g, b = _hex_to_rgb(h)
    return (r, g, b, a)


def _load_font(size: int, bold: bool = True):
    from PIL import ImageFont
    candidates = (
        ['arialbd.ttf', 'Arial Bold.ttf', 'verdanab.ttf', 'calibrib.ttf', 'trebucbd.ttf']
        if bold else
        ['arial.ttf', 'verdana.ttf', 'calibri.ttf', 'tahoma.ttf']
    )
    for name in candidates:
        try:
            return ImageFont.truetype(name, size)
        except Exception:
            pass
    try:
        return ImageFont.load_default(size=size)
    except Exception:
        return ImageFont.load_default()


def _measure(draw, text: str, font) -> tuple:
    bb = draw.textbbox((0, 0), text, font=font)
    return bb[2] - bb[0], bb[3] - bb[1]


def _fit_font(draw, text: str, max_width: int, max_size: int = 80,
              min_size: int = 16, bold: bool = True):
    """Return the largest font where text fits within max_width."""
    size = max_size
    while size >= min_size:
        font = _load_font(size, bold)
        w, _ = _measure(draw, text, font)
        if w <= max_width:
            return font, size
        size -= 4
    return _load_font(min_size, bold), min_size


def _new_canvas(bg_hex: str):
    from PIL import Image
    r, g, b = _hex_to_rgb(bg_hex)
    return Image.new('RGBA', (SIZE, SIZE), (r, g, b, 255))


def _paste_centered(canvas, layer, cy: int):
    """Paste RGBA layer centered horizontally, vertically at cy."""
    x = (canvas.width - layer.width) // 2
    y = cy - layer.height // 2
    canvas.paste(layer, (x, y), layer)


def _to_silhouette(img_bytes: bytes, fill_hex: str, size: int = 260):
    """Convert image bytes to a flat-colored silhouette on a transparent background."""
    from PIL import Image, ImageOps
    img = Image.open(io.BytesIO(img_bytes)).convert('L')
    img = img.resize((size, size), Image.LANCZOS)
    img = ImageOps.autocontrast(img, cutoff=5)
    alpha = img.point(lambda lum: max(0, min(255, int((210 - lum) * 1.8))))
    r, g, b = _hex_to_rgb(fill_hex)
    flat = Image.new('RGB', img.size, (r, g, b))
    result = Image.new('RGBA', img.size, (0, 0, 0, 0))
    result.paste(flat, mask=alpha)
    return result


def _recolor_silhouette(sil, fill_hex: str):
    """Return a copy of a silhouette image recolored to fill_hex."""
    from PIL import Image
    r, g, b = _hex_to_rgb(fill_hex)
    flat = Image.new('RGB', sil.size, (r, g, b))
    result = Image.new('RGBA', sil.size, (0, 0, 0, 0))
    result.paste(flat, mask=sil.split()[3])
    return result


# ── AI helpers ──────────────────────────────────────────────────────────────

def _get_keyword(business: Business) -> str:
    sector_name = business.sector.name if business.sector else 'Unknown'
    prompt = f"""You are a visual branding expert.

Business name: {business.name}
Description: {business.description or 'Not provided'}
Sector: {sector_name}
Brand keywords: {business.brand_keywords or 'Not provided'}

Give ONE single concrete noun that represents a clean, recognizable physical object.
It must work well as an isolated product photo on a white background.
Examples: "compass", "hammer", "stethoscope", "leaf", "gear", "book", "rocket", "key"
Avoid: landscapes, people, abstract concepts, actions.

Return ONLY the noun. No punctuation, no explanation."""
    return call_claude(prompt, max_tokens=20, expect_json=False).strip().split()[0]


def _get_sector_palette(business: Business) -> tuple:
    slug = business.sector.slug if business.sector else 'other'
    return SECTOR_PALETTES.get(slug, DEFAULT_PALETTE)


# ── Style renderers ─────────────────────────────────────────────────────────
# Each renderer accepts (name, initials, palette, sil) and returns a 500×500 RGBA Image.
# All renderers use random.randint / random.uniform for per-call visual variation.


# 1. Wordmark
def _render_wordmark(name, initials, palette, sil):
    from PIL import ImageDraw
    primary, accent, bg = palette
    canvas = _new_canvas(bg)
    draw = ImageDraw.Draw(canvas)
    font, _ = _fit_font(draw, name.upper(), 460, max_size=82)
    w, h = _measure(draw, name.upper(), font)
    y_offset = random.randint(-20, 20)
    x, y = (SIZE - w) // 2, (SIZE - h) // 2 - 14 + y_offset
    draw.text((x, y), name.upper(), font=font, fill=_hex_to_rgba(primary))
    bar_h = random.randint(3, 8)
    bar_gap = random.randint(12, 22)
    bar_y = y + h + bar_gap
    bar_indent = random.randint(0, int(w * 0.15))
    draw.rectangle([x + bar_indent, bar_y, x + w - bar_indent, bar_y + bar_h],
                   fill=_hex_to_rgba(accent))
    # Optional tagline dots
    if random.random() > 0.5:
        dot_y = bar_y + bar_h + random.randint(10, 18)
        dot_r = random.randint(3, 5)
        dot_gap = random.randint(12, 20)
        cx = SIZE // 2
        for dx in [-dot_gap, 0, dot_gap]:
            draw.ellipse([cx + dx - dot_r, dot_y - dot_r, cx + dx + dot_r, dot_y + dot_r],
                         fill=_hex_to_rgba(accent, random.randint(100, 200)))
    return canvas


# 2. Badge
def _render_badge(name, initials, palette, sil):
    from PIL import Image, ImageDraw
    primary, accent, bg = palette
    canvas = _new_canvas(bg)
    draw = ImageDraw.Draw(canvas)
    pad = random.randint(32, 52)
    radius = random.randint(20, 48)
    draw.rounded_rectangle([pad, pad, SIZE - pad, SIZE - pad], radius=radius,
                            fill=_hex_to_rgba(primary))
    # Optional inner accent ring
    if random.random() > 0.5:
        inset = pad + random.randint(8, 16)
        draw.rounded_rectangle([inset, inset, SIZE - inset, SIZE - inset],
                                radius=max(4, radius - 8),
                                outline=_hex_to_rgba(accent, random.randint(60, 130)),
                                width=random.randint(1, 3))
    sil_size = random.randint(130, 168)
    if sil:
        sil_sm = _recolor_silhouette(sil.resize((sil_size, sil_size), Image.LANCZOS), bg)
        sil_y = random.randint(174, 202)
        _paste_centered(canvas, sil_sm, sil_y)
        name_y = sil_y + sil_size // 2 + random.randint(14, 28)
    else:
        name_y = SIZE // 2 - random.randint(-10, 20)
    draw2 = ImageDraw.Draw(canvas)
    font, _ = _fit_font(draw2, name.upper(), 360, max_size=50)
    w, _ = _measure(draw2, name.upper(), font)
    draw2.text(((SIZE - w) // 2, name_y), name.upper(), font=font, fill=_hex_to_rgba(bg))
    return canvas


# 3. Icon + Name
def _render_icon_name(name, initials, palette, sil):
    from PIL import Image, ImageDraw
    primary, accent, bg = palette
    canvas = _new_canvas(bg)
    draw = ImageDraw.Draw(canvas)
    sil_size = random.randint(200, 250)
    sil_y = random.randint(175, 205)
    if sil:
        sil_lg = sil.resize((sil_size, sil_size), Image.LANCZOS)
        _paste_centered(canvas, sil_lg, sil_y)
    divider_y = sil_y + sil_size // 2 + random.randint(10, 22)
    line_indent = random.randint(50, 80)
    line_h = random.randint(1, 3)
    draw.rectangle([line_indent, divider_y, SIZE - line_indent, divider_y + line_h],
                   fill=_hex_to_rgba(accent))
    name_y = divider_y + line_h + random.randint(10, 20)
    font, _ = _fit_font(draw, name.upper(), 420, max_size=52)
    w, h = _measure(draw, name.upper(), font)
    draw.text(((SIZE - w) // 2, name_y), name.upper(), font=font, fill=_hex_to_rgba(primary))
    return canvas


# 4. Lettermark
def _render_lettermark(name, initials, palette, sil):
    from PIL import ImageDraw
    primary, accent, bg = palette
    canvas = _new_canvas(bg)
    draw = ImageDraw.Draw(canvas)
    letter_size = random.randint(112, 140)
    font_big = _load_font(letter_size)
    y_offset = random.randint(-20, 10)
    w, h = _measure(draw, initials, font_big)
    draw.text(((SIZE - w) // 2, (SIZE - h) // 2 - 38 + y_offset), initials,
              font=font_big, fill=_hex_to_rgba(primary))
    cx = SIZE // 2
    cy = SIZE // 2 - 18 + y_offset
    ring_r = random.randint(155, 185)
    draw.ellipse([cx - ring_r, cy - ring_r, cx + ring_r, cy + ring_r],
                 outline=_hex_to_rgba(accent, random.randint(60, 110)),
                 width=random.randint(1, 3))
    # Optional second ring
    if random.random() > 0.5:
        ring_r2 = ring_r + random.randint(8, 18)
        draw.ellipse([cx - ring_r2, cy - ring_r2, cx + ring_r2, cy + ring_r2],
                     outline=_hex_to_rgba(accent, random.randint(25, 55)),
                     width=1)
    font_sm, _ = _fit_font(draw, name.upper(), 380, max_size=22, min_size=14)
    w2, _ = _measure(draw, name.upper(), font_sm)
    draw.text(((SIZE - w2) // 2, SIZE - random.randint(68, 82)), name.upper(),
              font=font_sm, fill=_hex_to_rgba(accent))
    return canvas


# 5. Monogram
def _render_monogram(name, initials, palette, sil):
    from PIL import Image, ImageDraw
    primary, accent, bg = palette
    canvas = _new_canvas(bg)
    draw = ImageDraw.Draw(canvas)
    cx, cy = SIZE // 2, SIZE // 2 - random.randint(10, 30)
    ring_r = random.randint(165, 190)
    draw.ellipse([cx - ring_r, cy - ring_r, cx + ring_r, cy + ring_r],
                 outline=_hex_to_rgba(primary), width=random.randint(2, 4))
    letter_size = random.randint(105, 125)
    if len(initials) >= 2:
        font_big = _load_font(letter_size)
        w1, h1 = _measure(draw, initials[0], font_big)
        gap = random.randint(4, 12)
        draw.text((cx - w1 - gap, cy - h1 // 2), initials[0], font=font_big,
                  fill=_hex_to_rgba(primary))
        layer = Image.new('RGBA', (SIZE, SIZE), (0, 0, 0, 0))
        d2 = ImageDraw.Draw(layer)
        w2, h2 = _measure(d2, initials[1], font_big)
        d2.text((cx + gap, cy - h2 // 2), initials[1], font=font_big,
                fill=_hex_to_rgba(accent, random.randint(170, 220)))
        angle = random.uniform(-6, 6)
        from PIL import Image as PILImage
        rotated = layer.rotate(angle, resample=PILImage.BICUBIC)
        canvas = Image.alpha_composite(canvas, rotated)
    else:
        font_big = _load_font(letter_size + 20)
        w, h = _measure(draw, initials, font_big)
        draw.text(((SIZE - w) // 2, cy - h // 2), initials, font=font_big,
                  fill=_hex_to_rgba(primary))
    draw2 = ImageDraw.Draw(canvas)
    font_sm, _ = _fit_font(draw2, name, 340, max_size=22, min_size=14)
    w, _ = _measure(draw2, name, font_sm)
    draw2.text(((SIZE - w) // 2, SIZE - random.randint(56, 72)), name,
               font=font_sm, fill=_hex_to_rgba(accent))
    return canvas


# 6. Kinetic Typography Mark
def _render_kinetic(name, initials, palette, sil):
    from PIL import Image, ImageDraw
    primary, accent, bg = palette
    canvas = _new_canvas(bg)
    draw = ImageDraw.Draw(canvas)
    r, g, b = _hex_to_rgb(accent)
    line_start = random.randint(20, 34)
    for i, line_y in enumerate(range(172, 342, random.randint(16, 24))):
        length = max(8, random.randint(40, 90) - i * random.randint(5, 9))
        draw.line([(line_start, line_y), (line_start + length, line_y)],
                  fill=(r, g, b, random.randint(80, 140)), width=random.randint(1, 3))
    text_layer = Image.new('RGBA', (SIZE, SIZE), (0, 0, 0, 0))
    d2 = ImageDraw.Draw(text_layer)
    font, _ = _fit_font(d2, name.upper(), 400, max_size=72)
    w, h = _measure(d2, name.upper(), font)
    d2.text(((SIZE - w) // 2, (SIZE - h) // 2 - 8), name.upper(), font=font,
            fill=_hex_to_rgba(primary))
    angle = random.uniform(-12, -4)
    rotated = text_layer.rotate(angle, resample=Image.BICUBIC, expand=False)
    canvas = Image.alpha_composite(canvas, rotated)
    draw2 = ImageDraw.Draw(canvas)
    cx = SIZE // 2
    bar_y_base = SIZE // 2 + random.randint(44, 62)
    tilt = random.randint(-18, -10)
    draw2.line([(cx - 148, bar_y_base - tilt), (cx + 148, bar_y_base + tilt)],
               fill=_hex_to_rgba(accent), width=random.randint(3, 6))
    return canvas


# 7. Fractured Icon + Word
def _render_fractured(name, initials, palette, sil):
    from PIL import Image, ImageDraw
    primary, accent, bg = palette
    canvas = _new_canvas(bg)
    draw = ImageDraw.Draw(canvas)
    if sil:
        sil_size = random.randint(180, 220)
        sil_md = sil.resize((sil_size, sil_size), Image.LANCZOS)
        offset_x = random.randint(-15, 15)
        _paste_centered(canvas, sil_md, 196 + offset_x)
    r, g, b = _hex_to_rgb(accent)
    # 3 random fracture lines
    for _ in range(3):
        x0 = random.randint(50, 150)
        y0 = random.randint(60, 180)
        x1 = random.randint(350, 450)
        y1 = random.randint(300, 440)
        draw.line([(x0, y0), (x1, y1)], fill=(r, g, b, random.randint(120, 180)),
                  width=random.randint(1, 2))
    font, _ = _fit_font(draw, name.upper(), 420, max_size=50)
    w, h = _measure(draw, name.upper(), font)
    name_y = random.randint(370, 400)
    shadow_offset = random.randint(2, 5)
    draw.text(((SIZE - w) // 2 + shadow_offset, name_y + shadow_offset),
              name.upper(), font=font, fill=_hex_to_rgba(bg, 150))
    draw.text(((SIZE - w) // 2, name_y), name.upper(), font=font, fill=_hex_to_rgba(primary))
    return canvas


# 8. Echo Monogram
def _render_echo_monogram(name, initials, palette, sil):
    from PIL import Image, ImageDraw
    primary, accent, bg = palette
    canvas = _new_canvas(bg)
    base_size = random.randint(95, 115)
    sizes_alphas = [
        (base_size + 60, random.randint(25, 45)),
        (base_size + 40, random.randint(50, 70)),
        (base_size + 20, random.randint(85, 110)),
        (base_size,      random.randint(145, 175)),
    ]
    y_offset = random.randint(-20, 15)
    for font_size, alpha in sizes_alphas:
        layer = Image.new('RGBA', (SIZE, SIZE), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        font = _load_font(font_size)
        w, h = _measure(d, initials, font)
        d.text(((SIZE - w) // 2, (SIZE - h) // 2 - 22 + y_offset), initials,
               font=font, fill=_hex_to_rgba(primary, alpha))
        canvas = Image.alpha_composite(canvas, layer)
    draw = ImageDraw.Draw(canvas)
    font_sm, _ = _fit_font(draw, name, 380, max_size=22, min_size=14)
    w, _ = _measure(draw, name, font_sm)
    draw.text(((SIZE - w) // 2, SIZE - random.randint(58, 76)), name,
              font=font_sm, fill=_hex_to_rgba(accent))
    return canvas


# 9. Inverted Negative Space Seal
def _render_inverted_seal(name, initials, palette, sil):
    from PIL import ImageDraw
    primary, accent, bg = palette
    canvas = _new_canvas(bg)
    draw = ImageDraw.Draw(canvas)
    margin = random.randint(22, 38)
    draw.ellipse([margin, margin, SIZE - margin, SIZE - margin],
                 fill=_hex_to_rgba(primary))
    # Optional second ring inside the circle
    if random.random() > 0.4:
        inset = margin + random.randint(10, 20)
        draw.ellipse([inset, inset, SIZE - inset, SIZE - inset],
                     outline=_hex_to_rgba(bg, random.randint(50, 100)),
                     width=random.randint(1, 2))
    cx = SIZE // 2
    dot_r = random.randint(4, 8)
    dot_y = random.randint(90, 110)
    draw.ellipse([cx - dot_r, dot_y - dot_r, cx + dot_r, dot_y + dot_r],
                 fill=_hex_to_rgba(bg))
    line_indent = random.randint(44, 62)
    line_y = dot_y + dot_r + random.randint(8, 16)
    draw.line([(cx - line_indent, line_y), (cx + line_indent, line_y)],
              fill=_hex_to_rgba(bg, random.randint(110, 160)), width=1)
    font, _ = _fit_font(draw, name.upper(), 360, max_size=56)
    w, h = _measure(draw, name.upper(), font)
    draw.text(((SIZE - w) // 2, (SIZE - h) // 2 + random.randint(-14, 6)),
              name.upper(), font=font, fill=_hex_to_rgba(bg))
    label = random.choice(['EST.', 'SINCE', 'SINCE \'24', '— OFFICIAL —'])
    font2 = _load_font(random.randint(14, 20), bold=False)
    w2, _ = _measure(draw, label, font2)
    draw.text(((SIZE - w2) // 2, line_y + random.randint(6, 14)), label,
              font=font2, fill=_hex_to_rgba(bg, random.randint(120, 170)))
    return canvas


# 10. Morphing Hybrid Symbol
def _render_morphing(name, initials, palette, sil):
    from PIL import Image, ImageDraw
    primary, accent, bg = palette
    canvas = _new_canvas(bg)
    cx, cy = SIZE // 2, random.randint(180, 210)
    jitter = lambda: random.randint(-18, 18)
    layer1 = Image.new('RGBA', (SIZE, SIZE), (0, 0, 0, 0))
    d1 = ImageDraw.Draw(layer1)
    d1.polygon([
        (cx - 138 + jitter(), cy - 108 + jitter()),
        (cx - 8 + jitter(),   cy - 128 + jitter()),
        (cx + 22 + jitter(),  cy - 28 + jitter()),
        (cx - 18 + jitter(),  cy + 102 + jitter()),
        (cx - 148 + jitter(), cy + 78 + jitter()),
        (cx - 168 + jitter(), cy - 18 + jitter()),
    ], fill=_hex_to_rgba(primary, random.randint(190, 225)))
    layer2 = Image.new('RGBA', (SIZE, SIZE), (0, 0, 0, 0))
    d2 = ImageDraw.Draw(layer2)
    d2.ellipse([cx - 28 + jitter(), cy - 128 + jitter(),
                cx + 172 + jitter(), cy + 102 + jitter()],
               fill=_hex_to_rgba(accent, random.randint(190, 225)))
    canvas = Image.alpha_composite(canvas, layer1)
    canvas = Image.alpha_composite(canvas, layer2)
    draw = ImageDraw.Draw(canvas)
    draw.line([(cx - 8 + jitter(), cy - 128), (cx + 22, cy + 102)],
              fill=_hex_to_rgba(bg, random.randint(150, 200)),
              width=random.randint(2, 4))
    font, _ = _fit_font(draw, name, 420, max_size=48)
    w, _ = _measure(draw, name, font)
    name_y = cy + random.randint(130, 155)
    draw.text(((SIZE - w) // 2, name_y), name, font=font, fill=_hex_to_rgba(primary))
    return canvas


# 11. Glitch Layer Wordmark
def _render_glitch(name, initials, palette, sil):
    from PIL import Image, ImageDraw
    canvas = _new_canvas('#0F172A')
    draw = ImageDraw.Draw(canvas)
    scan_step = random.randint(3, 6)
    for scan_y in range(0, SIZE, scan_step):
        draw.line([(0, scan_y), (SIZE, scan_y)], fill=(255, 255, 255, random.randint(4, 12)), width=1)
    font, _ = _fit_font(draw, name.upper(), 420, max_size=74)
    w, h = _measure(draw, name.upper(), font)
    cx, cy = (SIZE - w) // 2, (SIZE - h) // 2
    ox = random.randint(3, 8)
    oy = random.randint(2, 6)
    lc = Image.new('RGBA', (SIZE, SIZE), (0, 0, 0, 0))
    ImageDraw.Draw(lc).text((cx - ox, cy - oy), name.upper(), font=font,
                             fill=(0, 255, 255, random.randint(100, 145)))
    lm = Image.new('RGBA', (SIZE, SIZE), (0, 0, 0, 0))
    ImageDraw.Draw(lm).text((cx + ox, cy + oy), name.upper(), font=font,
                             fill=(255, 0, 255, random.randint(100, 145)))
    # Optional third channel (yellow)
    if random.random() > 0.5:
        ly = Image.new('RGBA', (SIZE, SIZE), (0, 0, 0, 0))
        yo = random.randint(2, 5)
        ImageDraw.Draw(ly).text((cx, cy - yo * 2), name.upper(), font=font,
                                 fill=(255, 255, 0, random.randint(50, 90)))
        canvas = Image.alpha_composite(canvas, ly)
    lw = Image.new('RGBA', (SIZE, SIZE), (0, 0, 0, 0))
    ImageDraw.Draw(lw).text((cx, cy), name.upper(), font=font, fill=(255, 255, 255, 255))
    canvas = Image.alpha_composite(canvas, lc)
    canvas = Image.alpha_composite(canvas, lm)
    canvas = Image.alpha_composite(canvas, lw)
    return canvas


# 12. Symbiosis Mark
def _render_symbiosis(name, initials, palette, sil):
    from PIL import Image, ImageDraw
    primary, accent, bg = palette
    canvas = _new_canvas(bg)
    cx = SIZE // 2
    cy = random.randint(178, 208)
    r = random.randint(95, 120)
    overlap = random.randint(28, 68)
    alpha = random.randint(185, 220)
    layer1 = Image.new('RGBA', (SIZE, SIZE), (0, 0, 0, 0))
    ImageDraw.Draw(layer1).ellipse(
        [cx - r - overlap, cy - r, cx + r - overlap, cy + r],
        fill=_hex_to_rgba(primary, alpha))
    layer2 = Image.new('RGBA', (SIZE, SIZE), (0, 0, 0, 0))
    ImageDraw.Draw(layer2).ellipse(
        [cx - r + overlap, cy - r, cx + r + overlap, cy + r],
        fill=_hex_to_rgba(accent, alpha))
    canvas = Image.alpha_composite(canvas, layer1)
    canvas = Image.alpha_composite(canvas, layer2)
    draw = ImageDraw.Draw(canvas)
    name_y = cy + r + random.randint(18, 36)
    font, _ = _fit_font(draw, name, 420, max_size=46)
    w, _ = _measure(draw, name, font)
    draw.text(((SIZE - w) // 2, name_y), name, font=font, fill=_hex_to_rgba(primary))
    return canvas


# 13. Dimensional Wireframe Monogram
def _render_wireframe(name, initials, palette, sil):
    from PIL import ImageDraw
    primary, accent, bg = palette
    canvas = _new_canvas('#0F172A')
    draw = ImageDraw.Draw(canvas)
    cx, cy = SIZE // 2, SIZE // 2 - random.randint(20, 40)
    r, g, b = _hex_to_rgb(accent)
    jitter = lambda: random.randint(-20, 20)
    corners = [
        (50 + jitter(), 50 + jitter()),
        (450 + jitter(), 50 + jitter()),
        (50 + jitter(), 430 + jitter()),
        (450 + jitter(), 430 + jitter()),
    ]
    for corner in corners:
        draw.line([corner, (cx, cy)], fill=(r, g, b, random.randint(28, 55)), width=1)
    # Optional grid lines
    if random.random() > 0.5:
        mid_x = random.randint(cx - 40, cx + 40)
        draw.line([(mid_x, 50), (mid_x, 450)], fill=(r, g, b, 18), width=1)
    letter_size = random.randint(125, 148)
    font_big = _load_font(letter_size)
    w, h = _measure(draw, initials, font_big)
    tx, ty = (SIZE - w) // 2, (SIZE - h) // 2 - 34
    try:
        draw.text((tx, ty), initials, font=font_big,
                  fill=(0, 0, 0, 0),
                  stroke_width=random.randint(2, 4),
                  stroke_fill=_hex_to_rgba(primary))
    except TypeError:
        for dx, dy in [(-2, 0), (2, 0), (0, -2), (0, 2)]:
            draw.text((tx + dx, ty + dy), initials, font=font_big,
                      fill=_hex_to_rgba(primary, 120))
        draw.text((tx, ty), initials, font=font_big, fill=(15, 23, 42, 255))
    font_sm, _ = _fit_font(draw, name.upper(), 380, max_size=24, min_size=14)
    w2, _ = _measure(draw, name.upper(), font_sm)
    draw.text(((SIZE - w2) // 2, SIZE - random.randint(60, 76)), name.upper(),
              font=font_sm, fill=_hex_to_rgba(accent))
    return canvas


# 14. Shadow Echo Badge
def _render_shadow_badge(name, initials, palette, sil):
    from PIL import Image, ImageDraw
    primary, accent, bg = palette
    canvas = _new_canvas(bg)
    margin = random.randint(50, 72)
    bx0, by0, bx1, by1 = margin, margin, SIZE - margin, SIZE - margin
    radius = random.randint(18, 34)
    num_shadows = random.randint(2, 4)
    shadow_step = random.randint(6, 10)
    for i in range(num_shadows, 0, -1):
        ox, oy = i * shadow_step, i * shadow_step
        alpha = random.randint(10, 18) * i
        layer = Image.new('RGBA', (SIZE, SIZE), (0, 0, 0, 0))
        ImageDraw.Draw(layer).rounded_rectangle(
            [bx0 + ox, by0 + oy, bx1 + ox, by1 + oy],
            radius=radius, fill=_hex_to_rgba(primary, alpha))
        canvas = Image.alpha_composite(canvas, layer)
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle([bx0, by0, bx1, by1], radius=radius, fill=_hex_to_rgba(primary))
    sil_size = random.randint(125, 155)
    if sil:
        sil_sm = _recolor_silhouette(sil.resize((sil_size, sil_size), Image.LANCZOS), bg)
        sil_y = random.randint(182, 202)
        _paste_centered(canvas, sil_sm, sil_y)
        name_y = sil_y + sil_size // 2 + random.randint(16, 28)
    else:
        name_y = SIZE // 2 - random.randint(-10, 20)
    draw2 = ImageDraw.Draw(canvas)
    font, _ = _fit_font(draw2, name.upper(), 340, max_size=46)
    w, _ = _measure(draw2, name.upper(), font)
    draw2.text(((SIZE - w) // 2, name_y), name.upper(), font=font, fill=_hex_to_rgba(bg))
    return canvas


# 15. Unfolding Origami Symbol
def _render_origami(name, initials, palette, sil):
    from PIL import ImageDraw
    primary, accent, bg = palette
    canvas = _new_canvas(bg)
    draw = ImageDraw.Draw(canvas)
    cx = SIZE // 2
    tip_y = random.randint(48, 72)
    base_y = random.randint(278, 308)
    wing_w = random.randint(140, 175)
    r1, g1, b1 = _hex_to_rgb(primary)
    r2, g2, b2 = _hex_to_rgb(accent)
    # Main triangle
    draw.polygon([(cx, tip_y), (cx - wing_w, base_y), (cx + wing_w, base_y)],
                 fill=(r1, g1, b1, random.randint(210, 240)))
    # Inner lighter triangle
    inner_w = int(wing_w * random.uniform(0.45, 0.6))
    mid_r = r1 + (255 - r1) // 2
    mid_g = g1 + (255 - g1) // 2
    mid_b = b1 + (255 - b1) // 2
    inner_tip = tip_y + random.randint(90, 120)
    draw.polygon([(cx, inner_tip), (cx - inner_w, base_y), (cx + inner_w, base_y)],
                 fill=(mid_r, mid_g, mid_b, random.randint(170, 200)))
    # Side wings
    wing_h = random.randint(110, 140)
    wing_indent = random.randint(60, 90)
    draw.polygon([(cx - wing_w, base_y), (cx - wing_w - 80, base_y - wing_h),
                  (cx - wing_indent, base_y - wing_h // 2)],
                 fill=(r2, g2, b2, random.randint(170, 200)))
    draw.polygon([(cx + wing_w, base_y), (cx + wing_w + 80, base_y - wing_h),
                  (cx + wing_indent, base_y - wing_h // 2)],
                 fill=(r2, g2, b2, random.randint(170, 200)))
    # Center crease line
    rb, gb, bb = _hex_to_rgb(bg)
    draw.line([(cx, tip_y), (cx, base_y)], fill=(rb, gb, bb, random.randint(90, 130)), width=2)
    draw.line([(cx - wing_w, base_y), (cx + wing_w, base_y)],
              fill=(rb, gb, bb, random.randint(55, 85)), width=1)
    font, _ = _fit_font(draw, name.upper(), 380, max_size=48)
    w, _ = _measure(draw, name.upper(), font)
    name_y = base_y + random.randint(20, 36)
    draw.text(((SIZE - w) // 2, name_y), name.upper(), font=font, fill=_hex_to_rgba(primary))
    return canvas


# ── Dispatcher ──────────────────────────────────────────────────────────────

_RENDERERS = {
    'wordmark':      _render_wordmark,
    'badge':         _render_badge,
    'icon_name':     _render_icon_name,
    'lettermark':    _render_lettermark,
    'monogram':      _render_monogram,
    'kinetic':       _render_kinetic,
    'fractured':     _render_fractured,
    'echo_monogram': _render_echo_monogram,
    'inverted_seal': _render_inverted_seal,
    'morphing':      _render_morphing,
    'glitch':        _render_glitch,
    'symbiosis':     _render_symbiosis,
    'wireframe':     _render_wireframe,
    'shadow_badge':  _render_shadow_badge,
    'origami':       _render_origami,
}


def _compose_logo(style: str, business_name: str, palette: tuple,
                  silhouette=None) -> bytes:
    renderer = _RENDERERS.get(style, _render_badge)
    words = business_name.split()
    initials = ''.join(w[0].upper() for w in words[:2] if w) or business_name[0].upper()
    canvas = renderer(business_name, initials, palette, silhouette)
    buf = io.BytesIO()
    canvas.convert('RGB').save(buf, format='PNG', optimize=True)
    buf.seek(0)
    return buf.read()


# ── Storage ─────────────────────────────────────────────────────────────────

def _store_logo(png_bytes: bytes, key: str) -> str:
    s3_key = current_app.config.get('S3_ACCESS_KEY', '')
    s3_bucket = current_app.config.get('S3_BUCKET_NAME', '')
    if s3_key and s3_key not in ('your-s3-access-key', '') and s3_bucket:
        try:
            return upload_file(io.BytesIO(png_bytes), key, content_type='image/png')
        except Exception as e:
            current_app.logger.warning(f'S3 upload failed, falling back to local: {e}')
    import os
    from flask import url_for
    static_logos = os.path.join(current_app.root_path, 'static', 'logos')
    os.makedirs(static_logos, exist_ok=True)
    filename = key.replace('/', '_')
    filepath = os.path.join(static_logos, filename)
    with open(filepath, 'wb') as f:
        f.write(png_bytes)
    return url_for('static', filename=f'logos/{filename}', _external=True)


# ── Public API ───────────────────────────────────────────────────────────────

def generate_logo(business: Business, style: str = 'badge',
                  palette: tuple | None = None) -> Logo:
    """
    Full pipeline: palette → optional silhouette fetch → render → store → persist.

    If a logo of the same style already exists for this business, return it as-is
    (marked current) rather than re-rendering.

    Returns the Logo document (already saved).
    """
    if style not in _RENDERERS:
        style = 'badge'

    # ── Duplicate guard: same style already exists → return existing ──────
    existing = Logo.objects(business=business, style=style).first()
    if existing:
        Logo.objects(business=business, is_current=True).update(set__is_current=False)
        existing.is_current = True
        existing.save()
        return existing

    if palette is None:
        palette = _get_sector_palette(business)

    keyword = None
    image_urls = []
    silhouette = None

    if style in _ICON_STYLES:
        keyword = _get_keyword(business)
        query = f'{keyword} isolated white background'
        try:
            image_urls = search_photos(query, count=3)
        except Exception:
            image_urls = []
        if not image_urls:
            try:
                image_urls = search_photos(keyword, count=3)
            except Exception:
                pass
        if image_urls:
            import requests as req
            for url in image_urls:
                try:
                    r = req.get(url, timeout=8)
                    if r.status_code == 200:
                        silhouette = _to_silhouette(r.content, palette[0])
                        break
                except Exception:
                    continue

    if keyword is None:
        keyword = business.name.split()[0].lower()

    png_bytes = _compose_logo(style, business.name, palette, silhouette)
    key = f'logos/{business.id}_{int(time.time())}.png'
    s3_url = _store_logo(png_bytes, key)

    # Mark previous logos inactive
    Logo.objects(business=business, is_current=True).update(set__is_current=False)

    logo = Logo(
        business=business,
        keyword=keyword,
        file_url=s3_url,
        associated_objects=[],
        source_image_urls=image_urls,
        style=style,
        palette_primary=palette[0],
        palette_accent=palette[1],
        palette_bg=palette[2],
        is_current=True,
    )
    logo.save()
    return logo


def get_current_logo(business: Business) -> Logo | None:
    return Logo.objects(business=business, is_current=True).first()
