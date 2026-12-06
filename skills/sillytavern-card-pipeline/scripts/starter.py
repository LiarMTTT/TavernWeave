"""Create and export TavernWeave's editable starter project using the Python standard library."""
import base64
import copy
import json
import re
import struct
import sys
sys.dont_write_bytecode = True
import zlib
from pathlib import Path

import card_messages

TEMPLATES = Path(__file__).resolve().parents[1] / "assets" / "starter"
PNG = b"\x89PNG\r\n\x1a\n"

_CHINESE = json.loads((TEMPLATES / "messages.zh-CN.json").read_text(encoding="utf-8"))


def message(english, *values):
    template = _CHINESE[english] if card_messages.language == "zh-CN" else english
    return template.format(*values)


# Card type determines these obligations even if source and packaging mappings both disappear.
ROLES = {
    "initial": ("entries", "initial state"), "projection": ("entries", "current state projection"),
    "rules": ("entries", "update rules"), "format": ("entries", "update format"),
    "runtime": ("scripts", "MVU runtime loader"), "schema": ("scripts", "card-specific Zod registration script"),
    "hide": ("regexes", "prompt-only update filter"), "display": ("regexes", "display-only update formatting"),
    "status": ("scripts", "current state reader"),
}
KINDS = ("entries", "scripts", "regexes")


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, message("Duplicate JSON key {0}", key))
        result[key] = value
    return result


def parse(data):
    return json.loads(data, object_pairs_hook=unique_keys,
                      parse_constant=lambda value: require(False, message("Invalid JSON number {0}", value)))


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def local(root, relative):
    require(isinstance(relative, str) and relative and not Path(relative).is_absolute(), message("Specify a project-relative path"))
    resolved_root = Path(root).resolve()
    target = (resolved_root / relative).resolve()
    require(resolved_root in target.parents, message("Path leaves the project directory: {0}", relative))
    return target


def load(root, name):
    return parse(local(root, name).read_text(encoding="utf-8-sig"))


def index_by_id(items, kind, label):
    require(isinstance(items, list), message("{0}: {1} must be an array", label, kind))
    result = {}
    for item in items:
        key = item["id"]
        valid = type(key) is int if kind == "entries" else isinstance(key, str) and bool(key)
        require(valid and key not in result, message("{0}: invalid or duplicate {1} ID: {2}", label, kind, key))
        result[key] = item
    return result


def sources(root):
    profile = load(root, "profile.json")
    require(profile["cardType"] in ("text", "mvu_zod", "mvu"), message("profile.cardType must be text or mvu_zod (legacy mvu is accepted)"))
    card = load(root, "card.json")
    book = load(root, "worldbook.json")
    manifest = load(root, "manifest.json")
    require(set(manifest) == set(KINDS), message("Check entries, scripts and regexes in manifest.json"))
    items = {"entries": book.pop("entries")}
    for kind in ("scripts", "regexes"):
        items[kind] = load(root, kind + ".json") if local(root, kind + ".json").exists() else []
    for script in items["scripts"]:
        script["content"] = local(root, script.pop("contentFile")).read_text(encoding="utf-8-sig")
    catalog = {k: index_by_id(items[k], k, message("maintained source")) for k in KINDS}
    for kind in KINDS:
        ids = manifest[kind]
        require(isinstance(ids, list) and all(type(i) is (int if kind == "entries" else str) for i in ids)
                and len(set(ids)) == len(ids), message("Check the {0} ID list in manifest.json", kind))
        for key in ids:
            require(key in catalog[kind], message("manifest.json: {0} ID {1} has no maintained source", kind, key))
    return profile, card, book, catalog, manifest


