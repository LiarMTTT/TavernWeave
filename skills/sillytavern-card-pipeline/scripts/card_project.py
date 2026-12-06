"""Create, extend and compile a Markdown character-card project. Python 3.9+."""
import copy
import json
import re
import uuid
from pathlib import Path

from card_files import issue, Changes, ProjectError, body, check, decode, encoded, field, obj, path_in, portable_name, reparse, slug
from card_kits import ASSETS, MVU_BASE, component_catalog, plan_kits, remove_kits
from card_worldbook import DEFAULTS, SCAFFOLD, compile_book, from_outline, make_entry, seed_suite

FORMAT = "tavernweave.card-project"
TRADITIONAL = ("description", "personality", "scenario", "mes_example", "system_prompt", "post_history_instructions")
SCHEMA_MARKER = "/* TW:SCHEMA */"


def info(root):
    project = obj(path_in(root, "card.json"))
    check(isinstance(project, dict) and project.get("projectFormat") == FORMAT and
          type(project.get("schemaVersion")) is int and project["schemaVersion"] == 1, "card.json", issue("project.format"))
    check(project.get("mode") == "new", "card.json.mode", issue("project.mode"))
    check(project.get("cardType") in ("text", "mvu"), "card.json.cardType", issue("project.type"))
    check(field(project, "id", str, "card.json").strip(), "card.json.id", issue("project.id"))
    return project


def major_scaffolds(change, project, book, draft):
    check(isinstance(draft, (dict, type(None))), "outline.json.stateDraft", issue("state.draft"))
    initial = None if draft is None else field(draft, "initial", dict, "stateDraft")
    prefix = Path(project["worldbook"]).parent.as_posix() + "/"
    fields = [] if draft is None else field(draft, "fields", list, "stateDraft")
    seed_suite(change, book, prefix, initial, fields)
    mvu = {"schemaFile": "scripts/schema.js", "initEntryKey": "state.init", "stateCasesFile": "state-cases.json"}
    project["capabilities"]["mvu"] = mvu
    schema = (SCAFFOLD / "schema.js").read_bytes()
    cases = (SCAFFOLD / "state-cases.json").read_bytes()
    if initial is not None:
        schema = draft_schema(initial, fields)
        cases = encoded({"schemaVersion": 1, "cases": [{"id": "initial", "valid": True, "state": initial}]})
    change.add(mvu["schemaFile"], schema)
    change.add(mvu["stateCasesFile"], cases)
    project["cardType"] = "mvu"


