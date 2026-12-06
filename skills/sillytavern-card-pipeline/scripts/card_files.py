"""Project-local paths, exact source reads and no-clobber project mutations."""
from functools import lru_cache
import hashlib
import json
import os
import re
import stat
import tempfile
import unicodedata
from pathlib import Path


class ProjectError(ValueError):
    pass


@lru_cache(maxsize=2)
def _messages(language):
    table = Path(__file__).resolve().parents[1] / "assets" / "i18n" / ("project-errors." + language + ".json")
    return json.loads(table.read_bytes())


class _Issue:
    def __init__(self, key, values):
        self.key = key
        self.values = values

    def __str__(self):
        import card_messages
        return _messages(card_messages.language)[self.key].format(**self.values)


def issue(code, **fields):
    # Resolve prose only on a failed gate. Valid offline exports do not need installer catalogs.
    return _Issue(code, fields)


def check(condition, context, detail):
    if not condition:
        raise ProjectError(f"{context} · {detail}")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")


def decode(data, source):
    def pairs(items):
        result = {}
        for key, value in items:
            check(key not in result, source, issue("json.duplicate_key", key=key))
            result[key] = value
        return result

    def invalid(value):
        raise ProjectError(f"{source} · {issue('json.invalid_number', value=value)}")

    try:
        return json.loads(data.decode("utf-8-sig"), object_pairs_hook=pairs, parse_constant=invalid)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ProjectError(f"{source} · {exc}") from exc


def body(path):
    try:
        return path.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise ProjectError(f"{path} · {exc}") from exc


DEVICES = re.compile(r"(?:con|prn|aux|nul|conin\$|conout\$|com[1-9¹²³]|lpt[1-9¹²³])(?:\.|$)", re.I)
ILLEGAL = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def part_ok(part):
    stem = part.split(".", 1)[0].rstrip(" ") if isinstance(part, str) else ""
    return (isinstance(part, str) and part not in ("", ".", "..") and not ILLEGAL.search(part)
            and not DEVICES.match(stem) and not DEVICES.match(part.rstrip(" .")) and not part.endswith((" ", ".")))


def slug(value):
    text = ILLEGAL.sub("-", unicodedata.normalize("NFC", value)).strip(" .")[:70].rstrip(" .")
    return text if part_ok(text) else "item-" + digest(value.encode())[:8]


def reparse(path):
    """Detect symlinks and NTFS directory junctions without rejecting OneDrive cloud-sync tags."""
    try:
        attrs = path.lstat()
    except FileNotFoundError:
        return False
    if stat.S_ISLNK(attrs.st_mode):
        return True
    tag = getattr(attrs, "st_reparse_tag", 0)
    if tag:
        return tag in (
            getattr(stat, "IO_REPARSE_TAG_SYMLINK", 0xA000000C),
            getattr(stat, "IO_REPARSE_TAG_MOUNT_POINT", 0xA0000003),
        )
    return False


def path_in(root, rel):
    check(isinstance(rel, str) and all(part_ok(p) for p in rel.split("/")), rel, issue("path.relative"))
    target = Path(root).absolute()
    check(not reparse(target), target, issue("path.link"))
    for part in rel.split("/"):
        target = target / part
        check(not reparse(target), target, issue("path.link"))
    return target


def obj(path):
    return decode(path.read_bytes(), path)


def field(value, key, kind, context):
    check(isinstance(value, dict) and key in value and type(value[key]) is kind, context,
          issue("field.type", key=key, kind=kind.__name__))
    return value[key]


def portable_name(rel):
    return unicodedata.normalize("NFC", rel).casefold()


class Changes:
    """Preflight every path; publish new files exclusively, restore interrupted operations on exception."""
    def __init__(self, root):
        self.root = Path(root).absolute()
        self.files = {}
        self.dirs = set()
        self.originals = {}
        self.removed = set()
        self.keys = set()

    def add(self, relative, content, *, existing=None):
        target = path_in(self.root, relative)
        key = portable_name(relative)
        check(key not in self.keys, relative, issue("path.duplicate"))
        self.keys.add(key)
        if existing is None:
            check(not target.exists(), target, issue("path.exists"))
        else:
            check(target.is_file() and target.read_bytes() == existing, target, issue("edit.source_changed"))
            self.originals[relative] = existing
        self.files[relative] = content

    def remove(self, relative, existing):
        path = path_in(self.root, relative)
        check(path.is_file() and path.read_bytes() == existing, path, issue("edit.kit_changed"))
        self.originals[relative] = existing
        self.removed.add(relative)

    def commit(self):
        if not self.files and not self.removed and not self.dirs:
            return
        root = self.root
        check(root.parent.is_dir(), root.parent, issue("edit.parent_missing"))
        lock = root.parent / (".tw-edit-" + digest(os.fsencode(os.path.normcase(str(root))))[:20] + ".lock")
        try:
            fd = os.open(lock, os.O_EXCL | os.O_CREAT | os.O_WRONLY, 0o600)
        except FileExistsError as exc:
            raise ProjectError(f"{lock} · {issue('edit.busy')}") from exc
        os.close(fd)
        changed = []
        created_dirs = []
        def mkdir(path, *, check_link=True):
            if not path.exists():
                mkdir(path.parent, check_link=False)
                path.mkdir()
                created_dirs.append(path)
            check(path.is_dir() and (not check_link or not reparse(path)), path, issue("path.directory"))
        try:
            with tempfile.TemporaryDirectory(prefix=".tw-edit-", dir=root.parent) as scratch:
                staging = Path(scratch)
                mkdir(root, check_link=True)
                for rel in sorted(self.dirs):
                    mkdir(path_in(root, rel), check_link=True)
                # Publish the project manifest last so a reader never sees references to unstaged files.
                for index, rel in enumerate(sorted(set(self.files) | self.removed,
                                                   key=lambda name: (name == "card.json", name))):
                    target = path_in(root, rel)
                    mkdir(target.parent, check_link=True)
                    if rel in self.originals:
                        check(target.is_file() and target.read_bytes() == self.originals[rel], target,
                              issue("edit.concurrent"))
                    if rel in self.removed:
                        target.unlink()
                    else:
                        candidate = staging / str(index)
                        candidate.write_bytes(self.files[rel])
                        if rel in self.originals:
                            os.replace(candidate, target)
                        else:
                            # hard link cannot overwrite a target concurrently created by a user.
                            try:
                                os.link(candidate, target)
                            except FileExistsError:
                                raise
                            except OSError:
                                with target.open("xb") as out:
                                    changed.append(rel)
                                    out.write(self.files[rel])
                                continue
                    changed.append(rel)
        except BaseException:
            for rel in reversed(changed):
                path = root / rel
                if rel in self.originals:
                    path.write_bytes(self.originals[rel])
                else:
                    path.unlink(missing_ok=True)
            for directory in reversed(created_dirs):
                try:
                    directory.rmdir()
                except OSError:
                    pass
            raise
        finally:
            lock.unlink()
