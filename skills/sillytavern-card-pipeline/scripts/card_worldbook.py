"""Worldbook source metadata, outline consumption and new-card invariants."""
import re

from card_files import issue, body, check, decode, encoded, field, obj, path_in, portable_name, slug
from card_kits import ASSETS

DEFAULTS = {"scan_depth": 2, "exclude_recursion": True, "prevent_recursion": True,
            "probability": 100, "useProbability": True}
SUITE = {
    "init": ("[InitVar]", "00-init-var.md", None),
    "projection": ("变量列表", "01-variable-list.md", 2),
    "rules": ("[mvu_update]变量更新规则", "02-update-rules.md", 1),
    "format": ("[mvu_update]变量输出格式", "03-update-format.md", 0),
}
SCAFFOLD = ASSETS / "kits/mvu-worldbook"
COMMENT_PATTERN = re.compile(r"<!--[\s\S]*?-->|<%#[\s\S]*?%>")


def make_entry(records, title, folder, *, key=None, role="ordinary", keys=(), constant=True, filename=None):
    source = "worldbook/manifest.json"
    check(isinstance(title, str) and title.strip(), source, issue("entry.title"))
    check(isinstance(keys, (list, tuple)) and all(isinstance(k, str) and k for k in keys), title, issue("entry.keys"))
    check(constant or keys, title, issue("entry.keyword_missing"))
    ids = [field(row["entry"], "id", int, source) for row in records]
    uid = max(ids, default=-1) + 1
    stable = key or "entry." + str(uid)
    check(not any(row.get("key") == stable for row in records), title, issue("entry.key_duplicate"))
    name = filename or f"{uid:03d}-{slug(title)}.md"
    path = "/".join([*folder, name])
    check(not any(portable_name(row["file"]) == portable_name(path) for row in records), path, issue("entry.file_duplicate"))
    entry = {"id": uid, "comment": title, "keys": list(keys), "constant": constant,
             "enabled": role != "init", "insertion_order": 100 + uid}
    if role in SUITE and role != "init":
        entry["extensions"] = {"position": 4, "depth": SUITE[role][2], "role": 0}
    return {"key": stable, "role": role, "file": path, "entry": entry}


def _has_state_projection(text):
    active = COMMENT_PATTERN.sub("", text).strip()
    if not active:
        return False
    if re.search(r"\{\{(?:format|get)_message_variable::stat_data(?:\.[^}\s]+)?\}\}", active):
        return True
    return "<%" in active and any(token in active for token in ("stat_data", "getvar", "getVariables"))


def from_outline(outline, kind):
    source = "outline.json"
    if outline is None:
        return [], None
    check(isinstance(outline, dict) and outline.get("schemaVersion") == 1, source, issue("outline.version"))
    check(outline.get("cardType") == kind, source, issue("outline.type"))
    field(outline, "id", str, source)
    field(outline, "title", str, source)
    nodes = field(outline, "nodes", list, source)
    by_id = {}
    for node in nodes:
        key = field(node, "id", str, source)
        check(key and key not in by_id, source, issue("outline.id", id=key))
        check(field(node, "kind", str, key) in ("group", "entry"), key, issue("outline.kind"))
        check(field(node, "title", str, key).strip(), key, issue("outline.title"))
        check("parentId" in node and (node["parentId"] is None or isinstance(node["parentId"], str)), key,
              issue("outline.parent"))
        by_id[key] = node
    entries, roles = [], []
    for key, node in by_id.items():
        parent, groups, seen = node["parentId"], [], {key}
        while parent is not None:
            check(parent in by_id and parent not in seen and by_id[parent]["kind"] == "group", key, issue("outline.cycle"))
            seen.add(parent)
            groups.append(slug(by_id[parent]["title"]))
            parent = by_id[parent]["parentId"]
        if node["kind"] != "entry":
            continue
        role = node.get("role", "ordinary")
        if role in SUITE:
            check(node["title"] == SUITE[role][0], key, issue("outline.suite_name"))
            roles.append(role)
            continue
        check(role in ("ordinary", "plot"), key, issue("outline.role", role=role))
        activation = node.get("activation", "constant")
        check(activation in ("constant", "keyword"), key, issue("outline.activation"))
        entries.append(make_entry(entries, node["title"], list(reversed(groups)) or ["entries"],
                                  key=key, role=role, keys=node.get("keys", []), constant=activation == "constant"))
    expected = set(SUITE) if kind == "mvu" else set()
    check(set(roles) == expected and len(roles) == len(expected), source, issue("outline.suite"))
    return entries, outline.get("stateDraft")


def seed_suite(change, manifest, prefix, initial, fields):
    records = manifest["entries"]
    created = []
    for role, (name, file, _) in SUITE.items():
        row = make_entry(records + created, name, ["00_变量系统"], key="state." + role, role=role, filename=file)
        raw = (SCAFFOLD / file).read_bytes()
        if role == "init" and initial is not None:
            raw = encoded(initial)
        if role == "rules" and fields:
            notes = [f"- {item['path']}：{item['note']}" for item in fields
                     if isinstance(item, dict) and isinstance(item.get("path"), str)
                     and isinstance(item.get("note"), str) and item["note"].strip()]
            if notes:
                raw = raw.rstrip(b"\r\n") + ("\n\n" + "\n".join(notes) + "\n").encode()
        change.add(prefix + row["file"], raw)
        created.append(row)
    records[:0] = created


