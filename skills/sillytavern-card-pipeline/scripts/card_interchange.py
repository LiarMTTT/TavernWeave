"""Inspect and unpack inert card data. No card code is evaluated or downloaded."""
import base64
import json
import re
import struct
import tempfile
import zlib
from pathlib import Path

import starter
from card_exchange_io import MAX_JSON, encode, member, parse, read_bytes, read_json, regular_path, reserved, sha

TRADITIONAL = ("description", "personality", "scenario", "mes_example",
               "system_prompt", "post_history_instructions")
KEYS = ("chara", "ccv3")


def data_path(card):
    if not isinstance(card, dict):
        raise ValueError("卡片根字段必须是对象")
    spec = card.get("spec")
    if spec not in ("chara_card_v2", "chara_card_v3"):
        if spec is None and isinstance(card.get("name"), str) and "first_mes" in card:
            return []
        raise ValueError(f"未知角色卡 spec：{spec}")
    if not isinstance(card.get("data"), dict):
        raise ValueError("角色卡缺少 data 对象")
    data = card["data"]
    for field, kind in (("name", str), ("extensions", dict), ("character_book", dict),
                        ("alternate_greetings", list), ("group_only_greetings", list)):
        if field in data and data[field] is not None and not isinstance(data[field], kind):
            raise ValueError(f"data/{field}: 需要 {kind.__name__}")
    return ["data"]


def get(obj, path):
    for part in path:
        obj = obj[part]
    return obj


def png_record(tag, body):
    return struct.pack(">I", len(body)) + tag + body + struct.pack(">I", zlib.crc32(tag + body))


def strip_png_payloads(image):
    clean = [png_record(tag, body) for tag, body in starter.chunks(image)
             if not starter.payload_record(tag, body)]
    return starter.PNG + b"".join(clean)


def open_png(image):
    chunks = starter.chunks(image)
    payloads, clean = {}, []
    for tag, body in chunks:
        if not starter.payload_record(tag, body):
            clean.append(png_record(tag, body))
            continue
        key, _, content = body.partition(b"\0")
        label = key.decode("ascii").lower()
        if tag != b"tEXt" or key != label.encode() or label in payloads:
            raise ValueError(f"PNG：载荷 {label} 的类型无效或重复")
        if len(content) > 4 * ((MAX_JSON + 2) // 3):
            raise ValueError(f"PNG：{label} 载荷过大")
        try:
            raw = base64.b64decode(content, validate=True)
        except ValueError as exc:
            raise ValueError(f"PNG：{label} 不是有效 base64") from exc
        obj = parse(raw, f"PNG/{label}")
        data_path(obj)
        payloads[label] = obj
    if not payloads:
        raise ValueError("PNG 缺少 chara / ccv3 载荷")
    return payloads, starter.PNG + b"".join(clean)


def pack_png(cover, payloads):
    clean = strip_png_payloads(cover)
    records = []
    for key, obj in payloads.items():
        if key not in KEYS:
            raise ValueError(f"未知 PNG 载荷：{key}")
        records.append(png_record(b"tEXt", key.encode() + b"\0" + base64.b64encode(encode(obj))))
    return clean[:-12] + b"".join(records) + clean[-12:]


def load_input(path):
    raw = read_bytes(path)
    if raw.startswith(starter.PNG):
        return open_png(raw)
    card = parse(raw, str(path))
    data_path(card)
    return {"ccv3" if card.get("spec") == "chara_card_v3" else "chara": card}, None


def primary(payloads):
    return "ccv3" if "ccv3" in payloads else "chara"


def script_tree(items, parent_enabled=True):
    result = []
    for item in items if isinstance(items, list) else []:
        if isinstance(item, list) and len(item) == 2:
            item = item[1]
        if not isinstance(item, dict):
            continue
        enabled = item.get("enabled", True)
        row = {key: item[key] for key in ("id", "type", "name", "enabled") if key in item}
        row["effectiveEnabledInCard"] = bool(parent_enabled and enabled)
        if item.get("type") == "folder":
            row["scripts"] = script_tree(item.get("scripts", []), row["effectiveEnabledInCard"])
        result.append(row)
    return result


def helper_scripts(helper):
    if isinstance(helper, dict):
        return helper.get("scripts", [])
    if isinstance(helper, list):
        for pair in helper:
            if isinstance(pair, list) and len(pair) == 2 and pair[0] == "scripts":
                return pair[1]
        return helper
    return []


def inspect_card(path):
    payloads, cover = load_input(path)
    card = payloads[primary(payloads)]
    data = get(card, data_path(card))
    ext = data.get("extensions") or {}
    book = data.get("character_book") or {}
    return {
        "format": "png" if cover is not None else "json",
        "payloads": list(payloads) if cover is not None else [], "spec": card.get("spec", "legacy"),
        "name": data.get("name"), "traditionalFields": {key: bool(data.get(key)) for key in TRADITIONAL},
        "greetings": {"default": int(isinstance(data.get("first_mes"), str)),
                      "alternate": len(data.get("alternate_greetings") or []),
                      "groupOnly": len(data.get("group_only_greetings") or [])},
        "worldbook": {"name": book.get("name"), "entries": [
            {k: e[k] for k in ("id", "comment", "enabled", "constant") if k in e}
            for e in book.get("entries", [])]},
        "scripts": script_tree(helper_scripts(ext.get("tavern_helper"))),
        "regex": [{k: e[k] for k in ("id", "scriptName", "disabled") if k in e}
                  for e in ext.get("regex_scripts", [])],
        "unknownExtensions": sorted(set(ext) - {"world", "regex_scripts", "tavern_helper"}),
    }


def _readable_entry_stem(index, comment):
    if not isinstance(comment, str) or ".." in comment or "/" in comment or "\\" in comment:
        return f"{index:04d}"
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "-", comment.strip()).strip(" .-")[:48].rstrip(" .-")
    if not cleaned or reserved(cleaned):
        return f"{index:04d}"
    return f"{index:04d}-{cleaned}"


