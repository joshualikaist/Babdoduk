# -*- coding: utf-8 -*-
"""Draw one Instagram post (1080x1350, 4:5): the owner's photo, cropped and only lightly levelled (never
redrawn, no background or effect), with the words in plain white or black boxes like the text tool of
the Instagram app (owner 2026-12-09: "사진에 흰색 검은색 박스 만들고 그 위에 글씨"). docs/POST_EDIT.md."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageOps

W, H = 1080, 1350
FONT = "/usr/share/fonts/opentype/noto/NotoSansCJK-Medium.ttc"
FONT_INDEX = 1          # the Korean face of the collection
SIZE = 46
LINE_GAP = 6            # between lines inside one box
PAD_X, PAD_Y = 18, 9
BLOCK_GAP = 34          # between boxes
MAX_TEXT_W = int(W * 0.84)
STYLES = {"white": ("white", "black"), "black": ("black", "white")}
# The font has no emoji: they would come out as empty squares.
NO_GLYPH = re.compile("[\U0001F000-\U0001FFFF☀-➿️‍⃣]")


def cover(img: Image.Image, focus: Optional[tuple] = None) -> Image.Image:
    """Fill 4:5. `focus` is the subject's centre (0..1 of the photo, from the model): it stays in the frame;
    without it the crop is centred, a little above the middle (faces and food usually sit there)."""
    img = ImageOps.exif_transpose(img).convert("RGB")
    scale = max(W / img.width, H / img.height)
    img = img.resize((max(W, round(img.width * scale)), max(H, round(img.height * scale))), Image.LANCZOS)
    if focus:
        x = min(max(0, round(focus[0] * img.width - W / 2)), img.width - W)
        y = min(max(0, round(focus[1] * img.height - H / 2)), img.height - H)
    else:
        x, y = (img.width - W) // 2, int((img.height - H) * 0.4)
    return img.crop((x, y, x + W, y + H))


def touch(img: Image.Image) -> Image.Image:
    """Half-strength auto levels and a hair of contrast: what a person does with the phone's edit slider."""
    levelled = ImageOps.autocontrast(img, cutoff=0.5)
    return ImageEnhance.Contrast(Image.blend(img, levelled, 0.5)).enhance(1.04)


def clean(text: str) -> str:
    return re.sub(r"[ \t]+", " ", NO_GLYPH.sub("", text or "")).strip()


def wrap(text: str, font, draw) -> list[str]:
    """The owner's own line breaks, then breaks at spaces (or inside a word too long for one line)."""
    out = []
    for raw in text.split("\n"):
        line = ""
        for word in raw.strip().split(" "):
            cand = f"{line} {word}".strip()
            if not line or draw.textlength(cand, font=font) <= MAX_TEXT_W:
                line = cand
            else:
                out.append(line)
                line = word
            while draw.textlength(line, font=font) > MAX_TEXT_W:
                cut = len(line) - 1
                while cut > 1 and draw.textlength(line[:cut], font=font) > MAX_TEXT_W:
                    cut -= 1
                out.append(line[:cut])
                line = line[cut:]
        if line:
            out.append(line)
    return out


def render(photo: Path, blocks: list[str], style: str, at: float, out: Path, focus: Optional[tuple] = None) -> Path:
    with Image.open(photo) as source:
        img = touch(cover(source, focus))
    draw = ImageDraw.Draw(img)
    font = ImageFont.truetype(FONT, SIZE, index=FONT_INDEX)
    ascent, descent = font.getmetrics()
    lh = ascent + descent
    bg, fg = STYLES.get(style, STYLES["white"])

    laid = []
    for block in blocks:
        lines = wrap(clean(block), font, draw)
        if lines:
            w = max(draw.textlength(l, font=font) for l in lines) + 2 * PAD_X
            laid.append((lines, w, len(lines) * lh + (len(lines) - 1) * LINE_GAP + 2 * PAD_Y))
    if laid:
        total = sum(h for _, _, h in laid) + BLOCK_GAP * (len(laid) - 1)
        y = max(60, min(int(H * at - total / 2), H - 60 - total))
        for lines, w, h in laid:
            x0 = int((W - w) / 2)
            draw.rectangle((x0, y, x0 + w, y + h), fill=bg)
            ty = y + PAD_Y
            for line in lines:
                draw.text(((W - draw.textlength(line, font=font)) / 2, ty), line, font=font, fill=fg)
                ty += lh + LINE_GAP
            y += h + BLOCK_GAP
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, "JPEG", quality=93)
    return out
