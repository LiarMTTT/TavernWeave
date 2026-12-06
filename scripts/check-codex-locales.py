#!/usr/bin/env python3
"""Check localized source revisions, command interfaces, message keys and installed links."""

import argparse
import ast
from collections import Counter
from functools import lru_cache
import hashlib
import json
import os
import re
import shlex
from string import Formatter
import subprocess
import sys
from tempfile import NamedTemporaryFile
import unicodedata
from pathlib import Path
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "locales/reviewed-sources.json"
FENCE = re.compile(r"^```([^\n]*)\n(.*?)^```[^\n]*", re.M | re.S)
INLINE = re.compile(r"`[^`\n]+`")
LINK = re.compile(r"!?\[[^\]\n]*\]\((?:<([^>\n]+)>|([^\s)]+))(?:\s+\"[^\"]*\")?\)")
MARKER = re.compile(r"<!--\s*(?:tw-|tavernweave-)[^>]+-->")
INVOCATION = re.compile(r"\$([a-z][a-z0-9]+(?:-[a-z0-9]+)+)\b")
FLAG = re.compile(r"--[a-zA-Z][a-zA-Z0-9_-]*")
COMMAND = re.compile(r"(?:^|[\s`])(?:python3?|py|node)(?:\s+(?:-[A-Za-z]+(?:\s+utf8)?|--[\w-]+))*\s+[\"']?(?P<root><[\w-]+>)/(?P<path>scripts/[\w./-]+\.(?:mjs|cjs|js|py))\b[\"']?(?P<args>[^\n`]*)")
KNOWN_KITS = {"mvu-runtime", "mvu-regex", "mvu-fold", "mvu-hide"}
ALIASES = {"<pipeline>": "sillytavern-card-pipeline", "<pipeline-skill>": "sillytavern-card-pipeline",
           "<worldbook-skill>": "worldbook-design-and-writing"}


def markdown_contract(text):
    # A different number of examples or inline mentions has no runtime effect.
    graphs = {re.sub(r'\["[^"\n]*"\]', '["label"]', body).strip()
              for language, body in FENCE.findall(text) if language.strip() == "mermaid"}
    return {
        "Skill references": set(INVOCATION.findall(text)),
        "routing markers": MARKER.findall(text),
        "Mermaid structure": graphs,
        "protocol names": set(re.findall(r'\[(?:InitVar|mvu_update|mvu_plot)\]', text)),
    }


@lru_cache(maxsize=None)
def anchors(path):
    text = FENCE.sub("", path.read_text(encoding="utf-8"))
    names = set(re.findall(r'<(?:a|span)\b[^>]*\b(?:id|name)=["\']([^"\']+)["\']', text, re.I))
    headings = set()
    for title in re.findall(r"^ {0,3}#{1,6}[ \t]+(.+?)\s*#*\s*$", text, re.M):
        title = re.sub(r"<[^>]+>|\[([^\]]+)\]\([^)]+\)", lambda m: m[1] or "", title)
        slug = "".join(c for c in title.lower()
                       if c in "-_ " or unicodedata.category(c)[0] in "LMN").replace(" ", "-")
        original, suffix = slug, 0
        while slug in headings:
            suffix += 1
            slug = f"{original}-{suffix}"
        headings.add(slug)
    return names | headings


def validate_links(relative, localized, text, *, localized_targets_only=False):
    # Resolve from the actual installation view, where a translated document replaces its source.
    link_targets = set()
    doc = INLINE.sub("", FENCE.sub("", text))
    for first, second in LINK.findall(doc):
        target = first or second
        uri = urlsplit(target)
        if uri.scheme in ("https", "http", "mailto", "codex"):
            continue
        if uri.scheme or uri.netloc:
            raise ValueError(f"invalid local link: {target}")
        anchor, resource = unquote(uri.fragment), unquote(uri.path)
        logical = (ROOT / relative).parent / resource if resource else ROOT / relative
        logical = logical.resolve().relative_to(ROOT.resolve())
        if relative.parts[:1] == ("skills",) and logical.parts[:1] != ("skills",):
            raise ValueError(f"link outside installed skills: {target}")
        path = localized / logical
        if localized_targets_only and not path.is_file():
            continue
        if not path.exists():
            path = ROOT / logical
        if not path.exists():
            raise ValueError(f"link target missing: {target}")
        if anchor and path.suffix.lower() == ".md" and anchor not in anchors(path):
            raise ValueError(f"link anchor missing in {logical}: #{anchor}")
        link_targets.add(logical)
    return link_targets


