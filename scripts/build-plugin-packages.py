#!/usr/bin/env python3
"""Build and verify the native TavernWeave plugin ZIPs from one Git commit.

Inputs are committed blobs only. The output directory must be new and outside
the source checkout. This is an offline compatibility check, not host acceptance.
"""

import argparse
import hashlib
import json
import re
import subprocess
import tempfile
import unicodedata
import zipfile
from datetime import datetime, timezone
from pathlib import Path


ROOT = "tavernweave-agent-skills/"
COMMON_FILES = {
    "tavernweave-install-manifest.json", "README.md", "CHANGELOG.md",
    "LICENSE", "THIRD_PARTY_NOTICES.md",
    "scripts/install-codex-skills.py",
    "scripts/install-tavernweave.ps1", "scripts/verify-install.ps1",
    "scripts/manage-host-front-door.ps1", "scripts/sync-guidance.mjs",
}
MANIFESTS = {"Codex": ".codex-plugin/plugin.json", "Claude-ZCode": ".claude-plugin/plugin.json"}
PORTABLE_SCHEMA = "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"
CODEX_ONLY = {"scripts/register-local.ps1"}
CODEX_LOCALE_FILES = {"scripts/check-codex-locales.py"}
# Claude Code plugin components discovered at the plugin root; Codex never receives them.
CLAUDE_ONLY_PREFIXES = ("hooks/", "agents/")
RUNTIME_PATHS = {
    "docs/plugin-guide.md",
    "skills/consult-tavernweave-library/references/plugin-runtime.md",
}
DOCS = [
    "https://agent-plugins.org/specification",
    "https://developers.openai.com/plugins/build/plugins",
    "https://developers.openai.com/plugins/deploy/submission-errors",
    "https://zcode.z.ai/cn/docs/plugin",
]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def git(repo, *args, input_bytes=None):
    command = ["git", f"--work-tree={repo}", *args]
    result = subprocess.run(command, cwd=repo, input=input_bytes, capture_output=True)
    if result.returncode:
        raise ValueError(f"git {args[0]} failed: {result.stderr.decode('utf-8', 'replace').strip()}")
    return result.stdout


def safe_member(name, seen):
    require(isinstance(name, str) and name and "\\" not in name and "\x00" not in name,
            f"unsafe archive path: {name!r}")
    parts = name.split("/")
    require(not name.startswith("/") and not re.match(r"^[A-Za-z]:", name), f"absolute archive path: {name}")
    require(len(parts) <= 20 and all(part not in ("", ".", "..") for part in parts),
            f"unsafe archive path segments: {name}")
    normalized = unicodedata.normalize("NFC", name).casefold()
    require(normalized not in seen, f"case/Unicode archive collision: {name}")
    seen.add(normalized)


def committed_files(repo, ref):
    commit = git(repo, "rev-parse", "--verify", f"{ref}^{{commit}}").decode().strip()
    raw = git(repo, "ls-tree", "-r", "-z", "--full-tree", commit)
    tracked = {}
    for entry in raw.split(b"\0"):
        if not entry:
            continue
        metadata, path = entry.split(b"\t", 1)
        mode, kind, oid = metadata.decode("ascii").split()
        tracked[path.decode("utf-8")] = (mode, kind, oid)
    selected = {
        name: value for name, value in tracked.items()
        if name in COMMON_FILES or name in MANIFESTS.values() or name in CODEX_ONLY | CODEX_LOCALE_FILES
        or name.startswith(("skills/", "docs/", "host-adapters/", "locales/") + CLAUDE_ONLY_PREFIXES)
    }
    require(COMMON_FILES | set(MANIFESTS.values()) | CODEX_ONLY <= selected.keys(),
            "missing required package file in committed source")
    require(any(name.startswith("docs/") for name in selected), "docs/ is missing")
    require(any(name.startswith("host-adapters/") for name in selected), "host-adapters/ is missing")
    seen = set()
    for name, (mode, kind, _oid) in selected.items():
        safe_member(ROOT + name, seen)
        require(kind == "blob" and mode in ("100644", "100755"), f"non-regular source file: {name}")
    return commit, tracked, selected


