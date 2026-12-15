#!/usr/bin/env python3
"""
tools/compile_tw_card_and_map.py
================================
Zero-Dependency `dev-src/` Modular Map & SillyTavern Character Card V3 Compiler
for TavernWeave (TW) & AI Coding Agents (AGY).

Capabilities:
1. Pre-compile sanity & integrity checks:
   - Comment-, string-, template-literal-, and regex-aware JavaScript delimiter
     scanner verifying balanced `{}`, `[]`, and `()` across all modular `.js`
     files and inline `<script>` blocks with exact `file:line:col` diagnostics.
   - Accidental `var` hoisting guard (`--strict-let`) inside floor-spec
     functions/modules (and optional repo-wide `--strict-let-all`).
   - Recursive `manifest.json` asset auditor verifying every referenced texture
     and sprite exists on disk and is non-empty (`0` missing textures).
2. Modular HTML + JS + CSS + Assets compilation:
   - `--mode inline`: bundles `<map>.src.html`, modular `.css`/`.js`, and
     `manifest.json` into a self-contained single-file HTML with all local image
     and media assets encoded as `data:<mime>;base64,...` URIs.
   - `--mode vps --cdn-base https://...`: bundles modular `.css`/`.js` while
     rewriting all local asset URLs and `manifest.json` texture paths to lightweight
     external CDN/VPS URLs.
3. SillyTavern Character Card V3 PNG packager:
   - Normalizes Character Card V3 JSON (`chara_card_v3`, `spec_version: "3.0"`)
     and generates a V2-compatible (`chara_card_v2`) mirror payload.
   - Losslessly strips stale `chara`/`ccv3` text chunks from `--cover` PNG,
     embeds fresh base64 `tEXt` (`chara`) and `tEXt` (`ccv3`) chunks before
     `IEND` with freshly computed IEEE 802.3 **CRC32** checksums, and performs
     a binary chunk + CRC32 + JSON round-trip verification pass on `--out-png`.

Dependencies: Python 3.9+ standard library (`zlib`, `struct`, `base64`, `json`,
`re`, `mimetypes`, `urllib.parse`). Optional `Pillow` fallback only if `--cover`
is provided in a non-PNG format (e.g. WebP/JPEG).
"""

from __future__ import annotations

import argparse
import base64
import copy
import io
import json
import mimetypes
import os
import re
import struct
import sys
import time
import zlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple
from urllib.parse import quote

try:
    from PIL import Image as _PILImage  # type: ignore
except ImportError:
    _PILImage = None


PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

ASSET_EXTENSIONS = {
    ".png",
    ".webp",
    ".jpg",
    ".jpeg",
    ".gif",
    ".svg",
    ".avif",
    ".bmp",
    ".ico",
    ".mp3",
    ".ogg",
    ".wav",
    ".mp4",
    ".webm",
    ".woff",
    ".woff2",
    ".ttf",
    ".otf",
}

CUSTOM_MIME_MAP = {
    ".webp": "image/webp",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".svg": "image/svg+xml",
    ".avif": "image/avif",
    ".woff": "font/woff",
    ".woff2": "font/woff2",
    ".mp3": "audio/mpeg",
    ".ogg": "audio/ogg",
    ".wav": "audio/wav",
    ".webm": "video/webm",
    ".mp4": "video/mp4",
    ".json": "application/json",
}

FLOOR_SPEC_NAME_RE = re.compile(
    r"(?:floor|storey|indoor|floorplan|level_?spec|room_?spec|\b(?:b?\d+f)\b)",
    re.IGNORECASE,
)

JS_REGEX_PRECEDING_KEYWORDS = {
    "return",
    "case",
    "throw",
    "typeof",
    "void",
    "delete",
    "in",
    "of",
    "instanceof",
    "new",
    "yield",
    "await",
    "else",
    "do",
}

JS_REGEX_PRECEDING_PUNCT = set("([{:;,!&|?+-*%~^<>=")


class CompileAuditError(RuntimeError):
    """Raised when any JS sanity, asset existence, or PNG CRC assertion fails."""


# ---------------------------------------------------------------------------
# 1. Lexer-aware JS Sanity Checker (Balanced Delimiters + `--strict-let`)
# ---------------------------------------------------------------------------


@dataclass
class JsDiagnostic:
    file: str
    line: int
    col: int
    kind: str
    message: str

    def format(self) -> str:
        return f"{self.file}:{self.line}:{self.col} [{self.kind}] {self.message}"