@lru_cache(maxsize=None)
def script_flags(path):
    source = path.read_text(encoding="utf-8")
    if path.suffix == ".py":
        tree = ast.parse(source)
        flags = {"--help"}
        # Named argument declarations, including small loops over option names.
        for item in ast.walk(tree):
            if isinstance(item, ast.Call) and getattr(item.func, "attr", "") == "add_argument":
                flags.update(arg.value for arg in item.args if isinstance(arg, ast.Constant) and isinstance(arg.value, str))
            elif isinstance(item, ast.For) and isinstance(item.iter, (ast.List, ast.Tuple)):
                for child in ast.walk(item):
                    if (isinstance(child, ast.BinOp) and isinstance(child.op, ast.Add) and
                            isinstance(child.left, ast.Constant) and child.left.value == "--" and
                            isinstance(child.right, ast.Name) and child.right.id == getattr(item.target, "id", None)):
                        flags.update("--" + el.value for el in item.iter.elts if isinstance(el, ast.Constant) and isinstance(el.value, str))
        return flags
    flags = set(FLAG.findall(source))
    if re.search(r'args\[\w+\.slice\(2\)\]', source):
        flags.update("--" + key for key in re.findall(r'\bargs\.([\w-]+)', source))
        flags.update("--" + key for key in re.findall(r'''\bargs\[["']([\w-]+)["']\]''', source))
    return flags


@lru_cache(maxsize=None)
def card_help(script, commands):
    # Only inspect the parser of our own public entrypoints; never run an example's command or values.
    arguments = [sys.executable, "-X", "utf8", "-B", str(script), *commands, "--help"]
    result = subprocess.run(arguments, capture_output=True, encoding="utf-8", timeout=10)
    if result.returncode:
        raise ValueError(f"{script.name}: unsupported subcommand {' '.join(commands)}")
    return set(FLAG.findall(result.stdout))


def validate_commands(relative, text):
    text = re.sub(r"(?:\\|`)\r?\n[ \t]*", " ", text)
    references = set()
    for match in COMMAND.finditer(text):
        location = match["root"]
        if location == "<skill-root>" and relative.parts[:1] == ("skills",):
            skill = relative.parts[1]
        else:
            skill = ALIASES.get(location, location[1:-1])
        if not (ROOT / "skills" / skill / "SKILL.md").is_file():
            raise ValueError(f"unknown command root {location}")
        script = (ROOT / "skills" / skill / match["path"]).resolve()
        script.relative_to(ROOT / "skills" / skill)
        if not script.is_file():
            raise ValueError(f"missing command script {skill}/{match['path']}")
        args = shlex.split(match["args"].strip(), posix=True)
        # Options are tokens; a caption like "A -- B" is free to vary by language.
        options = (arg.lstrip("[").split("=", 1)[0].rstrip("]") for arg in args)
        flags = {arg for arg in options if FLAG.fullmatch(arg)}
        subcommands = ()
        if script.name in {"tw_card.py", "starter.py"}:
            count = 2 if args[:1] in (["entry"], ["greeting"], ["regex"], ["script"]) else 1
            subcommands = args[:count] if args and re.fullmatch(r"[a-z][a-z-]*", args[0]) else ()
            allowed = card_help(script, tuple(subcommands)) | card_help(script, ())
            kit_tokens = []
            if subcommands in (("add-kit",), ("remove-kit",)):
                for token in args[2:]:
                    if token.startswith("-") or token.startswith("<"):
                        break
                    kit_tokens.append(token.rstrip("]"))
            for idx, token in enumerate(args):
                if token == "--with":
                    for extra in args[idx + 1:]:
                        if extra.startswith("-") or extra.startswith("<"):
                            break
                        kit_tokens.append(extra.rstrip("]"))
            bad_kits = {k for k in kit_tokens if k and k not in KNOWN_KITS}
            if bad_kits:
                raise ValueError(f"unknown kit ID in {script.name}: {sorted(bad_kits)}")
        else:
            allowed = script_flags(script)
        if flags - allowed:
            raise ValueError(f"unknown CLI option in {script.name}: {sorted(flags - allowed)}")
        references.add((script, tuple(subcommands), tuple(sorted(flags))))
    return references


def placeholders(value):
    if not isinstance(value, str):
        raise ValueError("message must be text")
    return Counter((name, spec, conversion) for _, name, spec, conversion in Formatter().parse(value)
                   if name is not None)


