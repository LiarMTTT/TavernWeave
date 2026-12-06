#!/usr/bin/env python3
"""Preview, install, or verify the complete TavernWeave skills-only layout.

Python 3.9+; standard library only. No network, plugin registration, global
instruction edits, or host-discovery claims. Existing changed skills require
--replace and are retained in a backup outside the scanned skills directory.
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import stat
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def no_links(path):
    """Refuse symlinks and NTFS junctions without rejecting OneDrive cloud-sync tags."""
    for part in (path, *path.parents):
        require(not part.is_symlink() and not getattr(part, "is_junction", lambda: False)(),
                f"Linked path is not an installation target: {part}")
        try:
            st = part.lstat()
        except FileNotFoundError:
            continue
        attributes = getattr(st, "st_file_attributes", 0)
        if attributes & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400):
            tag = getattr(st, "st_reparse_tag", 0)
            require(
                tag not in (
                    0,
                    getattr(stat, "IO_REPARSE_TAG_SYMLINK", 0xA000000C),
                    getattr(stat, "IO_REPARSE_TAG_MOUNT_POINT", 0xA0000003),
                ),
                f"Reparse point is not an installation target: {part}",
            )


def resource_bytes(resource):
    return resource if isinstance(resource, bytes) else resource.read_bytes()


def tree_hash(directory, overlay=None):
    require(directory.is_dir(), f"Skill directory is missing: {directory}")
    no_links(directory)
    rows = []
    for path in sorted(directory.rglob("*")):
        no_links(path)
        require(path.is_dir() or path.is_file(), f"Non-regular skill resource: {path}")
        relative = path.relative_to(directory)
        if "__pycache__" in relative.parts or path.suffix == ".pyc":
            continue
        if path.is_file():
            selected = (overlay or {}).get(relative, path)
            digest = hashlib.sha256(resource_bytes(selected)).hexdigest()
            rows.append(f"{relative.as_posix()}\t{digest}")
    return hashlib.sha256(("\n".join(rows) + "\n").encode("utf-8")).hexdigest()


LANGUAGES = ("zh-CN", "en")
LANGUAGE_RECORD = ".tavernweave-language.json"


def locale_files(root, names, language):
    """Only project-authored prose/UI may replace an existing portable resource."""
    folder = root / "locales" / language / "skills"
    require(folder.is_dir(), f"Missing locale directory: {folder}")
    no_links(folder)
    result = {name: {} for name in names}
    for file in sorted(folder.rglob("*")):
        no_links(file)
        if file.is_dir():
            continue
        parts = file.relative_to(folder).parts
        require(len(parts) >= 2 and parts[0] in result, f"Unknown localized skill: {file}")
        name, relative = parts[0], Path(*parts[1:])
        require(relative.as_posix() in ("SKILL.md", "agents/openai.yaml") or
                (name == "tavern-card-builder" and relative.as_posix() == "authoring-detail.md") or
                (relative.parts[0] == "references" and relative.suffix == ".md"),
                f"Locale cannot replace executable or machine data: {file}")
        require(file.is_file() and (root / "skills" / name / relative).is_file(),
                f"Locale has no matching original: {file}")
        result[name][relative] = file
    if language == "zh-CN":
        for name, files in result.items():
            require(Path("SKILL.md") in files and Path("agents/openai.yaml") in files,
                    f"Missing Chinese entrypoint or UI: {name}")
    library = "consult-tavernweave-library"
    if library in result:
        localize_snapshot(root / "skills" / library, result[library], language)
    return result


def localize_snapshot(library, overlay, language):
    # A translated snapshot document has its own installed hash. Preserve the original
    # upstream source and hash, also recording the reviewed pre-translation target.
    manifest_path = Path("references/library-manifest.json")
    manifest = json.loads((library / manifest_path).read_text(encoding="utf-8-sig"))
    changed = False
    for item in manifest["documents"]:
        path = Path(item["path"])
        if path in overlay:
            localized = resource_bytes(overlay[path]).replace(b"\r\n", b"\n").replace(b"\r", b"\n")
            item.update(language=language, translatedFromHash=item["targetHash"], bytes=len(localized),
                        targetHash=hashlib.sha256(localized).hexdigest())
            changed = True
    if changed:
        picker_path = Path("assets/picker/manifest-data.js")
        picker = {key: manifest[key] for key in ("schemaVersion", "snapshotVersion", "expectedCounts",
                                                  "screening", "sourceFiles", "documents")}
        compact = json.dumps(picker, ensure_ascii=False, separators=(",", ":"))
        data = ("window.TW_LIBRARY_MANIFEST = " + compact + ";\n").encode("utf-8")
        asset = next(row for row in manifest["assets"] if row["path"] == picker_path.as_posix())
        asset.update(hash=hashlib.sha256(data).hexdigest(), bytes=len(data))
        overlay[picker_path] = data
        overlay[manifest_path] = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def check_source_revisions(root, manifest):
    catalog = manifest.get("codexLocaleReview")
    if catalog is None:
        return
    require(catalog == "locales/reviewed-sources.json", "Invalid locale review catalog")
    revisions = json.loads((root / catalog).read_text(encoding="utf-8"))
    require(isinstance(revisions, dict) and revisions, "Missing reviewed locale sources")
    for relative, expected in revisions.items():
        parts = relative.split("/")
        require(parts[0] in ("skills", "host-adapters") and all(p not in ("", ".", "..") for p in parts)
                and ":" not in relative and "\\" not in relative, f"Invalid reviewed locale path: {relative}")
        file = root / relative
        no_links(file)
        data = file.read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")
        require(hashlib.sha256(data).hexdigest() == expected, f"Stale locale source revision: {relative}")


def read_language(target):
    record = target.parent / LANGUAGE_RECORD
    no_links(record)
    if not record.exists():
        return None
    data = json.loads(record.read_text(encoding="utf-8"))
    require(isinstance(data, dict) and data.get("schemaVersion") == 1 and
            data.get("language") in LANGUAGES and isinstance(data.get("version"), str),
            f"Invalid installation language record: {record}")
    return data


def source_manifest(plugin_root):
    manifest = json.loads((plugin_root / "tavernweave-install-manifest.json").read_text(encoding="utf-8-sig"))
    names = manifest.get("skills")
    require(isinstance(names, list) and names and all(
        isinstance(name, str) and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name)
        for name in names), "Manifest skills must be safe, nonempty skill names")
    require(names == sorted(set(names)) and manifest.get("skillCount") == len(names),
            "Manifest skills must be sorted, unique, and match skillCount")
    source = plugin_root / "skills"
    actual = sorted(path.name for path in source.iterdir() if path.is_dir())
    require(actual == names, "Manifest does not match the complete source skills inventory")
    for relative in manifest.get("requiredPaths", []):
        require(isinstance(relative, str) and "\\" not in relative,
                f"Invalid required path: {relative!r}")
        parts = relative.split("/")
        require(parts[0] == "skills" and all(part not in ("", ".", "..") for part in parts),
                f"Required path is not part of the skills-only layout: {relative}")
        require((plugin_root / relative).is_file(), f"Missing required source resource: {relative}")
    return manifest


def source_inventory(plugin_root, overlays=None, manifest=None):
    plugin_root = Path(plugin_root).resolve(strict=True)
    manifest = manifest or source_manifest(plugin_root)
    hashes = {}
    for name in manifest["skills"]:
        directory = plugin_root / "skills" / name
        require((directory / "SKILL.md").is_file(), f"Missing SKILL.md: {name}")
        hashes[name] = tree_hash(directory, (overlays or {}).get(name))
    return plugin_root, manifest, hashes


def target_path(value, plugin_root):
    target = Path(os.path.abspath(Path(value).expanduser()))
    require(target.name == "skills", "Target must be an explicit directory named skills")
    no_links(target)
    require(target != plugin_root and plugin_root not in target.parents and target not in plugin_root.parents,
            "Target must be separate from the TavernWeave source checkout")
    # Path strings alone do not catch different casing on case-insensitive volumes.
    for ancestor in (target, *target.parents):
        require(not ancestor.exists() or not ancestor.samefile(plugin_root),
                "Target must be separate from the TavernWeave source checkout")
    if target.exists():
        require(not any(target.samefile(ancestor) for ancestor in plugin_root.parents),
                "Target must not contain the TavernWeave source checkout")
    require(not target.exists() or target.is_dir(), f"Target is not a directory: {target}")
    return target


def compare(target, hashes):
    missing, changed, matched = [], [], []
    for name, expected in hashes.items():
        destination = target / name
        no_links(destination)
        if not destination.exists():
            missing.append(name)
        else:
            require(destination.is_dir(), f"Existing skill is not a directory: {destination}")
            (matched if tree_hash(destination) == expected else changed).append(name)
    unrelated = sorted(path.name for path in target.iterdir() if path.name not in hashes) if target.exists() else []
    return missing, changed, matched, unrelated


@contextmanager
def installation_lock(plugin_root, target, apply):
    if not apply:
        yield
        return
    target = target_path(target, Path(plugin_root).resolve(strict=True))
    target.parent.mkdir(parents=True, exist_ok=True)
    lock = target.parent / ".tavernweave-install.lock"
    try:
        lock.mkdir()
    except FileExistsError as error:
        raise ValueError(f"Another installation or rollback owns {lock}. Check for an active operation.") from error
    try:
        yield
    finally:
        lock.rmdir()


def operate(plugin_root, target, *, apply=False, replace=False, verify=False, language=None):
    with installation_lock(plugin_root, target, apply):
        return install_selected(plugin_root, target, apply=apply, replace=replace, verify=verify, language=language)


def install_selected(plugin_root, target, *, apply=False, replace=False, verify=False, language=None):
    require(not (apply and verify), "--apply and --verify are mutually exclusive")
    plugin_root = Path(plugin_root).resolve(strict=True)
    target = target_path(target, plugin_root)
    manifest = source_manifest(plugin_root)
    localized = "codexSkillLanguages" in manifest
    overlays, previous, desired = {}, None, None
    if localized:
        require(manifest["codexSkillLanguages"] == list(LANGUAGES), "Unsupported installation language manifest")
        check_source_revisions(plugin_root, manifest)
        previous = read_language(target)
        if language is None:
            if previous:
                language = previous["language"]
            elif target.is_dir() and any((target / name).exists() for name in manifest["skills"]):
                # Legacy pre-bilingual English installs keep English unless --language zh-CN is passed.
                language = "en"
            else:
                language = "zh-CN"
        require(language in LANGUAGES, f"Unsupported language: {language}")
        overlays = locale_files(plugin_root, manifest["skills"], language)
        desired = {"schemaVersion": 1, "language": language, "version": manifest["version"]}
    else:
        require(language is None, "This source version has no selectable language")
    plugin_root, manifest, hashes = source_inventory(plugin_root, overlays, manifest)
    missing, changed, matched, unrelated = compare(target, hashes)
    receipt = {
        "status": "verified" if verify and not (missing or changed) else "preview",
        "version": manifest["version"], "layout": "skills", "target": str(target),
        "expectedSkills": len(hashes), "matchedSkills": len(matched),
        "newSkills": missing, "changedSkills": changed, "unrelatedEntries": unrelated,
        "backup": None, "hostDiscovery": "not-verified",
        "globalInstructions": "not-modified", "pluginRegistration": "not-modified",
    }
    if localized:
        receipt.update(language=language, previousLanguage=previous["language"] if previous else None,
                       recommendedLanguage="zh-CN", availableLanguages={"zh-CN": "简体中文", "en": "English"},
                       languageRecord=str(target.parent / LANGUAGE_RECORD))
    if verify:
        receipt["status"] = "verification-failed" if missing or changed or desired != previous else "verified"
        return receipt
    if not apply:
        receipt["replacementApprovalRequired"] = bool(changed) and not replace
        return receipt
    require(not changed or replace,
            "Changed skills already exist. Review the preview and use --replace to retain and replace them: "
            + ", ".join(changed))
    if not missing and not changed and desired == previous:
        receipt["status"] = "unchanged"
        return receipt

    keep_backup = bool(changed or (localized and (previous or matched) and (missing or desired != previous)))
    old_hashes = {name: tree_hash(target / name) for name in changed}
    # Stage beside skills, never inside it: backups must not become duplicate skills.
    target.parent.mkdir(parents=True, exist_ok=True)
    transaction = Path(tempfile.mkdtemp(prefix=".tavernweave-install-", dir=target.parent))
    staged, backup = transaction / "stage", transaction / "backup"
    installed, saved = [], []
    target_created = False
    try:
        staged.mkdir()
        backup.mkdir()
        for name in missing + changed:
            shutil.copytree(plugin_root / "skills" / name, staged / name,
                            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            for relative, resource in overlays.get(name, {}).items():
                (staged / name / relative).write_bytes(resource_bytes(resource))
            require(tree_hash(staged / name) == hashes[name], f"Staged skill differs from source: {name}")
        # Detect changes during preview/staging rather than clobbering concurrent edits.
        require(compare(target, hashes)[:3] == (missing, changed, matched),
                "Target inventory changed while staging; review it again")
        require(all(tree_hash(target / name) == digest for name, digest in old_hashes.items()),
                "Target contents changed while staging; review them again")
        if not target.exists():
            target.mkdir()
            target_created = True
        for name in missing + changed:
            destination = target / name
            no_links(destination)
            if name in changed:
                require(tree_hash(destination) == old_hashes[name], f"Target changed before replacement: {name}")
                destination.rename(backup / name)
                saved.append(name)
            else:
                require(not destination.exists(), f"Target appeared during installation: {name}")
            (staged / name).rename(destination)
            installed.append(name)
        require(compare(target, hashes)[:2] == ([], []), "Installed tree failed verification")
        if keep_backup:
            # Write restoration metadata before committing the selected language.
            info = {"target": str(target), "replacedSkills": saved, "newSkills": missing,
                    "beforeHashes": old_hashes, "installedHashes": hashes,
                    "previousLanguageRecord": previous, "installedLanguageRecord": desired}
            (transaction / "receipt.json").write_text(json.dumps(info, ensure_ascii=False, indent=2) + "\n",
                                                      encoding="utf-8")
        if localized:
            require(read_language(target) == previous, "Target language changed during installation")
            next_record = transaction / "language.json"
            next_record.write_text(json.dumps(desired, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            os.replace(next_record, target.parent / LANGUAGE_RECORD)
    except BaseException as error:
        failures = []
        for name in reversed(installed):
            try:
                # Do not delete a skill changed by another writer during rollback.
                require(tree_hash(target / name) == hashes[name],
                        f"Concurrent edit prevents rollback: {target / name}")
                shutil.rmtree(target / name)
            except (OSError, ValueError) as rollback_error:
                failures.append(str(rollback_error))
        for name in reversed(saved):
            try:
                require(not (target / name).exists(), f"Rollback target is occupied: {target / name}")
                (backup / name).rename(target / name)
            except (OSError, ValueError) as rollback_error:
                failures.append(str(rollback_error))
        if failures:
            raise RuntimeError(f"Rollback incomplete; preserve {transaction}: {'; '.join(failures)}") from error
        shutil.rmtree(transaction)
        if target_created and target.exists() and not any(target.iterdir()):
            target.rmdir()
        raise
    receipt.update(status="installed", matchedSkills=len(hashes))
    receipt["backup"] = str(backup) if keep_backup else None
    try:
        if keep_backup:
            shutil.rmtree(staged)
        else:
            shutil.rmtree(transaction)
    except OSError as error:
        receipt.update(status="installed-with-cleanup-warning", cleanupWarning=str(error),
                       retainedWorkDirectory=str(transaction))
    return receipt


def restore(plugin_root, target, backup, *, apply=False):
    with installation_lock(plugin_root, target, apply):
        return restore_selected(plugin_root, target, backup, apply=apply)


def restore_selected(plugin_root, target, backup, *, apply=False):
    """Restore a specific replacement, refusing changed files or stale receipts."""
    root = Path(plugin_root).resolve(strict=True)
    target = target_path(target, root)
    backup = Path(os.path.abspath(backup))
    no_links(backup)
    require(backup.name == "backup" and backup.parent.name.startswith(".tavernweave-install-") and
            backup.parent.parent == target.parent, "Backup is not a transaction for this target")
    receipt_path = backup.parent / "receipt.json"
    no_links(receipt_path)
    info = json.loads(receipt_path.read_text(encoding="utf-8"))
    require(isinstance(info, dict) and {"target", "beforeHashes", "installedHashes", "replacedSkills",
            "newSkills", "previousLanguageRecord", "installedLanguageRecord"} <= info.keys(),
            "This backup predates automatic rollback. Inspect its saved skill directories before restoring.")
    require(info.get("target") == str(target), "Recorded target does not match")
    before, after = info["beforeHashes"], info["installedHashes"]
    saved, added = info["replacedSkills"], info["newSkills"]
    manifest = json.loads((root / "tavernweave-install-manifest.json").read_text(encoding="utf-8-sig"))
    require(set(before) == set(saved) and not set(added).intersection(saved)
            and len(set(saved + added)) == len(saved + added) and set(saved + added) <= set(after)
            and set(after) <= set(manifest["skills"])
            and all(isinstance(name, str) and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name) for name in after),
            "Invalid skill inventory in backup receipt")
    desired, previous = info["installedLanguageRecord"], info["previousLanguageRecord"]
    for record in (desired, previous):
        require(record is None or (isinstance(record, dict) and record.get("schemaVersion") == 1 and
                record.get("language") in LANGUAGES and isinstance(record.get("version"), str)),
                "Invalid language in backup receipt")
    require(read_language(target) == desired, "Installation language changed after this backup")
    require(all(tree_hash(target / name) == digest for name, digest in after.items()),
            "Installed skills changed since this backup; review later work before restoring")
    require(all(tree_hash(backup / name) == digest for name, digest in before.items()),
            "Backup differs from the pre-install contents")
    result = {"status": "rollback-preview", "target": str(target), "backup": str(backup),
              "restoredSkills": saved, "removedNewSkills": added, "languageRecord": previous,
              "hostDiscovery": "not-verified"}
    if not apply:
        return result
    retained = Path(tempfile.mkdtemp(prefix=".tavernweave-rollback-", dir=target.parent))
    displaced, restored = [], []
    try:
        for name in saved + added:
            destination = target / name
            require(tree_hash(destination) == after[name], f"Installed skill changed: {name}")
            destination.rename(retained / name)
            displaced.append(name)
            if name in before:
                (backup / name).rename(destination)
                restored.append(name)
                require(tree_hash(destination) == before[name], f"Restored skill differs: {name}")
        require(read_language(target) == desired, "Language record changed during rollback")
        if previous != desired:
            state = target.parent / LANGUAGE_RECORD
            if previous is None:
                state.rename(retained / LANGUAGE_RECORD)
            else:
                temporary = retained / "language.json"
                temporary.write_text(json.dumps(previous, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                os.replace(temporary, state)
    except BaseException as error:
        try:
            for name in reversed(restored):
                require(tree_hash(target / name) == before[name], f"Concurrent change while restoring: {name}")
                (target / name).rename(backup / name)
            for name in reversed(displaced):
                require(not (target / name).exists(), f"Recovery path is occupied: {name}")
                (retained / name).rename(target / name)
        except (OSError, ValueError) as repair_error:
            raise RuntimeError(f"Restoration incomplete; preserve {backup} and {retained}: {repair_error}") from error
        raise
    result.update(status="rolled-back", retainedInstall=str(retained))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plugin-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--target", type=Path, required=True, help="e.g. ~/.agents/skills or <project>/.agents/skills")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true", help="write the previewed installation")
    mode.add_argument("--verify", action="store_true", help="read-only comparison of the installed tree")
    parser.add_argument("--rollback", type=Path, metavar="BACKUP", help="preview restoration of the retained installation; add --apply to restore")
    parser.add_argument("--language", choices=LANGUAGES, help="简体中文 (recommended for a new install) or English; upgrades keep the installed language")
    parser.add_argument("--replace", action="store_true", help="allow replacing changed skills; retain originals in backup")
    args = parser.parse_args()
    try:
        if args.rollback:
            require(not (args.language or args.verify or args.replace), "--rollback accepts --apply only")
            receipt = restore(args.plugin_root, args.target, args.rollback, apply=args.apply)
        else:
            receipt = operate(args.plugin_root, args.target, apply=args.apply, replace=args.replace,
                              verify=args.verify, language=args.language)
    except (OSError, ValueError, RuntimeError) as error:
        parser.exit(1, f"Codex skills installation failed: {error}\n")
    if not sys.stdout.isatty():
        # Receipts feed JSON readers even on Windows systems with a legacy console code page.
        sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(receipt, ensure_ascii=False, indent=2))
    return 1 if receipt["status"] == "verification-failed" else 0


if __name__ == "__main__":
    raise SystemExit(main())