def read_blobs(repo, selected):
    oids = sorted({oid for _mode, _kind, oid in selected.values()})
    raw = git(repo, "cat-file", "--batch", input_bytes=("\n".join(oids) + "\n").encode("ascii"))
    blobs = {}
    offset = 0
    for expected in oids:
        end = raw.index(b"\n", offset)
        oid, kind, length = raw[offset:end].decode("ascii").split()
        require((oid, kind) == (expected, "blob"), f"unexpected Git object: {expected}")
        start = end + 1
        offset = start + int(length)
        blobs[oid] = raw[start:offset]
        require(raw[offset:offset + 1] == b"\n", f"truncated Git blob: {oid}")
        offset += 1
    require(offset == len(raw), "unexpected trailing Git object data")
    return {name: blobs[oid] for name, (_mode, _kind, oid) in selected.items()}


def json_object(data, path):
    value = json.loads(data.decode("utf-8"))
    require(isinstance(value, dict), f"JSON root is not an object: {path}")
    return value


def text_field(value, limit, label, single_line=False):
    require(isinstance(value, str) and 0 < len(value) <= limit, f"{label} must be 1-{limit} characters")
    if single_line:
        require("\n" not in value and "\r" not in value, f"{label} must be one line")


def is_allowed_locale_skill_relative(skill_name, rel_posix):
    return (
        rel_posix in ("SKILL.md", "agents/openai.yaml")
        or (skill_name == "tavern-card-builder" and rel_posix == "authoring-detail.md")
        or (rel_posix.startswith("references/") and rel_posix.endswith(".md"))
    )


def localize_library_payload(payload, localized_rel_paths, language):
    library_prefix = "skills/consult-tavernweave-library/"
    manifest_key = library_prefix + "references/library-manifest.json"
    if manifest_key not in payload or not localized_rel_paths:
        return
    manifest = json.loads(payload[manifest_key][1].decode("utf-8-sig"))
    changed = False
    for item in manifest.get("documents", []):
        doc_rel = item["path"]
        if doc_rel not in localized_rel_paths:
            continue
        doc_key = library_prefix + doc_rel
        localized = payload[doc_key][1].replace(b"\r\n", b"\n").replace(b"\r", b"\n")
        item.update(
            language=language,
            translatedFromHash=item["targetHash"],
            bytes=len(localized),
            targetHash=hashlib.sha256(localized).hexdigest(),
        )
        changed = True
    if not changed:
        return
    picker_rel = "assets/picker/manifest-data.js"
    picker = {
        key: manifest[key]
        for key in ("schemaVersion", "snapshotVersion", "expectedCounts", "screening", "sourceFiles", "documents")
    }
    compact = json.dumps(picker, ensure_ascii=False, separators=(",", ":"))
    picker_bytes = ("window.TW_LIBRARY_MANIFEST = " + compact + ";\n").encode("utf-8")
    asset = next(row for row in manifest["assets"] if row["path"] == picker_rel)
    asset.update(hash=hashlib.sha256(picker_bytes).hexdigest(), bytes=len(picker_bytes))
    payload[library_prefix + picker_rel] = ("100644", picker_bytes, "generated")
    manifest_bytes = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    payload[manifest_key] = ("100644", manifest_bytes, "generated")


