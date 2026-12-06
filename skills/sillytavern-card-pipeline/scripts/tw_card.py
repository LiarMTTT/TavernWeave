"""Build, inspect and maintain a TavernWeave character-card project (Python 3.9+)."""
import sys
sys.dont_write_bytecode = True

import argparse
import json
from pathlib import Path
import subprocess

import card_messages
from card_messages import tr
from card_interchange import inspect_card, unpack
import card_publish


def parser():
    app = argparse.ArgumentParser(description=__doc__)
    app.add_argument("--language", choices=("zh-CN", "en"))
    commands = app.add_subparsers(dest="command", required=True)
    commands.add_parser("outline", help="print a Mermaid diagram, text tree or JSON")
    inspect = commands.add_parser("inspect", help="read-only card inventory")
    inspect.add_argument("input", type=Path)
    unpacker = commands.add_parser("unpack", help="extract editable bodies")
    unpacker.add_argument("input", type=Path)
    unpacker.add_argument("project", type=Path)
    unlocker = commands.add_parser("unlock", help="promote preserve project to full editable mode")
    unlocker.add_argument("project", type=Path)
    unlocker.add_argument("--type", choices=("text", "mvu"), default="text")
    init = commands.add_parser("init")
    init.add_argument("project", type=Path)
    init.add_argument("--type", choices=("text", "mvu"))
    init.add_argument("--name")
    init.add_argument("--from-outline", type=Path)
    init.add_argument("--with", dest="kits", action="append", nargs="+", default=[])
    for command in ("add-kit", "update-kit", "remove-kit"):
        sub = commands.add_parser(command)
        sub.add_argument("project", type=Path)
        sub.add_argument("kit", nargs="+" if command != "update-kit" else "*")
        if command in ("update-kit", "remove-kit"):
            sub.add_argument("--force", action="store_true")
    entries = commands.add_parser("entry").add_subparsers(dest="action", required=True)
    add = entries.add_parser("add")
    add.add_argument("project", type=Path)
    add.add_argument("--title", required=True)
    add.add_argument("--group", default="world")
    add.add_argument("--key", action="append", default=[])
    group = add.add_mutually_exclusive_group()
    group.add_argument("--constant", action="store_true")
    group.add_argument("--keyword", action="store_true")
    greetings = commands.add_parser("greeting").add_subparsers(dest="action", required=True)
    g_add = greetings.add_parser("add")
    g_add.add_argument("project", type=Path)
    g_add.add_argument("--id", dest="greeting_id")
    g_add.add_argument("--file")
    g_add.add_argument("--kind", choices=("default", "alternate", "groupOnly"), default="alternate")
    for kind_cmd in ("regex", "script"):
        comp_sub = commands.add_parser(kind_cmd).add_subparsers(dest="action", required=True)
        c_add = comp_sub.add_parser("add")
        c_add.add_argument("project", type=Path)
        c_add.add_argument("file")
        c_add.add_argument("--id", dest="component_id")
        c_add.add_argument("--name")
        c_add.add_argument("--order", type=int)
        c_add.add_argument("--role")
        c_add.add_argument("--disabled", action="store_true")
        if kind_cmd == "script":
            c_add.add_argument("--folder", action="store_true")
    item_exp = commands.add_parser("export-item", help="export standalone worldbook, regex or script JSON")
    item_exp.add_argument("project", type=Path)
    target_group = item_exp.add_mutually_exclusive_group(required=True)
    target_group.add_argument("--worldbook", action="store_true")
    target_group.add_argument("--regex")
    target_group.add_argument("--script")
    item_exp.add_argument("--out", type=Path)
    item_exp.add_argument("--force", action="store_true")
    commands.add_parser("export").add_argument("project", type=Path)
    check = commands.add_parser("check")
    check.add_argument("project", type=Path)
    check.add_argument("candidate", type=Path)
    return app


