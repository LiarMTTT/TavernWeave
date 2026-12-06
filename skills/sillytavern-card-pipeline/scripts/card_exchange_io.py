"""Bounded JSON and file operations for archival card interchange."""
import hashlib
import json
import os
import re
import stat
from decimal import Decimal
from pathlib import Path, PureWindowsPath

MAX_FILE = 64 * 1024 * 1024
MAX_JSON = 24 * 1024 * 1024


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_bytes(path, limit=MAX_FILE):
    with path.open("rb") as stream:
        if os.fstat(stream.fileno()).st_size > limit:
            raise ValueError(f"{path}: 文件超过上限 {limit}")
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError(f"{path}: 文件超过上限 {limit}")
    return raw


def unique(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"JSON 重复字段 {key}")
        obj[key] = value
    return obj


def parse(raw, label):
    if len(raw) > MAX_JSON:
        raise ValueError(f"{label}: JSON 载荷过大")

    def invalid(value):
        raise ValueError(f"非法 JSON 数字 {value}")

    try:
        return json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique,
                          parse_float=Decimal, parse_constant=invalid)
    except (ValueError, RecursionError) as exc:
        raise ValueError(f"{label}: {exc}") from exc


def encode(obj, *, sorted_keys=False):
    """Standard JSON encoding with exact decimal tokens for imported extension fields."""
    def emit(item):
        if isinstance(item, dict):
            keys = sorted(item) if sorted_keys else item
            return "{" + ",".join(emit(k) + ":" + emit(item[k]) for k in keys) + "}"
        if isinstance(item, list):
            return "[" + ",".join(emit(v) for v in item) + "]"
        if isinstance(item, Decimal):
            if not item.is_finite():
                raise ValueError("非法 JSON 数字")
            return str(item)
        return json.dumps(item, ensure_ascii=False, allow_nan=False)
    return (emit(obj) + "\n").encode("utf-8")


def read_json(path):
    return parse(read_bytes(path, MAX_JSON), str(path))


def regular_path(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return path
    is_link = stat.S_ISLNK(info.st_mode)
    if not is_link:
        tag = getattr(info, "st_reparse_tag", 0)
        is_link = tag in (
            getattr(stat, "IO_REPARSE_TAG_SYMLINK", 0xA000000C),
            getattr(stat, "IO_REPARSE_TAG_MOUNT_POINT", 0xA0000003),
        )
    if is_link:
        raise ValueError(f"不接受链接或重解析路径：{path}")
    return path


def reserved(part):
    return re.fullmatch(r"(?:CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|(?:COM|LPT)[1-9¹²³])",
                        part.split(".", 1)[0].rstrip(" "), re.I) is not None


def member(root, name):
    if not isinstance(name, str) or not name or "\\" in name or PureWindowsPath(name).drive:
        raise ValueError(f"工程相对路径无效：{name}")
    path = regular_path(Path(root).absolute())
    for part in name.split("/"):
        if part in ("", ".", "..") or reserved(part) or part[-1] in " ." or any(ord(c) < 32 or c in '<>:"|?*' for c in part):
            raise ValueError(f"工程相对路径无效：{name}")
        path = regular_path(path / part)
    return path


def safe_stem(name):
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "_", (name or "").strip()).strip(" .")[:80].rstrip(" .")
    if not cleaned or reserved(cleaned) or cleaned.lower() == "archive":
        return "card"
    return cleaned