def compile_book(root, project):
    filename = field(project, "worldbook", str, "card.json")
    source = path_in(root, filename)
    manifest = obj(source)
    check(isinstance(manifest, dict) and manifest.get("schemaVersion") == 1, filename, issue("book.version"))
    book = field(manifest, "book", dict, filename).copy()
    check("entries" not in book, filename, issue("book.entries_collision"))
    specified_defaults = book.pop("defaults", {})
    check(isinstance(specified_defaults, dict), f"{filename}.book.defaults", issue("entry.extensions"))
    defaults = {**DEFAULTS, **specified_defaults}
    check(type(defaults.get("scan_depth")) is int and defaults["scan_depth"] >= 0,
          f"{filename}.book.defaults.scan_depth", issue("entry.extensions"))
    entries = field(manifest, "entries", list, filename)
    check(entries, filename, issue("book.empty"))
    is_v3 = project.get("targetSpec", "v2") == "v3"
    seen_keys, paths, ids, suite, result = set(), set(), set(), [], []
    for row in entries:
        key = field(row, "key", str, filename)
        title = f"{filename} [{key}]"
        rel = field(row, "file", str, title)
        entry = field(row, "entry", dict, title).copy()
        check("content" not in entry, title, issue("entry.inline"))
        ident = field(entry, "id", int, title)
        check(ident >= 0 and ident not in ids and key not in seen_keys and portable_name(rel) not in paths,
              title, issue("entry.identity"))
        ids.add(ident)
        seen_keys.add(key)
        paths.add(portable_name(rel))
        entry["content"] = body(path_in(source.parent, rel))
        constant = field(entry, "constant", bool, title)
        field(entry, "enabled", bool, title)
        field(entry, "insertion_order", int, title)
        comment = field(entry, "comment", str, title)
        role = row.get("role", "ordinary")
        check(role in (*SUITE, "ordinary", "plot"), title, issue("entry.role"))
        ext = entry.get("extensions", {})
        check(isinstance(ext, dict), title, issue("entry.extensions"))
        merged_ext = {**defaults, **{k: v for k, v in ext.items() if v is not None}}
        check(type(merged_ext.get("scan_depth")) is int and merged_ext["scan_depth"] >= 0, title, issue("entry.extensions"))
        entry["extensions"] = merged_ext
        entry.setdefault("position", "after_char")
        entry.setdefault("secondary_keys", [])
        entry.setdefault("selective", False)
        if is_v3:
            entry.setdefault("use_regex", False)
            check(type(entry["use_regex"]) is bool, title, issue("field.type", key="use_regex", kind="bool"))
        keys = field(entry, "keys", list, title)
        check(all(isinstance(k, str) and k for k in keys) and (constant or not entry["enabled"] or keys), title, issue("entry.keys_missing"))
        markers = comment.lower()
        check(not ("[mvu_update]" in markers and "[mvu_plot]" in markers), title, issue("entry.prefix_conflict"))
        if role in SUITE:
            canonical, disk, _ = SUITE[role]
            suite.append(role)
            check(comment == canonical and rel.rsplit("/", 1)[-1] == disk, title, issue("suite.title"))
            check(constant and entry["enabled"] is (role != "init"), title, issue("suite.activation"))
            check(entry["content"].strip(), title, issue("suite.empty"))
            if role == "init":
                check(field(project["capabilities"]["mvu"], "initEntryKey", str, title) == key,
                      title, issue("suite.initial_binding"))
                initial = decode(entry["content"].encode(), title)
                check(isinstance(initial, dict), title, issue("suite.initial_object"))
            else:
                ext = entry["extensions"]
                check(ext.get("position") == 4 and type(ext.get("depth")) is int and ext["depth"] >= 0
                      and ext.get("role", 0) == 0, title, issue("suite.depth"))
            if role == "projection":
                check(_has_state_projection(entry["content"]), title, issue("suite.projection"))
        elif role == "ordinary":
            check(comment not in (s[0] for s in SUITE.values()) and "[initvar]" not in markers,
                  title, issue("suite.role_binding"))
        result.append(entry)
    expected_suite = set(SUITE) if project["cardType"] == "mvu" else set()
    check(set(suite) == expected_suite and len(suite) == len(expected_suite), filename, issue("suite.order"))
    metadata = project["metadata"]
    version = metadata.get("character_version", "1.0")
    major = re.match(r"v?(\d+)", version, re.I)
    book.setdefault("name", f"{metadata['name']} v{major.group(1) if major else '1'}")
    check(isinstance(book["name"], str) and book["name"].strip(), filename, issue("book.name"))
    book.setdefault("extensions", {})
    field(book, "extensions", dict, filename).update(tavernweave_id=project["id"], version=version)
    book["entries"] = result
    return book
