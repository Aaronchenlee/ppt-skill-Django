"""Prefer installed faces, allow explicit local files and use in-memory fallbacks.
This module can also diagnose a bare standard-library Python installation.
"""
from functools import lru_cache
from io import BytesIO
from pathlib import Path
import os
import re
import shutil
import struct
import subprocess

try:
    from PIL import ImageFont
    from fontTools.ttLib import TTFont
    _missing = None
except ImportError as exc:
    _missing = str(exc)

_DEFAULT = {"latin": "Liberation Sans", "cjk": "Noto Sans CJK SC"}
_FILENAMES = {
    "cjk": ("notosanscjksc", "notosanscjk", "notosanssc", "sourcehansanssc",
            "sourcehansanscn", "sourcehansans", "msyh", "pingfang", "simhei",
            "deng", "stheiti", "heiti", "wqyzenhei", "wqymicrohei", "simsun"),
    "latin": ("liberationsans", "arial", "dejavusans", "notosans", "helvetica", "calibri")
}
_SAMPLE = {"latin": "ABCxyz0139%.-", "cjk":"中文汇报数据，。"}
_CJK = "pymupdf:china-s"
_LATIN = "pillow:default"

@lru_cache(maxsize=2)
def _buffer(path):
    if path == _CJK:
        import pymupdf
        return pymupdf.Font("china-s").buffer
    return ImageFont.load_default(size=256).font_bytes

def _open(path):
    return BytesIO(_buffer(path)) if path in (_CJK, _LATIN) else path

@lru_cache(maxsize=12)
def _pillow(path, index):
    return ImageFont.truetype(_open(path), 256, index=index)

@lru_cache(maxsize=12)
def _cmap(path, index):
    with TTFont(_open(path), fontNumber=index, lazy=True) as face:
        return frozenset(face.getBestCmap() or {})

def _usable(path, index, role):
    return all(ord(ch) in _cmap(path, index) for ch in _SAMPLE[role])

def _faces(path, role, bold):
    if path in (_CJK, _LATIN):
        yield path, 0
        return
    raw, _, index = path.rpartition("#")
    if raw and index.isdecimal():
        yield str(Path(raw).expanduser().resolve()), int(index)
        return
    path = str(Path(path).expanduser().resolve())
    with open(path, "rb") as stream:
        header = stream.read(12)
    count = struct.unpack(">I", header[8:12])[0] if header[:4] == b"ttcf" else 1
    if not 1 <= count <= 256:
        raise ValueError("字体集合的字面数量异常")
    # Prefer the Simplified Chinese face in collections such as Noto and PingFang.
    def score(i):
        family, weight = _pillow(path, i).getname()
        regular = weight.lower() in ("regular", "normal", "book", "medium")
        matching = "bold" in weight.lower() if bold else regular
        chinese = role == "cjk" and bool(re.search(r"\b(?:SC|CN)\b|简体",family))
        return (not chinese, not matching, "mono" in family.lower(), i)
    for i in (sorted(range(count), key=score) if count > 1 else [0]):
        yield path, i

@lru_cache(maxsize=1)
def _system_files():
    dirs = [Path("/usr/share/fonts"), Path("/usr/local/share/fonts"), Path.home()/".fonts",
            Path.home()/".local/share/fonts", Path("/System/Library/Fonts"),
            Path("/Library/Fonts"), Path.home()/"Library/Fonts"]
    if os.name == "nt":
        dirs = [Path(os.getenv("WINDIR","C:/Windows"))/"Fonts"]
        if os.getenv("LOCALAPPDATA"):
            dirs.append(Path(os.environ["LOCALAPPDATA"])/"Microsoft/Windows/Fonts")
    return [p for d in dirs if d.is_dir() for p in d.rglob("*")
            if p.suffix.lower() in (".ttf", ".ttc", ".otf", ".otc")]

def _system(role, bold):
    if shutil.which("fc-match"):
        pattern = _DEFAULT[role] + (":bold" if bold else ":regular")
        if role == "cjk":
            pattern += ":lang=zh-cn"
        try:
            path, index = subprocess.check_output(
                ["fc-match", "-f", "%{file}\n%{index}", pattern],
                timeout=4, encoding="utf-8", stderr=subprocess.DEVNULL).splitlines()
            if path and index.isdecimal():
                yield path+"#"+index, "fontconfig"
        except (ValueError, OSError, subprocess.SubprocessError):
            pass
    choices = []
    for p in _system_files():
        name = re.sub("[^a-z0-9]", "", p.stem.lower())
        for rank, prefix in enumerate(_FILENAMES[role]):
            if name.startswith(prefix) and "italic" not in name and "oblique" not in name:
                strong = name.endswith(("bold","bd")) or name in ("arialbd", "calibrib", "dengb")
                regular = name in (prefix,prefix+"regular")
                choices.append((rank, not (strong if bold else regular), len(name), str(p)))
                break
    for *_, path in sorted(choices):
        yield path, "system"

