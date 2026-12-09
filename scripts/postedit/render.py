# -*- coding: utf-8 -*-
"""Draw one Instagram post page (docs/POST_EDIT.md): the owner's photo, cropped and only touched the way a
person touches a photo on the phone (levels, an optional filter, grain, vignette; never redrawn, never a
generated background), with the words in boxes like the Instagram text tool (owner 2026-12-09: "사진에
흰색 검은색 박스 만들고 그 위에 글씨", then "글씨체 설정", "글씨 키워", "효과 맘대로").

Words: "\\n" breaks a line inside a box; *별표* marks the punchline (accent colour); emoji are drawn in colour.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from pathlib import Path
from typing import Optional

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageOps

from postedit import fonts
from postedit import style as S

W, H = S.RATIOS["4:5"]
EMOJI_RUN = re.compile("([\U0001F000-\U0001FAFF☀-➿⬀-⯿⌀-⏿←-⇿〰〽"
                       "㊗㊙‍️⃣\U0001F3FB-\U0001F3FF]+)")
NO_GLYPH = re.compile("[︎​]")


# --- the photo ----------------------------------------------------------------------------------------
def cover(img: Image.Image, focus: Optional[tuple] = None, size: tuple = (W, H)) -> Image.Image:
    """Fill `size`. `focus` is the subject's centre (0..1 of the photo, from the model): it stays in the frame;
    without it the crop is centred, a little above the middle (faces and food usually sit there)."""
    w, h = size
    img = ImageOps.exif_transpose(img).convert("RGB")
    scale = max(w / img.width, h / img.height)
    img = img.resize((max(w, round(img.width * scale)), max(h, round(img.height * scale))), Image.LANCZOS)
    if focus:
        x = min(max(0, round(focus[0] * img.width - w / 2)), img.width - w)
        y = min(max(0, round(focus[1] * img.height - h / 2)), img.height - h)
    else:
        x, y = (img.width - w) // 2, int((img.height - h) * 0.4)
    return img.crop((x, y, x + w, y + h))


def touch(img: Image.Image) -> Image.Image:
    """Half-strength auto levels and a hair of contrast: what a person does with the phone's edit slider."""
    levelled = ImageOps.autocontrast(img, cutoff=0.5)
    return ImageEnhance.Contrast(Image.blend(img, levelled, 0.5)).enhance(1.04)


def _channels(img: Image.Image, r: float, g: float, b: float) -> Image.Image:
    red, green, blue = img.split()
    return Image.merge("RGB", (red.point(lambda v: min(255, int(v * r))), green.point(lambda v: min(255, int(v * g))),
                               blue.point(lambda v: min(255, int(v * b)))))


def photo_filter(img: Image.Image, name: str) -> Image.Image:
    if name == "warm":
        return ImageEnhance.Color(_channels(img, 1.06, 1.0, 0.9)).enhance(1.05)
    if name == "cool":
        return _channels(img, 0.93, 1.0, 1.08)
    if name == "bw":
        return ImageEnhance.Contrast(ImageOps.grayscale(img).convert("RGB")).enhance(1.12)
    if name == "film":
        lifted = img.point(lambda v: int(v * 0.9 + 16))
        return ImageEnhance.Color(_channels(lifted, 1.04, 1.0, 0.94)).enhance(0.88)
    if name == "vivid":
        return ImageEnhance.Contrast(ImageEnhance.Color(img).enhance(1.3)).enhance(1.08)
    if name == "bright":
        return ImageEnhance.Brightness(img).enhance(1.12)
    if name == "fade":
        return ImageEnhance.Color(img.point(lambda v: int(v * 0.84 + 32))).enhance(0.85)
    if name == "vintage":
        sepia = ImageOps.colorize(ImageOps.grayscale(img), (40, 26, 13), (255, 240, 205))
        return Image.blend(img, sepia, 0.55)
    return img


def grain(img: Image.Image, amount: float = 0.07) -> Image.Image:
    noise = Image.effect_noise(img.size, 40).convert("RGB")
    return Image.blend(img, ImageChops.overlay(img, noise), amount * 4)