def execute(args):
    if args.command == "inspect":
        return inspect_card(args.input)
    root = args.project.absolute()
    if args.command == "unpack":
        unpack(args.input, root)
    elif args.command == "export":
        dest = card_publish.export(root)
        return {ext: str(dest / ("card." + ext)) for ext in ("json", "png")}
    elif args.command == "check":
        card_publish.check(root, args.candidate.absolute())
        return {"status": "verified"}
    else:
        import card_project
        if args.command == "init":
            outline = None
            if args.from_outline:
                from card_files import decode
                outline = decode(args.from_outline.read_bytes(), args.from_outline)
            kind = args.type or (outline or {}).get("cardType", "text")
            kits = [kit for values in args.kits for kit in values]
            card_project.init_project(root, kind, name=args.name, outline=outline, kits=kits)
        elif args.command == "unlock":
            card_project.unlock_project(root, card_type=args.type)
        elif args.command == "add-kit":
            card_project.add_kits(root, args.kit)
        elif args.command == "update-kit":
            card_project.update_kits(root, args.kit, force=args.force)
        elif args.command == "remove-kit":
            card_project.remove_kits_cmd(root, args.kit, force=args.force)
        elif args.command == "entry":
            card_project.add_entry(root, args.title, args.group, keys=args.key,
                                   constant=args.constant or (not args.keyword and not args.key))
        elif args.command == "greeting":
            card_project.add_greeting(root, greeting_id=args.greeting_id, kind=args.kind, file=args.file)
        elif args.command in ("regex", "script"):
            kind = "folder" if getattr(args, "folder", False) else args.command
            card_project.add_component(root, kind, args.file, component_id=args.component_id,
                                       name=args.name, order=args.order, role=args.role,
                                       enabled=not args.disabled)
        elif args.command == "export-item":
            return card_project.export_item(root, worldbook=args.worldbook,
                                            regex_target=args.regex, script_target=args.script,
                                            out=args.out, force=args.force)
    return {"project": str(root)}


def main(argv=None):
    arguments = list(sys.argv[1:] if argv is None else argv)
    language = None
    # Accept --language <code|=> before or after each subcommand, including the old outline alias.
    for idx, token in enumerate(list(arguments)):
        if token == "--language":
            if idx + 1 >= len(arguments):
                parser().error("--language requires en or zh-CN")
            language = arguments[idx + 1]
            del arguments[idx:idx + 2]
            break
        if token.startswith("--language="):
            language = token.split("=", 1)[1]
            del arguments[idx]
            break
    args = None
    try:
        card_messages.select(language)
        if arguments[:1] == ["outline"]:
            path = Path(__file__).resolve().parents[2] / "worldbook-design-and-writing/scripts/outline.py"
            if not path.is_file():
                path = Path(__file__).resolve().parents[1] / "assets/outline/outline.py"
            if not path.is_file():
                raise ValueError(tr("E_OUTLINE", path=path))
            return subprocess.call([sys.executable, "-B", str(path), *arguments[1:],
                                    "--language", card_messages.language])
        args = parser().parse_args(arguments)
        receipt = execute(args)
        print(json.dumps(receipt, ensure_ascii=False))
        return 0
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError, RecursionError) as exc:
        if isinstance(exc, KeyError):
            detail = tr("E_FIELD", file=str(getattr(args, "project", "") or getattr(args, "input", "")),
                        field=str(exc))
        else:
            detail = tr("E_DETAIL", detail=str(exc))
        print(detail, file=sys.stderr)
        if args and args.command in ("check", "export"):
            try:
                previous = card_publish.previous_good(args.project.absolute())
                status = tr("E_PREVIOUS", path=previous) if previous else tr("E_NO_PREVIOUS")
            except (OSError, ValueError, KeyError, TypeError) as error:
                status = tr("E_PREVIOUS_INVALID", detail=str(error))
            print(status, file=sys.stderr)
        return 1


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