def validate_source(contents, selected, tracked=None):
    install = json_object(contents["tavernweave-install-manifest.json"], "install manifest")
    manifests = {host: json_object(contents[path], path) for host, path in MANIFESTS.items()}
    version = install.get("version")
    require(isinstance(version, str) and re.fullmatch(r"\d+\.\d+\.\d+", version), "invalid package version")
    require(install.get("package") == ROOT.rstrip("/"), "installation package identity mismatch")
    require(install.get("hostFrontDoor", {}).get("version") == version, "host front door version mismatch")
    skills = sorted(name.split("/")[1] for name in selected if re.fullmatch(r"skills/[^/]+/SKILL\.md", name))
    require(len(skills) > 0 and len(set(skills)) == len(skills), "package must contain unique native Skills")
    require(install.get("skillCount") == len(skills) and install.get("skills") == skills,
            "declared Skills do not match committed SKILL.md files")
    if "codexSkillLanguages" in install:
        require(CODEX_LOCALE_FILES <= selected.keys(), "missing Codex localization validator")
        require(install["codexSkillLanguages"] == ["zh-CN", "en"], "unsupported Codex locale manifest")
        for skill in skills:
            for entry in ("SKILL.md", "agents/openai.yaml"):
                require(f"locales/zh-CN/skills/{skill}/{entry}" in selected, f"missing Chinese {entry}: {skill}")
        require(any(name.startswith("locales/en/skills/") for name in selected), "missing English locale")
        catalogue = "locales/reviewed-sources.json"
        require(catalogue in contents and "locales/authoring-rules.json" in contents,
                "missing reviewed locale revisions or authoring rules")
        for language in install["codexSkillLanguages"]:
            require(f"locales/{language}/host-adapters/tavernweave-front-door.md" in selected,
                    f"missing {language} front door")
        for name in selected:
            if name.startswith(("locales/en/skills/", "locales/zh-CN/skills/")):
                parts = name.split("/")
                require(len(parts) >= 4 and parts[3] in skills, f"unknown localized skill: {name}")
                rel_posix = "/".join(parts[4:])
                require(is_allowed_locale_skill_relative(parts[3], rel_posix),
                        f"locale cannot replace executable or machine data: {name}")
        localized = {name.split("/", 2)[2] for name in selected
                     if name.startswith(("locales/en/", "locales/zh-CN/"))}
        revisions = json_object(contents[catalogue], catalogue)
        require(set(revisions) == localized, "locale revision inventory differs")
        for source in localized:
            require(source in contents, f"missing original resource: {source}")
            data = contents[source].replace(b"\r\n", b"\n").replace(b"\r", b"\n")
            require(hashlib.sha256(data).hexdigest() == revisions[source], f"stale locale revision: {source}")
    declared = list(install.get("requiredPaths", [])) + list(install.get("hostFrontDoor", {}).get("requiredSourcePaths", []))
    require(RUNTIME_PATHS <= selected.keys(), "plugin guide or runtime reference missing from package")
    require("skills/consult-tavernweave-library/references/plugin-runtime.md" in install.get("requiredPaths", []),
            "runtime reference must be declared in requiredPaths for standalone Skill installation")
    for group, fields in (("hostFrontDoor", ("managedBlock", "hostMap", "manager")),
                          ("communication", ("reference", "preferenceManager"))):
        object_value = install.get(group, {})
        require(isinstance(object_value, dict), f"invalid {group}")
        declared.extend(object_value.get(field) for field in fields if field in object_value)
    for path in declared:
        require(isinstance(path, str) and path in selected, f"declared path missing from package: {path}")
    dsh_plugin = install.get("dshPlugin", {})
    if dsh_plugin:
        require(dsh_plugin.get("status") in ("preview-plugin-bundle", "plugin-bundle"),
                "invalid DSH plugin status")
        require(dsh_plugin.get("package") == "liarmttt-tavernweave-dsh", "invalid DSH plugin package")
        require(dsh_plugin.get("presetId") == "tavernweave", "invalid DSH plugin preset id")
        # The contract/plugin files ship in the host packages; the build script is repository tooling
        # and is validated against the committed tree instead of the ZIP payload.
        for field in ("contract", "entry", "patch", "packageManifest"):
            path = dsh_plugin.get(field)
            require(isinstance(path, str) and path in selected, f"declared DSH plugin path missing from package: {path}")
        build_script = dsh_plugin.get("buildScript")
        require(isinstance(build_script, str) and tracked is not None and build_script in tracked,
                f"declared DSH build script missing from committed source: {build_script}")
    claude_plugin = install.get("claudePlugin", {})
    if claude_plugin:
        for field in ("hooks", "frontDoorHook", "presetAgent", "soulSwitch", "soulSwitchTypes"):
            path = claude_plugin.get(field)
            if field.startswith("soulSwitch") and path is None:
                continue
            require(isinstance(path, str) and path.startswith(CLAUDE_ONLY_PREFIXES) and path in selected,
                    f"declared Claude plugin path missing from package: {path}")
        require(claude_plugin.get("presetAgentId") == f"{install['package']}:"
                + claude_plugin["presetAgent"].rsplit("/", 1)[-1].removesuffix(".md"),
                "Claude preset agent id must be <plugin>:<agent file name>")
    agy_plugin = install.get("antigravityPlugin", {})
    if agy_plugin:
        require(agy_plugin.get("status") == "plugin-bundle", "invalid Antigravity plugin status")
        for field in ("packageManifest", "logo", "i18n", "presetAgent", "presetAgentZhCN", "guide"):
            path = agy_plugin.get(field)
            require(isinstance(path, str) and path in selected,
                    f"declared Antigravity plugin path missing from package: {path}")
        build_script = agy_plugin.get("buildScript")
        require(isinstance(build_script, str) and tracked is not None and build_script in tracked,
                f"declared Antigravity build script missing from committed source: {build_script}")
    for host, manifest in manifests.items():
        require(manifest.get("name") == install["package"] and manifest.get("version") == version,
                f"{host} manifest identity or version mismatch")
        text_field(manifest.get("description"), 1024, f"{host} description")
        author = manifest.get("author")
        require(isinstance(author, dict), f"{host} author missing")
        text_field(author.get("name"), 120, f"{host} author.name")
    codex = manifests["Codex"]
    require(codex.get("skills") == "./skills/", "Codex skills path must be ./skills/")
    onboarding = codex.get("extensions", {}).get("com.openai", {}).get("onboardingSkill")
    require(onboarding == "./skills/consult-tavernweave-library/SKILL.md",
            "Codex onboarding Skill must use the bundled consult Skill")
    require(onboarding[2:] in selected, "Codex onboarding Skill missing")
    ui = codex.get("interface")
    require(isinstance(ui, dict), "Codex interface missing")
    for key, limit, one_line in (("displayName", 30, True), ("shortDescription", 30, True),
                                 ("longDescription", 4000, False), ("developerName", 80, True)):
        text_field(ui.get(key), limit, f"interface.{key}", one_line)
    require(ui.get("category") in ("Productivity", "Creativity", "Developer Tools", "Business & Operations",
                                    "Data & Analytics", "Communication", "Education & Research", "Security",
                                    "Finance", "Healthcare", "Travel", "Entertainment", "Other"),
            "unsupported Codex category")
    capabilities = ui.get("capabilities", [])
    require(isinstance(capabilities, list) and len(capabilities) <= 20, "invalid capabilities")
    for item in capabilities:
        text_field(item, 120, "capability", True)
    prompts = ui.get("defaultPrompt", [])
    require(isinstance(prompts, list) and len(prompts) <= 3, "invalid starter prompts")
    normalized_prompts = set()
    for prompt in prompts:
        text_field(prompt, 128, "starter prompt", True)
        require("@" not in prompt, "starter prompt must not include an MCP mention")
        normalized = " ".join(unicodedata.normalize("NFC", prompt).split()).casefold()
        require(normalized not in normalized_prompts, "duplicate starter prompts")
        normalized_prompts.add(normalized)
    require(not any(key in codex for key in ("mcpServers", "apps", "hooks")), "unexpected runtime component")
    return version, skills