def vignette(img: Image.Image, strength: float = 0.5) -> Image.Image:
    mask = Image.radial_gradient("L").resize(img.size, Image.BILINEAR).point(lambda v: int(min(255, v * 1.25) * strength))
    return Image.composite(Image.new("RGB", img.size, (0, 0, 0)), img, mask)


# --- the words ----------------------------------------------------------------------------------------
class Metrics:
    def __init__(self, st: dict, width: int):
        self.font = fonts.load(st["font"], max(12, round(S.SIZES[st["size"]] * fonts.scale(st["font"]))))
        top, bottom = self.font.getbbox("가", anchor="ls")[1::2]
        self.top, self.bottom = top, bottom
        self.gh = max(8, bottom - top)                  # the height of a Hangul glyph
        self.slot = self.gh * 1.5                        # one line, in a box
        self.pad_x, self.pad_y = round(self.gh * 0.42), round(self.gh * 0.3)
        self.gap = round(self.gh * 0.55)                 # between boxes
        self.radius = round(self.gh * 0.38)
        self.max_w = width * (0.84 if st["align"] == "center" else 0.8)
        self.emoji = fonts.emoji_font()
        # Some web fonts have no blank space glyph (it comes out as a box): spaces are then only an advance.
        self.space_ink = self.font.getmask(" ").getbbox() is not None
        self.space = self.gh * 0.3 if self.space_ink else self.font.getlength(" ")

    def length(self, text: str) -> float:
        if not self.space_ink:
            return self.font.getlength(text)
        parts = text.split(" ")
        return sum(self.font.getlength(p) for p in parts if p) + self.space * (len(parts) - 1)


def clean(text: str) -> str:
    return re.sub(r"[ \t]+", " ", NO_GLYPH.sub("", text or "")).strip()


def runs(text: str) -> list[tuple[str, bool]]:
    """(text, emphasised) pieces: *별표* toggles the accent colour; a lone star stays a star."""
    if text.count("*") < 2:
        return [(text, False)] if text else []
    out, on = [], False
    for i, part in enumerate(text.split("*")):
        if part:
            out.append((part, on))
        if i < text.count("*"):
            on = not on
    return out


def split_emoji(styled: list[tuple[str, bool]]) -> list[tuple[str, bool, bool]]:
    """(text, emphasised) -> (text, emphasised, emoji), neighbours of the same kind joined."""
    out = []
    for part, emph in styled:
        for i, chunk in enumerate(EMOJI_RUN.split(part)):
            if not chunk:
                continue
            if out and out[-1][1] == emph and out[-1][2] == (i % 2 == 1):
                out[-1] = (out[-1][0] + chunk, emph, out[-1][2])
            else:
                out.append((chunk, emph, i % 2 == 1))
    return out


def pieces(text: str) -> list[tuple[str, bool, bool]]:
    """(text, emphasised, emoji) pieces of one line."""
    return split_emoji(runs(text))


def width(m: Metrics, piece: tuple) -> float:
    text, _, is_emoji = piece
    if is_emoji:
        count = len([c for c in text if c not in "\u200d\ufe0f" and not "\U0001F3FB" <= c <= "\U0001F3FF"])
        return count * m.gh * 1.25 if m.emoji else 0
    return m.length(text)


def line_width(m: Metrics, line: list) -> float:
    return sum(width(m, p) for p in line)


def words(raw: str) -> list[list[tuple[str, bool]]]:
    """The words of one line, each a list of (text, emphasised) fragments (a star may sit inside a word)."""
    out, current = [], []
    for part, emph in runs(raw):
        chunks = part.split(" ")
        for i, chunk in enumerate(chunks):
            if i > 0:
                if current:
                    out.append(current)
                current = []
            if chunk:
                current.append((chunk, emph))
    if current:
        out.append(current)
    return out


def join(ws: list) -> list[tuple[str, bool, bool]]:
    styled = []
    for i, word in enumerate(ws):
        if i:
            styled.append((" ", False))
        styled += word
    return split_emoji(styled)