def draft_schema(initial, rows):
    # JSON pointers are project data. Encode names and bounds as literals in generated source.
    types = {"object": (dict,), "record": (dict,), "array": (list,), "string": (str,), "boolean": (bool,),
             "integer": (int,), "number": (int, float), "null": (type(None),)}
    def infer(value):
        return next(k for k, typ in types.items() if type(value) in typ)

    def spec_expression(spec, context):
        check(isinstance(spec, dict), context, issue("state.pointer_type"))
        kind = field(spec, "type", str, context)
        check(kind in types, context, issue("state.pointer_type"))
        if kind == "object":
            props = spec.get("properties", {})
            check(isinstance(props, dict), context, issue("state.pointer_type"))
            members = [f"[{json.dumps(k, ensure_ascii=False)}]: {spec_expression(v, f'{context}/{k}')}"
                       for k, v in props.items()]
            result = "z.object({" + ", ".join(members) + "})"
        elif kind == "record":
            val_spec = spec.get("values")
            val_expr = spec_expression(val_spec, context + "/*") if val_spec is not None else "z.unknown()"
            result = "z.record(z.string(), " + val_expr + ")"
        elif kind == "array":
            item_spec = spec.get("items")
            elem = spec_expression(item_spec, context + "/[]") if item_spec is not None else "z.unknown()"
            result = "z.array(" + elem + ")"
        elif "enum" in spec:
            options = spec["enum"]
            check(kind == "string" and type(options) is list and options and all(type(v) is str for v in options)
                  and len(set(options)) == len(options), context, issue("state.enum"))
            result = "z.enum(" + json.dumps(options, ensure_ascii=False) + ")"
        else:
            result = {"integer": "z.number().int()", "number": "z.number()", "boolean": "z.boolean()",
                      "string": "z.string()", "null": "z.null()"}[kind]
        for method in ("min", "max"):
            if method in spec:
                check(kind in ("integer", "number", "string", "array") and type(spec[method]) in (int, float),
                      context, issue("state.bounds", method=method))
                result += "." + method + "(" + json.dumps(spec[method], allow_nan=False) + ")"
        if spec.get("required") is False:
            result += ".optional()"
        return result

    declared = {}
    for row in rows:
        path = field(row, "path", str, "stateDraft.fields")
        typ = field(row, "type", str, path)
        field(row, "required", bool, path)
        check(path.startswith("/") and not re.search(r"~(?![01])", path) and path not in declared and typ in types,
              path, issue("state.pointer_type"))
        declared[path] = row
    rendered = set()
    def expression(value, path, present=True):
        row = declared.get(path, {})
        if row:
            rendered.add(path)
        kind = row.get("type", infer(value))
        check(type(value) in types[kind], path, issue("state.initial_type"))
        if kind == "record":
            if "values" in row:
                val_expr = spec_expression(row["values"], path + "/*")
            else:
                variants = list(dict.fromkeys(expression(v, path + "/" + k.replace("~", "~0").replace("/", "~1"))
                                              for k, v in value.items()))
                val_expr = variants[0] if len(variants) == 1 else (
                    "z.union([" + ", ".join(variants) + "])" if variants else "z.unknown()")
            result = "z.record(z.string(), " + val_expr + ")"
        elif kind == "object":
            names = list(value)
            for ptr, spec in declared.items():
                parent, _, leaf = ptr.rpartition("/")
                key = leaf.replace("~1", "/").replace("~0", "~")
                if parent == path and key not in names:
                    check(not spec["required"], ptr, issue("state.required_missing"))
                    names.append(key)
            members = []
            for key in names:
                child = path + "/" + key.replace("~", "~0").replace("/", "~1")
                base = value[key] if key in value else {"object": {}, "record": {}, "array": [], "string": "",
                    "boolean": False, "integer": 0, "number": 0, "null": None}[declared[child]["type"]]
                members.append("[" + json.dumps(key, ensure_ascii=False) + "]: " +
                               expression(base, child, present and key in value))
            result = "z.object({" + ", ".join(members) + "})"
        elif kind == "array":
            if "items" in row and not value:
                elem = spec_expression(row["items"], path + "/[]")
            else:
                variants = list(dict.fromkeys(expression(item, path + "/" + str(i)) for i, item in enumerate(value)))
                if not variants:
                    elem = spec_expression(row["items"], path + "/[]") if "items" in row else "z.unknown()"
                elif len(variants) == 1:
                    elem = variants[0]
                else:
                    elem = "z.union([" + ", ".join(variants) + "])"
            result = "z.array(" + elem + ")"
        elif "enum" in row:
            options = row["enum"]
            check(kind == "string" and type(options) is list and options and all(type(v) is str for v in options)
                  and len(set(options)) == len(options) and (not present or value in options), path,
                  issue("state.enum"))
            result = "z.enum(" + json.dumps(options, ensure_ascii=False) + ")"
        else:
            result = {"integer": "z.number().int()", "number": "z.number()", "boolean": "z.boolean()",
                      "string": "z.string()", "null": "z.null()"}[kind]
        for method in ("min", "max"):
            if method in row:
                check(kind in ("integer", "number", "string", "array") and type(row[method]) in (int, float),
                      path, issue("state.bounds", method=method))
                measure = len(value) if kind in ("string", "array") else value
                check(not present or (measure >= row[method] if method == "min" else measure <= row[method]),
                      path, issue("state.initial_type"))
                result += "." + method + "(" + json.dumps(row[method], allow_nan=False) + ")"
        return result if row.get("required", True) else result + ".optional()"
    source = expression(initial, "")
    check(set(declared) == rendered, "stateDraft.fields", issue("state.unmapped"))
    return ("export function createSchema(z) {\n  return " + source + ";\n}\n").encode()