def audit_javascript_source(
    source: str,
    filename: str,
    strict_let: bool = False,
    strict_let_all: bool = False,
) -> List[JsDiagnostic]:
    """
    Scan JavaScript source code with full handling of comments, single/double
    strings, nested template literals (`...${...}...`), and regex literals:
      1. Verifies balanced `{}`, `[]`, `()` delimiters.
      2. When `strict_let` is enabled, flags accidental `var` hoisting inside
         floor-spec functions, methods, object properties, or floor-spec files
         (or everywhere when `strict_let_all=True`).
    """
    diags: List[JsDiagnostic] = []
    n = len(source)
    i = 0
    line = 1
    col = 1

    # Stack of (char, line, col, is_template_expr_brace, is_floor_scope, scope_label)
    delim_stack: List[Tuple[str, int, int, bool, bool, str]] = []
    matching_open = {"}": "{", "]": "[", ")": "("}
    matching_close = {"{": "}", "[": "]", "(": ")"}

    file_is_floor = bool(FLOOR_SPEC_NAME_RE.search(Path(filename).stem))

    # Track recent tokens to distinguish regex `/` vs division `/` and detect floor-spec scopes
    last_sig_kind = "START"  # 'IDENT', 'NUMBER', 'PUNCT', 'STRING', 'REGEX', 'START'
    last_sig_val = ""
    recent_identifiers: List[Tuple[str, int]] = []  # (ident, brace_depth)
    pending_floor_label: Optional[str] = None
    paren_depth_for_pending: Optional[int] = None

    def current_floor_context() -> Optional[str]:
        if strict_let_all:
            return f"module:{Path(filename).name}"
        for entry in reversed(delim_stack):
            if entry[4]:
                return entry[5]
        if file_is_floor:
            return f"floor-module:{Path(filename).name}"
        return None

    def advance(steps: int = 1) -> None:
        nonlocal i, line, col
        for _ in range(steps):
            if i < n:
                if source[i] == "\n":
                    line += 1
                    col = 1
                else:
                    col += 1
                i += 1

    def scan_template_literal(start_line: int, start_col: int) -> None:
        """Scan inside backtick `...`, recursing cleanly on `${ ... }`."""
        nonlocal last_sig_kind, last_sig_val
        advance(1)  # consume opening '`'
        while i < n:
            ch = source[i]
            if ch == "\\":
                advance(2)
                continue
            if ch == "`":
                advance(1)
                last_sig_kind = "STRING"
                last_sig_val = "`"
                return
            if ch == "$" and i + 1 < n and source[i + 1] == "{":
                expr_line, expr_col = line, col
                advance(2)  # consume '${'
                inh_floor = current_floor_context()
                delim_stack.append(
                    ("{", expr_line, expr_col, True, bool(inh_floor), inh_floor or "")
                )
                last_sig_kind = "PUNCT"
                last_sig_val = "${"
                # Return to main loop until matching '}' closes this template expression!
                return
            advance(1)

        diags.append(
            JsDiagnostic(
                file=filename,
                line=start_line,
                col=start_col,
                kind="UNCLOSED_TEMPLATE",
                message="Unclosed template literal (`)",
            )
        )

    def can_start_regex() -> bool:
        if last_sig_kind == "START":
            return True
        if last_sig_kind == "PUNCT":
            if last_sig_val in {")", "]", "++", "--"}:
                return False
            return last_sig_val[-1] in JS_REGEX_PRECEDING_PUNCT
        if last_sig_kind == "IDENT":
            return last_sig_val in JS_REGEX_PRECEDING_KEYWORDS
        return False

    while i < n:
        ch = source[i]

        # Whitespace
        if ch in " \t\r\n\f\v":
            advance(1)
            continue

        # Single-line comment
        if ch == "/" and i + 1 < n and source[i + 1] == "/":
            advance(2)
            while i < n and source[i] != "\n":
                advance(1)
            continue

        # Block comment
        if ch == "/" and i + 1 < n and source[i + 1] == "*":
            c_line, c_col = line, col
            advance(2)
            closed = False
            while i < n:
                if source[i] == "*" and i + 1 < n and source[i + 1] == "/":
                    advance(2)
                    closed = True
                    break
                advance(1)
            if not closed:
                diags.append(
                    JsDiagnostic(
                        file=filename,
                        line=c_line,
                        col=c_col,
                        kind="UNCLOSED_COMMENT",
                        message="Unclosed block comment (/* ... */)",
                    )
                )
            continue

        # Single or double quoted string
        if ch in ("'", '"'):
            quote_ch = ch
            s_line, s_col = line, col
            advance(1)
            closed = False
            raw_chars: List[str] = []
            while i < n:
                c = source[i]
                if c == "\\":
                    advance(2)
                    continue
                if c == quote_ch:
                    advance(1)
                    closed = True
                    break
                if c == "\n":
                    break
                if len(raw_chars) < 64:
                    raw_chars.append(c)
                advance(1)
            if not closed:
                diags.append(
                    JsDiagnostic(
                        file=filename,
                        line=s_line,
                        col=s_col,
                        kind="UNCLOSED_STRING",
                        message=f"Unclosed string literal ({quote_ch})",
                    )
                )
            str_preview = "".join(raw_chars)
            # Object key like `"1F": function() { ... }` or `"floors": { ... }`
            if FLOOR_SPEC_NAME_RE.search(str_preview):
                j = i
                while j < n and source[j] in " \t\r\n":
                    j += 1
                if j < n and source[j] == ":":
                    pending_floor_label = f"property:'{str_preview}'"
            last_sig_kind = "STRING"
            last_sig_val = quote_ch
            continue

        # Template literal start
        if ch == "`":
            scan_template_literal(line, col)
            continue

        # Regex literal vs division operator
        if ch == "/" and can_start_regex():
            r_line, r_col = line, col
            advance(1)  # consume '/'
            in_char_class = False
            closed = False
            while i < n:
                c = source[i]
                if c == "\\":
                    advance(2)
                    continue
                if c == "[":
                    in_char_class = True
                    advance(1)
                    continue
                if c == "]" and in_char_class:
                    in_char_class = False
                    advance(1)
                    continue
                if c == "/" and not in_char_class:
                    advance(1)
                    while i < n and (source[i].isalpha()):
                        advance(1)
                    closed = True
                    break
                if c == "\n":
                    break
                advance(1)
            if not closed:
                diags.append(
                    JsDiagnostic(
                        file=filename,
                        line=r_line,
                        col=r_col,
                        kind="UNCLOSED_REGEX",
                        message="Unclosed regular expression literal",
                    )
                )
            last_sig_kind = "REGEX"
            last_sig_val = "/"
            continue

        # Identifiers & Keywords
        if ch.isalpha() or ch in ("_", "$"):
            id_line, id_col = line, col
            start_idx = i
            while i < n and (source[i].isalnum() or source[i] in ("_", "$")):
                advance(1)
            ident = source[start_idx:i]

            is_prop_access = last_sig_kind == "PUNCT" and last_sig_val in {".", "?."}

            if ident == "var" and not is_prop_access and (strict_let or strict_let_all):
                fctx = current_floor_context()
                if fctx is not None:
                    diags.append(
                        JsDiagnostic(
                            file=filename,
                            line=id_line,
                            col=id_col,
                            kind="STRICT_LET_VAR_HOIST",
                            message=(
                                f"Forbidden 'var' declaration inside floor-spec context "
                                f"({fctx}); use block-scoped 'let' or 'const' to prevent closure hoisting bugs."
                            ),
                        )
                    )

            if FLOOR_SPEC_NAME_RE.search(ident):
                pending_floor_label = f"scope:{ident}"
                paren_depth_for_pending = sum(1 for d in delim_stack if d[0] == "(")

            recent_identifiers.append((ident, len(delim_stack)))
            if len(recent_identifiers) > 12:
                recent_identifiers.pop(0)

            last_sig_kind = "IDENT"
            last_sig_val = ident
            continue

        # Numbers
        if ch.isdigit():
            while i < n and (source[i].isalnum() or source[i] in (".", "_")):
                advance(1)
            last_sig_kind = "NUMBER"
            last_sig_val = "0"
            continue

        # Opening delimiters
        if ch in ("{", "[", "("):
            d_line, d_col = line, col
            advance(1)
            is_floor_here = False
            floor_lbl = ""
            inh = current_floor_context()
            if inh and not strict_let_all:
                is_floor_here = True
                floor_lbl = inh
            elif ch == "{" and pending_floor_label is not None:
                is_floor_here = True
                floor_lbl = pending_floor_label
                pending_floor_label = None
                paren_depth_for_pending = None

            delim_stack.append((ch, d_line, d_col, False, is_floor_here, floor_lbl))
            last_sig_kind = "PUNCT"
            last_sig_val = ch
            continue

        # Closing delimiters
        if ch in ("}", "]", ")"):
            d_line, d_col = line, col
            advance(1)
            expected_open = matching_open[ch]
            if not delim_stack:
                diags.append(
                    JsDiagnostic(
                        file=filename,
                        line=d_line,
                        col=d_col,
                        kind="UNMATCHED_CLOSER",
                        message=f"Unexpected closing '{ch}' with no matching '{expected_open}'",
                    )
                )
                last_sig_kind = "PUNCT"
                last_sig_val = ch
                continue

            top_ch, top_line, top_col, is_tpl_brace, _, _ = delim_stack[-1]
            if top_ch != expected_open:
                diags.append(
                    JsDiagnostic(
                        file=filename,
                        line=d_line,
                        col=d_col,
                        kind="MISMATCHED_DELIMITER",
                        message=(
                            f"Mismatched closing '{ch}'; expected '{matching_close[top_ch]}' "
                            f"to close '{top_ch}' opened at line {top_line}, col {top_col}"
                        ),
                    )
                )
                delim_stack.pop()
            else:
                delim_stack.pop()
                if ch == "}" and is_tpl_brace:
                    # Resume scanning enclosing template literal immediately after `}`
                    # Step back 1 char logic not needed: `}` was already consumed, so continue template body!
                    tpl_resume_line, tpl_resume_col = d_line, d_col
                    closed_tpl = False
                    while i < n:
                        tc = source[i]
                        if tc == "\\":
                            advance(2)
                            continue
                        if tc == "`":
                            advance(1)
                            last_sig_kind = "STRING"
                            last_sig_val = "`"
                            closed_tpl = True
                            break
                        if tc == "$" and i + 1 < n and source[i + 1] == "{":
                            el, ec = line, col
                            advance(2)
                            inh_f = current_floor_context()
                            delim_stack.append(
                                ("{", el, ec, True, bool(inh_f), inh_f or "")
                            )
                            last_sig_kind = "PUNCT"
                            last_sig_val = "${"
                            closed_tpl = True
                            break
                        advance(1)
                    if not closed_tpl:
                        diags.append(
                            JsDiagnostic(
                                file=filename,
                                line=tpl_resume_line,
                                col=tpl_resume_col,
                                kind="UNCLOSED_TEMPLATE",
                                message="Unclosed template literal (`) after ${...} expression",
                            )
                        )
                    continue

            last_sig_kind = "PUNCT"
            last_sig_val = ch
            continue

        # Statement terminators clear unused pending floor-spec label if not inside signature parens
        if ch == ";":
            curr_parens = sum(1 for d in delim_stack if d[0] == "(")
            if paren_depth_for_pending is None or curr_parens <= paren_depth_for_pending:
                pending_floor_label = None
                paren_depth_for_pending = None

        # Multi-char operators (`++`, `--`, `?.`, `=>`)
        if i + 1 < n and source[i : i + 2] in {"++", "--", "?.", "=>"}:
            tok = source[i : i + 2]
            advance(2)
            last_sig_kind = "PUNCT"
            last_sig_val = tok
            continue

        advance(1)
        last_sig_kind = "PUNCT"
        last_sig_val = ch

    for open_ch, o_line, o_col, is_tpl, _, _ in reversed(delim_stack):
        label = "${" if is_tpl else open_ch
        diags.append(
            JsDiagnostic(
                file=filename,
                line=o_line,
                col=o_col,
                kind="UNCLOSED_DELIMITER",
                message=f"Unclosed '{label}' (missing matching '{matching_close[open_ch]}')",
            )
        )

    return diags


