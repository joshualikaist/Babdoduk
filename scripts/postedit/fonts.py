# -*- coding: utf-8 -*-
"""The fonts of the photo posts (docs/POST_EDIT.md, owner 2026-12-09: "글씨체 설정할 수 있게").

Free Korean fonts that allow use in published images: SIL Open Font License, or the makers' own free
licences that allow commercial use. Each file is fetched once from the pinned address, checked against its
SHA-256 and kept in FONT_DIR (outside the repository). A font that is not installed falls back to the
system Noto Sans CJK, so drawing never fails for want of a font.

    python scripts/postedit/fonts.py install     # fetch every missing font
    python scripts/postedit/fonts.py list
"""
from __future__ import annotations

import hashlib
import os
import sys
import urllib.request
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Callable, Optional

from PIL import ImageFont, features

FONT_DIR = Path(os.environ.get("BABDODUK_FONTS", str(Path.home() / ".local/share/babdoduk/fonts")))
SYSTEM = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
SYSTEM_INDEX = 1                      # the Korean face of the collection
EMOJI = "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"
EMOJI_SIZE = 109                      # the only size of its colour bitmaps
DEFAULT = "pretendard"
MAX_BYTES = 20_000_000


@dataclass(frozen=True)
class Font:
    key: str
    name: str
    group: str
    file: str
    url: str
    sha256: str
    license: str