def init_project(root, kind, *, name=None, outline=None, kits=()):
    root = Path(root).absolute()
    check(kind in ("text", "mvu"), "init --type", issue("init.type"))
    if root.exists():
        check(root.is_dir() and not reparse(root)
              and not (root / "card.json").exists() and not (root / "profile.json").exists(),
              root, issue("init.directory"))
    if isinstance(outline, (str, Path)):
        outline = obj(Path(outline))
    entries, draft = from_outline(outline, kind)
    title = name or (outline or {}).get("title") or root.name
    check(isinstance(title, str) and title.strip(), "--name", issue("project.name"))
    identifier = (outline or {}).get("id") or str(uuid.uuid4())
    project = {"projectFormat": FORMAT, "schemaVersion": 1, "id": identifier, "mode": "new", "cardType": kind,
               "targetSpec": "v2", "metadata": {"name": title, "creator": "", "character_version": "1.0",
               "creator_notes": "", "tags": []}, "cover": "cover.png",
               "greetings": [{"id": "first", "kind": "default", "file": "greetings/00-default.md"}],
               "worldbook": "worldbook/manifest.json", "kits": [], "components": [], "capabilities": {}}
    change = Changes(root)
    change.dirs.update(("worldbook", "greetings", "scripts", "regex", "ui"))
    if not (root / "cover.png").exists():
        change.add("cover.png", (ASSETS / "starter/cover.png").read_bytes())
    change.add("greetings/00-default.md", "请描述你此刻想做的事。".encode())
    if not entries and kind == "text":
        entries.append(make_entry(entries, "开场背景", ["世界"], key="world.setting"))
    for row in entries:
        change.add("worldbook/" + row["file"], (row["entry"]["comment"] + "。").encode())
    book = {"schemaVersion": 1, "book": {"defaults": dict(DEFAULTS)}, "entries": entries}
    if kind == "mvu" or kits:
        major_scaffolds(change, project, book, draft)
        plan_kits(change, project, list(kits) or list(MVU_BASE))
    change.add(project["worldbook"], encoded(book))
    change.add("card.json", encoded(project))
    change.commit()
    return project


def add_kits(root, ids):
    check(bool(ids), "add-kit", issue("kit.request_empty"))
    root = Path(root)
    project = info(root)
    original = path_in(root, "card.json").read_bytes()
    check(decode(original, "card.json") == project, "card.json", issue("project.changed"))
    change = Changes(root)
    if project["cardType"] == "text":
        file = project["worldbook"]
        previous = path_in(root, file).read_bytes()
        book = decode(previous, file)
        major_scaffolds(change, project, book, None)
        change.add(file, encoded(book), existing=previous)
    plan_kits(change, project, list(ids))
    if decode(original, "card.json") != project:
        change.add("card.json", encoded(project), existing=original)
    change.commit()
    return project


def update_kits(root, ids=(), force=False):
    root = Path(root)
    old = path_in(root, "card.json").read_bytes()
    project = info(root)
    check(decode(old, "card.json") == project, "card.json", issue("project.changed"))
    change = Changes(root)
    plan_kits(change, project, ids, update=True, force=force)
    if decode(old, "card.json") != project:
        change.add("card.json", encoded(project), existing=old)
    change.commit()
    return project


def remove_kits_cmd(root, ids, force=False):
    root = Path(root)
    old = path_in(root, "card.json").read_bytes()
    project = info(root)
    check(decode(old, "card.json") == project, "card.json", issue("project.changed"))
    change = Changes(root)
    remove_kits(change, project, ids, force=force)
    if decode(old, "card.json") != project:
        change.add("card.json", encoded(project), existing=old)
    change.commit()
    return project


def add_entry(root, title, group, *, keys=(), constant=True):
    root = Path(root)
    project = info(root)
    file = project["worldbook"]
    previous = path_in(root, file).read_bytes()
    book = decode(previous, file)
    groups = group.split("/") if isinstance(group, str) else list(group)
    check(groups and all(isinstance(x, str) and x.strip() for x in groups), "entry add", issue("entry.group"))
    row = make_entry(book["entries"], title, [slug(p) for p in groups], keys=keys, constant=constant)
    change = Changes(root)
    change.add((Path(file).parent / row["file"]).as_posix(), (title + "。").encode())
    book["entries"].append(row)
    change.add(file, encoded(book), existing=previous)
    change.commit()
    return row