def codex_portable_manifest(compat):
    """Derive the portable root solely from the validated Codex compatibility file."""
    fields = ("name", "version", "description", "author", "homepage", "repository", "license", "keywords")
    author = compat["author"]
    require(set(author) <= {"name", "url", "email"} and all(isinstance(x, str) for x in author.values()),
            "unsupported portable plugin author")
    for field in ("homepage", "repository", "license"):
        require(field not in compat or isinstance(compat[field], str), f"invalid portable plugin {field}")
    keywords = compat.get("keywords", [])
    require(isinstance(keywords, list) and all(isinstance(k, str) for k in keywords),
            "invalid portable plugin keywords")
    # The inline OpenAI extension replaces the compatibility overlay as a unit.
    # Include both settings. Portable hosts discover skills/ by convention.
    settings = compat["extensions"]["com.openai"]
    require(set(settings) == {"onboardingSkill"}, "unmapped Codex plugin extension setting")
    return {"$schema": PORTABLE_SCHEMA, **{k: compat[k] for k in fields if k in compat},
            "extensions": {"com.openai": {**settings, "interface": compat["interface"]}}}


def package_names(version):
    return {host: f"TavernWeave-{host}-v{version}.zip" for host in MANIFESTS}


def write_zip(path, names, contents, selected, stamp):
    require(len(names) <= 5000, "archive has too many entries")
    require(sum(len(contents[name]) for name in names) <= 512 * 1024 * 1024, "archive expands past 512 MiB")
    with zipfile.ZipFile(path, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name in sorted(names):
            require(len(contents[name]) <= 100 * 1024 * 1024, f"archive member too large: {name}")
            info = zipfile.ZipInfo(ROOT + name, stamp)
            info.create_system = 3
            info.external_attr = int(selected[name][0], 8) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, contents[name], compresslevel=9)
    require(path.stat().st_size <= 100_000_000, "compressed ZIP exceeds 100 MB")