def wrap(m: Metrics, text: str) -> list[list]:
    """Lines of pieces: the owner's own breaks, then breaks at spaces (or inside a word too long for one line).
    Emphasis carries over a break."""
    lines = []
    for raw in clean_lines(text):
        current = []
        for word in words(raw):
            if current and line_width(m, join(current + [word])) > m.max_w:
                lines.append(join(current))
                current = []
            current.append(word)
            if len(current) == 1 and line_width(m, join(current)) > m.max_w:
                chars = [(c, emph) for frag, emph in word for c in frag]
                while chars:
                    cut = len(chars)
                    while cut > 1 and line_width(m, split_emoji(chars[:cut])) > m.max_w:
                        cut -= 1
                    if cut == len(chars):
                        break
                    lines.append(split_emoji(chars[:cut]))
                    chars = chars[cut:]
                current = [[(c, e) for c, e in chars]] if chars else []
        if current:
            lines.append(join(current))
    return [line for line in lines if line]


def clean_lines(text: str) -> list[str]:
    return [clean(line) for line in (text or "").split("\n") if clean(line)]


def text_colour(st: dict) -> tuple:
    return S.TEXT_COLORS.get(st.get("text") or "", S.BOXES[st["box"]][1])


def draw_line(layer: Image.Image, m: Metrics, line: list, x: float, cy: float, st: dict) -> None:
    """One line of pieces, its Hangul centred on `cy`, with the text effects."""
    fill, accent = text_colour(st), S.BOXES[st["box"]][3]
    baseline = cy - (m.top + m.bottom) / 2
    effects = st["effects"]
    outline = "outline" in effects or st["box"] == "none"
    stroke = max(2, round(m.gh * 0.09)) if outline else 0
    stroke_fill = (17, 17, 17) if sum(fill) > 380 else (255, 255, 255)
    if "neon" in effects or (st["box"] == "none" and "shadow" in effects):
        glow = Image.new("RGBA", layer.size, (0, 0, 0, 0))
        gd, gx = ImageDraw.Draw(glow), x
        tint = accent if "neon" in effects else (0, 0, 0)
        for text, emph, is_emoji in line:
            if not is_emoji:
                words_at(m, text, gx, lambda wx, word: gd.text((wx, baseline), word, font=m.font, fill=tint + (255,),
                                                            anchor="ls", stroke_width=round(m.gh * 0.12),
                                                            stroke_fill=tint + (255,)))
            gx += width(m, (text, emph, is_emoji))
        blurred = glow.filter(ImageFilter.GaussianBlur(m.gh * (0.35 if "neon" in effects else 0.18)))
        if "neon" not in effects:
            blurred = ImageChops.offset(blurred, round(m.gh * 0.06), round(m.gh * 0.08))
        layer.alpha_composite(blurred)
        if "neon" in effects:
            layer.alpha_composite(blurred)
    d = ImageDraw.Draw(layer)
    for text, emph, is_emoji in line:
        w = width(m, (text, emph, is_emoji))
        if is_emoji and m.emoji:
            glyphs = Image.new("RGBA", (round(fonts.EMOJI_SIZE * 1.3 * max(1, len(text))), round(fonts.EMOJI_SIZE * 1.3)), (0, 0, 0, 0))
            ImageDraw.Draw(glyphs).text((0, 0), text, font=m.emoji, embedded_color=True)
            box = glyphs.getbbox()
            if box:
                glyphs = glyphs.crop(box)
                h = round(m.gh * 1.2)
                glyphs = glyphs.resize((max(1, round(glyphs.width * h / glyphs.height)), h), Image.LANCZOS)
                layer.alpha_composite(glyphs, (round(x + (w - glyphs.width) / 2), round(cy - h / 2)))
        elif not is_emoji:
            colour = accent if emph else fill
            if "neon" in effects:
                colour = (255, 255, 255) if not emph else accent
            words_at(m, text, x, lambda wx, word: d.text((wx, baseline), word, font=m.font, fill=colour + (255,),
                                                       anchor="ls", stroke_width=stroke, stroke_fill=stroke_fill + (255,)))
        x += w