def add_greeting(root, *, greeting_id=None, kind="alternate", file=None, content=None):
    root = Path(root)
    old = path_in(root, "card.json").read_bytes()
    project = info(root)
    check(kind in ("default", "alternate", "groupOnly"), "greeting add", issue("greeting.identity"))
    if kind == "groupOnly":
        project["targetSpec"] = "v3"
    greetings = field(project, "greetings", list, "card.json")
    seen = {row.get("id") for row in greetings if isinstance(row, dict)}
    index = len(greetings)
    gid = greeting_id or f"greeting-{index:02d}"
    check(gid not in seen, gid, issue("greeting.identity"))
    rel = file or f"greetings/{index:02d}-{slug(gid)}.md"
    target = path_in(root, rel)
    change = Changes(root)
    if not target.exists():
        text = (content if content is not None else "请描述这一分支的开场情境。").encode("utf-8")
        change.add(rel, text)
    greetings.append({"id": gid, "kind": kind, "file": rel})
    change.add("card.json", encoded(project), existing=old)
    change.commit()
    return greetings[-1]


def add_component(root, kind, source_file, *, component_id=None, name=None, order=None, role=None, enabled=True):
    root = Path(root)
    check(kind in ("regex", "script", "folder"), "component add", issue("component.kind"))
    old = path_in(root, "card.json").read_bytes()
    project = info(root)
    components = field(project, "components", list, "card.json")
    existing_ids = {row.get("id") for row in components if isinstance(row, dict)}
    change = Changes(root)
    rel = source_file.replace("\\", "/").lstrip("/")
    src_path = path_in(root, rel)
    cid = component_id or str(uuid.uuid4())
    if kind == "script" and rel.lower().endswith(".js"):
        check(src_path.is_file(), rel, issue("field.type", key="file", kind="file"))
        wrapper_rel = rel[:-3] + ".json"
        wrapper_path = path_in(root, wrapper_rel)
        if not wrapper_path.exists():
            wrapper = {
                "type": "script",
                "id": cid,
                "name": name or Path(rel).stem,
                "info": "",
                "enabled": enabled,
                "contentFile": Path(rel).name,
                "button": {"enabled": False, "buttons": []},
                "data": {},
            }
            change.add(wrapper_rel, encoded(wrapper))
        else:
            existing_obj = obj(wrapper_path)
            cid = component_id or existing_obj.get("id") or cid
        rel = wrapper_rel
    else:
        if src_path.is_file():
            existing_obj = obj(src_path)
            cid = component_id or existing_obj.get("id") or cid
        elif kind == "regex":
            wrapper = {
                "id": cid,
                "scriptName": name or Path(rel).stem,
                "findRegex": "/<StatusPlaceHolderImpl\\s*\\/\\s*>/gi",
                "replaceString": "",
                "trimStrings": [],
                "placement": [2],
                "disabled": not enabled,
                "markdownOnly": True,
                "promptOnly": False,
                "runOnEdit": True,
                "substituteRegex": 0,
                "minDepth": None,
                "maxDepth": None,
            }
            change.add(rel, encoded(wrapper))
        else:
            check(False, rel, issue("field.type", key="file", kind="file"))
    check(cid not in existing_ids, cid, issue("component.duplicate_id", id=cid))
    spec = {"id": cid, "kind": kind, "file": rel, "enabled": enabled, "required": True}
    if order is not None:
        spec["order"] = int(order)
    if role:
        spec["role"] = role
    components.append(spec)
    change.add("card.json", encoded(project), existing=old)
    change.commit()
    return spec