def distinct_keys(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate CLI message key")
    return result


def check_messages(skill, catalog="messages", helper="tr"):
    directory = skill / "assets/i18n"
    english, chinese = [json.loads((directory / f"{catalog}.{code}.json").read_text(encoding="utf-8"),
                                   object_pairs_hook=distinct_keys)
                        for code in ("en", "zh-CN")]
    if not isinstance(english, dict) or not isinstance(chinese, dict):
        raise ValueError("CLI messages must be JSON objects")
    if english.keys() != chinese.keys():
        raise ValueError(f"CLI message keys differ: {sorted(english.keys() ^ chinese.keys())}")
    used = set()
    for script in (skill / "scripts").glob("*.py"):
        for node in ast.walk(ast.parse(script.read_text(encoding="utf-8-sig"))):
            if not isinstance(node, ast.Call) or not node.args or not isinstance(node.args[0], ast.Constant):
                continue
            if not ((isinstance(node.func, ast.Name) and node.func.id == helper) or
                    (isinstance(node.func, ast.Attribute) and node.func.attr == helper
                     and getattr(node.func.value, "id", "") in {"card_messages", "card_files"})):
                continue
            key = node.args[0].value
            used.add(key)
            if key in english and all(arg.arg is not None for arg in node.keywords):
                fields = {name for name, _, _ in placeholders(english[key])}
                if fields != {arg.arg for arg in node.keywords}:
                    raise ValueError(f"{script.name}:{node.lineno}: wrong CLI message arguments for {key}")
    if used != english.keys():
        raise ValueError(f"CLI source and message keys differ: {sorted(used ^ english.keys())}")
    for key in english:
        if placeholders(english[key]) != placeholders(chinese[key]):
            raise ValueError(f"CLI message placeholders differ: {key}")


def is_allowed_locale_relative(relative, skill_names):
    posix = relative.as_posix()
    if posix == "host-adapters/tavernweave-front-door.md":
        return True
    parts = relative.parts
    if len(parts) < 3 or parts[0] != "skills" or parts[1] not in skill_names:
        return False
    inner = Path(*parts[2:]).as_posix()
    return (
        inner in ("SKILL.md", "agents/openai.yaml")
        or (parts[1] == "tavern-card-builder" and inner == "authoring-detail.md")
        or (inner.startswith("references/") and inner.endswith(".md"))
    )


def check():
    manifest = json.loads((ROOT / "tavernweave-install-manifest.json").read_text(encoding="utf-8"))
    names = manifest["skills"]
    errors = []
    actual = {p.name for p in (ROOT / "skills").iterdir() if (p / "SKILL.md").is_file()}
    if set(names) != actual or len(names) != manifest["skillCount"] or len(names) != 23:
        errors.append("expected 23 distinct installed Skill IDs matching the source directories")
    revisions = {}
    for language in manifest["codexSkillLanguages"]:
        directory = ROOT / "locales" / language
        for common in (ROOT / "skills").rglob("*.md"):
            relative = common.relative_to(ROOT)
            if (directory / relative).exists() or "assets" in relative.parts:
                continue
            try:
                validate_links(relative, directory, common.read_text(encoding="utf-8"),
                               localized_targets_only=True)
            except (OSError, ValueError) as exc:
                errors.append(f"{language} {relative}: {exc}")
        for name in names:
            for rel in ("SKILL.md", "agents/openai.yaml"):
                localized = directory / "skills" / name / rel
                if language == "zh-CN" and not localized.is_file():
                    errors.append(f"missing {language} {name}/{rel}")
                selected = localized if localized.is_file() else ROOT / "skills" / name / rel
                body = selected.read_text(encoding="utf-8")
                if rel == "SKILL.md" and not body.startswith(f"---\nname: {name}\n"):
                    errors.append(f"wrong Skill ID in {selected}")
                if rel.endswith("yaml") and f"${name}" not in body:
                    errors.append(f"missing invocation ID in {selected}")
        if not (directory / "host-adapters/tavernweave-front-door.md").is_file():
            errors.append(f"missing {language} front door")
        for file in sorted(p for p in directory.rglob("*") if p.is_file()):
            relative = file.relative_to(directory)
            if not is_allowed_locale_relative(relative, set(names)):
                errors.append(f"locale cannot replace executable or machine data: {file.relative_to(ROOT)}")
                continue
            source = ROOT / relative
            if not source.is_file():
                errors.append(f"no common source for {file.relative_to(ROOT)}")
                continue
            original = source.read_text(encoding="utf-8")
            translated = file.read_text(encoding="utf-8")
            revisions[relative.as_posix()] = hashlib.sha256(original.encode("utf-8")).hexdigest()
            if file.suffix == ".md":
                if language == "zh-CN" and not (ROOT / "locales/en" / relative).is_file() and original == translated:
                    prose = INLINE.sub("", FENCE.sub("", original))
                    cjk = sum(1 for ch in prose if "\u4e00" <= ch <= "\u9fff")
                    if cjk > 80:
                        errors.append(f"{relative}: English installation inherits identical Chinese prose without locales/en override")
                before = markdown_contract(original)
                after = markdown_contract(translated)
                for key in before:
                    if key in {"Skill references", "protocol names"}:
                        missing = before[key] - after[key]
                        if missing:
                            errors.append(f"{file.relative_to(ROOT)} omits {key}: {sorted(missing)}")
                        if key == "Skill references":
                            unknown = after[key] - before[key] - set(names)
                            if unknown:
                                errors.append(f"{file.relative_to(ROOT)} has unknown Skill IDs: {sorted(unknown)}")
                    elif before[key] != after[key]:
                        errors.append(f"{file.relative_to(ROOT)} differs in {key}")
                try:
                    original_links = validate_links(relative, ROOT, original)
                    translated_links = validate_links(relative, directory, translated)
                    lost_routes = {path for path in original_links - translated_links if path.name == "SKILL.md"}
                    if lost_routes:
                        errors.append(f"{file.relative_to(ROOT)} drops Skill routes: {sorted(map(str, lost_routes))}")
                    if validate_commands(relative, original) != validate_commands(relative, translated):
                        errors.append(f"{file.relative_to(ROOT)} changes executable script references")
                except (ValueError, OSError, subprocess.SubprocessError) as exc:
                    errors.append(f"{file.relative_to(ROOT)}: {exc}")
    try:
        pipeline = ROOT / "skills/sillytavern-card-pipeline"
        check_messages(pipeline)
        check_messages(pipeline, "project-errors", "issue")
    except (ValueError, OSError) as exc:
        errors.append(f"CLI localization: {exc}")
    rules_path = ROOT / "locales/authoring-rules.json"
    if not rules_path.is_file():
        errors.append("missing locales/authoring-rules.json")
    else:
        try:
            rules = json.loads(rules_path.read_text(encoding="utf-8"))
            if not isinstance(rules, dict) or not rules:
                errors.append("locales/authoring-rules.json must be a non-empty JSON object")
            else:
                for rule_id, rule in rules.items():
                    rel = rule.get("source") if isinstance(rule, dict) else None
                    if not isinstance(rel, str) or not (ROOT / rel).is_file():
                        errors.append(f"authoring-rules.json invalid source for {rule_id}: {rel}")
                        continue
                    for lang in manifest["codexSkillLanguages"]:
                        phrase = rule.get(lang)
                        if not isinstance(phrase, str) or not phrase:
                            errors.append(f"authoring-rules.json missing {lang} phrase for {rule_id}")
                            continue
                        loc_file = ROOT / "locales" / lang / rel
                        effective = loc_file if loc_file.is_file() else ROOT / rel
                        if phrase not in effective.read_text(encoding="utf-8"):
                            errors.append(f"authoring-rules.json {rule_id} ({lang}) phrase missing in {effective.relative_to(ROOT)}")
        except (ValueError, OSError) as exc:
            errors.append(f"authoring-rules.json: {exc}")
    return dict(sorted(revisions.items())), errors


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record-reviewed", action="store_true",
                        help="record the common revisions after reviewing changed translations")
    args = parser.parse_args()
    revisions, errors = check()
    if not errors and args.record_reviewed:
        with NamedTemporaryFile(dir=CATALOG.parent, delete=False) as file:
            pending = Path(file.name)
            file.write((json.dumps(revisions, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
        try:
            os.replace(pending, CATALOG)
        finally:
            pending.unlink(missing_ok=True)
    elif not CATALOG.is_file() or json.loads(CATALOG.read_text(encoding="utf-8")) != revisions:
        errors.append("Localized documents have a new source revision. Review translations before --record-reviewed.")
    if errors:
        raise SystemExit("\n".join(errors))
    print(f"Verified two installation languages and {len(revisions)} reviewed source files.")