def verify_zip(path, names, contents, selected):
    inventory = []
    seen = set()
    with zipfile.ZipFile(path) as archive:
        entries = archive.infolist()
        require(len(entries) == len(names) <= 5000, f"archive entry count mismatch: {path.name}")
        require(sum(entry.file_size for entry in entries) <= 512 * 1024 * 1024,
                f"archive expands past 512 MiB: {path.name}")
        require({entry.filename for entry in entries} == {ROOT + name for name in names},
                f"archive files differ from selection: {path.name}")
        require(archive.testzip() is None, f"archive CRC failed: {path.name}")
        for entry in entries:
            safe_member(entry.filename, seen)
            require(entry.filename.startswith(ROOT) and not entry.is_dir(), "archive root or file type mismatch")
            require(not entry.flag_bits & 1, f"encrypted member: {entry.filename}")
            require(entry.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED),
                    f"unsupported compression: {entry.filename}")
            mode = (entry.external_attr >> 16) & 0o170000
            require(mode in (0, 0o100000), f"non-regular archive member: {entry.filename}")
            require(entry.file_size <= 100 * 1024 * 1024, f"oversize archive member: {entry.filename}")
            name = entry.filename[len(ROOT):]
            data = archive.read(entry)
            require(data == contents[name], f"archive byte mismatch with expected payload: {name}")
            item = {"path": name, "gitBlob": selected[name][2], "bytes": len(data),
                    "sha256": hashlib.sha256(data).hexdigest()}
            if name == "plugin.json":
                item["derivedFrom"] = MANIFESTS["Codex"]
            inventory.append(item)
    require(path.stat().st_size <= 100_000_000, f"compressed ZIP exceeds 100 MB: {path.name}")
    return inventory


def write_generated_zip(path, payload_map, stamp):
    require(len(payload_map) <= 5000, "archive has too many entries")
    require(sum(len(data) for _mode, data, _blob in payload_map.values()) <= 512 * 1024 * 1024,
            "archive expands past 512 MiB")
    with zipfile.ZipFile(path, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name in sorted(payload_map):
            mode_str, data, _blob = payload_map[name]
            require(len(data) <= 100 * 1024 * 1024, f"archive member too large: {name}")
            info = zipfile.ZipInfo(ROOT + name, stamp)
            info.create_system = 3
            info.external_attr = int(mode_str, 8) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, data, compresslevel=9)
    require(path.stat().st_size <= 100_000_000, "compressed ZIP exceeds 100 MB")
    inventory = []
    seen = set()
    with zipfile.ZipFile(path) as archive:
        entries = archive.infolist()
        require(len(entries) == len(payload_map) <= 5000, f"archive entry count mismatch: {path.name}")
        require({entry.filename for entry in entries} == {ROOT + name for name in payload_map},
                f"archive files differ from selection: {path.name}")
        require(archive.testzip() is None, f"archive CRC failed: {path.name}")
        for entry in entries:
            safe_member(entry.filename, seen)
            name = entry.filename[len(ROOT):]
            data = archive.read(entry)
            expected_mode, expected_bytes, blob_id = payload_map[name]
            require(data == expected_bytes, f"archive byte mismatch: {name}")
            inventory.append({"path": name, "gitBlob": blob_id, "bytes": len(data),
                              "sha256": hashlib.sha256(data).hexdigest()})
    return inventory