def unlock_project(root, *, card_type="text"):
    """Promote an unpacked preserve-mode project into an editable new-mode project."""
    root = Path(root).absolute()
    check(card_type in ("text", "mvu"), "unlock --type", issue("init.type"))
    old_card = path_in(root, "card.json").read_bytes()
    current = decode(old_card, "card.json")
    check(isinstance(current, dict) and current.get("projectFormat") == FORMAT
          and current.get("mode") == "preserve", "card.json.mode", issue("project.unlock_mode"))
    from card_interchange import data_path, get, helper_scripts, preserve_payloads, primary
    payloads = preserve_payloads(root, current)
    card_obj = payloads[primary(payloads)]
    data = json.loads(json.dumps(get(card_obj, data_path(card_obj)), default=str))
    residual_rel = current["preservation"]["residualFile"]
    residual_bytes = path_in(root, residual_rel).read_bytes()
    change = Changes(root)
    change.dirs.update(("worldbook", "greetings", "scripts", "regex", "ui"))
    metadata = {"name": data.get("name") or "Card",
                "creator": str(data.get("creator") or ""),
                "character_version": str(data.get("character_version") or "1.0"),
                "creator_notes": str(data.get("creator_notes") or ""),
                "tags": list(data.get("tags") or [])}
    for key in TRADITIONAL:
        if data.get(key):
            metadata[key] = str(data[key])
    ext = dict(data.get("extensions") or {})
    raw_helper = ext.pop("tavern_helper", None)
    raw_regex = ext.pop("regex_scripts", None)
    ext.pop("world", None)
    if ext:
        metadata["extensions"] = ext
    components = []
    for idx, rx in enumerate(raw_regex or []):
        if not isinstance(rx, dict):
            continue
        cid = str(rx.get("id") or f"regex-{idx:03d}")
        rx_copy = copy.deepcopy(rx)
        rx_copy["id"] = cid
        enabled = not bool(rx_copy.get("disabled", False))
        rx_copy["disabled"] = not enabled
        rel = f"regex/{idx:03d}-{slug(str(rx_copy.get('scriptName') or cid))}.json"
        change.add(rel, encoded(rx_copy))
        components.append({"id": cid, "kind": "regex", "file": rel, "enabled": enabled, "required": True})
    for idx, sc in enumerate(helper_scripts(raw_helper)):
        if isinstance(sc, list) and len(sc) == 2:
            sc = sc[1]
        if not isinstance(sc, dict) or sc.get("type") not in ("script", "folder"):
            continue
        cid = str(sc.get("id") or f"script-{idx:03d}")
        sc_copy = copy.deepcopy(sc)
        sc_copy["id"] = cid
        enabled = bool(sc_copy.get("enabled", True))
        sc_copy["enabled"] = enabled
        stem = f"{idx:03d}-{slug(str(sc_copy.get('name') or cid))}"
        if sc_copy["type"] == "script":
            js_name = f"{stem}.js"
            js_content = str(sc_copy.pop("content", ""))
            sc_copy["contentFile"] = js_name
            change.add("scripts/" + js_name, js_content.encode("utf-8"))
            rel = f"scripts/{stem}.json"
            change.add(rel, encoded(sc_copy))
            components.append({"id": cid, "kind": "script", "file": rel, "enabled": enabled, "required": True})
        else:
            rel = f"scripts/{stem}.json"
            change.add(rel, encoded(sc_copy))
            components.append({"id": cid, "kind": "folder", "file": rel, "enabled": enabled, "required": True})
    greetings = list(current.get("greetings") or [])
    if not any(g.get("kind") == "default" for g in greetings):
        default_rel = "greetings/00-default.md"
        change.add(default_rel, (str(data.get("first_mes") or "请描述你此刻想做的事。")).encode("utf-8"))
        greetings.insert(0, {"id": "first", "kind": "default", "file": default_rel})
    else:
        first_row = next(g for g in greetings if g.get("kind") == "default")
        first_path = path_in(root, first_row["file"])
        if not first_path.read_bytes().strip():
            change.add(first_row["file"], "请描述你此刻想做的事。".encode("utf-8"), existing=first_path.read_bytes())
    wb_rel = current.get("worldbook", "worldbook/manifest.json")
    wb_path = path_in(root, wb_rel)
    if wb_path.is_file():
        old_wb = wb_path.read_bytes()
        manifest = decode(old_wb, wb_rel)
        if not manifest.get("entries"):
            row = make_entry([], "开场背景", ["世界"], key="world.setting")
            change.add("worldbook/" + row["file"], "开场背景。".encode("utf-8"))
            manifest["entries"] = [row]
            change.add(wb_rel, encoded(manifest), existing=old_wb)
    else:
        row = make_entry([], "开场背景", ["世界"], key="world.setting")
        change.add("worldbook/" + row["file"], "开场背景。".encode("utf-8"))
        manifest = {"schemaVersion": 1, "book": {"defaults": dict(DEFAULTS)}, "entries": [row]}
        change.add(wb_rel, encoded(manifest))
    upgraded = {
        "projectFormat": FORMAT,
        "schemaVersion": 1,
        "id": current["id"],
        "mode": "new",
        "cardType": "text",
        "targetSpec": current.get("targetSpec", "v2"),
        "metadata": metadata,
        "cover": current.get("cover", "cover.png"),
        "greetings": greetings,
        "worldbook": wb_rel,
        "kits": [],
        "components": components,
        "capabilities": {},
    }
    if card_type == "mvu":
        wb_existing = change.files.get(wb_rel) or wb_path.read_bytes()
        book_obj = decode(wb_existing, wb_rel)
        major_scaffolds(change, upgraded, book_obj, None)
        plan_kits(change, upgraded, list(MVU_BASE))
        if wb_rel in change.files:
            change.files[wb_rel] = encoded(book_obj)
        else:
            change.add(wb_rel, encoded(book_obj), existing=wb_existing)
    change.remove(residual_rel, residual_bytes)
    change.add("card.json", encoded(upgraded), existing=old_card)
    change.commit()
    return upgraded