# ---------------------------------------------------------------------------
# 2. Manifest & Local Asset Verification + Rewriting
# ---------------------------------------------------------------------------


ASSET_KEY_HINTS = {
    "file",
    "src",
    "image",
    "img",
    "cutout",
    "sprite",
    "texture",
    "icon",
    "floorplan",
    "background",
    "bg",
    "day",
    "dusk",
    "night",
    "empty",
    "cover",
    "preview",
    "thumb",
    "thumbnail",
    "url",
    "map",
}


def is_external_or_data_uri(val: str) -> bool:
    v = val.strip().lower()
    return (
        v.startswith("http://")
        or v.startswith("https://")
        or v.startswith("data:")
        or v.startswith("blob:")
        or v.startswith("#")
        or v.startswith("javascript:")
        or v.startswith("mailto:")
    )


def looks_like_asset_path(val: str, key_hint: Optional[str] = None) -> bool:
    s = val.strip()
    if not s or is_external_or_data_uri(s) or "\n" in s or len(s) > 512:
        return False
    clean_s = s.split("?", 1)[0].split("#", 1)[0]
    ext = Path(clean_s).suffix.lower()
    if ext in ASSET_EXTENSIONS:
        return True
    if key_hint and key_hint.lower() in ASSET_KEY_HINTS and "/" in clean_s and ext:
        return ext not in {".js", ".ts", ".html", ".htm", ".py", ".md"}
    return False


def resolve_local_asset(
    rel_str: str,
    search_roots: Sequence[Path],
) -> Optional[Path]:
    clean = rel_str.strip().split("?", 1)[0].split("#", 1)[0].lstrip("/")
    rel_p = Path(clean)
    for root in search_roots:
        cand = (root / rel_p).resolve()
        if cand.is_file():
            return cand
    return None


def guess_mime_type(path: Path) -> str:
    ext = path.suffix.lower()
    if ext in CUSTOM_MIME_MAP:
        return CUSTOM_MIME_MAP[ext]
    guessed, _ = mimetypes.guess_type(path.name)
    return guessed or "application/octet-stream"


def encode_file_as_data_uri(path: Path, cache: Dict[Path, str]) -> str:
    resolved = path.resolve()
    if resolved in cache:
        return cache[resolved]
    mime = guess_mime_type(resolved)
    b64 = base64.b64encode(resolved.read_bytes()).decode("ascii")
    uri = f"data:{mime};base64,{b64}"
    cache[resolved] = uri
    return uri


def build_vps_asset_url(
    raw_ref: str,
    resolved_path: Path,
    canonical_root: Path,
    cdn_base: str,
) -> str:
    base = cdn_base.rstrip("/")
    try:
        rel_posix = resolved_path.resolve().relative_to(canonical_root.resolve()).as_posix()
    except ValueError:
        rel_posix = raw_ref.strip().lstrip("./").lstrip("/")
    encoded_parts = "/".join(quote(seg) for seg in rel_posix.split("/") if seg)
    return f"{base}/{encoded_parts}"


def walk_and_transform_manifest(
    node: Any,
    search_roots: Sequence[Path],
    missing_out: List[str],
    verified_files: Set[Path],
    rewriter: Optional[Callable[[str, Path], str]] = None,
    json_path: str = "$",
    key_hint: Optional[str] = None,
) -> Any:
    """
    Recursively validate all texture/image paths in `manifest.json` and
    optionally rewrite them (to `data:...` URIs or CDN URLs).
    """
    if isinstance(node, dict):
        new_dict: Dict[str, Any] = {}
        for k, v in node.items():
            new_dict[k] = walk_and_transform_manifest(
                v,
                search_roots=search_roots,
                missing_out=missing_out,
                verified_files=verified_files,
                rewriter=rewriter,
                json_path=f"{json_path}.{k}",
                key_hint=str(k),
            )
        return new_dict

    if isinstance(node, list):
        return [
            walk_and_transform_manifest(
                item,
                search_roots=search_roots,
                missing_out=missing_out,
                verified_files=verified_files,
                rewriter=rewriter,
                json_path=f"{json_path}[{idx}]",
                key_hint=key_hint,
            )
            for idx, item in enumerate(node)
        ]

    if isinstance(node, str) and looks_like_asset_path(node, key_hint=key_hint):
        resolved = resolve_local_asset(node, search_roots)
        if resolved is None:
            missing_out.append(f"{json_path} -> '{node}' (file not found)")
            return node
        if resolved.stat().st_size == 0:
            missing_out.append(f"{json_path} -> '{node}' (0-byte empty file at {resolved})")
            return node
        verified_files.add(resolved)
        if rewriter is not None:
            return rewriter(node, resolved)
        return node

    return node


# ---------------------------------------------------------------------------
# 3. Modular HTML + CSS + JS Bundler (`--mode inline` & `--mode vps`)
# ---------------------------------------------------------------------------


SCRIPT_TAG_RE = re.compile(
    r"<script\b([^>]*)>(.*?)</script\s*>",
    re.IGNORECASE | re.DOTALL,
)
LINK_STYLESHEET_RE = re.compile(
    r"<link\b([^>]*?)/?>",
    re.IGNORECASE | re.DOTALL,
)
ATTR_PAIR_RE = re.compile(
    r"""([a-zA-Z_:][-a-zA-Z0-9_:.]*)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>`]+))"""
)
CSS_URL_RE = re.compile(
    r"""url\(\s*(?:"([^"]+)"|'([^']+)'|([^)"'\s]+))\s*\)""",
    re.IGNORECASE,
)
HTML_ASSET_ATTR_RE = re.compile(
    r"""(\b(?:src|href|poster|data-src|data-bg)\s*=\s*)(?:"([^"]+)"|'([^']+)')""",
    re.IGNORECASE,
)
TW_INCLUDE_DIRECTIVE_RE = re.compile(
    r"""/\*\s*@tw-include\s+["']([^"']+)["']\s*\*/"""
)
STATIC_MODULE_IMPORT_RE = re.compile(
    r"(?m)^(?P<prefix>[ \t]*import(?:[ \t]*\{[^}]*\}[ \t]*from[ \t]*|[ \t]+(?:[^;\n]*?[ \t]+from[ \t]+)?))(?P<quote>['\"])(?P<spec>[^'\"\n]+)(?P=quote)"
)


def _parse_html_attrs(attr_str: str) -> Dict[str, str]:
    attrs: Dict[str, str] = {}
    for m in ATTR_PAIR_RE.finditer(attr_str):
        key = m.group(1).lower()
        val = m.group(2) if m.group(2) is not None else (m.group(3) if m.group(3) is not None else m.group(4))
        attrs[key] = val or ""
    return attrs


def _safe_inline_script_body(js_code: str) -> str:
    """Prevent literal `</script` sequences inside strings/JSON from closing `<script>` prematurely."""
    return re.sub(r"</(script)", r"<\/\1", js_code, flags=re.IGNORECASE)


def _expand_js_includes(
    js_path: Path,
    search_roots: Sequence[Path],
    visited: Set[Path],
) -> str:
    resolved = js_path.resolve()
    if resolved in visited:
        return f"/* [tw-compiler] skipped duplicate include: {js_path.name} */\n"
    visited.add(resolved)
    text = resolved.read_text(encoding="utf-8")

    def _repl(match: re.Match[str]) -> str:
        inc_rel = match.group(1)
        cand = resolve_local_asset(inc_rel, [resolved.parent, *search_roots])
        if cand is None:
            raise CompileAuditError(f"Missing @tw-include JS module '{inc_rel}' referenced in {resolved}")
        return _expand_js_includes(cand, search_roots, visited)

    return TW_INCLUDE_DIRECTIVE_RE.sub(_repl, text)