def words_at(m: Metrics, text: str, x: float, draw) -> None:
    """Draw `text` from `x`, word by word when the font's space has ink (so no box is drawn for it)."""
    if not m.space_ink:
        draw(x, text)
        return
    for i, word in enumerate(text.split(" ")):
        if i:
            x += m.space
        if word:
            draw(x, word)
            x += m.font.getlength(word)


def box_shape(d: ImageDraw.ImageDraw, rect: tuple, st: dict, m: Metrics, fill: tuple) -> None:
    if st["shape"] == "round":
        d.rounded_rectangle(rect, radius=m.radius, fill=fill)
    else:
        d.rectangle(rect, fill=fill)


def words_layer(blocks: list[str], st: dict, at: float, size: tuple) -> Image.Image:
    """The boxes and words on a clear layer of the page's size."""
    w_page, h_page = size
    m = Metrics(st, w_page)
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    laid = [wrap(m, block) for block in blocks]
    laid = [lines for lines in laid if lines]
    if not laid:
        return layer
    fill, _, alpha, _ = S.BOXES[st["box"]]
    per_line = st["mode"] == "line"
    slot = m.gh + 2 * m.pad_y if per_line else m.slot

    def height(lines):
        return (len(lines) - 1) * slot + m.gh + 2 * m.pad_y

    total = sum(height(lines) for lines in laid) + m.gap * (len(laid) - 1)
    margin = round(h_page * 0.05)
    y = max(margin, min(round(h_page * at - total / 2), h_page - margin - total))
    margin_x = round(w_page * 0.08)
    boxes = Image.new("RGBA", size, (0, 0, 0, 0))
    bd = ImageDraw.Draw(boxes)
    rects = []
    for lines in laid:
        widths = [line_width(m, line) for line in lines]
        bw = max(widths) + 2 * m.pad_x
        bh = height(lines)
        x0 = {"center": (w_page - bw) / 2, "left": margin_x, "right": w_page - margin_x - bw}[st["align"]]
        for i, (line, lw) in enumerate(zip(lines, widths)):
            cy = y + m.pad_y + m.gh / 2 + i * slot
            if st["align"] == "center":
                lx = (w_page - lw) / 2
            elif st["align"] == "left":
                lx = x0 + m.pad_x
            else:
                lx = x0 + bw - m.pad_x - lw
            if per_line and fill:
                rects.append((lx - m.pad_x, cy - m.gh / 2 - m.pad_y, lx + lw + m.pad_x, cy + m.gh / 2 + m.pad_y))
        if not per_line and fill:
            rects.append((x0, y, x0 + bw, y + bh))
        y += bh + m.gap
    if fill:
        if "shadow" in st["effects"]:
            shade = Image.new("RGBA", size, (0, 0, 0, 0))
            sd = ImageDraw.Draw(shade)
            for r in rects:
                box_shape(sd, (r[0] + m.gh * 0.08, r[1] + m.gh * 0.12, r[2] + m.gh * 0.08, r[3] + m.gh * 0.12), st, m, (0, 0, 0, 110))
            layer.alpha_composite(shade.filter(ImageFilter.GaussianBlur(m.gh * 0.18)))
        for r in rects:
            box_shape(bd, tuple(round(v) for v in r), st, m, fill + (alpha,))
        layer.alpha_composite(boxes)
    y = max(margin, min(round(h_page * at - total / 2), h_page - margin - total))
    for lines in laid:
        widths = [line_width(m, line) for line in lines]
        bw = max(widths) + 2 * m.pad_x
        x0 = {"center": (w_page - bw) / 2, "left": margin_x, "right": w_page - margin_x - bw}[st["align"]]
        for i, (line, lw) in enumerate(zip(lines, widths)):
            cy = y + m.pad_y + m.gh / 2 + i * slot
            lx = (w_page - lw) / 2 if st["align"] == "center" else (x0 + m.pad_x if st["align"] == "left" else x0 + bw - m.pad_x - lw)
            draw_line(layer, m, line, lx, cy, st)
        y += height(lines) + m.gap
    if "tilt" in st["effects"]:
        box = layer.getbbox()
        if box:
            centre = ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)
            layer = layer.rotate(-3 if round(at * 100) % 2 else 3, resample=Image.BICUBIC, center=centre)
    return layer