def assemble(src):
    _, card, book, catalog, manifest = src
    data = copy.deepcopy(card)
    ext = data["extensions"]
    require(not ({"regex_scripts", "tavern_helper", "world"} & ext.keys()) and "character_book" not in data,
            message("card.json declares worldbook, regex or script data already supplied by the dedicated mappings"))
    selected = {k: [catalog[k][key] for key in manifest[k]] for k in KINDS}
    data["character_book"] = {**book, "entries": selected["entries"]}
    ext["world"] = book["name"]
    if selected["regexes"]:
        ext["regex_scripts"] = selected["regexes"]
    if selected["scripts"]:
        ext["tavern_helper"] = {"scripts": selected["scripts"], "variables": {}}
    return {"spec": "chara_card_v2", "spec_version": "2.0", "data": data}


def validate_fields(profile, roles, label):
    fields = profile.get("fields")
    require(isinstance(fields, dict) and fields, message("{0}: field definition missing from the profile", label))
    init = parse(roles["initial"][0]["content"])
    require(isinstance(init, dict) and set(init) == set(fields), message("{0}: initial fields differ from profile.fields", label))
    projections = "\n".join(e["content"] for e in roles["projection"])
    rules = "\n".join(e["content"] for e in roles["rules"])
    formats = "\n".join(e["content"] for e in roles["format"])
    schemas = "\n".join(e["content"] for e in roles["schema"])
    require(re.search(r"\bregisterMvuSchema\s*\(\s*schema\s*\)", schemas), message("{0}: missing Zod schema registration call", label))
    # Keep the legacy scalar fixture's verifiable type/enum checks. Arbitrary nested
    # Zod expressions are validated by the installed adapter, not a Python JS parser.
    declaration = re.search(r"\bconst\s+schema\s*=\s*z\.object\(\s*\{([^{}]*)\}\s*\)", schemas)
    member = re.compile(r"(\w+)\s*:\s*z\.(boolean|string|number|enum)\s*\((\s*\[[^\]]*\]\s*|\s*)\)\s*,?\s*")
    if declaration:
        members = declaration[1].strip()
        known = list(member.finditer(members))
        if "".join(m.group() for m in known) == members:
            shape = {}
            for match in known:
                key, kind, arg = match.groups()
                options = parse(arg) if kind == "enum" else None
                require(options == fields.get(key, {}).get("allowedValues"),
                        message("{0}: schema enumeration differs from profile.allowedValues for {1}", label, key))
                shape[key] = "string" if kind == "enum" else kind
            require(shape == {k: v["type"] for k, v in fields.items()},
                    message("{0}: Zod keys or types differ from profile.fields", label))
    examples = []
    for chunk in re.findall(r"<JSONPatch>(.*?)</JSONPatch>", formats, re.S):
        patches = parse(chunk)
        require(isinstance(patches, list), message("{0}: JSONPatch examples must be arrays", label))
        examples.extend(patches)
    for field, spec in fields.items():
        types = {"boolean": bool, "string": str, "number": (int, float), "integer": int,
                 "object": dict, "array": list, "null": type(None)}
        kind = spec["type"]
        value = init[field]
        require(kind in types and isinstance(value, types[kind]) and not (kind in ("number", "integer") and type(value) is bool)
                and canonical(value) == canonical(spec["initial"]), message("{0}: wrong initial type or value for {1}", label, field))
        key = re.escape(field)
        require(any(token in projections for token in ("{{format_message_variable::stat_data}}",
                "{{format_message_variable::stat_data." + field + "}}")), message("{0}: {1} has no current-state projection", label, field))
        require(re.search(rf"/{key}(?!\w)", rules), message("{0}: {1} has no update rule", label, field))
        matches = [op for op in examples if isinstance(op, dict) and op.get("op") in ("replace", "add") and op.get("path") == "/" + field]
        if "allowedValues" in spec:
            allowed = spec["allowedValues"]
            require(value in allowed and all(op.get("value") in allowed for op in matches),
                    message("{0}: initial value or update example outside allowedValues for {1}", label, field))
        require(all(isinstance(op.get("value"), types[kind]) and not
                (kind in ("number", "integer") and type(op["value"]) is bool) for op in matches), message("{0}: {1} needs a correctly typed update example", label, field))
        if not spec.get("reader"):
            continue
        reader = next((s for s in roles["status"] if s["id"] == spec["reader"]), None)
        require(reader and re.search(r"\b(getMvuData|getVariables)\s*\(", reader["content"])
                and re.search(rf"\.{key}\b", reader["content"]),
                message("{0}: no matching status reader for {1}", label, field))
        source = reader["content"]
        scopes = re.findall(r"\b(?:getMvuData|getVariables)\s*\(\s*\{([^{}]*)\}\s*\)", source)
        require(any(re.search(r"""\btype\s*:\s*(['"])message\1""", scope) and
                    re.search(r"""\bmessage_id\s*:\s*(['"])latest\1""", scope) for scope in scopes),
                message("{0}: {1} status reader must read the latest message", label, field))
        if re.search(r"\bMvu\.getMvuData\s*\(", reader["content"]):
            require(re.search(r"""\bwaitGlobalInitialized\(\s*(['"])Mvu\1\s*\)""", reader["content"]),
                    message("{0}: {1} reads Mvu in the status iframe before requesting its Tavern Helper binding", label, field))