FONTS = (
    Font("pretendard", "프리텐다드", "깔끔", "Pretendard-ExtraBold.otf",
         "https://cdn.jsdelivr.net/npm/pretendard@1.3.9/dist/public/static/Pretendard-ExtraBold.otf",
         "c35fe941b7568d52a96010561540e47f9d3948dfde66ba25bc1908233e0a40cd", "OFL"),
    Font("gmarket", "G마켓 산스", "깔끔", "GmarketSansBold.woff",
         "https://cdn.jsdelivr.net/gh/projectnoonnu/noonfonts_2001@1.1/GmarketSansBold.woff",
         "c9f30fc9cb858a716c07da51c5817e90c27bd7387016a2047a8b02b02fb4040d", "G마켓 무료 폰트 (상업 이용 가능)"),
    Font("scoredream", "에스코어 드림", "깔끔", "S-CoreDream-6Bold.woff",
         "https://cdn.jsdelivr.net/gh/projectnoonnu/noonfonts_six@1.2/S-CoreDream-6Bold.woff",
         "e313ad29b71c447983886f038d272d4b3cdaab02ea61770fc5cc85899d103bd7", "에스코어 무료 폰트 (상업 이용 가능)"),
    Font("nanumgothic", "나눔고딕", "깔끔", "NanumGothic-ExtraBold.ttf",
         "https://cdn.jsdelivr.net/gh/google/fonts@main/ofl/nanumgothic/NanumGothic-ExtraBold.ttf",
         "5c4568e5295a8c52bc30e7efa1ea6d2de43556268ef42daba93540a1ece691ae", "OFL"),
    Font("gowundodum", "고운돋움", "깔끔", "GowunDodum-Regular.ttf",
         "https://cdn.jsdelivr.net/gh/google/fonts@main/ofl/gowundodum/GowunDodum-Regular.ttf",
         "a6e457933227483a11758fd0947bc74422a106d46f0bf057fdaa5af94a30067d", "OFL"),
    Font("jalnan", "여기어때 잘난체", "임팩트", "JalnanOTF00.woff",
         "https://cdn.jsdelivr.net/gh/projectnoonnu/noonfonts_four@1.2/JalnanOTF00.woff",
         "46fc3434dbd3b616859b3c459aac52b60aa944f51c4860447437d1243a57da26", "여기어때 무료 폰트 (상업 이용 가능)"),
    Font("blackhan", "검은고딕", "임팩트", "BlackHanSans-Regular.ttf",
         "https://cdn.jsdelivr.net/gh/google/fonts@main/ofl/blackhansans/BlackHanSans-Regular.ttf",
         "31960809284026681774a8e52dc19ebcad26cf69b0ad9d560f288296fbb52739", "OFL"),
    Font("dohyeon", "도현체", "임팩트", "DoHyeon-Regular.ttf",
         "https://cdn.jsdelivr.net/gh/google/fonts@main/ofl/dohyeon/DoHyeon-Regular.ttf",
         "35644be7f28e0a68a447b1f7af351dcde5674b870f24f7b5f43e26d00b4ab653", "OFL"),
    Font("bagel", "베이글팻원", "임팩트", "BagelFatOne-Regular.ttf",
         "https://cdn.jsdelivr.net/gh/google/fonts@main/ofl/bagelfatone/BagelFatOne-Regular.ttf",
         "9286944032c5a9b20ad70940105417beae14013e0b4f5fc292425afdc4330245", "OFL"),
    Font("gasoek", "가석원", "임팩트", "GasoekOne-Regular.ttf",
         "https://cdn.jsdelivr.net/gh/google/fonts@main/ofl/gasoekone/GasoekOne-Regular.ttf",
         "73a6b8e0d12a56f0a070f19b44a93ae050f98eb926da5d2a7c8d6db92bd8d9c3", "OFL"),
    Font("ssurround", "카페24 써라운드", "귀여움", "Cafe24Ssurround.woff",
         "https://cdn.jsdelivr.net/gh/projectnoonnu/noonfonts_2105_2@1.0/Cafe24Ssurround.woff",
         "a23ffb04c098fba24e3e96186a9d5e4c3b9ba9b34ab0b3b91bddd9d313c6d39b", "카페24 무료 폰트 (상업 이용 가능)"),
    Font("jua", "주아체", "귀여움", "Jua-Regular.ttf",
         "https://cdn.jsdelivr.net/gh/google/fonts@main/ofl/jua/Jua-Regular.ttf",
         "769677aef240bfc3b9965f2b50748075bff885e6c6992fc591a3fb268279f898", "OFL"),
    Font("onepop", "원스토어 모바일POP", "귀여움", "ONE-Mobile-POP.woff",
         "https://cdn.jsdelivr.net/gh/projectnoonnu/noonfonts_2105_2@1.0/ONE-Mobile-POP.woff",
         "f4bee0ae05bb506744f7eda3d0ce1305f701a8dcd350f25088351fef2d1bfd48", "원스토어 무료 폰트 (상업 이용 가능)"),
    Font("maple", "메이플스토리", "귀여움", "MaplestoryOTFBold.woff",
         "https://cdn.jsdelivr.net/gh/projectnoonnu/noonfonts_20-04@2.1/MaplestoryOTFBold.woff",
         "5e0926d4042b0235d23b56917753e548c6fe59d2db045725aff9e46b0709027a", "넥슨 무료 폰트 (상업 이용 가능)"),
    Font("dongle", "동글", "귀여움", "Dongle-Bold.ttf",
         "https://cdn.jsdelivr.net/gh/google/fonts@main/ofl/dongle/Dongle-Bold.ttf",
         "944c498c0d1a1832ab36f173b1b3aa5ae77b2a914e00c4d79e05338fae36472d", "OFL"),
    Font("kyobo", "교보 손글씨", "손글씨", "KyoboHand.woff",
         "https://cdn.jsdelivr.net/gh/projectnoonnu/noonfonts_20-04@1.0/KyoboHand.woff",
         "b27085e90c97f940e1c4e0ac88d3e759f722bf77c9cf3cac970763c29f6b53c4", "교보문고 무료 폰트 (상업 이용 가능)"),
    Font("nanumpen", "나눔손글씨 펜", "손글씨", "NanumPenScript-Regular.ttf",
         "https://cdn.jsdelivr.net/gh/google/fonts@main/ofl/nanumpenscript/NanumPenScript-Regular.ttf",
         "6f0d1ab29c7894010dc88831fb7a0a51edb79136e450344183de5b1a8b52bd43", "OFL"),
    Font("gaegu", "개구", "손글씨", "Gaegu-Bold.ttf",
         "https://cdn.jsdelivr.net/gh/google/fonts@main/ofl/gaegu/Gaegu-Bold.ttf",
         "cc38a4af9506a45254d1ce07c589ec473d9e5f0be319e5a77b17c214903f8c1c", "OFL"),
    Font("gamja", "감자꽃", "손글씨", "GamjaFlower-Regular.ttf",
         "https://cdn.jsdelivr.net/gh/google/fonts@main/ofl/gamjaflower/GamjaFlower-Regular.ttf",
         "ece32819ed58536355a49a095b0cdfdd3b8ef9081c5ed9ca1cef8f5d999ae1ac", "OFL"),
    Font("himelody", "하이멜로디", "손글씨", "HiMelody-Regular.ttf",
         "https://cdn.jsdelivr.net/gh/google/fonts@main/ofl/himelody/HiMelody-Regular.ttf",
         "360d2c0a880918aa48328d1d9219f5390788d09a1c9353e12b471de018673ae6", "OFL"),
    Font("poorstory", "푸어스토리", "손글씨", "PoorStory-Regular.ttf",
         "https://cdn.jsdelivr.net/gh/google/fonts@main/ofl/poorstory/PoorStory-Regular.ttf",
         "831ab87f7b5463f9cd83ac249bf386816f3a478f1d226427c88cac907adb7ee2", "OFL"),
    Font("singleday", "싱글데이", "손글씨", "SingleDay-Regular.ttf",
         "https://cdn.jsdelivr.net/gh/google/fonts@main/ofl/singleday/SingleDay-Regular.ttf",
         "716ff67a4b0675b35c26d60a4bb83173f7d153ab754474ed36c3369593ca1ca8", "OFL"),
    Font("dokdo", "동해독도", "손글씨", "EastSeaDokdo-Regular.ttf",
         "https://cdn.jsdelivr.net/gh/google/fonts@main/ofl/eastseadokdo/EastSeaDokdo-Regular.ttf",
         "8cebb39d375134fdbcedef9bf4ec4f6c3f02c39ed0aacd6e83f7a0f435e593b2", "OFL"),
    Font("gowunbatang", "고운바탕", "감성", "GowunBatang-Bold.ttf",
         "https://cdn.jsdelivr.net/gh/google/fonts@main/ofl/gowunbatang/GowunBatang-Bold.ttf",
         "dbfcaa646e5831e7478524924f02906f550285a5050699b4e38c9950b3ec4b94", "OFL"),
    Font("nanummyeongjo", "나눔명조", "감성", "NanumMyeongjo-ExtraBold.ttf",
         "https://cdn.jsdelivr.net/gh/google/fonts@main/ofl/nanummyeongjo/NanumMyeongjo-ExtraBold.ttf",
         "60c0077fce069ba90ae97c0a3679f6eb3712e0ca637bdd0c15b72d335ec46db7", "OFL"),
    Font("yeonsung", "연성체", "감성", "YeonSung-Regular.ttf",
         "https://cdn.jsdelivr.net/gh/google/fonts@main/ofl/yeonsung/YeonSung-Regular.ttf",
         "49ac2a11009f5f58307d377911eb45d210cf4c1d379d9eca38fb4cdad5491ef6", "OFL"),
    Font("orbit", "오르빛", "감성", "Orbit-Regular.ttf",
         "https://cdn.jsdelivr.net/gh/google/fonts@main/ofl/orbit/Orbit-Regular.ttf",
         "5d0206fb0a9e3eeac51aff8d4a6dbb7613d63fc435f1a51f96dc35cefb5f9f87", "OFL"),
)
DATE_FONT = Font("dseg7", "날짜 도장", "도장", "DSEG7Classic-Bold.ttf",
                 "https://cdn.jsdelivr.net/npm/dseg@0.46.0/fonts/DSEG7-Classic/DSEG7Classic-Bold.ttf",
                 "d16181c4eeae29e695ca547ee9be437d01d4909ac1f8f349f04176dc6858873b", "OFL")