def stamp(img: Image.Image, when: Optional[date]) -> None:
    """The orange date of a film camera, bottom right."""
    when = when or date.today()
    text = when.strftime("%y %m %d")
    font = fonts.date_font(round(img.width * 0.045))
    glow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    x, y = img.width * 0.93, img.height * 0.955
    ImageDraw.Draw(glow).text((x, y), text, font=font, fill=(255, 120, 0, 255), anchor="rs")
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(img.width * 0.006)))
    ImageDraw.Draw(img).text((x, y), text, font=font, fill=(255, 160, 40, 235), anchor="rs")


def sign(img: Image.Image, text: str, st: dict) -> None:
    font = fonts.load(st["font"], round(img.width * 0.028 * fonts.scale(st["font"])))
    d = ImageDraw.Draw(img)
    x, y = img.width * 0.07, img.height * 0.955
    d.text((x, y), text, font=font, fill=(255, 255, 255, 210), anchor="ls", stroke_width=2, stroke_fill=(0, 0, 0, 120))


def finish(img: Image.Image, blocks: list[str], st: dict, at: float, when: Optional[date]) -> Image.Image:
    img = photo_filter(touch(img), st["filter"])
    if "grain" in st["effects"] or st["filter"] == "film":
        img = grain(img)
    if "vignette" in st["effects"] or st["filter"] == "vintage":
        img = vignette(img)
    page = img.convert("RGBA")
    page.alpha_composite(words_layer(blocks, st, at, page.size))
    if st["datestamp"]:
        stamp(page, when)
    if st["watermark"]:
        sign(page, st["watermark"], st)
    return page.convert("RGB")


def render(photo: Path, blocks: list[str], style, at: float, out: Path, focus: Optional[tuple] = None,
           when: Optional[date] = None) -> Path:
    """One page. `style` is a style dict (postedit/style.py) or just a box name."""
    st = S.merge({"box": style} if isinstance(style, str) else style)
    with Image.open(photo) as source:
        img = cover(source, focus, S.RATIOS[st["ratio"]])
    page = finish(img, blocks, st, at, when)
    out.parent.mkdir(parents=True, exist_ok=True)
    page.save(out, "JPEG", quality=94)
    return out


