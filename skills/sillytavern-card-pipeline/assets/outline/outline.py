"""Print an editable worldbook plan as Mermaid, a text tree or project input JSON."""
import argparse
import hashlib
import json
import sys
from pathlib import Path


ROLES = ("init", "projection", "rules", "format")
TITLES = ("[InitVar]", "变量列表", "[mvu_update]变量更新规则", "[mvu_update]变量输出格式")


def label(value):
    if not value.strip() or not value.isprintable():
        raise argparse.ArgumentTypeError("需要非空的单行标题 / Use a nonempty single-line title.")
    return value.strip()


def graph_label(value):
    return "".join(c if c.isalnum() or c == " " or not c.isascii() else f"#{ord(c)};" for c in value)


def stable_key(*parts):
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False).encode()).hexdigest()[:16]


def build(args, words):
    nodes, labels = [], {}
    def node(parent, kind, title, *, role="ordinary", key=None, keys=(), caption=None, activation="constant"):
        ident = key if key is not None else stable_key(parent, kind, title)
        if ident not in labels:
            item = dict(id=ident, parentId=parent, kind=kind, title=title)
            if kind == "entry":
                item.update(role=role, activation=activation, keys=list(keys))
            nodes.append(item)
            labels[ident] = caption or title
        return ident

    def add_path(root_parent, path, *, role="ordinary", activation="constant"):
        current = root_parent
        for name in path[:-1]:
            current = node(current, "group", name)
        leaf = path[-1]
        entry_keys = [leaf] if activation == "keyword" else ()
        caption = leaf
        if role == "plot":
            caption = f"{leaf} · {words['plotEntry']}"
        elif activation == "keyword":
            caption = f"{leaf} · {words['keywordEntry']}"
        node(current, "entry", leaf, role=role, activation=activation, keys=entry_keys, caption=caption)

    is_mvu = args.type in ("mvu", "variable")
    if is_mvu:
        folder = node(None, "group", words["variables"], key="variables")
        for role, title, caption in zip(ROLES, TITLES, words["suite"]):
            node(folder, "entry", title, role=role, key="state." + role, caption=caption)
    total = len(args.role) + len(args.constant_role) + len(args.keyword_role)
    cast = [(name, total == 1) for name in args.role]
    cast += [(name, True) for name in args.constant_role] + [(name, False) for name in args.keyword_role]
    if len({name for name, _ in cast}) != total:
        raise ValueError("角色标题重复 / Duplicate character title")
    if cast:
        folder = node(None, "group", words["cast"], key="cast")
        if total > 1:
            node(folder, "entry", words["overview"].split(" · ")[0], key="cast.overview", caption=words["overview"])
        for name, constant in cast:
            policy = "constant" if constant else "keyword"
            node(folder, "entry", name, activation=policy, keys=[] if constant else [name],
                 caption=f"{name} · {words[policy]}")
    for path in args.constant_group:
        if len(path) < 2:
            raise ValueError("--constant-group 需要至少一个分组名与一个条目标题 / Provide at least one group and an entry title")
        top = node(None, "group", path[0])
        add_path(top, path[1:], activation="constant")
    for path in args.keyword_group:
        if len(path) < 2:
            raise ValueError("--keyword-group 需要至少一个分组名与一个条目标题 / Provide at least one group and an entry title")
        top = node(None, "group", path[0])
        add_path(top, path[1:], activation="keyword")
    if args.world or args.keyword_world:
        world_parent = node(None, "group", words["world"], key="world")
        for path in args.world:
            add_path(world_parent, path, activation="constant")
        for path in args.keyword_world:
            add_path(world_parent, path, activation="keyword")
    if args.story or args.plot:
        story_parent = node(None, "group", words["story"], key="story")
        for path in args.story:
            add_path(story_parent, path, activation="constant")
        for path in args.plot:
            add_path(story_parent, path, role="plot", activation="constant")
    return dict(schemaVersion=1, id="card-" + stable_key(args.title), title=args.title,
                cardType="mvu" if is_mvu else "text", nodes=nodes), labels


def render(plan, labels, tree):
    children = {}
    for node in plan["nodes"]:
        children.setdefault(node["parentId"], []).append(node["id"])
    lines = [plan["title"]] if tree else ["flowchart TD", f'    n0["{graph_label(plan["title"])}"]']
    serial = 0
    def visit(parent, graph_parent, indent):
        nonlocal serial
        siblings = children.get(parent, [])
        for i, key in enumerate(siblings):
            serial += 1
            current = serial
            last = i == len(siblings) - 1
            text = labels[key]
            if tree:
                lines.append(indent + ("└─ " if last else "├─ ") + text)
            else:
                lines.append(f'    n{graph_parent} --> n{current}["{graph_label(text)}"]')
            visit(key, current, indent + ("   " if last else "│  "))
    visit(None, 0, "")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--title", type=label, required=True)
    parser.add_argument("--type", choices=("text", "mvu", "variable"), required=True)
    for role in ("role", "constant-role", "keyword-role"):
        parser.add_argument("--" + role, type=label, action="append", default=[])
    for kind in ("world", "keyword-world", "story", "plot", "constant-group", "keyword-group"):
        parser.add_argument("--" + kind, nargs="+", type=label, action="append", default=[], metavar="LABEL")
    views = parser.add_mutually_exclusive_group()
    views.add_argument("--text", action="store_true")
    views.add_argument("--format", choices=("mermaid", "tree", "json"), default="mermaid")
    parser.add_argument("--language", choices=("en", "zh-CN"))
    args = parser.parse_args(argv)
    path = Path(__file__).resolve()
    try:
        receipt = next((p / ".tavernweave-language.json" for p in tuple(path.parents)[:6]
                        if (p / ".tavernweave-language.json").is_file()), None)
        language = args.language or (json.loads(receipt.read_bytes())["language"] if receipt else "zh-CN")
        words = json.loads(path.with_name("outline-labels.json").read_bytes())[language]
        plan, labels = build(args, words)
    except (ValueError, KeyError, OSError) as exc:
        parser.error(str(exc))
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if args.format == "json":
        print(json.dumps(plan, ensure_ascii=False, indent=2))
    else:
        print(render(plan, labels, args.text or args.format == "tree"))


if __name__ == "__main__":
    main()