def _bundle_es_module(
    module_path: Path,
    search_roots: Sequence[Path],
    cache: Dict[Path, str],
    stack: Set[Path],
) -> str:
    """Inline a bounded static relative-import graph as browser-native data modules."""
    resolved = module_path.resolve()
    if resolved in stack:
        raise CompileAuditError(f"Circular ES module import at {resolved}")
    if resolved in cache:
        return cache[resolved]
    source = resolved.read_text(encoding="utf-8")
    if TW_INCLUDE_DIRECTIVE_RE.search(source):
        raise CompileAuditError(f"@tw-include is unsupported in ES modules: {resolved}")
    if re.search(r"\bimport\s*\(", source):
        raise CompileAuditError(f"Dynamic import is unsupported in portable ES modules: {resolved}")
    supported_import_starts = {match.start() for match in STATIC_MODULE_IMPORT_RE.finditer(source)}
    for match in re.finditer(r"(?m)^[ \t]*import\b", source):
        if match.start() not in supported_import_starts:
            raise CompileAuditError(f"Unsupported ES module import form in {resolved}")
    stack.add(resolved)
    try:
        def replace_import(match: re.Match[str]) -> str:
            spec = match.group("spec")
            if not spec.startswith("./") and not spec.startswith("../"):
                raise CompileAuditError(f"Only relative ES module imports are supported: {spec} in {resolved}")
            imported = resolve_local_asset(spec, [resolved.parent, *search_roots])
            if imported is None or imported.suffix.lower() not in {".js", ".mjs"}:
                raise CompileAuditError(f"Missing local ES module '{spec}' in {resolved}")
            bundled = _bundle_es_module(imported, search_roots, cache, stack)
            data_url = "data:text/javascript;base64," + base64.b64encode(bundled.encode("utf-8")).decode("ascii")
            return match.group("prefix") + match.group("quote") + data_url + match.group("quote")

        bundled = STATIC_MODULE_IMPORT_RE.sub(replace_import, source)
        if re.search(r"(?m)^[ \t]*(?:import|export)[ \t]+[^\n]*?\bfrom[ \t]*['\"](?!data:)", bundled):
            raise CompileAuditError(f"Unsupported ES module import/export form in {resolved}")
        cache[resolved] = bundled
        return bundled
    finally:
        stack.remove(resolved)


def _rewrite_css_urls(
    css_text: str,
    css_base_dir: Path,
    search_roots: Sequence[Path],
    asset_rewriter: Callable[[str, Path], str],
    missing_assets: List[str],
    verified_files: Set[Path],
    source_label: str,
) -> str:
    def _repl(match: re.Match[str]) -> str:
        raw_url = match.group(1) or match.group(2) or match.group(3) or ""
        raw_url = raw_url.strip()
        if not raw_url or is_external_or_data_uri(raw_url):
            return match.group(0)
        resolved = resolve_local_asset(raw_url, [css_base_dir, *search_roots])
        if resolved is None:
            missing_assets.append(f"{source_label}: CSS url('{raw_url}') not found")
            return match.group(0)
        if resolved.stat().st_size == 0:
            missing_assets.append(f"{source_label}: CSS url('{raw_url}') is empty (0 bytes)")
            return match.group(0)
        verified_files.add(resolved)
        new_uri = asset_rewriter(raw_url, resolved)
        return f'url("{new_uri}")'

    return CSS_URL_RE.sub(_repl, css_text)


def _runtime_asset_literals(
    manifest: Any,
    asset_map: Dict[str, str],
    generated_uris: Sequence[str],
) -> Tuple[str, str, str]:
    """Emit each generated data URI once across runtime manifest and aliases."""
    eligible = set(generated_uris)
    pool: List[str] = []
    indexes: Dict[str, int] = {}

    def collect(node: Any) -> None:
        if isinstance(node, str) and node in eligible:
            if node not in indexes:
                indexes[node] = len(pool)
                pool.append(node)
        elif isinstance(node, dict):
            for value in node.values():
                collect(value)
        elif isinstance(node, list):
            for value in node:
                collect(value)

    collect(manifest)
    collect(asset_map)

    def expression(node: Any) -> str:
        if isinstance(node, str) and node in indexes:
            return f"__twPool[{indexes[node]}]"
        if isinstance(node, dict):
            return "{" + ",".join(
                json.dumps(str(key), ensure_ascii=False) + ":" + expression(value)
                for key, value in node.items()
            ) + "}"
        if isinstance(node, list):
            return "[" + ",".join(expression(value) for value in node) + "]"
        return json.dumps(node, ensure_ascii=False, separators=(",", ":"))

    return (
        json.dumps(pool, ensure_ascii=False, separators=(",", ":")),
        expression(manifest),
        expression(asset_map),
    )