def extract_sources(stage, payloads, cover):
    preferred = primary(payloads)
    data = get(payloads[preferred], data_path(payloads[preferred]))
    residual = {"schemaVersion": 1, "primary": preferred, "payloads": payloads, "slots": {}}
    project = {"projectFormat": "tavernweave.card-project", "schemaVersion": 1,
               "id": "import-" + sha(encode(data))[:16], "mode": "preserve", "cardType": "unclassified",
               "targetSpec": "v3" if preferred == "ccv3" else "v2",
               "metadata": {"name": data.get("name", "")}, "cover": "cover.png",
               "greetings": [], "kits": [], "components": [], "capabilities": {},
               "preservation": {"residualFile": "residual.json", "payloadKinds": list(payloads),
                                "coverProvided": cover is not None}}
    book = data.get("character_book")
    entries = book.get("entries", []) if isinstance(book, dict) else []
    book_manifest = {"schemaVersion": 1, "book": {k: v for k, v in (book or {}).items() if k != "entries"},
                     "entries": []}
    # Discover all slots before replacing any of the original strings.
    bindings = []
    for field, kind in (("first_mes", "default"), ("alternate_greetings", "alternate"),
                        ("group_only_greetings", "groupOnly")):
        if data.get(field) is None:
            continue
        values = [data[field]] if field == "first_mes" else data[field]
        if not isinstance(values, list):
            raise ValueError(f"{field}: 期望字符串列表")
        for index, value in enumerate(values):
            if not isinstance(value, str):
                raise ValueError(f"{field}/{index}: 开场必须是文本")
            key = f"g-{kind}-{index}"
            file = f"greetings/{len(project['greetings']):03d}-{kind}.md"
            project["greetings"].append({"id": key, "kind": kind, "file": file})
            targets = []
            for pk, obj in payloads.items():
                bases = [data_path(obj)]
                if bases[0] and field in obj:
                    bases.append([])
                for base in bases:
                    target = base + [field] + ([] if field == "first_mes" else [index])
                    try:
                        original = get(obj, target)
                    except (KeyError, IndexError, TypeError):
                        continue
                    if isinstance(original, str):
                        targets.append((pk, target, original))
            bindings.append((key, file, value, targets))
    for index, item in enumerate(entries):
        if not isinstance(item, dict) or not isinstance(item.get("content"), str):
            raise ValueError(f"worldbook/entries/{index}/content: 期望正文字符串")
        key = f"e-{index}"
        file = f"imported/{_readable_entry_stem(index, item.get('comment'))}.md"
        book_manifest["entries"].append({"key": key, "file": file, "role": "ordinary",
                                       "entry": {k: v for k, v in item.items() if k != "content"}})
        targets = []
        for pk, obj in payloads.items():
            base = data_path(obj)
            others = (get(obj, base).get("character_book") or {}).get("entries", [])
            if pk == preferred:
                target_index = index
            elif "id" in item:
                matches = [i for i, e in enumerate(others) if isinstance(e, dict) and e.get("id") == item["id"]]
                if len(matches) > 1:
                    raise ValueError(f"{pk}/character_book: 条目 ID 重复 {item['id']}")
                if not matches:
                    continue
                target_index = matches[0]
            elif index < len(others) and others[index].get("comment") == item.get("comment"):
                target_index = index
            else:
                continue
            target = base + ["character_book", "entries", target_index, "content"]
            original = get(obj, target)
            if isinstance(original, str):
                targets.append((pk, target, original))
        bindings.append((key, "worldbook/" + file, item["content"], targets))
    for key, file, value, targets in bindings:
        target_file = member(stage, file)
        target_file.parent.mkdir(parents=True, exist_ok=True)
        raw = value.encode()
        target_file.write_bytes(raw)
        slot = {"initialHash": sha(raw), "targets": []}
        for pk, path, original in targets:
            ref = {"payload": pk, "path": path}
            if original != value:
                ref["previousValue"] = original
            get(payloads[pk], path[:-1])[path[-1]] = None
            slot["targets"].append(ref)
        residual["slots"][key] = slot
    if isinstance(book, dict):
        project["worldbook"] = "worldbook/manifest.json"
        (stage / "worldbook").mkdir(exist_ok=True)
        (stage / project["worldbook"]).write_bytes(encode(book_manifest))
        residual["bookMetadataHash"] = sha(encode([book_manifest["book"], [
            [e["key"], e["entry"]] for e in book_manifest["entries"]]], sorted_keys=True))
    residual["greetingOrder"] = [[g["id"], g["kind"]] for g in project["greetings"]]
    (stage / "residual.json").write_bytes(encode(residual))
    # The parent repository can enforce LF for Markdown. Preserve source-card
    # newlines if the author transfers this extracted project through Git.
    (stage / ".gitattributes").write_bytes(b"greetings/*.md -text\nworldbook/**/*.md -text\n")
    if cover is None:
        cover = read_bytes(Path(__file__).resolve().parents[1] / "assets/starter/cover.png")
    (stage / "cover.png").write_bytes(cover)
    (stage / "card.json").write_text(json.dumps(project, ensure_ascii=False, indent=2), encoding="utf-8")


