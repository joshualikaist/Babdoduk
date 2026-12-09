# -*- coding: utf-8 -*-
"""The looks of a photo post (docs/POST_EDIT.md, owner 2026-12-09: "글씨체 설정", "효과 맘대로", "기능 막 추가").

A style is a small dict. The owner's saved defaults (.local/post-edit/settings.json, set from the bot's
/font /style /tone /sign) come first, then what the owner asked for this post or page (through the model,
`clean` keeps only known values). Every value has a Korean label, for the buttons and the model.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Optional

from postedit import fonts

SIZES = {"s": 48, "m": 62, "l": 78, "xl": 96}
# fill, text colour, fill opacity (0-255), accent for *emphasis*
BOXES = {
    "white": ((255, 255, 255), (17, 17, 17), 255, (255, 45, 85)),
    "black": ((17, 17, 17), (255, 255, 255), 255, (255, 214, 10)),
    "yellow": ((255, 225, 77), (17, 17, 17), 255, (230, 0, 60)),
    "pink": ((255, 160, 190), (17, 17, 17), 255, (200, 0, 70)),
    "mint": ((165, 240, 210), (17, 17, 17), 255, (0, 120, 90)),
    "sky": ((150, 210, 255), (17, 17, 17), 255, (0, 80, 180)),
    "red": ((255, 59, 48), (255, 255, 255), 255, (255, 230, 0)),
    "glass": ((255, 255, 255), (17, 17, 17), 185, (255, 45, 85)),
    "dark": ((0, 0, 0), (255, 255, 255), 140, (255, 214, 10)),
    "none": (None, (255, 255, 255), 0, (255, 214, 10)),
}
TEXT_COLORS = {"black": (17, 17, 17), "white": (255, 255, 255), "yellow": (255, 214, 10), "red": (255, 45, 60),
               "pink": (255, 110, 170), "blue": (40, 120, 255), "green": (30, 180, 100), "orange": (255, 140, 0)}
SHAPES = ("square", "round")
MODES = ("block", "line")
ALIGNS = ("center", "left", "right")
FILTERS = ("none", "warm", "cool", "bw", "film", "vivid", "bright", "fade", "vintage")
EFFECTS = ("shadow", "outline", "neon", "tilt", "grain", "vignette")
RATIOS = {"4:5": (1080, 1350), "1:1": (1080, 1080), "9:16": (1080, 1920)}
RATIO_CODES = {"45": "4:5", "11": "1:1", "916": "9:16"}     # ":" cannot go in a button's data
# How each tone writes (for the model); "그대로" keeps the owner's words letter for letter.
TONE_RULES = {
    "킹받는": "킹받는 느낌의 반말 일기체. 짧게 끊고 느낌표·물음표를 넉넉히 (!!, ?!, .., ㅋㅋ). 주인 말을 살리면서 맛만 더한다.",
    "밈": "요즘 유행어와 밈 말투를 적극적으로 (아래 유행 정리에서 어울리는 것만 골라). 반말, 짧고 리듬감 있게. 억지로 우겨넣지는 마라.",
    "감성": "차분한 감성 일기체. 짧은 문장, 느낌표는 아끼고 마침표나 말줄임표. 여백이 있는 말투.",
    "담백": "꾸밈 없이 짧고 깔끔하게. 있는 그대로 말하듯, 느낌표는 많아야 하나.",
    "귀여운": "귀엽고 발랄한 말투. 물결(~), 의성어·의태어, 귀여운 어미(~했당, ~임) 정도.",
    "시크": "무심하게 툭 던지는 말투. 아주 짧게, 마침표로 끝낸다. 느낌표 없음.",
    "그대로": "주인 멘트의 글자를 한 글자도 바꾸지 마라 (상자 나누기, 위치, 자르기만 정한다).",
}
TONES = tuple(TONE_RULES)
TONE_EXAMPLES = {"킹받는": "버스 또 잘못 탐?! 아니 진짜 킹받네!!", "밈": "이 정도면 거의 국룰 아님? 맛도리 그 자체",
                 "감성": "오늘은 조금 천천히 걸었다.", "담백": "오늘 점심은 라멘.", "귀여운": "라멘 먹고 기분 쪼아졌당~",
                 "시크": "라멘. 끝.", "그대로": "(쓰신 말 그대로)"}

LABELS = {
    "size": {"s": "작게", "m": "보통", "l": "크게", "xl": "아주 크게"},
    "box": {"white": "흰 상자", "black": "검은 상자", "yellow": "노랑", "pink": "분홍", "mint": "민트", "sky": "하늘",
            "red": "빨강", "glass": "반투명 흰", "dark": "반투명 검정", "none": "상자 없음"},
    "shape": {"square": "네모", "round": "둥글게"},
    "mode": {"block": "묶음 상자", "line": "줄마다 상자"},
    "align": {"center": "가운데", "left": "왼쪽", "right": "오른쪽"},
    "filter": {"none": "필터 없음", "warm": "따뜻하게", "cool": "차갑게", "bw": "흑백", "film": "필름",
               "vivid": "선명하게", "bright": "밝게", "fade": "바랜 느낌", "vintage": "빈티지"},
    "effects": {"shadow": "그림자", "outline": "글씨 테두리", "neon": "네온", "tilt": "살짝 기울이기",
                "grain": "필름 입자", "vignette": "가장자리 어둡게"},
    "ratio": {"4:5": "게시물 4:5", "1:1": "정사각형", "9:16": "스토리 9:16"},
    "text": {"black": "검정", "white": "흰색", "yellow": "노랑", "red": "빨강", "pink": "분홍", "blue": "파랑",
             "green": "초록", "orange": "주황"},
}

DEFAULTS = {"font": fonts.DEFAULT, "size": "m", "box": "white", "shape": "square", "mode": "block",
            "align": "center", "filter": "none", "effects": [], "datestamp": False, "ratio": "4:5",
            "watermark": "", "tone": "킹받는", "text": ""}

# "🎨 다른 스타일": ready-made looks to try on the first page.
PRESETS = (
    {"name": "깔끔 흰 상자", "font": "pretendard", "box": "white", "shape": "square", "mode": "block", "filter": "none", "effects": []},
    {"name": "노랑 줄마다", "font": "jalnan", "box": "yellow", "shape": "round", "mode": "line", "filter": "vivid", "effects": []},
    {"name": "손글씨 필름", "font": "kyobo", "box": "none", "shape": "square", "mode": "block", "filter": "film",
     "effects": ["outline", "grain"], "datestamp": True},
    {"name": "네온 밤", "font": "gmarket", "box": "dark", "shape": "round", "mode": "block", "filter": "cool",
     "effects": ["neon", "vignette"]},
    {"name": "감성 바탕", "font": "gowunbatang", "box": "glass", "shape": "round", "mode": "block", "filter": "fade", "effects": []},
    {"name": "귀여운 분홍", "font": "ssurround", "box": "pink", "shape": "round", "mode": "line", "filter": "warm",
     "effects": ["tilt"]},
)


def clean(style) -> dict:
    """Only known keys with known values (fonts by key, number or Korean name)."""
    if not isinstance(style, dict):
        return {}
    out = {}
    font = fonts.resolve(style.get("font")) if "font" in style else None
    if font:
        out["font"] = font
    for key, allowed in (("size", SIZES), ("box", BOXES), ("shape", SHAPES), ("mode", MODES), ("align", ALIGNS),
                         ("filter", FILTERS), ("ratio", RATIOS), ("text", TEXT_COLORS), ("tone", TONES)):
        if style.get(key) in allowed:
            out[key] = style[key]
    if style.get("text") == "":
        out["text"] = ""
    if isinstance(style.get("effects"), list):
        out["effects"] = [e for e in dict.fromkeys(style["effects"]) if e in EFFECTS]
    if isinstance(style.get("datestamp"), bool):
        out["datestamp"] = style["datestamp"]
    if isinstance(style.get("watermark"), str):
        out["watermark"] = style["watermark"].strip()[:30]
    return out


def merge(*styles) -> dict:
    out = dict(DEFAULTS)
    for style in styles:
        out.update(clean(style))
    return out


def settings_path(root: Path) -> Path:
    """`root` is .local/post-edit (the jobs' folder)."""
    return Path(root) / "settings.json"


def load_settings(root: Path) -> dict:
    try:
        return clean(json.loads(settings_path(root).read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return {}


def save_setting(root: Path, key: str, value) -> dict:
    """One saved default (a list value of "effects" toggles the effect). Returns the new settings."""
    current = load_settings(root)
    if key == "effects":
        effects = list(current.get("effects") or [])
        effects = [e for e in effects if e != value] if value in effects else effects + [value]
        update = {"effects": effects}
    else:
        update = {key: value}
    new = clean(current | update)
    if key == "text" and value == "":
        new["text"] = ""
    Path(root).mkdir(mode=0o700, parents=True, exist_ok=True)
    tmp = settings_path(root).with_suffix(".tmp")
    tmp.write_text(json.dumps(new, ensure_ascii=False), encoding="utf-8")
    os.chmod(tmp, 0o600)
    os.replace(tmp, settings_path(root))
    return new


def describe(style: dict) -> str:
    """The saved look in one Korean paragraph (for /style)."""
    s = merge(style)
    font = fonts.BY_KEY.get(s["font"], fonts.SYSTEM_FONT)
    effects = ", ".join(LABELS["effects"][e] for e in s["effects"]) or "없음"
    rows = [f"글씨체: {fonts.number(font.key)}. {font.name}", f"글씨 크기: {LABELS['size'][s['size']]}",
            f"상자: {LABELS['box'][s['box']]} · {LABELS['shape'][s['shape']]} · {LABELS['mode'][s['mode']]}",
            f"정렬: {LABELS['align'][s['align']]}", f"필터: {LABELS['filter'][s['filter']]}", f"효과: {effects}",
            f"날짜 도장: {'켬' if s['datestamp'] else '끔'}", f"비율: {LABELS['ratio'][s['ratio']]}",
            f"말투: {s['tone']}", f"서명: {s['watermark'] or '없음'}"]
    return "\n".join(rows)


def catalog() -> str:
    """Every option with its label, for the model's prompt."""
    lines = ["글씨체(font, 번호나 키): " + ", ".join(f"{fonts.number(f.key)}={f.key}({f.name},{f.group})" for f in fonts.ALL)]
    for key in ("size", "box", "shape", "mode", "align", "filter", "effects", "ratio", "text"):
        lines.append(f"{key}: " + ", ".join(f"{v}({label})" for v, label in LABELS[key].items()))
    lines.append("datestamp: true/false (사진 구석에 필름 카메라 날짜 도장)")
    lines.append(f"tone: {', '.join(TONES)}")
    return "\n".join(lines)


# --- orders in brackets ("편집 라멘 맛집 [노랑 상자, 손글씨, 네온]") -----------------------------------------
ORDER = re.compile(r"[\[［]([^\]］\n]{1,80})[\]］]")
FONT_ALIASES = {"손글씨": "kyobo", "잘난": "jalnan", "지마켓": "gmarket", "g마켓": "gmarket", "명조": "nanummyeongjo",
                "궁서": "nanummyeongjo", "바탕": "gowunbatang", "고딕": "pretendard", "메이플": "maple", "도현": "dohyeon",
                "주아": "jua", "베이글": "bagel", "써라운드": "ssurround", "카페24": "ssurround", "독도": "dokdo",
                "검은고딕": "blackhan", "본고딕": "noto", "원스토어": "onepop", "팝": "onepop", "에스코어": "scoredream"}
COLOR_WORDS = (("흰|하얀|화이트", "white"), ("검은|검정|까만|블랙", "black"), ("노랑|노란|옐로", "yellow"),
               ("분홍|핑크", "pink"), ("민트", "mint"), ("하늘|파란|파랑|블루", "sky"), ("빨강|빨간|레드", "red"),
               ("초록|녹색|그린", "green"), ("주황|오렌지", "orange"))
WORDS = (
    (r"아주\s*크게|엄청\s*크게|왕\s*크게|제일\s*크게|최대로", "size", "xl"), (r"크게", "size", "l"),
    (r"작게", "size", "s"), (r"보통\s*크기", "size", "m"),
    (r"반투명\s*(흰|하얀)", "box", "glass"), (r"반투명\s*(검|까만)|어두운\s*상자", "box", "dark"),
    (r"상자\s*(없|빼)|박스\s*(없|빼)|글씨만", "box", "none"),
    (r"둥글|둥근|라운드", "shape", "round"), (r"네모|각진", "shape", "square"),
    (r"줄마다|한\s*줄씩|줄별", "mode", "line"), (r"묶음|한\s*상자", "mode", "block"),
    (r"왼쪽", "align", "left"), (r"오른쪽", "align", "right"), (r"가운데", "align", "center"),
    (r"흑백", "filter", "bw"), (r"필름", "filter", "film"), (r"빈티지|옛날\s*사진", "filter", "vintage"),
    (r"따뜻|웜톤", "filter", "warm"), (r"차갑|차가운|쿨톤", "filter", "cool"), (r"선명|쨍", "filter", "vivid"),
    (r"밝게|화사", "filter", "bright"), (r"바랜|물\s*빠진", "filter", "fade"), (r"필터\s*(없|빼)|원래\s*색", "filter", "none"),
    (r"스토리", "ratio", "9:16"), (r"정사각|1:1", "ratio", "1:1"), (r"4:5", "ratio", "4:5"),
    (r"날짜\s*(빼|없|지워)", "datestamp", False), (r"날짜", "datestamp", True),
    (r"원문\s*그대로|그대로", "tone", "그대로"), (r"킹받", "tone", "킹받는"), (r"밈", "tone", "밈"), (r"감성", "tone", "감성"),
    (r"담백", "tone", "담백"), (r"귀엽|귀여운|깜찍", "tone", "귀여운"), (r"시크|무심", "tone", "시크"),
)
EFFECT_WORDS = (("그림자", "shadow"), ("테두리|외곽선", "outline"), ("네온|빛나", "neon"), ("기울|삐뚤", "tilt"),
                ("입자|노이즈|그레인|자글", "grain"), ("비네팅|가장자리|모서리", "vignette"))


def orders(text: str) -> tuple[str, list[str]]:
    """The words without their [bracketed] orders, and the orders."""
    found = [o.strip() for o in ORDER.findall(text or "") if o.strip()]
    rest = ORDER.sub("", text or "")
    rest = "\n".join(re.sub(r"[ \t]{2,}", " ", line).strip() for line in rest.split("\n"))
    return rest.strip(), found


def parse_order(text: str, base: Optional[dict] = None) -> dict:
    """What the owner's bracketed orders ask for, in style values (the model may refine it). Effects are
    turned on or, with 빼/없/끄, off from `base`."""
    out: dict = {}
    text = (text or "").lower()
    compact = text.replace(" ", "")
    numbered = re.search(r"(\d{1,2})\s*번?\s*(?:글씨체|폰트)|(?:글씨체|폰트)\s*(\d{1,2})", text)
    font = fonts.resolve(next(g for g in numbered.groups() if g)) if numbered else None
    if not font:
        for f in sorted(fonts.ALL, key=lambda f: -len(f.name)):
            name = f.name.replace(" ", "").split("(")[0].lower()
            if len(name) >= 2 and name in compact:
                font = f.key
                break
    if not font:
        font = next((key for alias, key in sorted(FONT_ALIASES.items(), key=lambda a: -len(a[0])) if alias in compact), None)
    if font:
        out["font"] = font
    for words, colour in COLOR_WORDS:            # "노란 글씨" is the text, "노란 상자" or a bare colour the box
        for match in re.finditer(rf"({words})\s*(?:색\s*)?(글씨|글자|상자|박스)?", text):
            if match.group(2) in ("글씨", "글자"):
                out.setdefault("text", colour)
            elif colour in BOXES and "반투명" not in text[max(0, match.start() - 4):match.start()]:
                out.setdefault("box", colour)
    for pattern, key, value in WORDS:
        if key not in out and re.search(pattern, text):
            out[key] = value
    effects = list(merge(base or {})["effects"])
    for words, effect in EFFECT_WORDS:
        for match in re.finditer(rf"({words})\s*(효과|넣어|넣고|추가)?\s*(빼|없|끄|지워)?", text):
            if match.group(3) and effect in effects:
                effects.remove(effect)
            elif not match.group(3) and effect not in effects:
                effects.append(effect)
    if effects != list(merge(base or {})["effects"]):
        out["effects"] = effects
    return clean(out)


# --- the bot's buttons ---------------------------------------------------------------------------------
BOX_BUTTONS = {"white": "⬜ 흰", "black": "⬛ 검정", "yellow": "🟨 노랑", "pink": "🩷 분홍", "mint": "🟩 민트",
               "sky": "🟦 하늘", "red": "🟥 빨강", "glass": "🔲 반투명 흰", "dark": "🔳 반투명 검정", "none": "✖️ 상자 없음"}


def _button(label: str, data: str, on: bool = False) -> dict:
    return {"text": ("✅ " if on else "") + label, "callback_data": data}


def style_keyboard(settings: dict, job: str = "") -> dict:
    """The /style panel: every look as a button, the saved ones ticked."""
    s = merge(settings)
    rows = [[_button(LABELS["size"][k], f"ps:size:{k}", s["size"] == k) for k in SIZES]]
    boxes = list(BOXES)
    rows += [[_button(BOX_BUTTONS[k], f"ps:box:{k}", s["box"] == k) for k in part] for part in (boxes[:5], boxes[5:])]
    rows.append([_button(LABELS["shape"][k], f"ps:shape:{k}", s["shape"] == k) for k in SHAPES]
                + [_button(LABELS["mode"][k], f"ps:mode:{k}", s["mode"] == k) for k in MODES])
    rows.append([_button(LABELS["align"][k], f"ps:align:{k}", s["align"] == k) for k in ALIGNS])
    rows += [[_button(LABELS["filter"][k], f"ps:filter:{k}", s["filter"] == k) for k in part]
             for part in (FILTERS[:5], FILTERS[5:])]
    rows += [[_button(LABELS["effects"][k], f"ps:effects:{k}", k in s["effects"]) for k in part]
             for part in (EFFECTS[:3], EFFECTS[3:])]
    rows.append([_button("날짜 도장", f"ps:datestamp:{'off' if s['datestamp'] else 'on'}", s["datestamp"])]
                + [_button(LABELS["ratio"][r], f"ps:ratio:{code}", s["ratio"] == r) for code, r in RATIO_CODES.items()])
    rows.append([_button("🎨 글씨 색", "ps:textmenu:1"), _button("↺ 처음 설정으로", "ps:reset:all")])
    if job:
        rows.append([_button("🔁 방금 게시물에 적용", f"pv:restyle:{job}")])
    return {"inline_keyboard": rows}


def text_keyboard(settings: dict) -> dict:
    s = merge(settings)
    colours = [("", "상자에 맞게")] + [(k, v) for k, v in LABELS["text"].items()]
    rows = [[_button(label, f"ps:text:{k or 'auto'}", s["text"] == k) for k, label in colours[i:i + 3]]
            for i in range(0, len(colours), 3)]
    rows.append([_button("⬅️ 꾸미기로", "ps:back:1")])
    return {"inline_keyboard": rows}


def tone_keyboard(settings: dict, job: str = "") -> dict:
    s = merge(settings)
    rows = [[_button(t, f"ps:tone:{t}", s["tone"] == t) for t in TONES[i:i + 3]] for i in range(0, len(TONES), 3)]
    if job:
        rows.append([_button("🔁 방금 게시물 멘트 이 말투로 다시", f"pv:retone:{job}")])
    return {"inline_keyboard": rows}


def font_keyboard(current: str, prefix: str = "ps:font:", job: str = "") -> dict:
    """Numbered buttons, seven to a row; `prefix` "pv:font:" picks for one post (its job name after)."""
    keys = [f.key for f in fonts.ALL]
    def data(i, key):
        return f"{prefix}{i}:{job}" if job else f"{prefix}{key}"
    rows = [[_button(str(i), data(i, k), k == current) for i, k in enumerate(keys[n:n + 7], n + 1)]
            for n in range(0, len(keys), 7)]
    return {"inline_keyboard": rows}


def tone_text(settings: dict) -> str:
    s = merge(settings)
    rows = [f"🗣 지금 말투: {s['tone']}", ""]
    rows += [f"• {t}: {TONE_EXAMPLES[t]}" for t in TONES]
    rows += ["", "버튼을 누르면 다음 게시물부터 그 말투로 써요.", "한 게시물만 바꾸려면 편집 멘트 끝에 [감성]처럼 써 주세요."]
    return "\n".join(rows)


def setting_value(key: str, value: str):
    """A button's value in the settings' own terms (None when it is not one)."""
    if key == "ratio":
        return RATIO_CODES.get(value)
    if key == "datestamp":
        return {"on": True, "off": False}.get(value)
    if key == "text":
        return "" if value == "auto" else (value if value in TEXT_COLORS else None)
    if key == "font":
        return fonts.resolve(value)
    allowed = {"size": SIZES, "box": BOXES, "shape": SHAPES, "mode": MODES, "align": ALIGNS, "filter": FILTERS,
               "effects": EFFECTS, "tone": TONES}.get(key, ())
    return value if value in allowed else None


def reset_settings(root: Path, keep: tuple = ("watermark",)) -> dict:
    """Back to the first look (the signature stays unless asked)."""
    current = load_settings(root)
    new = {k: v for k, v in current.items() if k in keep}
    Path(root).mkdir(mode=0o700, parents=True, exist_ok=True)
    tmp = settings_path(root).with_suffix(".tmp")
    tmp.write_text(json.dumps(new, ensure_ascii=False), encoding="utf-8")
    os.chmod(tmp, 0o600)
    os.replace(tmp, settings_path(root))
    return new