def compile_map_project(
    dev_src: Optional[Path],
    src_html_path: Optional[Path],
    manifest_path: Optional[Path],
    assets_dir: Optional[Path],
    mode: str,
    cdn_base: Optional[str],
    strict_let: bool,
    strict_let_all: bool,
    out_html_path: Optional[Path],
) -> Tuple[Optional[str], Dict[str, Any]]:
    """
    Validate JS modules + `manifest.json` textures and compile `<map>.src.html`
    into a standalone `--mode inline` or `--mode vps` single-file HTML string.
    """
    if mode == "vps" and not cdn_base:
        raise CompileAuditError("--cdn-base https://... is required when --mode vps is selected.")

    # Auto-discover paths inside `--dev-src` when omitted
    if dev_src is not None:
        if not dev_src.is_dir():
            raise CompileAuditError(f"--dev-src directory does not exist: {dev_src}")
        if src_html_path is None:
            src_candidates = sorted(dev_src.glob("*.src.html"))
            if not src_candidates:
                src_candidates = sorted(dev_src.glob("*.html"))
            if src_candidates:
                src_html_path = src_candidates[0]
        if manifest_path is None and (dev_src / "manifest.json").is_file():
            manifest_path = dev_src / "manifest.json"
        if assets_dir is None and (dev_src / "assets").is_dir():
            assets_dir = dev_src / "assets"

    canonical_root = (
        dev_src.resolve()
        if dev_src is not None
        else (
            src_html_path.parent.resolve()
            if src_html_path is not None
            else (manifest_path.parent.resolve() if manifest_path is not None else Path.cwd().resolve())
        )
    )

    search_roots: List[Path] = []
    for p in (
        src_html_path.parent if src_html_path else None,
        manifest_path.parent if manifest_path else None,
        dev_src,
        assets_dir,
        assets_dir.parent if assets_dir else None,
    ):
        if p is not None and p.is_dir():
            rp = p.resolve()
            if rp not in search_roots:
                search_roots.append(rp)

    b64_cache: Dict[Path, str] = {}

    def rewrite_asset(raw_ref: str, resolved_file: Path) -> str:
        if mode == "inline":
            return encode_file_as_data_uri(resolved_file, b64_cache)
        assert cdn_base is not None
        return build_vps_asset_url(raw_ref, resolved_file, canonical_root, cdn_base)

    # 1. Audit all `.js` modules in `dev_src` (and referenced by `src_html_path`)
    js_files_to_audit: List[Path] = []
    if dev_src is not None:
        for jsp in sorted(p for p in dev_src.rglob("*") if p.suffix.lower() in {".js", ".mjs"}):
            if "node_modules" not in jsp.parts:
                js_files_to_audit.append(jsp.resolve())

    all_js_diags: List[JsDiagnostic] = []
    for jsp in js_files_to_audit:
        code = jsp.read_text(encoding="utf-8")
        all_js_diags.extend(
            audit_javascript_source(
                source=code,
                filename=str(jsp),
                strict_let=strict_let,
                strict_let_all=strict_let_all,
            )
        )

    # 2. Audit `manifest.json` texture existence & build compiled manifest object + lookup table
    missing_assets: List[str] = []
    verified_files: Set[Path] = set()
    compiled_manifest: Optional[Any] = None
    asset_lookup_map: Dict[str, str] = {}

    if manifest_path is not None:
        if not manifest_path.is_file():
            raise CompileAuditError(f"Manifest file not found: {manifest_path}")
        raw_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

        def manifest_rewriter(raw_ref: str, resolved_file: Path) -> str:
            transformed = rewrite_asset(raw_ref, resolved_file)
            asset_lookup_map[raw_ref] = transformed
            asset_lookup_map[raw_ref.lstrip("./")] = transformed
            try:
                rel_canon = resolved_file.resolve().relative_to(canonical_root).as_posix()
                asset_lookup_map[rel_canon] = transformed
            except ValueError:
                pass
            return transformed

        compiled_manifest = walk_and_transform_manifest(
            copy.deepcopy(raw_manifest),
            search_roots=search_roots,
            missing_out=missing_assets,
            verified_files=verified_files,
            rewriter=manifest_rewriter,
        )

    # Also pre-index files under `assets_dir` so runtime `window.__TW_RESOLVE_ASSET__("assets/...")` works
    if assets_dir is not None and assets_dir.is_dir():
        for af in sorted(assets_dir.rglob("*")):
            if af.is_file() and af.suffix.lower() in ASSET_EXTENSIONS:
                if af.stat().st_size == 0:
                    missing_assets.append(f"assets_dir -> '{af}' (0-byte empty asset file)")
                    continue
                try:
                    rel_key = af.resolve().relative_to(canonical_root).as_posix()
                except ValueError:
                    rel_key = f"assets/{af.relative_to(assets_dir).as_posix()}"
                if rel_key not in asset_lookup_map:
                    asset_lookup_map[rel_key] = rewrite_asset(rel_key, af.resolve())
                    verified_files.add(af.resolve())

    # 3. Compile `<map>.src.html` if present
    compiled_html: Optional[str] = None
    inlined_js_modules = 0
    inlined_css_modules = 0

    if src_html_path is not None:
        if not src_html_path.is_file():
            raise CompileAuditError(f"Source HTML file not found: {src_html_path}")

        html_text = src_html_path.read_text(encoding="utf-8")
        html_dir = src_html_path.parent.resolve()

        # 3a. Inline local `<link rel="stylesheet" href="...">` modules
        def _replace_stylesheet_link(match: re.Match[str]) -> str:
            nonlocal inlined_css_modules
            attrs = _parse_html_attrs(match.group(1))
            rel_val = attrs.get("rel", "").lower().split()
            href = attrs.get("href", "").strip()
            if "stylesheet" not in rel_val or not href or is_external_or_data_uri(href):
                return match.group(0)
            css_file = resolve_local_asset(href, [html_dir, *search_roots])
            if css_file is None:
                missing_assets.append(f"{src_html_path.name}: missing stylesheet '{href}'")
                return match.group(0)
            css_raw = css_file.read_text(encoding="utf-8")
            css_rewritten = _rewrite_css_urls(
                css_raw,
                css_base_dir=css_file.parent,
                search_roots=search_roots,
                asset_rewriter=rewrite_asset,
                missing_assets=missing_assets,
                verified_files=verified_files,
                source_label=css_file.name,
            )
            inlined_css_modules += 1
            return f'<style data-tw-css="{href}">\n{css_rewritten}\n</style>'

        html_text = LINK_STYLESHEET_RE.sub(_replace_stylesheet_link, html_text)

        # 3b. Rewrite CSS `url(...)` inside existing `<style>...</style>` blocks
        style_block_re = re.compile(r"(<style\b[^>]*>)(.*?)(</style\s*>)", re.IGNORECASE | re.DOTALL)

        def _replace_inline_style_block(match: re.Match[str]) -> str:
            if "data-tw-css" in match.group(1).lower():
                return match.group(0)
            rewritten = _rewrite_css_urls(
                match.group(2),
                css_base_dir=html_dir,
                search_roots=search_roots,
                asset_rewriter=rewrite_asset,
                missing_assets=missing_assets,
                verified_files=verified_files,
                source_label=src_html_path.name,
            )
            return f"{match.group(1)}{rewritten}{match.group(3)}"

        html_text = style_block_re.sub(_replace_inline_style_block, html_text)

        # 3c. Audit & inline local `<script src="...">` modules + audit inline `<script>` blocks
        module_cache: Dict[Path, str] = {}

        def _replace_script_tag(match: re.Match[str]) -> str:
            nonlocal inlined_js_modules
            attr_raw = match.group(1)
            body_raw = match.group(2)
            attrs = _parse_html_attrs(attr_raw)
            src_attr = attrs.get("src", "").strip()
            script_type = attrs.get("type", "").strip().lower()

            # Replace `<script type="application/json" id="tw-manifest">` if present
            if (
                compiled_manifest is not None
                and (attrs.get("id") == "tw-manifest" or "data-tw-manifest" in attr_raw.lower())
            ):
                safe_json = _safe_inline_script_body(
                    json.dumps(compiled_manifest, ensure_ascii=False, separators=(",", ":"))
                )
                return f'<script type="application/json" id="tw-manifest">{safe_json}</script>'

            if src_attr:
                if is_external_or_data_uri(src_attr):
                    return match.group(0)
                if script_type not in {"", "text/javascript", "application/javascript", "module"}:
                    raise CompileAuditError(f"Unsupported local script type '{script_type}' for {src_attr}")
                if script_type != "module" and ("defer" in attr_raw.lower() or "async" in attr_raw.lower()):
                    raise CompileAuditError(f"Cannot preserve defer/async on inlined classic script: {src_attr}")
                js_file = resolve_local_asset(src_attr, [html_dir, *search_roots])
                if js_file is None:
                    missing_assets.append(f"{src_html_path.name}: missing JS module '{src_attr}'")
                    return match.group(0)
                expanded_js = (
                    _bundle_es_module(js_file, search_roots, module_cache, set())
                    if script_type == "module"
                    else _expand_js_includes(js_file, search_roots, set())
                )
                if js_file.resolve() not in js_files_to_audit:
                    all_js_diags.extend(
                        audit_javascript_source(
                            source=expanded_js,
                            filename=str(js_file),
                            strict_let=strict_let,
                            strict_let_all=strict_let_all,
                        )
                    )
                inlined_js_modules += 1
                type_attr = ' type="module"' if script_type == "module" else ""
                safe_js = _safe_inline_script_body(expanded_js)
                return f'<script{type_attr} data-tw-module="{src_attr}">\n{safe_js}\n</script>'

            # Audit inline JS `<script>` blocks (skip non-JS JSON/template blocks)
            if script_type in {"", "text/javascript", "application/javascript", "module"} and body_raw.strip():
                all_js_diags.extend(
                    audit_javascript_source(
                        source=body_raw,
                        filename=f"{src_html_path.name}#inline-script",
                        strict_let=strict_let,
                        strict_let_all=strict_let_all,
                    )
                )
            return match.group(0)

        html_text = SCRIPT_TAG_RE.sub(_replace_script_tag, html_text)

        # 3d. Rewrite local HTML media/image attributes (`src="..."`, `poster="..."`, etc.)
        def _replace_html_asset_attr(match: re.Match[str]) -> str:
            prefix = match.group(1)
            raw_val = (match.group(2) if match.group(2) is not None else match.group(3)) or ""
            if not looks_like_asset_path(raw_val):
                return match.group(0)
            resolved = resolve_local_asset(raw_val, [html_dir, *search_roots])
            if resolved is None:
                missing_assets.append(f"{src_html_path.name}: missing HTML asset '{raw_val}'")
                return match.group(0)
            if resolved.stat().st_size == 0:
                missing_assets.append(f"{src_html_path.name}: empty 0-byte HTML asset '{raw_val}'")
                return match.group(0)
            verified_files.add(resolved)
            new_uri = rewrite_asset(raw_val, resolved)
            return f'{prefix}"{new_uri}"'

        html_text = HTML_ASSET_ATTR_RE.sub(_replace_html_asset_attr, html_text)

        # 3e. Rewrite inline `style="...url(...)..."` attributes on HTML elements
        inline_style_attr_re = re.compile(r'(\bstyle\s*=\s*)"([^"]*url\([^"]*)"', re.IGNORECASE)

        def _replace_style_attr(match: re.Match[str]) -> str:
            rewritten = _rewrite_css_urls(
                match.group(2),
                css_base_dir=html_dir,
                search_roots=search_roots,
                asset_rewriter=rewrite_asset,
                missing_assets=missing_assets,
                verified_files=verified_files,
                source_label=src_html_path.name,
            )
            return f'{match.group(1)}"{rewritten}"'

        html_text = inline_style_attr_re.sub(_replace_style_attr, html_text)

        # 3f. Inject `{{TW_MANIFEST_JSON}}` or runtime `window.__TW_MANIFEST__` & `__TW_RESOLVE_ASSET__`
        if "{{TW_MANIFEST_JSON}}" in html_text:
            manifest_json_str = _safe_inline_script_body(
                json.dumps(compiled_manifest, ensure_ascii=False, separators=(",", ":"))
            )
            html_text = html_text.replace("{{TW_MANIFEST_JSON}}", manifest_json_str)

        pool_json, runtime_manifest_js, runtime_asset_map_js = _runtime_asset_literals(
            compiled_manifest,
            asset_lookup_map,
            tuple(b64_cache.values()) if mode == "inline" else (),
        )
        pool_json = _safe_inline_script_body(pool_json)
        runtime_manifest_js = _safe_inline_script_body(runtime_manifest_js)
        runtime_asset_map_js = _safe_inline_script_body(runtime_asset_map_js)
        cdn_js_literal = json.dumps(cdn_base.rstrip("/") if cdn_base else "")
        runtime_prelude = (
            "<script data-tw-runtime=\"prelude\">\n(function() {\n"
            f"const __twPool = {pool_json};\n"
            f"window.__TW_BUILD_MODE__ = {json.dumps(mode)};\n"
            f"window.__TW_CDN_BASE__ = {cdn_js_literal};\n"
            f"if (typeof window.__TW_MANIFEST__ === 'undefined') {{ window.__TW_MANIFEST__ = {runtime_manifest_js}; }}\n"
            f"window.__TW_ASSET_MAP__ = {runtime_asset_map_js};\n"
            "window.__TW_RESOLVE_ASSET__ = function(relPath) {\n"
            "  if (!relPath) return relPath;\n"
            "  const clean = String(relPath).replace(/^\\.\\//, '');\n"
            "  if (window.__TW_ASSET_MAP__ && Object.prototype.hasOwnProperty.call(window.__TW_ASSET_MAP__, clean)) {\n"
            "    return window.__TW_ASSET_MAP__[clean];\n"
            "  }\n"
            "  if (window.__TW_ASSET_MAP__ && Object.prototype.hasOwnProperty.call(window.__TW_ASSET_MAP__, relPath)) {\n"
            "    return window.__TW_ASSET_MAP__[relPath];\n"
            "  }\n"
            "  if (window.__TW_BUILD_MODE__ === 'vps' && window.__TW_CDN_BASE__ && !/^(?:https?:|data:|blob:)/i.test(clean)) {\n"
            "    return window.__TW_CDN_BASE__ + '/' + clean.replace(/^\\/+/, '');\n"
            "  }\n"
            "  return relPath;\n"
            "};\n"
            "})();\n</script>\n"
        )

        if re.search(r"<script\b", html_text, flags=re.IGNORECASE):
            html_text = re.sub(r"<script\b", lambda m: runtime_prelude + m.group(0), html_text, count=1, flags=re.IGNORECASE)
        elif re.search(r"</head\s*>", html_text, flags=re.IGNORECASE):
            html_text = re.sub(r"</head\s*>", lambda m: runtime_prelude + m.group(0), html_text, count=1, flags=re.IGNORECASE)
        else:
            html_text = runtime_prelude + html_text

        compiled_html = html_text

    # Abort immediately if ANY JS sanity error or missing texture was detected!
    if all_js_diags or missing_assets:
        lines = []
        if all_js_diags:
            lines.append(f"JavaScript sanity check failed ({len(all_js_diags)} issue(s)):")
            for d in all_js_diags:
                lines.append(f"  - {d.format()}")
        if missing_assets:
            lines.append(f"Asset verification failed ({len(missing_assets)} missing/empty texture(s)):")
            for m in missing_assets:
                lines.append(f"  - {m}")
        raise CompileAuditError("\n".join(lines))

    if compiled_html is not None and out_html_path is not None:
        write_new_outputs([(out_html_path, compiled_html.encode("utf-8"))])

    stats = {
        "js_modules_audited": len(js_files_to_audit),
        "js_modules_inlined": inlined_js_modules,
        "css_modules_inlined": inlined_css_modules,
        "verified_textures_count": len(verified_files),
        "mode": mode,
        "compiled_html_bytes": len(compiled_html.encode("utf-8")) if compiled_html else 0,
    }
    return compiled_html, stats