def validate_card(candidate, src, label):
    profile, source_card, source_book, catalog, manifest = src
    require(candidate.get("spec") == "chara_card_v2" and candidate.get("spec_version") == "2.0",
            message("{0}: missing character card v2 format markers", label))
    data = candidate["data"]
    for key in ("name", "description", "personality", "scenario", "first_mes", "mes_example", "creator_notes",
                "system_prompt", "post_history_instructions", "creator", "character_version"):
        require(isinstance(data.get(key), str), message("{0}: data.{1} must be text", label, key))
    for key in ("tags", "alternate_greetings"):
        require(isinstance(data.get(key), list) and all(isinstance(v, str) for v in data[key]),
                message("{0}: data.{1} must be a list of strings", label, key))
    ext = data["extensions"]
    book = data["character_book"]
    require(isinstance(data["first_mes"], str) and data["first_mes"].strip(), message("{0}: missing opening message", label))
    require(book["extensions"]["tavernweave_id"] == profile["worldbookId"] and
            book["name"] == ext["world"] == source_book["name"] and
            book["extensions"]["version"] == data["character_version"] == source_card["character_version"],
            message("{0}: incorrect worldbook binding or version. Check worldbook.json", label))
    actual = {"entries": index_by_id(book["entries"], "entries", label),
              "scripts": index_by_id(ext.get("tavern_helper", {}).get("scripts", []), "scripts", label),
              "regexes": index_by_id(ext.get("regex_scripts", []), "regexes", label)}
    require(actual["entries"], message("{0}: the required worldbook is empty", label))
    for entry in actual["entries"].values():
        require(all(isinstance(entry.get(k), list) and all(isinstance(v, str) for v in entry[k])
                    for k in ("keys", "secondary_keys")) and isinstance(entry.get("content"), str)
                and type(entry.get("enabled")) is bool and isinstance(entry.get("extensions"), dict)
                and type(entry.get("insertion_order")) is int, message("{0}: worldbook entry {1} is incomplete", label, entry['id']))
    bindings = profile["bindings"]
    extras = profile.get("requiredExtras", {})
    require(isinstance(extras, dict) and set(extras) <= {"scripts", "regexes"},
            message("{0}: requiredExtras should map scripts or regexes to IDs and enabled flags", label))
    for kind, requirements in extras.items():
        require(isinstance(requirements, dict), message("{0}: requiredExtras should map scripts or regexes to IDs and enabled flags", label))
        for key, enabled in requirements.items():
            item = actual[kind].get(key)
            require(item is not None and type(enabled) is bool and
                    item.get("disabled" if kind == "regexes" else "enabled") is (not enabled if kind == "regexes" else enabled),
                    message("{0}: required {1} component {2} is missing or has the wrong enabled flag. Check manifest.json", label, kind, key))
    if profile["cardType"] in ("mvu_zod", "mvu"):
        require(set(bindings) == set(ROLES), message("{0}: incomplete MVU capability contract. Check profile.json", label))
        roles = {}
        for role, (kind, english) in ROLES.items():
            name = message(english)
            ids = bindings[role]
            require(isinstance(ids, list) and ids and len(set(ids)) == len(ids), message("{0}: missing or duplicate binding for {1}", label, name))
            roles[role] = []
            for key in ids:
                item = actual[kind].get(key)
                require(item is not None, message("{0}: missing {1} ({2}). Check {3} in manifest.json and the maintained source", label, name, key, kind))
                enabled_key = "disabled" if kind == "regexes" else "enabled"
                expected = role != "initial"
                if role == "runtime" and len(ids) > 1:
                    require(profile.get("activeRuntime") in ids, message("{0}: choose an activeRuntime from the declared loaders", label))
                    expected = key == profile["activeRuntime"]
                require(item.get(enabled_key) is (not expected if kind == "regexes" else expected),
                        message("{0}: wrong enabled state for {1}. Check the {2} source", label, name, kind))
                if kind == "entries":
                    require((role == "initial" or item["constant"] is True) and item["content"].strip(),
                            message("{0}: {1} needs constant activation and a body", label, name))
                if kind == "scripts":
                    require(item.get("type") == "script" and item["content"].strip(), message("{0}: {1} has no script body", label, name))
                if kind == "regexes":
                    require(item["placement"] == [2] and item["promptOnly"] is (role == "hide") and
                            item["markdownOnly"] is (role == "display"), message("{0}: wrong application stage for {1}", label, name))
                require(canonical(item) == canonical(catalog[kind][key]), message("{0}: {1} differs from source. Check the {2} packaging map", label, name, kind))
                roles[role].append(item)
        require(len(roles["initial"]) == 1 and "[initvar]" in roles["initial"][0]["comment"].lower(), message("{0}: missing recognizable [InitVar] entry", label))
        entry_ids = [key for role in ("initial", "projection", "rules", "format") for key in bindings[role]]
        require(len(set(entry_ids)) == len(entry_ids), message("{0}: the four variable entries have overlapping bindings", label))
        imports = profile.get("remoteImports", {})
        for key in set(bindings["runtime"] + bindings["schema"]):
            declared = imports.get(key)
            actual_imports = re.findall(r"""\bimport\(\s*['"](https://[^'"]+)['"]\s*\)""",
                                        actual["scripts"][key]["content"])
            require(isinstance(declared, list) and declared and set(actual_imports) == set(declared),
                    message("{0}: imports differ from profile.remoteImports for {1}", label, key))
        validate_fields(profile, roles, label)
    else:
        require(not bindings and not any(
            "[initvar]" in e["comment"].lower() for e in catalog["entries"].values()), message("{0}: text card profile conflicts with its variable components", label))
        for kind in ("scripts", "regexes"):
            require(set(actual[kind]) == set(extras.get(kind, {})),
                    message("{0}: declare the text card's selected {1} in profile.requiredExtras", label, kind))
    for kind in KINDS:
        require(list(actual[kind]) == manifest[kind], message("{0}: {1} IDs or order differ from manifest.json", label, kind))
    require(canonical(candidate) == canonical(assemble(src)), message("{0}: candidate differs from maintained source", label))


