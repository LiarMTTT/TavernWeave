"""Publish verified pairs and preserve the last completed archive across interruptions."""
import contextlib
import copy
import os
import re
import tempfile
import time
from pathlib import Path

import starter
from card_exchange_io import encode, member, read_bytes, read_json, safe_stem, sha
from card_interchange import helper_scripts, open_png, pack_png, preserve_payloads, primary, strip_png_payloads
from card_messages import tr

STATE = ".tw-state.json"
PENDING = ".tw-pending.json"


def snapshot(root):
    card = read_json(member(root, "card.json"))
    old = member(root, "profile.json").exists()
    if card.get("projectFormat"):
        if old and member(root, "worldbook.json").exists():
            raise ValueError("工程同时存在新旧清单，请选择一个维护源")
        if card.get("mode") == "preserve":
            payloads = preserve_payloads(root, card)
            mode_kind = ("preserve", "unclassified")
        elif card.get("mode") == "new":
            from card_project import assemble_project
            result = assemble_project(root)
            if result.get("spec") == "chara_card_v3":
                v2_compat = copy.deepcopy(result)
                v2_compat["spec"] = "chara_card_v2"
                v2_compat["spec_version"] = "2.0"
                v2_data = v2_compat["data"]
                v2_data.pop("group_only_greetings", None)
                for wb_entry in (v2_data.get("character_book") or {}).get("entries") or []:
                    if isinstance(wb_entry, dict):
                        wb_entry.pop("use_regex", None)
                payloads = {"chara": v2_compat, "ccv3": result}
            else:
                payloads = {"chara": result}
            mode_kind = ("new", card.get("cardType"))
        else:
            raise ValueError("card.json/mode: 期望 new 或 preserve")
        legacy = None
    elif old:
        legacy = starter.sources(root)
        assembled = starter.assemble(legacy)
        starter.validate_card(assembled, legacy, starter.message("Candidate JSON"))
        payloads = {"chara": assembled}
        mode_kind = ("legacy", None)
    else:
        raise ValueError("card.json/projectFormat: 不是可编译的角色卡工程")
    raw_cover = read_bytes(member(root, card.get("cover", "cover.png")))
    shell = raw_cover if legacy is not None else strip_png_payloads(raw_cover)
    return payloads, shell, legacy, mode_kind


def difference(left, right, path="data"):
    if isinstance(left, dict) and isinstance(right, dict):
        for key in sorted(set(left) | set(right)):
            location = f"{path}/{key}"
            if key not in left or key not in right:
                return location
            found = difference(left[key], right[key], location)
            if found:
                return found
        return None
    if isinstance(left, list) and isinstance(right, list):
        if len(left) != len(right):
            present = {encode(w["id"]) for w in right if isinstance(w, dict) and "id" in w}
            missing = [v.get("id") for v in left if isinstance(v, dict) and
                       "id" in v and encode(v["id"]) not in present]
            return f"{path} 数量 {len(left)} / {len(right)}，差异 ID {missing[:6]}"
        for i, (a, b) in enumerate(zip(left, right)):
            found = difference(a, b, f"{path}/{i}")
            if found:
                return found
        return None
    return None if encode(left) == encode(right) else path


def _has_enabled_runtime_script(card_payload):
    data = card_payload.get("data", card_payload)
    ext = data.get("extensions") or {}
    for item in helper_scripts(ext.get("tavern_helper")):
        if isinstance(item, list) and len(item) == 2:
            item = item[1]
        if isinstance(item, dict) and item.get("type") == "script" and item.get("enabled", True):
            if isinstance(item.get("content"), str) and "createSchema" in item["content"]:
                return True
    return False


def verify_pair(files, project_snapshot):
    expected, cover, legacy, mode_kind = project_snapshot
    packed = read_json(files["json"])
    embedded, shell = open_png(read_bytes(files["png"]))
    if legacy is not None:
        for candidate, label in ((packed, "Candidate JSON"), (embedded[primary(embedded)], "Candidate PNG")):
            starter.validate_card(starter.parse(encode(candidate)), legacy, starter.message(label))
    if set(embedded) != set(expected):
        raise ValueError(f"{files['png']}: PNG 载荷集合应为 {list(expected)}，实为 {list(embedded)}")
    for key, original in expected.items():
        location = difference(original, embedded[key], key)
        if location:
            raise ValueError(f"{files['png']}: 候选 PNG 与工程不一致，字段 {location}")
    location = difference(embedded[primary(embedded)], packed, "JSON")
    if location or shell != cover:
        raise ValueError(f"{files['json']}: PNG/JSON 或封面不一致：{location or 'cover.png'}")
    if mode_kind == ("new", "mvu"):
        for target_label, payload in (("JSON", packed), ("PNG", embedded[primary(embedded)])):
            if not _has_enabled_runtime_script(payload):
                raise ValueError(f"{files['png']}: {target_label} 缺少启用的 MVU 运行时与 Schema 助手脚本")


def pair_at(directory, stem="card"):
    return {ext: member(directory, f"{stem}.{ext}") for ext in ("json", "png")}


def check(root, candidate):
    dist = member(root, "dist")
    if member(dist, PENDING).exists():
        raise ValueError("dist/.tw-pending.json: " + tr("E_RECOVERY"))
    if candidate.is_dir():
        files = pair_at(candidate)
    elif candidate.suffix.lower() in (".json", ".png"):
        files = pair_at(candidate.parent, candidate.stem)
    else:
        raise ValueError(tr("E_CANDIDATE", path=candidate))
    verify_pair(files, snapshot(root))
    return files