def export_item(root, *, worldbook=False, regex_target=None, script_target=None, out=None):
    root = Path(root).absolute()
    card = assemble_project(root)
    data = card["data"]
    ext = data.get("extensions") or {}
    if worldbook:
        payload = data["character_book"]
        default_name = f"{slug(payload.get('name') or 'worldbook')}.json"
    elif regex_target is not None:
        items = ext.get("regex_scripts") or []
        matches = [r for r in items if r.get("id") == regex_target or r.get("scriptName") == regex_target]
        check(len(matches) == 1, regex_target, issue("export.item_missing", target=regex_target))
        payload = matches[0]
        default_name = f"regex-{slug(payload.get('scriptName') or payload['id'])}.json"
    else:
        items = (ext.get("tavern_helper") or {}).get("scripts") or []
        matches = [s for s in items if s.get("id") == script_target or s.get("name") == script_target]
        check(len(matches) == 1, str(script_target), issue("export.item_missing", target=str(script_target)))
        payload = matches[0]
        default_name = f"script-{slug(payload.get('name') or payload['id'])}.json"
    dest = Path(out).absolute() if out else (root / "dist" / "items" / default_name)
    if dest.exists() and dest.is_dir():
        dest = dest / default_name
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(encoded(payload))
    return {"item": str(dest)}


def schema_source(root, caps):
    spec = field(caps, "mvu", dict, "card.json.capabilities")
    file = field(spec, "schemaFile", str, "capabilities.mvu")
    source = body(path_in(root, file))
    factory = re.compile(r"(?m)^([ \t]*)export[ \t]+(?=function[ \t]+createSchema\s*\()")
    result, count = factory.subn(r"\1", source)
    check(count == 1 and not re.search(r"(?m)^[ \t]*export\b", result), file, issue("schema.factory"))
    file = field(spec, "stateCasesFile", str, "capabilities.mvu")
    test = obj(path_in(root, file))
    check(test.get("schemaVersion") == 1, file, issue("state.version"))
    ids = set()
    for row in field(test, "cases", list, file):
        key = field(row, "id", str, file)
        check(key and key not in ids, file, issue("state.case_id"))
        ids.add(key)
        field(row, "valid", bool, key)
        field(row, "state", dict, key)
    return "const createSchema = (() => {\n" + result + "\n  return createSchema;\n})();"