SYSTEM_FONT = Font("noto", "본고딕 (처음 글씨체)", "깔끔", "", "", "", "OFL (시스템)")
ALL = FONTS + (SYSTEM_FONT,)
BY_KEY = {f.key: f for f in ALL}


def number(key: str) -> int:
    """The font's number in the owner's list (1-based)."""
    return next((i for i, f in enumerate(ALL, 1) if f.key == key), 0)


def resolve(value) -> Optional[str]:
    """A font key from a key, a list number or the Korean name (spaces ignored); None when unknown."""
    text = str(value or "").strip()
    if text in BY_KEY:
        return text
    if text.isdigit() and 1 <= int(text) <= len(ALL):
        return ALL[int(text) - 1].key
    plain = text.replace(" ", "")
    for f in ALL:
        if plain and (plain == f.name.replace(" ", "") or plain in f.name.replace(" ", "").split("(")[0]):
            return f.key
    return None


def path(key: str) -> Optional[Path]:
    font = BY_KEY.get(key)
    if not font or not font.file:
        return None
    candidate = FONT_DIR / font.file
    return candidate if candidate.is_file() else None


def engine():
    """Raqm (proper Hangul and emoji shaping) where Pillow has it, else the basic layout."""
    return ImageFont.Layout.RAQM if features.check_feature("raqm") else ImageFont.Layout.BASIC