def chunks(image):
    require(image.startswith(PNG), message("Invalid PNG signature"))
    offset = len(PNG)
    records = []
    if len(image) > 64 * 1024 * 1024:
        raise ValueError('PNG exceeds 64 MiB')
    while offset < len(image):
        if len(records) > 100000:
            raise ValueError("PNG contains too many chunks")
        require(offset + 12 <= len(image), message("Truncated PNG chunk"))
        length, tag = struct.unpack_from(">I4s", image, offset)
        end = offset + 12 + length
        require(end <= len(image), message("Invalid PNG chunk length"))
        data = image[offset + 8:end - 4]
        require(zlib.crc32(tag + data) == struct.unpack_from(">I", image, end - 4)[0], message("Invalid PNG checksum"))
        records.append((tag, data))
        offset = end
    tags = [tag for tag, _ in records]
    require(tags and tags[0] == b"IHDR" and tags.count(b"IHDR") == 1 and len(records[0][1]) == 13 and
            b"IDAT" in tags and tags[-1] == b"IEND" and tags.count(b"IEND") == 1 and not records[-1][1], message("Incomplete PNG image"))
    width, height, depth, color, compression, filtering, interlace = struct.unpack(">IIBBBBB", records[0][1])
    bit_depths = {0: (1, 2, 4, 8, 16), 2: (8, 16), 3: (1, 2, 4, 8), 4: (8, 16), 6: (8, 16)}
    require(width and height and depth in bit_depths.get(color, ()) and compression == filtering == 0
            and interlace in (0, 1), message("Invalid PNG dimensions, colour or compression"))
    if width * height > 64_000_000:
        raise ValueError('PNG exceeds pixel budget')
    samples = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color]
    passes = [(0, 0, 1, 1)] if not interlace else [
        (0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4),
        (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2)]
    expected = 0
    for x, y, stride_x, stride_y in passes:
        if width > x and height > y:
            cols = (width - x + stride_x - 1) // stride_x
            rows = (height - y + stride_y - 1) // stride_y
            expected += rows * (1 + (cols * samples * depth + 7) // 8)
    if expected > 256 * 1024 * 1024:
        raise ValueError("PNG exceeds decoded image budget")
    inflated = 0
    decoder = zlib.decompressobj()
    for tag, data in records:
        if tag == b"IDAT":
            try:
                while data:
                    inflated += len(decoder.decompress(data, 65536))
                    if inflated > expected:
                        raise ValueError("PNG pixel stream exceeds declared dimensions")
                    data = decoder.unconsumed_tail
            except zlib.error as exc:
                raise ValueError(message("Corrupt compressed PNG pixels")) from exc
    require(inflated == expected and decoder.eof and not decoder.unused_data, message("Incomplete PNG pixel stream"))
    return records


def payload_record(tag, data):
    return tag in (b"tEXt", b"iTXt", b"zTXt") and data.partition(b"\0")[0].lower() in (b"chara", b"ccv3")


def make_png(shell, card_bytes):
    records = chunks(shell)
    require(not any(payload_record(*r) for r in records), message("Cover already contains a character payload. Use a plain image"))
    tag = b"tEXt"
    value = b"chara\0" + base64.b64encode(card_bytes)
    record = struct.pack(">I", len(value)) + tag + value + struct.pack(">I", zlib.crc32(tag + value))
    return shell[:-12] + record + shell[-12:]


def check_pair(src, folder, shell):
    packed = parse((folder / "card.json").read_bytes())
    validate_card(packed, src, message("Candidate JSON"))
    records = chunks((folder / "card.png").read_bytes())
    payloads = [record for record in records if payload_record(*record)]
    require(len(payloads) == 1 and payloads[0][0] == b"tEXt" and payloads[0][1].startswith(b"chara\0"), message("Candidate PNG needs one chara payload"))
    embedded = parse(base64.b64decode(payloads[0][1].partition(b"\0")[2], validate=True))
    validate_card(embedded, src, message("Candidate PNG"))
    require(canonical(embedded) == canonical(packed), message("Candidate PNG and JSON have different payloads"))
    require([r for r in records if not payload_record(*r)] == chunks(shell), message("Candidate PNG cover differs from the source cover"))


def initialize(root, kind):
    from card_project import init_project
    return init_project(root, kind)


def export(root):
    from card_publish import export as publish
    return publish(root)


if __name__ == "__main__":
    from tw_card import main
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