def _compile_folder_scripts(folder_path, items):
    compiled = []
    for child in items:
        check(isinstance(child, dict) and child.get("type") in ("script", "folder"), folder_path, issue("script.source"))
        entry = copy.deepcopy(child)
        if entry["type"] == "folder":
            entry["scripts"] = _compile_folder_scripts(folder_path, field(entry, "scripts", list, folder_path))
        else:
            if "contentFile" in entry:
                check("content" not in entry, folder_path, issue("script.source"))
                scriptfile = path_in(folder_path.parent, field(entry, "contentFile", str, folder_path))
                del entry["contentFile"]
                js = body(scriptfile)
            else:
                js = field(entry, "content", str, folder_path)
            check(not re.search(r"</script(?:[\s/>]|$)", js, re.I), folder_path, issue("script.end_tag"))
            if re.search(r"\bMvu\s*\.\s*getMvuData\s*\(", js):
                check(re.search(r"""waitGlobalInitialized\s*\(\s*['"]Mvu['"]""", js), folder_path, issue("script.bind"))
            entry["content"] = js
        compiled.append(entry)
    return compiled


def compile_components(root, project):
    scripts, regexes, roles, files = [], [], set(), set()
    caps = field(project, "capabilities", dict, "card.json")
    schema = schema_source(root, caps) if project["cardType"] == "mvu" else None
    for spec, kit in component_catalog(root, project):
        file = field(spec, "file", str, "components")
        path = path_in(root, file)
        check(file not in files, file, issue("component.file_duplicate"))
        files.add(file)
        if not path.is_file() and not spec["required"]:
            continue
        item = obj(path)
        check(item.get("id", spec["id"]) == spec["id"], file, issue("component.id_mismatch"))
        item["id"] = spec["id"]
        enabled = spec["enabled"]
        overridden = bool(spec.get("_enabledOverridden"))
        provided = spec.get("provides", [])
        check(isinstance(provided, list) and all(isinstance(x, str) for x in provided), file, issue("component.provides"))
        row_roles = set(provided)
        if spec.get("role"):
            row_roles.add(spec["role"])
        if spec["kind"] == "regex":
            check(not (row_roles & {"runtime", "schema"}), file, issue("regex.stage"))
            check(overridden or "disabled" not in item or item["disabled"] is (not enabled), file, issue("regex.enabled"))
            item["disabled"] = not enabled
            field(item, "findRegex", str, file)
            field(item, "replaceString", str, file)
            if row_roles & {"display", "hide"}:
                check(item.get("placement") == [2] and item.get("promptOnly") is ("hide" in row_roles)
                      and item.get("markdownOnly") is ("display" in row_roles), file, issue("regex.stage"))
            if enabled:
                roles.update(row_roles)
            regexes.append(item)
        elif spec["kind"] == "folder":
            check(not (row_roles & {"runtime", "schema"}), file, issue("script.source"))
            check(item.get("type") == "folder" and (overridden or item.get("enabled", enabled) is enabled),
                  file, issue("script.source"))
            item["enabled"] = enabled
            item["scripts"] = _compile_folder_scripts(path, field(item, "scripts", list, file))
            if enabled:
                roles.update(row_roles)
            scripts.append(item)
        else:
            check(item.get("type") == "script" and (overridden or item.get("enabled", enabled) is enabled)
                  and "content" not in item, file, issue("script.source"))
            item["enabled"] = enabled
            scriptfile = path_in(path.parent, field(item, "contentFile", str, file))
            del item["contentFile"]
            if kit:
                rel = scriptfile.relative_to(path_in(root, "kits/" + kit)).as_posix()
                record = next(row for row in project["kits"] if row["id"] == kit)
                check(rel in record["files"], scriptfile, issue("kit.content_unlisted"))
            js = body(scriptfile)
            embedded_schema = False
            if kit == "mvu-runtime" or SCHEMA_MARKER in js:
                check(schema is not None and js.count(SCHEMA_MARKER) == 1, file, issue("schema.marker"))
                js = js.replace(SCHEMA_MARKER, schema)
                embedded_schema = True
            check(not re.search(r"</script(?:[\s/>]|$)", js, re.I), scriptfile,
                  issue("script.end_tag"))
            if re.search(r"\bMvu\s*\.\s*getMvuData\s*\(", js):
                check(re.search(r"""waitGlobalInitialized\s*\(\s*['"]Mvu['"]""", js), file, issue("script.bind"))
            item["content"] = js
            if enabled:
                roles.update(row_roles - {"schema"})
                if embedded_schema:
                    roles.add("schema")
            scripts.append(item)
    for folder in ("scripts", "regex"):
        directory = path_in(root, folder)
        if directory.is_dir():
            for path in directory.rglob("*.json"):
                rel = path.relative_to(root).as_posix()
                if rel in files:
                    continue
                unknown = obj(path_in(root, rel))
                if isinstance(unknown, dict):
                    check("findRegex" not in unknown and unknown.get("type") not in ("script", "folder")
                          and "contentFile" not in unknown, rel, issue("component.unlisted"))
    if project["cardType"] == "mvu":
        missing = {"runtime", "schema", "hide", "display"} - roles
        check(not missing, "card.json.components", issue("component.mvu_missing", roles=", ".join(sorted(missing))))
    return scripts, regexes