def unpack(path, destination):
    payloads, cover = load_input(path)
    dest = Path(destination).absolute()
    regular_path(dest)
    if dest.exists():
        raise ValueError(f"unpack 需要新的工程目录：{dest}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".tw-unpack-", dir=dest.parent) as tmp:
        stage = Path(tmp) / "project"
        stage.mkdir()
        extract_sources(stage, payloads, cover)
        verify = preserve_payloads(stage, read_json(stage / "card.json"))
        original, _ = load_input(path)
        if encode(verify, sorted_keys=True) != encode(original, sorted_keys=True):
            raise ValueError("unpack: 往返回读差异")
        stage.rename(dest)


def preserve_payloads(root, project):
    residual = read_json(member(root, project["preservation"]["residualFile"]))
    payloads = residual["payloads"]
    if not payloads or not set(payloads) <= set(KEYS) or list(payloads) != project["preservation"]["payloadKinds"]:
        raise ValueError("residual.json: 载荷列表与工程映射不匹配")
    card = payloads[primary(payloads)]
    original_name = get(card, data_path(card)).get("name", "")
    if project.get("metadata") != {"name": original_name} or project.get("kits") or project.get("components"):
        raise ValueError("card.json: 保真工程默认只改开场与世界书正文；如需改名或增删组件，请先执行 tw_card.py unlock")
    files = {g["id"]: member(root, g["file"]) for g in project["greetings"]}
    if [[g["id"], g["kind"]] for g in project["greetings"]] != residual["greetingOrder"]:
        raise ValueError("card.json/greetings: 如需新增或调整开场分支，请先执行 tw_card.py unlock")
    if "worldbook" in project:
        manifest = member(root, project["worldbook"])
        book = read_json(manifest)
        metadata = [book["book"], [[e["key"], e["entry"]] for e in book["entries"]]]
        if sha(encode(metadata, sorted_keys=True)) != residual.get("bookMetadataHash"):
            raise ValueError("worldbook/manifest.json: 如需增删世界书条目或改触发词，请先执行 tw_card.py unlock")
        for entry in book["entries"]:
            if entry["key"] in files:
                raise ValueError("worldbook/manifest.json: 重复项目键")
            files[entry["key"]] = member(manifest.parent, entry["file"])
    if set(files) != set(residual["slots"]):
        raise ValueError("residual.json: 正文映射缺失或重复")
    for key, file in files.items():
        raw = read_bytes(file, MAX_JSON)
        text = raw.decode("utf-8")
        slot = residual["slots"][key]
        unchanged = sha(raw) == slot["initialHash"]
        for ref in slot["targets"]:
            obj = payloads[ref["payload"]]
            path = ref["path"]
            if get(obj, path) is not None:
                raise ValueError(f"residual.json: 已管理字段重叠 {key} {path}")
            get(obj, path[:-1])[path[-1]] = ref.get("previousValue", text) if unchanged else text
    return payloads