def _pick(role, bold, regular=None):
    key = "PPT_FONT_" + role.upper() + ("_BOLD" if bold else "")
    explicit = os.getenv(key)
    if explicit:
        candidates = [(explicit, "file")]
    elif regular and regular[2] in ("file", "memory"):
        return regular
    else:
        candidates = _system(role, bold)
    for name, source in candidates:
        try:
            for path, index in _faces(name, role, bold):
                family, weight = _pillow(path, index).getname()
                if not _usable(path, index, role):
                    continue
                if regular and family != regular[3]:
                    continue
                if bold and not explicit and "bold" not in weight.lower():
                    continue
                return path, index, source, family
        except Exception as exc:
            if explicit:
                raise ValueError(f"{key} 无法读取 {name} ({exc})") from exc
    if explicit:
        raise ValueError(f"{key} 字形覆盖不足、索引错误或与常规字族不一致，请检查 {explicit}")
    if regular:
        return regular
    path = _CJK if role == "cjk" else _LATIN
    try:
        if _usable(path, 0, role):
            return path, 0, "memory", _pillow(path, 0).getname()[0]
    except Exception as exc:
        raise ValueError(f"缺少可用字体，请设置 {key} 指向本地字体文件 ({exc})") from exc
    raise ValueError(f"缺少可用字体，请设置 {key} 指向本地字体文件")

@lru_cache(maxsize=1)
def report():
    """Detect once per process. Set PPT_FONT_CJK / PPT_FONT_LATIN before startup."""
    result = dict(ok=False, private=False, estimated=True, warnings=[], errors=[])
    if _missing:
        result["errors"].append("精确测量需要 Pillow 和 fontTools ("+_missing+")")
        return result
    for role in _DEFAULT:
        try:
            regular = _pick(role, False)
            bold = _pick(role, True, regular)
            path, index, source, family = regular
            result[role] = dict(family=family, path=path, index=index, bold_path=bold[0],
                                bold_index=bold[1], source=source)
            if {source, bold[2]} & {"memory", "file"}:
                result["private"] = True
                result["warnings"].append(f"{family} 仅应用于本机测量和 Python 预览，PPTX 接收端可能替换字体")
            if regular[:2] == bold[:2]:
                result["warnings"].append(f"{family} 无独立粗体，预览与客户端粗体效果可能不同")
        except Exception as exc:
            result["errors"].append(str(exc))
    result["estimated"] = bool(result["errors"])
    result["ok"] = not result["estimated"]
    return result

def _lookup(role, bold):
    data = report()
    if role not in data:
        raise ValueError("；".join(data["errors"]))
    field = "bold_" if bold else ""
    return data[role][field+"path"], data[role][field+"index"]

@lru_cache(maxsize=8)
def font(family, bold=False):
    data = report()
    for role, default in _DEFAULT.items():
        if family in (default, data.get(role, {}).get("family")):
            return _pillow(*_lookup(role, bold))
    raise ValueError(f"未选择该字体族 {family}")

def runs(text, bold=False):
    """Return logical text runs with real glyph coverage for the Python renderer."""
    text = str(text)
    faces = [_lookup(role, bold) for role in ("latin", "cjk")]
    cmaps = [_cmap(*face) for face in faces]
    result = []
    start, previous = 0, None
    for i, ch in enumerate(text):
        preferred = int(not ch.isascii())
        if ord(ch) not in cmaps[preferred]:
            preferred = 1 - preferred
            if ord(ch) not in cmaps[preferred]:
                raise ValueError(f"缺少字形 {ch} (U+{ord(ch):04X})，请用 PPT_FONT_CJK 或 PPT_FONT_LATIN 指定覆盖该字的字体")
        if previous is not None and previous != preferred:
            result.append((text[start:i], _pillow(*faces[previous])))
            start = i
        previous = preferred
    if previous is not None:
        result.append((text[start:], _pillow(*faces[previous])))
    return result