# ---------------------------------------------------------------------------
# 4. SillyTavern V3 Card Normalization & PNG `tEXt` (`chara` + `ccv3`) CRC32 Packager
# ---------------------------------------------------------------------------


V2_CORE_STRING_FIELDS = (
    "name",
    "description",
    "personality",
    "scenario",
    "first_mes",
    "mes_example",
    "creator_notes",
    "system_prompt",
    "post_history_instructions",
    "creator",
    "character_version",
)


def _substitute_template_tokens_in_obj(node: Any, token: str, replacement: str) -> Any:
    if isinstance(node, dict):
        return {k: _substitute_template_tokens_in_obj(v, token, replacement) for k, v in node.items()}
    if isinstance(node, list):
        return [_substitute_template_tokens_in_obj(v, token, replacement) for v in node]
    if isinstance(node, str) and token in node:
        return node.replace(token, replacement)
    return node


def build_v3_and_v2_card_payloads(
    raw_card: Dict[str, Any],
    compiled_html: Optional[str] = None,
    inject_field: Optional[str] = None,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """
    Normalize input JSON into:
      1. Canonical SillyTavern Character Card V3 dict (`spec: "chara_card_v3"`, `spec_version: "3.0"`)
      2. V2-compatible mirror dict (`spec: "chara_card_v2"`, `spec_version: "2.0"`)
         for the legacy `chara` PNG `tEXt` chunk.
    """
    card = copy.deepcopy(raw_card)
    if not isinstance(card, dict):
        raise CompileAuditError("Character Card JSON root must be an object.")
    if compiled_html is None and "{{TW_COMPILED_MAP_HTML}}" in json.dumps(card, ensure_ascii=False):
        raise CompileAuditError("Card contains {{TW_COMPILED_MAP_HTML}} but no map HTML was compiled.")
    if compiled_html is not None:
        card = _substitute_template_tokens_in_obj(card, "{{TW_COMPILED_MAP_HTML}}", compiled_html)

    if "data" in card and not isinstance(card["data"], dict):
        raise CompileAuditError("Character Card 'data' field must be an object.")
    if "data" in card:
        data_obj = copy.deepcopy(card["data"])
        # Carry over any top-level fields missing from `data`
        for k in (*V2_CORE_STRING_FIELDS, "tags", "alternate_greetings", "extensions", "character_book"):
            if k not in data_obj and k in card:
                data_obj[k] = copy.deepcopy(card[k])
    else:
        # Flat V1/V2-style dict -> wrap cleanly into V3 `data`
        data_obj = {
            k: v
            for k, v in card.items()
            if k not in {"spec", "spec_version"}
        }

    for field_name in V2_CORE_STRING_FIELDS:
        data_obj.setdefault(field_name, "")
    data_obj.setdefault("tags", [])
    data_obj.setdefault("alternate_greetings", [])
    data_obj.setdefault("extensions", {})
    data_obj.setdefault("group_only_greetings", [])
    for field_name, expected_type in (
        ("name", str), ("extensions", dict), ("tags", list),
        ("alternate_greetings", list), ("group_only_greetings", list),
    ):
        if not isinstance(data_obj[field_name], expected_type):
            raise CompileAuditError(f"Character Card data.{field_name} must be {expected_type.__name__}.")
    book = data_obj.get("character_book")
    if book is not None and not isinstance(book, dict):
        raise CompileAuditError("Character Card data.character_book must be an object.")
    if isinstance(book, dict) and not isinstance(book.get("entries", []), list):
        raise CompileAuditError("Character Card data.character_book.entries must be an array.")

    if inject_field and compiled_html is not None:
        data_obj[inject_field] = compiled_html

    if not str(data_obj.get("name", "")).strip():
        raise CompileAuditError("Character Card JSON is missing a non-empty 'name' (or 'data.name') field.")

    now_ts = int(time.time())
    data_obj.setdefault("creation_date", now_ts)
    data_obj["modification_date"] = int(data_obj.get("modification_date", now_ts))

    v3_card: Dict[str, Any] = {
        "spec": "chara_card_v3",
        "spec_version": "3.0",
        "data": data_obj,
    }
    # Preserve top-level mirrors commonly expected by hybrid ST importers
    for field_name in ("name", "description", "personality", "scenario", "first_mes", "mes_example"):
        v3_card[field_name] = data_obj[field_name]

    v2_card: Dict[str, Any] = {
        "spec": "chara_card_v2",
        "spec_version": "2.0",
        "data": copy.deepcopy(data_obj),
    }
    v2_card["data"].pop("group_only_greetings", None)
    for entry in (v2_card["data"].get("character_book") or {}).get("entries", []):
        if isinstance(entry, dict):
            entry.pop("use_regex", None)
    for field_name in (*V2_CORE_STRING_FIELDS, "tags", "alternate_greetings", "extensions"):
        if field_name in data_obj:
            v2_card[field_name] = copy.deepcopy(data_obj[field_name])

    return v3_card, v2_card


def compute_png_chunk_crc32(chunk_type: bytes, chunk_data: bytes) -> int:
    """Compute unsigned 32-bit IEEE 802.3 CRC32 over `chunk_type + chunk_data`."""
    if len(chunk_type) != 4:
        raise ValueError(f"PNG chunk type must be exactly 4 bytes, got {chunk_type!r}")
    crc = zlib.crc32(chunk_type)
    crc = zlib.crc32(chunk_data, crc)
    return crc & 0xFFFFFFFF


def pack_png_chunk(chunk_type: bytes, chunk_data: bytes) -> bytes:
    """Serialize `[length:u32be][type:4B][data:NB][crc32:u32be]`."""
    crc = compute_png_chunk_crc32(chunk_type, chunk_data)
    return (
        struct.pack(">I", len(chunk_data))
        + chunk_type
        + chunk_data
        + struct.pack(">I", crc)
    )


def build_png_text_chunk(keyword: str, text_ascii: str) -> bytes:
    """Build an RFC 2083 `tEXt` chunk with freshly computed IEEE CRC32."""
    kw_bytes = keyword.encode("latin-1")
    if not (1 <= len(kw_bytes) <= 79) or b"\x00" in kw_bytes:
        raise ValueError(f"Invalid PNG tEXt keyword: {keyword!r}")
    payload = kw_bytes + b"\x00" + text_ascii.encode("latin-1")
    return pack_png_chunk(b"tEXt", payload)


def parse_png_chunks(png_bytes: bytes, verify_crc: bool = True) -> List[Tuple[bytes, bytes, int]]:
    """
    Parse a binary PNG byte stream into `[(chunk_type, chunk_data, stored_crc32), ...]`.
    Optionally verifies IEEE CRC32 on every chunk.
    """
    if not png_bytes.startswith(PNG_SIGNATURE):
        raise CompileAuditError("Invalid PNG signature header (not a valid RFC 2083 PNG file).")

    pos = len(PNG_SIGNATURE)
    total = len(png_bytes)
    chunks: List[Tuple[bytes, bytes, int]] = []

    while pos < total:
        if pos + 8 > total:
            raise CompileAuditError(f"Truncated PNG chunk header at byte offset {pos}.")
        (length,) = struct.unpack(">I", png_bytes[pos : pos + 4])
        ctype = png_bytes[pos + 4 : pos + 8]
        data_start = pos + 8
        data_end = data_start + length
        crc_end = data_end + 4
        if crc_end > total:
            raise CompileAuditError(
                f"Truncated PNG chunk {ctype!r} (declared {length} bytes at offset {pos})."
            )
        cdata = png_bytes[data_start:data_end]
        (stored_crc,) = struct.unpack(">I", png_bytes[data_end:crc_end])

        if verify_crc:
            expected_crc = compute_png_chunk_crc32(ctype, cdata)
            if stored_crc != expected_crc:
                raise CompileAuditError(
                    f"PNG CRC32 mismatch in chunk {ctype.decode('latin-1', errors='replace')}: "
                    f"stored=0x{stored_crc:08X} != computed=0x{expected_crc:08X}"
                )

        chunks.append((ctype, cdata, stored_crc))
        pos = crc_end
        if ctype == b"IEND":
            break

    if not chunks or chunks[0][0] != b"IHDR" or chunks[-1][0] != b"IEND":
        raise CompileAuditError("Malformed PNG chunk structure (missing leading IHDR or trailing IEND).")

    return chunks


def _extract_text_chunk_keyword(ctype: bytes, cdata: bytes) -> Optional[str]:
    if ctype not in {b"tEXt", b"zTXt", b"iTXt"}:
        return None
    nul_idx = cdata.find(b"\x00")
    if nul_idx <= 0:
        return None
    return cdata[:nul_idx].decode("latin-1", errors="replace")


def _load_cover_as_png_bytes(cover_path: Path) -> bytes:
    raw = cover_path.read_bytes()
    if raw.startswith(PNG_SIGNATURE):
        return raw
    if _PILImage is None:
        raise CompileAuditError(
            f"Cover image '{cover_path}' is not a PNG file and Pillow is unavailable to transcode it."
        )
    try:
        with _PILImage.open(io.BytesIO(raw)) as img:
            buf = io.BytesIO()
            mode = "RGBA" if "A" in img.getbands() else "RGB"
            img.convert(mode).save(buf, format="PNG")
            return buf.getvalue()
    except OSError as exc:
        raise CompileAuditError(f"Cover image is invalid or unreadable: {cover_path}") from exc


def embed_card_into_png(
    cover_path: Path,
    v3_card: Dict[str, Any],
    v2_card: Dict[str, Any],
) -> Tuple[bytes, Dict[str, Any]]:
    """
    Embed base64-encoded `chara` (V2 mirror) and `ccv3` (V3 canonical) `tEXt`
    chunks with freshly computed IEEE CRC32 checksums into `cover_path` and
    perform a full binary round-trip CRC32 + JSON audit before any write.
    """
    src_png_bytes = _load_cover_as_png_bytes(cover_path)
    src_chunks = parse_png_chunks(src_png_bytes, verify_crc=True)

    v2_json_bytes = json.dumps(v2_card, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    v3_json_bytes = json.dumps(v3_card, ensure_ascii=False, separators=(",", ":")).encode("utf-8")

    b64_chara = base64.b64encode(v2_json_bytes).decode("ascii")
    b64_ccv3 = base64.b64encode(v3_json_bytes).decode("ascii")

    chara_chunk_raw = build_png_text_chunk("chara", b64_chara)
    ccv3_chunk_raw = build_png_text_chunk("ccv3", b64_ccv3)

    out_parts: List[bytes] = [PNG_SIGNATURE]
    stripped_old = 0

    for ctype, cdata, _ in src_chunks:
        kw = _extract_text_chunk_keyword(ctype, cdata)
        if kw is not None and kw.lower() in {"chara", "ccv3"}:
            stripped_old += 1
            continue
        if ctype == b"IEND":
            out_parts.append(chara_chunk_raw)
            out_parts.append(ccv3_chunk_raw)
        # Re-pack every chunk with freshly verified IEEE CRC32
        out_parts.append(pack_png_chunk(ctype, cdata))

    final_bytes = b"".join(out_parts)
    verified_chunks = parse_png_chunks(final_bytes, verify_crc=True)
    decoded_keywords: Dict[str, Tuple[Dict[str, Any], int]] = {}
    for ctype, cdata, crc_val in verified_chunks:
        if ctype == b"tEXt":
            nul = cdata.find(b"\x00")
            if nul > 0:
                kw = cdata[:nul].decode("latin-1")
                if kw in {"chara", "ccv3"}:
                    b64_body = cdata[nul + 1 :].decode("ascii")
                    parsed_json = json.loads(base64.b64decode(b64_body).decode("utf-8"))
                    decoded_keywords[kw] = (parsed_json, crc_val)

    if "chara" not in decoded_keywords or "ccv3" not in decoded_keywords:
        raise CompileAuditError("Post-write PNG verification failed: missing 'chara' or 'ccv3' tEXt chunk.")

    rt_v3, crc_ccv3 = decoded_keywords["ccv3"]
    rt_v2, crc_chara = decoded_keywords["chara"]
    if rt_v3 != v3_card:
        raise CompileAuditError("Post-write PNG verification failed: ccv3 payload mismatch.")
    if rt_v2 != v2_card:
        raise CompileAuditError("Post-write PNG verification failed: chara payload mismatch.")

    stats = {
        "stripped_stale_card_chunks": stripped_old,
        "total_png_chunks": len(verified_chunks),
        "chara_crc32_hex": f"0x{crc_chara:08X}",
        "ccv3_crc32_hex": f"0x{crc_ccv3:08X}",
        "chara_base64_bytes": len(b64_chara),
        "ccv3_base64_bytes": len(b64_ccv3),
        "output_png_bytes": len(final_bytes),
    }
    return final_bytes, stats


def write_new_outputs(outputs: Sequence[Tuple[Path, bytes]]) -> None:
    """Publish prepared artifacts without overwriting existing user files."""
    resolved = [path.resolve() for path, _ in outputs]
    if len(resolved) != len(set(resolved)):
        raise CompileAuditError("Output paths must be distinct.")
    for path, _ in outputs:
        if path.exists():
            raise CompileAuditError(f"Output already exists; choose a new path: {path}")
    created: List[Path] = []
    try:
        for path, payload in outputs:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as handle:
                created.append(path)
                handle.write(payload)
    except Exception:
        for path in created:
            path.unlink(missing_ok=True)
        raise


# ---------------------------------------------------------------------------
# CLI Entrypoint
# ---------------------------------------------------------------------------


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="compile_tw_card_and_map.py",
        description=(
            "Zero-dependency dev-src/ Modular Map Compiler & SillyTavern Character "
            "Card V3 (chara + ccv3 IEEE CRC32) PNG Packager."
        ),
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )

    g_map = parser.add_argument_group("Modular Map Compilation & QA Checks")
    g_map.add_argument(
        "--dev-src",
        type=str,
        default=None,
        help="Root directory of modular dev-src/ project (auto-discovers *.src.html, manifest.json, assets/).",
    )
    g_map.add_argument(
        "--src-html",
        type=str,
        default=None,
        help="Explicit path to <map>.src.html entry template.",
    )
    g_map.add_argument(
        "--manifest",
        type=str,
        default=None,
        help="Explicit path to manifest.json for zero-missing-texture verification and injection.",
    )
    g_map.add_argument(
        "--assets-dir",
        type=str,
        default=None,
        help="Explicit path to assets/ directory.",
    )
    g_map.add_argument(
        "--mode",
        choices=["inline", "vps"],
        default="inline",
        help="Compilation mode: 'inline' (single-file Base64 data URIs) or 'vps' (lightweight external CDN URLs).",
    )
    g_map.add_argument(
        "--cdn-base",
        type=str,
        default=None,
        help="Base external HTTPS URL prefix required when --mode vps is used (e.g. https://cdn.example.com/map).",
    )
    g_map.add_argument(
        "--strict-let",
        action="store_true",
        help="Fail build if accidental 'var' hoisting declarations appear inside floor-spec functions/modules.",
    )
    g_map.add_argument(
        "--strict-let-all",
        action="store_true",
        help="Fail build if 'var' declarations appear anywhere in any audited JavaScript module.",
    )
    g_map.add_argument(
        "--out-html",
        type=str,
        default=None,
        help="Output path for the compiled standalone/VPS HTML bundle.",
    )

    g_card = parser.add_argument_group("SillyTavern V3 Character Card Packaging")
    g_card.add_argument(
        "--card-json",
        type=str,
        default=None,
        help="Input SillyTavern Character Card JSON (.json); supports {{TW_COMPILED_MAP_HTML}} token injection.",
    )
    g_card.add_argument(
        "--inject-field",
        type=str,
        default=None,
        help="Optional card.data field (e.g. 'first_mes') into which compiled HTML is directly placed.",
    )
    g_card.add_argument(
        "--out-card-json",
        type=str,
        default=None,
        help="Optional output path to write the normalized SillyTavern V3 JSON file.",
    )
    g_card.add_argument(
        "--cover",
        type=str,
        default=None,
        help="Input cover image (.png, or WebP/JPEG if Pillow is installed) for embedding chara + ccv3 chunks.",
    )
    g_card.add_argument(
        "--out-png",
        type=str,
        default=None,
        help="Output release Character Card PNG path with fresh IEEE CRC32 tEXt (chara + ccv3) chunks.",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    has_map_task = any([args.dev_src, args.src_html, args.manifest, args.assets_dir])
    has_card_task = any([args.card_json, args.cover, args.out_png, args.out_card_json])

    if not has_map_task and not has_card_task:
        parser.error(
            "Nothing to compile: provide map inputs (--dev-src / --src-html / --manifest) "
            "and/or Character Card inputs (--cover + --card-json + --out-png)."
        )

    if (args.cover or args.out_png) and not (args.cover and args.card_json and args.out_png):
        parser.error("PNG card packaging requires all three of --cover, --card-json, and --out-png.")
    if args.out_card_json and not args.card_json:
        parser.error("--out-card-json requires --card-json.")
    if args.inject_field and not args.card_json:
        parser.error("--inject-field requires --card-json.")
    if args.inject_field and not has_map_task:
        parser.error("--inject-field requires map inputs for compiled HTML.")
    if args.out_html and not has_map_task:
        parser.error("--out-html requires map inputs.")

    t0 = time.perf_counter()

    try:
        compiled_html: Optional[str] = None
        outputs: List[Tuple[Path, bytes]] = []
        if has_map_task:
            compiled_html, map_stats = compile_map_project(
                dev_src=Path(args.dev_src) if args.dev_src else None,
                src_html_path=Path(args.src_html) if args.src_html else None,
                manifest_path=Path(args.manifest) if args.manifest else None,
                assets_dir=Path(args.assets_dir) if args.assets_dir else None,
                mode=args.mode,
                cdn_base=args.cdn_base,
                strict_let=args.strict_let,
                strict_let_all=args.strict_let_all,
                out_html_path=None,
            )
            if args.out_html:
                if compiled_html is None:
                    raise CompileAuditError("--out-html requires an HTML source template.")
                outputs.append((Path(args.out_html), compiled_html.encode("utf-8")))
            print(
                f"[TW-COMPILE:MAP-OK] mode={map_stats['mode']} "
                f"js_audited={map_stats['js_modules_audited']} "
                f"js_inlined={map_stats['js_modules_inlined']} "
                f"css_inlined={map_stats['css_modules_inlined']} "
                f"textures_verified={map_stats['verified_textures_count']} "
                f"html_size={map_stats['compiled_html_bytes']}B"
            )

        if args.card_json:
            card_json_path = Path(args.card_json)
            if not card_json_path.is_file():
                raise CompileAuditError(f"--card-json file not found: {card_json_path}")
            raw_card = json.loads(card_json_path.read_text(encoding="utf-8"))
            v3_card, v2_card = build_v3_and_v2_card_payloads(
                raw_card=raw_card,
                compiled_html=compiled_html,
                inject_field=args.inject_field,
            )

            if args.out_card_json:
                out_cj = Path(args.out_card_json)
                outputs.append((out_cj, (json.dumps(v3_card, indent=2, ensure_ascii=False) + "\n").encode("utf-8")))

            if args.cover and args.out_png:
                cover_path = Path(args.cover)
                if not cover_path.is_file():
                    raise CompileAuditError(f"--cover image not found: {cover_path}")
                png_bytes, png_stats = embed_card_into_png(
                    cover_path=cover_path,
                    v3_card=v3_card,
                    v2_card=v2_card,
                )
                outputs.append((Path(args.out_png), png_bytes))
                print(
                    f"[TW-COMPILE:CARD-OK] card='{v3_card['data']['name']}' "
                    f"chara_crc={png_stats['chara_crc32_hex']} "
                    f"ccv3_crc={png_stats['ccv3_crc32_hex']} "
                    f"chunks={png_stats['total_png_chunks']} "
                    f"png_size={png_stats['output_png_bytes']}B"
                )
        write_new_outputs(outputs)
        for output_path, _ in outputs:
            print(f"  Verified output written to: {output_path}")

        elapsed = time.perf_counter() - t0
        print(f"[TW-COMPILE:DONE] Completed in {elapsed:.3f}s")
        return 0

    except CompileAuditError as exc:
        print(f"[TW-COMPILE:FAIL]\n{exc}", file=sys.stderr)
        return 1
    except json.JSONDecodeError as exc:
        print(f"[TW-COMPILE:FAIL] Invalid JSON syntax: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"[TW-COMPILE:FAIL] File operation failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
