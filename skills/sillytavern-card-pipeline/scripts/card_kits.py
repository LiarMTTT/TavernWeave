"""Copy versioned kit resources at install time; build from project-local snapshots only."""
import re
from pathlib import Path

from card_files import issue, ProjectError, check, decode, digest, field, obj, path_in, reparse

ASSETS = Path(__file__).resolve().parents[1] / "assets"
KIT_SOURCES = {
    "mvu-runtime": ASSETS / "kits/mvu-runtime",
    "mvu-regex": ASSETS / "kits/mvu-regex",
    "mvu-fold": ASSETS / "kits/mvu-fold",
    "mvu-hide": ASSETS / "kits/mvu-hide",
}
MVU_BASE = ("mvu-runtime", "mvu-regex")


def tree(directory):
    check(directory.is_dir() and not reparse(directory), directory, issue("kit.source"))
    result = {}
    for p in sorted(directory.rglob("*")):
        check(not reparse(p), p, issue("kit.link"))
        if p.is_file():
            relative = p.relative_to(directory).as_posix()
            path_in(directory, relative)
            result[relative] = p.read_bytes()
    check("kit.json" in result, directory, issue("kit.manifest"))
    return result


def describe(files, name):
    source = f"kits/{name}/kit.json"
    meta = decode(files["kit.json"], source)
    check(field(meta, "id", str, source) == name, source, issue("kit.id"))
    version = field(meta, "version", str, source)
    check(re.fullmatch(r"\d+\.\d+\.\d+(?:[-+][\w.-]+)?", version), source, issue("kit.version"))
    field(meta, "components", list, source)
    deps = meta.get("dependencies", [])
    check(isinstance(deps, list) and all(isinstance(dep, str) for dep in deps), source,
          issue("kit.dependencies"))
    conflicts = meta.get("conflicts", [])
    check(isinstance(conflicts, list) and all(isinstance(c, str) for c in conflicts), source,
          issue("kit.dependencies"))
    return meta


def snapshot(root, record, *, allow_missing=False):
    name = field(record, "id", str, "card.json.kits")
    directory = path_in(root, "kits/" + name)
    expected = field(record, "files", dict, f"card.json.kits.{name}")
    check("kit.json" in expected, name, issue("kit.record"))
    found = {}
    for rel, old_hash in expected.items():
        target = path_in(directory, rel)
        check(isinstance(old_hash, str) and re.fullmatch("[0-9a-f]{64}", old_hash), target, issue("kit.hash"))
        if target.is_file():
            found[rel] = target.read_bytes()
            if not allow_missing:
                check(digest(found[rel]) == old_hash, target, issue("kit.drift"))
        elif not allow_missing:
            raise ProjectError(f"{target} · {issue('kit.file_missing')}")
    return found


def plan_kits(change, project, requested, *, update=False, force=False):
    records = field(project, "kits", list, "card.json")
    locked = {}
    for row in records:
        key = field(row, "id", str, "card.json.kits")
        check(key not in locked, key, issue("kit.duplicate"))
        locked[key] = row
    queue = list(requested)
    check(all(isinstance(k, str) and k in KIT_SOURCES for k in queue), "kits", issue("kit.unknown"))
    if update:
        queue = queue or list(locked)
        check(all(k in locked for k in queue), "update-kit", issue("kit.not_installed"))
    else:
        queue = list(dict.fromkeys([*MVU_BASE, *queue])) if queue else []
    done = set()
    while queue:
        name = queue.pop(0)
        if name in done:
            continue
        done.add(name)
        previous = locked.get(name)
        if previous and not update:
            continue
        check(name in KIT_SOURCES, name, issue("kit.provider"))
        files = tree(KIT_SOURCES[name])
        meta = describe(files, name)
        declared_conflicts = set(meta.get("conflicts", []))
        for existing_name, existing_row in locked.items():
            if existing_name == name:
                continue
            existing_files = snapshot(change.root, existing_row, allow_missing=True)
            existing_conflicts = set(describe(existing_files, existing_name).get("conflicts", [])) if "kit.json" in existing_files else set()
            if existing_name in declared_conflicts or name in existing_conflicts:
                raise ProjectError(f"{name} · {issue('kit.incompatible', other=existing_name)}")
        prefix = "kits/" + name + "/"
        old = snapshot(change.root, previous, allow_missing=True) if previous else {}
        old_hashes = previous["files"] if previous else {}
        altered = [rel for rel, h in old_hashes.items() if rel not in old or digest(old[rel]) != h]
        check(not altered or force, prefix, issue("kit.conflict", files=", ".join(altered)))
        for rel, contents in files.items():
            if old.get(rel) != contents:
                change.add(prefix + rel, contents, existing=old.get(rel))
        for rel in old.keys() - files.keys():
            change.remove(prefix + rel, old[rel])
        new = {"id": name, "version": meta["version"], "files": {key: digest(v) for key, v in files.items()}}
        if previous is None:
            records.append(new)
        else:
            records[records.index(previous)] = new
        locked[name] = new
        for dep in meta.get("dependencies", []):
            if dep not in locked:
                queue.append(dep)