@lru_cache(maxsize=128)
def load(key: str, size: int) -> ImageFont.FreeTypeFont:
    """The font at `size`; the system font when it is not installed (or unreadable); Pillow's own font
    where neither exists (a test machine without Korean fonts: boxes still come out, glyphs as blanks)."""
    for candidate, index in ((path(key), 0), (Path(SYSTEM), SYSTEM_INDEX)):
        if candidate and candidate.is_file():
            try:
                return ImageFont.truetype(str(candidate), size, index=index, layout_engine=engine())
            except OSError:
                continue
    return ImageFont.load_default(size)


@lru_cache(maxsize=64)
def scale(key: str) -> float:
    """How much to enlarge `key` so that its Hangul is as tall as the system font's at the same size
    (handwriting fonts are drawn small): 0.8 to 1.7."""
    ref = load("noto", 100).getbbox("가", anchor="ls")
    own = load(key, 100).getbbox("가", anchor="ls")
    height = own[3] - own[1]
    return 1.0 if height <= 0 else max(0.8, min(1.7, (ref[3] - ref[1]) / height))


@lru_cache(maxsize=1)
def emoji_font() -> Optional[ImageFont.FreeTypeFont]:
    try:
        return ImageFont.truetype(EMOJI, EMOJI_SIZE, layout_engine=engine())
    except OSError:
        return None


def install(fonts=None, fetch: Callable = urllib.request.urlopen, log: Callable = print) -> int:
    """Fetch every missing font; a file whose SHA-256 differs is refused. Returns the number refused."""
    FONT_DIR.mkdir(parents=True, exist_ok=True)
    refused = 0
    for font in fonts or FONTS + (DATE_FONT,):
        target = FONT_DIR / font.file
        if target.is_file() and hashlib.sha256(target.read_bytes()).hexdigest() == font.sha256:
            continue
        try:
            with fetch(urllib.request.Request(font.url, headers={"User-Agent": "babdoduk-fonts"}), timeout=60) as response:
                data = response.read(MAX_BYTES + 1)
        except OSError as error:
            log(f"FONT_FETCH_FAILED {font.key} {type(error).__name__}")
            refused += 1
            continue
        if len(data) > MAX_BYTES or hashlib.sha256(data).hexdigest() != font.sha256:
            log(f"FONT_REFUSED {font.key}")
            refused += 1
            continue
        tmp = target.with_name(target.name + ".tmp")
        tmp.write_bytes(data)
        os.replace(tmp, target)
        log(f"FONT_INSTALLED {font.key}")
    load.cache_clear()
    scale.cache_clear()
    return refused


def date_font(size: int) -> ImageFont.FreeTypeFont:
    found = FONT_DIR / DATE_FONT.file
    try:
        return ImageFont.truetype(str(found), size)
    except OSError:
        return load("noto", size)


if __name__ == "__main__":
    if sys.argv[1:] == ["install"]:
        raise SystemExit(1 if install() else 0)
    for i, f in enumerate(ALL, 1):
        print(f"{i:2d}. {f.name} ({f.group}) {'설치됨' if f.key == 'noto' or path(f.key) else '없음'} - {f.license}")