def build_antigravity_payload(language, install, version, contents, selected):
    agy = install["antigravityPlugin"]
    template = json_object(contents[agy["packageManifest"]], agy["packageManifest"])
    i18n_table = json_object(contents[agy["i18n"]], agy["i18n"])
    require(language in i18n_table, f"missing Antigravity locale entry: {language}")
    locale_meta = i18n_table[language]
    payload = {}
    for name in sorted(selected):
        if name.startswith("skills/") and not re.fullmatch(r"skills/[^/]+/agents/openai\.yaml", name):
            payload[name] = (selected[name][0], contents[name], selected[name][2])
    prefix = f"locales/{language}/skills/"
    library_localized = set()
    for name in sorted(selected):
        if name.startswith(prefix):
            rel = name[len(f"locales/{language}/"):]
            parts = rel.split("/")
            require(len(parts) >= 3 and is_allowed_locale_skill_relative(parts[1], "/".join(parts[2:])),
                    f"locale cannot replace executable or machine data: {name}")
            if not re.fullmatch(r"skills/[^/]+/agents/openai\.yaml", rel):
                payload[rel] = (selected[name][0], contents[name], selected[name][2])
                if parts[1] == "consult-tavernweave-library":
                    library_localized.add("/".join(parts[2:]))
    localize_library_payload(payload, library_localized, language)
    for common_doc in ("LICENSE", "THIRD_PARTY_NOTICES.md"):
        payload[common_doc] = (selected[common_doc][0], contents[common_doc], selected[common_doc][2])
    guide = agy["guide"]
    payload["README.md"] = (selected[guide][0], contents[guide], selected[guide][2])
    logo = agy["logo"]
    payload["assets/logo.svg"] = (selected[logo][0], contents[logo], selected[logo][2])
    agent_src = locale_meta["presetAgent"]
    require(agent_src in selected, f"missing Antigravity preset agent blob: {agent_src}")
    payload["agents/tavernweave.md"] = (selected[agent_src][0], contents[agent_src], selected[agent_src][2])
    fd_local = f"locales/{language}/{install['hostFrontDoor']['managedBlock']}"
    fd_src = fd_local if fd_local in contents else install["hostFrontDoor"]["managedBlock"]
    fd_text = contents[fd_src].decode("utf-8").lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n").rstrip()
    require(fd_text.startswith(f"<!-- tavernweave-host-front-door:begin version={version} -->"),
            "Antigravity Front Door version mismatch")
    rules_text = (
        f"<!-- Generated from {fd_src}; edit the maintained source. -->\n"
        f"{fd_text}\n\n{locale_meta['adapterRule'].rstrip()}\n"
    )
    rules_bytes = rules_text.encode("utf-8")
    require(len(rules_bytes) <= 24000, "Generated AGY rule exceeds 24,000 bytes")
    payload["rules/AGENTS.md"] = ("100644", rules_bytes, "generated")
    manifest = {
        **template,
        "displayName": locale_meta["displayName"],
        "version": version,
        "description": locale_meta["description"],
        "logo": "assets/logo.svg",
        "suggestedPrompts": locale_meta["suggestedPrompts"],
    }
    manifest_bytes = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    payload["plugin.json"] = ("100644", manifest_bytes, "generated")
    skills = list(install.get("skills", []))
    receipt = {
        "schemaVersion": 2,
        "host": "antigravity",
        "package": manifest["name"],
        "version": version,
        "language": language,
        "manifest": "plugin.json",
        "logo": "assets/logo.svg",
        "skillCount": len(skills),
        "skills": skills,
        "frontDoor": "rules/AGENTS.md",
        "agent": "agents/tavernweave.md",
        "hooks": [],
        "source": "committed Git blobs only",
        "nativeValidation": "not-run",
        "hostLoading": "not-verified",
        "humanAcceptance": "not-verified",
    }
    payload["build-receipt.json"] = (
        "100644",
        (json.dumps(receipt, ensure_ascii=False, indent=2) + "\n").encode("utf-8"),
        "generated",
    )
    return payload


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def build(repo, ref, output_dir):
    repo = Path(repo).resolve(strict=True)
    output_dir = Path(output_dir).resolve()
    require(repo.is_dir() and (repo / ".git").exists(), "--repo must be a Git checkout")
    require(output_dir != repo and repo not in output_dir.parents, "output directory must be outside source checkout")
    require(not output_dir.exists(), "output directory already exists; refusing to overwrite results")
    commit, tracked, selected = committed_files(repo, ref)
    contents = read_blobs(repo, selected)
    install_meta = json_object(contents["tavernweave-install-manifest.json"], "install manifest")
    version, skills = validate_source(contents, selected, tracked)
    timestamp = int(git(repo, "show", "-s", "--format=%ct", commit))
    stamp = datetime.fromtimestamp(max(timestamp, 315532800), timezone.utc).timetuple()[:6]
    names = package_names(version)
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".tw-plugin-build-", dir=output_dir.parent) as temp_name:
        temp = Path(temp_name)
        inventories = {}
        artifacts = {}
        for host, manifest_path in MANIFESTS.items():
            chosen = set(selected) - (set(MANIFESTS.values()) - {manifest_path})
            payload, entries = contents, selected
            if host == "Codex":
                chosen -= {name for name in chosen if name.startswith(CLAUDE_ONLY_PREFIXES)}
                portable = codex_portable_manifest(json_object(contents[manifest_path], manifest_path))
                data = (json.dumps(portable, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
                chosen.add("plugin.json")
                payload = {**contents, "plugin.json": data}
                entries = {**selected, "plugin.json": ("100644", "generated", None)}
            else:
                chosen -= CODEX_ONLY | CODEX_LOCALE_FILES
            target = temp / names[host]
            write_zip(target, chosen, payload, entries, stamp)
            inventories[host] = verify_zip(target, chosen, payload, entries)
            artifacts[host] = {"file": target.name, "bytes": target.stat().st_size,
                               "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
                               "fileCount": len(chosen)}
        marketplace_name = f"TavernWeave-ZCode-marketplace-v{version}.json"
        marketplace = {
            "name": "tavernweave-zcode", "description": f"TavernWeaveX {version} skills for ZCode and compatible plugin hosts.",
            "owner": {"name": "LiarMTTT", "url": "https://github.com/LiarMTTT"},
            "plugins": [{"name": ROOT.rstrip("/"), "version": version,
                         "description": f"{len(skills)} skills for rolecards, software workflows, research and quality checks.",
                         "description_i18n": {"zh-CN": f"TavernWeaveX无限月读 {version}：完整 {len(skills)} 个 Skills，支持角色卡、软件开发、作品资料库与质量检查。"},
                         # ZCode URL sources resolve JSON. The separate ZIP keeps its own checksum.
                         "source": {"source": "github", "repo": "LiarMTTT/TavernWeave",
                                    "ref": f"v{version}"}}],
        }
        write_json(temp / marketplace_name, marketplace)
        sums = [(artifacts[host]["sha256"], names[host]) for host in MANIFESTS]
        if install_meta.get("antigravityPlugin"):
            for agy_key, lang, zname in (
                ("Antigravity", "zh-CN", f"TavernWeave-Antigravity-v{version}.zip"),
                ("Antigravity-en", "en", f"TavernWeave-Antigravity-en-v{version}.zip"),
            ):
                agy_target = temp / zname
                agy_payload = build_antigravity_payload(lang, install_meta, version, contents, selected)
                inventories[agy_key] = write_generated_zip(agy_target, agy_payload, stamp)
                artifacts[agy_key] = {
                    "file": agy_target.name, "bytes": agy_target.stat().st_size,
                    "sha256": hashlib.sha256(agy_target.read_bytes()).hexdigest(),
                    "fileCount": len(agy_payload), "language": lang,
                }
                sums.append((artifacts[agy_key]["sha256"], zname))
        sums.append((hashlib.sha256((temp / marketplace_name).read_bytes()).hexdigest(), marketplace_name))
        (temp / "SHA256SUMS.txt").write_text("".join(f"{sha}  {name}\n" for sha, name in sums),
                                             encoding="utf-8", newline="\n")
        receipt = {
            "status": "offline-package-verified-host-not-run", "sourceCommit": commit,
            "sourceRef": ref, "version": version, "archiveRoot": ROOT, "skillCount": len(skills),
            "source": "committed Git inputs, derived Codex root manifest and localized Antigravity payloads",
            "archives": artifacts,
            "marketplace": marketplace_name, "signatureStatus": "unsigned; SHA-256 checksums supplied",
            "dotVerification": "not-run", "officialSchemaCertification": "not-run",
            "checks": ["single plugin root", "manifest identity, version and declared paths",
                       f"{len(skills)} native Skills", "documented ZIP limits", "CRC and member bytes against source or derived payload"],
            "excludedTrackedFiles": sorted(set(tracked) - set(selected)), "documentation": DOCS,
            "limits": ["Offline schema compatibility checks are not official OpenAI certification",
                       "Before publishing, verify the ZCode release tag resolves to sourceCommit",
                       "No client install, dot verification, host rediscovery, or real SillyTavern run"],
        }
        write_json(temp / "archive-inventory.json", inventories)
        write_json(temp / "package-receipt.json", receipt)
        temp.rename(output_dir)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, type=Path)
    parser.add_argument("--ref", required=True, help="committed Git ref, tag, or SHA")
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    try:
        receipt = build(args.repo, args.ref, args.output_dir)
    except (ValueError, OSError, subprocess.SubprocessError, zipfile.BadZipFile) as error:
        parser.exit(1, f"plugin package build failed: {error}\n")
    print(json.dumps(receipt, ensure_ascii=False))


if __name__ == "__main__":
    main()