def remove_kits(change, project, requested, *, force=False):
    check(bool(requested), "remove-kit", issue("kit.request_empty"))
    records = field(project, "kits", list, "card.json")
    locked = {field(row, "id", str, "card.json.kits"): row for row in records}
    targets = list(dict.fromkeys(requested))
    check(all(isinstance(k, str) and k in locked for k in targets), "remove-kit", issue("kit.not_installed"))
    for row in records:
        name = row["id"]
        if name in targets:
            continue
        files = snapshot(change.root, row, allow_missing=True)
        if "kit.json" in files:
            deps = set(describe(files, name).get("dependencies", []))
            check(not (deps & set(targets)), name, issue("kit.in_use", kit=name))
    overrides = project.get("componentOverrides")
    removed_ids = set()
    for name in targets:
        previous = locked[name]
        prefix = "kits/" + name + "/"
        old = snapshot(change.root, previous, allow_missing=True)
        if "kit.json" in old:
            for spec in describe(old, name).get("components", []):
                if isinstance(spec, dict) and isinstance(spec.get("id"), str):
                    removed_ids.add(spec["id"])
        old_hashes = previous["files"]
        altered = [rel for rel, h in old_hashes.items() if rel not in old or digest(old[rel]) != h]
        check(not altered or force, prefix, issue("kit.conflict", files=", ".join(altered)))
        for rel, contents in old.items():
            change.remove(prefix + rel, contents)
        records.remove(previous)
    if isinstance(overrides, dict):
        for cid in removed_ids:
            overrides.pop(cid, None)


def component_catalog(root, project):
    """Resolve all published components in customizable execution order."""
    raw_items = []
    ids = set()
    versions = {}
    dependencies = []
    conflicts = []
    for record in field(project, "kits", list, "card.json"):
        name = field(record, "id", str, "card.json.kits")
        check(name not in versions, name, issue("kit.duplicate_id"))
        files = snapshot(root, record)
        meta = describe(files, name)
        check(meta["version"] == record.get("version"), name, issue("kit.version_drift"))
        versions[name] = meta["version"]
        dependencies.extend(meta.get("dependencies", []))
        for other in meta.get("conflicts", []):
            conflicts.append((name, other))
        for spec in meta["components"]:
            file = field(spec, "file", str, f"kits/{name}/kit.json")
            check(file in files, file, issue("kit.file_unlisted"))
            raw_items.append((dict(spec, file="kits/" + name + "/" + file), name))
    check(set(dependencies) <= set(versions), "card.json.kits", issue("kit.dependency_missing"))
    for name, other in conflicts:
        check(other not in versions, name, issue("kit.incompatible", other=other))
    for row in field(project, "components", list, "card.json"):
        raw_items.append((dict(row), None))
    overrides = project.get("componentOverrides", {})
    check(isinstance(overrides, dict), "card.json.componentOverrides", issue("field.type", key="componentOverrides", kind="dict"))
    ordered = []
    for index, (row, kit) in enumerate(raw_items):
        source = f"kits/{kit}/kit.json" if kit else "card.json.components"
        cid = field(row, "id", str, source)
        check(cid and cid not in ids, source, issue("component.duplicate_id", id=cid))
        ids.add(cid)
        check(field(row, "kind", str, source) in ("regex", "script", "folder"), cid, issue("component.kind"))
        field(row, "enabled", bool, cid)
        field(row, "required", bool, cid)
        if "order" in row:
            check(type(row["order"]) is int, cid, issue("field.type", key="order", kind="int"))
        override = overrides.get(cid)
        if override is not None:
            check(isinstance(override, dict), f"componentOverrides.{cid}", issue("field.type", key=cid, kind="dict"))
            if "enabled" in override:
                check(type(override["enabled"]) is bool, f"componentOverrides.{cid}", issue("field.type", key="enabled", kind="bool"))
                row["enabled"] = override["enabled"]
                row["_enabledOverridden"] = True
            if "order" in override:
                check(type(override["order"]) is int, f"componentOverrides.{cid}", issue("field.type", key="order", kind="int"))
                row["order"] = override["order"]
        effective_order = row.get("order", 50)
        ordered.append((effective_order, index, row, kit))
    unknown_overrides = set(overrides) - ids
    check(not unknown_overrides, "card.json.componentOverrides",
          issue("component.override_unknown", ids=", ".join(sorted(unknown_overrides))))
    ordered.sort(key=lambda item: (item[0], item[1]))
    return [(row, kit) for _, _, row, kit in ordered]