@contextlib.contextmanager
def writer_lock(dist):
    path = member(dist, ".tw-lock")
    with path.open("a+b") as handle:
        handle.seek(0, os.SEEK_END)
        if not handle.tell():
            handle.write(b"\0")
            handle.flush()
        handle.seek(0)
        if os.name == "nt":
            import msvcrt
            deadline = time.monotonic() + 30
            while True:
                try:
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError:
                    if time.monotonic() >= deadline:
                        raise ValueError("dist: 另一个导出尚未完成")
                    time.sleep(0.05)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield
        finally:
            handle.seek(0)
            if os.name == "nt":
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(handle, fcntl.LOCK_UN)


def atomic_bytes(path, raw):
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tw-write-")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def archived(dist, state):
    key = state["sha256"]
    if not isinstance(key, str) or not re.fullmatch("[0-9a-f]{64}", key):
        raise ValueError("dist/.tw-state.json: 无效归档摘要")
    if safe_stem(state["stem"]) != state["stem"]:
        raise ValueError("dist/.tw-state.json: 无效直达成品名")
    return pair_at(member(dist, "archive/" + key))


def previous_good(root):
    dist = member(root, "dist")
    pointer = member(dist, STATE)
    if not pointer.is_file():
        return None
    state = read_json(pointer)
    files = archived(dist, state)
    image = read_bytes(files["png"])
    if sha(image) != state["sha256"]:
        raise ValueError("上次归档 PNG 摘要不一致")
    payloads, _ = open_png(image)
    if difference(payloads[primary(payloads)], read_json(files["json"])):
        raise ValueError("上次归档 PNG 与 JSON 不一致")
    return files["png"]


def set_aliases(dist, state):
    aliases = pair_at(dist, state["stem"])
    for ext, file in archived(dist, state).items():
        raw = read_bytes(file)
        if not aliases[ext].is_file() or read_bytes(aliases[ext]) != raw:
            atomic_bytes(aliases[ext], raw)


def recover(dist):
    journal = member(dist, PENDING)
    if not journal.exists():
        return
    entry = read_json(journal)
    pointer = member(dist, STATE)
    current = read_json(pointer) if pointer.exists() else None
    previous, proposed = entry["previous"], entry["next"]
    if current != proposed and current != previous:
        raise ValueError("导出恢复记录与指针冲突，请保留现有归档")
    if current != proposed and (not previous or os.path.normcase(previous["stem"]) != os.path.normcase(proposed["stem"])):
        for ext, path in pair_at(dist, proposed["stem"]).items():
            if path.exists():
                raw = read_bytes(archived(dist, proposed)[ext])
                if read_bytes(path) != raw:
                    raise ValueError(f"恢复时发现其他文件：{path}")
                path.unlink()
    if current:
        set_aliases(dist, current)
    journal.unlink()


def export(root):
    root = Path(root).absolute()
    dist = member(root, "dist")
    dist.mkdir(exist_ok=True)
    with writer_lock(dist):
        recover(dist)
        base = snapshot(root)
        payloads, cover, legacy, _ = base
        model = payloads[primary(payloads)]
        stem = safe_stem(model.get("data", model)["name"])
        json_bytes = encode(model)
        png_bytes = starter.make_png(cover, json_bytes) if legacy is not None else pack_png(cover, payloads)
        state = {"version": 1, "sha256": sha(png_bytes), "stem": stem}
        archive = member(dist, "archive")
        archive.mkdir(exist_ok=True)
        target = member(archive, state["sha256"])
        with tempfile.TemporaryDirectory(prefix=".tw-stage-", dir=dist) as tmp:
            staging = Path(tmp) / "pair"
            staging.mkdir()
            candidate = pair_at(staging)
            candidate["json"].write_bytes(json_bytes)
            candidate["png"].write_bytes(png_bytes)
            verify_pair(candidate, base)
            fresh, fresh_cover, _, _ = snapshot(root)
            if difference(payloads, fresh) or fresh_cover != cover:
                raise ValueError("编译期间源文件已变动，请重新导出")
            if target.exists():
                verify_pair(pair_at(target), base)
                if any(read_bytes(candidate[k]) != read_bytes(pair_at(target)[k]) for k in candidate):
                    raise ValueError(f"现有归档与新成品不同：{target}")
            else:
                staging.rename(target)
        pointer = member(dist, STATE)
        previous = read_json(pointer) if pointer.exists() else None
        aliases = pair_at(dist, stem)
        if not previous or os.path.normcase(previous["stem"]) != os.path.normcase(stem):
            known_archive_hashes = set()
            if archive.is_dir():
                for entry_dir in archive.iterdir():
                    if entry_dir.is_dir():
                        for ext_name in ("json", "png"):
                            archived_file = entry_dir / f"card.{ext_name}"
                            if archived_file.is_file():
                                known_archive_hashes.add((ext_name, sha(read_bytes(archived_file))))
            for k, f in aliases.items():
                if f.exists():
                    existing_bytes = read_bytes(f)
                    if existing_bytes != read_bytes(archived(dist, state)[k]) and (k, sha(existing_bytes)) not in known_archive_hashes:
                        raise ValueError(f"直达成品与已有文件重名：{stem}")
        journal = member(dist, PENDING)
        atomic_bytes(journal, encode({"previous": previous, "next": state}))
        try:
            set_aliases(dist, state)
            atomic_bytes(pointer, encode(state))
        except OSError:
            recover(dist)
            raise
        journal.unlink()
        return target