def assemble_project(root):
    root = Path(root).absolute()
    project = info(root)
    check(not ((root / "worldbook.json").exists() or "requiredExtras" in project), "card.json",
          issue("project.conflict"))
    metadata = field(project, "metadata", dict, "card.json")
    name = field(metadata, "name", str, "card.json.metadata")
    check(bool(name.strip()), "card.json.metadata.name", issue("project.name"))
    data = copy.deepcopy(metadata)
    for key in TRADITIONAL:
        data.setdefault(key, "")
        field(data, key, str, f"metadata.{key}")
    for key in ("creator", "character_version", "creator_notes"):
        data.setdefault(key, "1.0" if key == "character_version" else "")
        field(data, key, str, "metadata")
    data.setdefault("tags", [])
    check(isinstance(data["tags"], list) and all(isinstance(x, str) for x in data["tags"]), "metadata.tags", issue("metadata.tags"))
    if "character_book" in data or any(k in data for k in ("first_mes", "alternate_greetings", "group_only_greetings")):
        raise ProjectError(f"card.json.metadata · {issue('metadata.greeting')}")
    ext = data.setdefault("extensions", {})
    check(isinstance(ext, dict) and not ({"world", "tavern_helper", "regex_scripts"} & set(ext)), "metadata.extensions",
          issue("metadata.extensions"))
    greetings = {"default": [], "alternate": [], "groupOnly": []}
    seen, paths = set(), set()
    for row in field(project, "greetings", list, "card.json"):
        key = field(row, "id", str, "card.json.greetings")
        kind = field(row, "kind", str, key)
        rel = field(row, "file", str, key)
        check(kind in greetings and key and key not in seen and portable_name(rel) not in paths, key, issue("greeting.identity"))
        seen.add(key)
        paths.add(portable_name(rel))
        greetings[kind].append(body(path_in(root, rel)))
    check(len(greetings["default"]) == 1 and greetings["default"][0].strip(), "card.json.greetings", issue("greeting.default"))
    data["first_mes"], data["alternate_greetings"] = greetings["default"][0], greetings["alternate"]
    version = project.get("targetSpec", "v2")
    check(version in ("v2", "v3") and (version == "v3" or not greetings["groupOnly"]), "card.json.targetSpec",
          issue("greeting.spec"))
    if version == "v3":
        data["group_only_greetings"] = greetings["groupOnly"]
    check(isinstance(project.get("capabilities"), dict) and
          (project["cardType"] != "mvu" or isinstance(project["capabilities"].get("mvu"), dict)), "card.json.capabilities",
          issue("capability.mvu"))
    book = compile_book(root, project)
    data["character_book"] = book
    ext["world"] = book["name"]
    scripts, regexes = compile_components(root, project)
    if scripts:
        ext["tavern_helper"] = {"scripts": scripts, "variables": {}}
    if regexes:
        ext["regex_scripts"] = regexes
    return {"spec": "chara_card_" + version, "spec_version": version[1:] + ".0", "data": data}