def render_cover(photos: list[Path], title: str, style, out: Path, when: Optional[date] = None) -> Path:
    """A cover page: up to four photos in a grid with a big title in the middle."""
    st = S.merge({"box": style} if isinstance(style, str) else style)
    st = st | {"size": "xl"}
    w, h = S.RATIOS[st["ratio"]]
    photos = photos[:4]
    if len(photos) <= 1:
        cells = [(0, 0, w, h)]
    elif len(photos) == 2:
        cells = [(0, 0, w, h // 2), (0, h // 2, w, h)]
    elif len(photos) == 3:
        cells = [(0, 0, w, h // 2), (0, h // 2, w // 2, h), (w // 2, h // 2, w, h)]
    else:
        cells = [(0, 0, w // 2, h // 2), (w // 2, 0, w, h // 2), (0, h // 2, w // 2, h), (w // 2, h // 2, w, h)]
    canvas = Image.new("RGB", (w, h), (255, 255, 255))
    for photo, (x0, y0, x1, y1) in zip(photos, cells):
        with Image.open(photo) as source:
            canvas.paste(cover(source, None, (x1 - x0, y1 - y0)), (x0, y0))
    if len(photos) > 1:
        d = ImageDraw.Draw(canvas)
        for x0, y0, x1, y1 in cells:
            d.rectangle((x0, y0, x1 - 1, y1 - 1), outline=(255, 255, 255), width=4)
    page = finish(canvas, [title], st, 0.5, when)
    out.parent.mkdir(parents=True, exist_ok=True)
    page.save(out, "JPEG", quality=94)
    return out


def taken(photo: Path) -> Optional[date]:
    """The day the photo was taken, from its EXIF (photos sent as files keep it; compressed ones do not)."""
    try:
        with Image.open(photo) as img:
            exif = img.getexif()
            value = exif.get_ifd(0x8769).get(36867) or exif.get(306)
        return datetime.strptime(str(value)[:10], "%Y:%m:%d").date() if value else None
    except (OSError, ValueError, SyntaxError):
        return None


def plain_text(d: ImageDraw.ImageDraw, xy: tuple, text: str, font, fill: tuple) -> None:
    """One line in `font`, word by word when its space has ink (see Metrics.space_ink)."""
    x, y = xy
    if font.getmask(" ").getbbox() is None:
        d.text((x, y), text, font=font, fill=fill, anchor="ls")
        return
    gap = font.getlength("가") * 0.3
    for word in text.split(" "):
        if word:
            d.text((x, y), word, font=font, fill=fill, anchor="ls")
            x += font.getlength(word)
        x += gap


def sample_text(text: str) -> str:
    """The first line of `text` for a font sample: no stars, no emoji."""
    first = next((line for line in clean_lines(text)), "")
    first = EMOJI_RUN.sub("", first.replace("*", "")).strip()
    return first[:18] or "오늘 꽁밥 실화냐?! 1등 맛집"


def font_sheet(sample: str, out: Path, current: str = "", columns: int = 2) -> Path:
    """Every font writing `sample`, numbered like the buttons; the current one on yellow."""
    sample = sample_text(sample)
    cell_w, cell_h, pad, head = 780, 150, 24, 100
    rows = (len(fonts.ALL) + columns - 1) // columns
    canvas = Image.new("RGB", (columns * cell_w + 2 * pad, rows * cell_h + 2 * pad + head), (250, 250, 250))
    d = ImageDraw.Draw(canvas)
    plain_text(d, (pad + 20, pad + 60), "글씨체 고르기 · 아래 번호 버튼을 누르세요", fonts.load("pretendard", 44), (17, 17, 17))
    label = fonts.load("pretendard", 26)
    for i, f in enumerate(fonts.ALL):
        x = pad + (i % columns) * cell_w
        y = pad + head + (i // columns) * cell_h
        if f.key == current:
            d.rounded_rectangle((x + 6, y + 6, x + cell_w - 6, y + cell_h - 6), radius=18, fill=(255, 236, 150))
        plain_text(d, (x + 24, y + 42), f"{i + 1}. {f.name}", label, (120, 120, 120))
        size = round(58 * fonts.scale(f.key))
        font = fonts.load(f.key, size)
        while font.getlength(sample) > cell_w - 60 and size > 24:
            size -= 4
            font = fonts.load(f.key, size)
        plain_text(d, (x + 24, y + 118), sample, font, (17, 17, 17))
    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out, "JPEG", quality=90)
    return out


def sheet(images: list[Path], labels: list[str], out: Path, columns: int = 2) -> Path:
    """Several pages side by side with a label under each (the 🎨 choices)."""
    thumbs = [Image.open(p).convert("RGB") for p in images]
    tw = 520
    th = round(thumbs[0].height * tw / thumbs[0].width) if thumbs else 650
    rows = (len(thumbs) + columns - 1) // columns
    label_h = 70
    canvas = Image.new("RGB", (columns * (tw + 20) + 20, rows * (th + label_h + 20) + 20), (245, 245, 245))
    font = fonts.load("pretendard", 34)
    d = ImageDraw.Draw(canvas)
    for i, (thumb, label) in enumerate(zip(thumbs, labels)):
        x = 20 + (i % columns) * (tw + 20)
        y = 20 + (i // columns) * (th + label_h + 20)
        canvas.paste(thumb.resize((tw, th), Image.LANCZOS), (x, y))
        plain_text(d, (x + (tw - font.getlength(label)) / 2, y + th + label_h / 2 + 12), label, font, (17, 17, 17))
    canvas.save(out, "JPEG", quality=90)
    return out
