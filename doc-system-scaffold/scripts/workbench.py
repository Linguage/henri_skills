"""Generate a project-workbench index and publish progress events."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import tempfile
from uuid import uuid4

ID = re.compile(r"[A-Za-z0-9_-]{1,80}")
STATES = ("running", "blocked", "review", "verified", "completed", "interrupted")
ALIASES = {"doing": "running", "done": "completed"}


def identifier(value):
    if not ID.fullmatch(value):
        raise argparse.ArgumentTypeError("标识限用字母、数字、下划线或连字符，最多 80 个字符。")
    return value


def text(value, limit):
    if not value.strip() or len(value) > limit:
        raise ValueError(f"文字应包含 1 到 {limit} 个字符。")
    return value


def relative(value):
    return isinstance(value, str) and ":" not in value and "\\" not in value and "\x00" not in value and all(
        part not in {"", ".", ".."} for part in value.split("/")
    )


def require_existing(root, value, *, folder=False):
    if not (folder and value == ".") and not relative(value):
        raise ValueError(f"无效的相对路径：{value}")
    path = root
    for part in value.split("/"):
        if part.startswith(".") and part != ".":
            raise ValueError(f"请使用非隐藏路径：{value}")
        path = path / part
        if path.is_symlink():
            raise ValueError(f"请使用真实目录或文件：{value}")
    if not (path.is_dir() if folder else path.is_file()):
        raise ValueError(f"找不到目录或文件：{value}")
    return path


def publish(path, value):
    """Publish a complete new file, leaving any existing record in place."""
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", prefix=".pending-", dir=path.parent,
                                     delete=False) as stream:
        stage = Path(stream.name)
        try:
            json.dump(value, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
            os.link(stage, path)
        finally:
            stage.unlink()


def directory(path):
    if path.is_symlink():
        raise ValueError(f"工作台的记录目录不能为符号链接：{path}")
    path.mkdir(mode=0o700, exist_ok=True)


def read_index(path):
    if path.is_symlink():
        raise ValueError("workbench.json 不能为符号链接。")
    index = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(index, dict) or index.get("schemaVersion") != 1:
        raise ValueError("管理目录索引版本无效。")
    projects = index.get("projects")
    if not isinstance(projects, list) or len(projects) > 300:
        raise ValueError("项目列表无效。")
    ids = set()
    for project in projects:
        if not isinstance(project, dict):
            raise ValueError("项目登记项无效。")
        key, location = project.get("id"), project.get("path")
        if (not isinstance(key, str) or not ID.fullmatch(key) or key in ids or
                (location != "." and not relative(location))):
            raise ValueError("请检查项目标识和相对路径。")
        ids.add(key)
    return index


def initialize(args, root):
    index = {"schemaVersion": 1, "title": text(args.title, 200), "projects": []}
    ids = set()
    if len(args.project) > 300:
        raise ValueError("最多可登记 300 个项目。")
    for project_id, title, path in args.project:
        identifier(project_id)
        if project_id in ids or (path != "." and not relative(path)):
            raise ValueError("项目标识重复或给出的项目路径无效。")
        require_existing(root.parent, path, folder=True)
        ids.add(project_id)
        index["projects"].append({"id": project_id, "title": text(title, 200), "path": path})
    root.mkdir(parents=True, exist_ok=True)
    target = root / "workbench.json"
    try:
        publish(target, index)
    except FileExistsError:
        if read_index(target) != index:
            raise ValueError(f"已存在的索引内容不同。请先核对：{target}") from None
    print(target)


def record(args, root):
    index = read_index(root / "workbench.json")
    if args.project and args.project not in {project["id"] for project in index.get("projects", [])}:
        raise ValueError("事件所引用的项目尚未登记。")
    args.status = ALIASES.get(args.status, args.status)
    if args.project:
        entry = next(p for p in index["projects"] if p["id"] == args.project)
        require_existing(root.parent, entry["path"], folder=True)
    args.evidence = list(args.evidence or [])
    for file in args.evidence_file or []:
        args.evidence.append("file:" + file)
    for item in args.evidence:
        if item.startswith("file:") and not require_existing(root, item[5:]).stat().st_size:
            raise ValueError("证据文件为空。")
    if args.status in {"verified", "completed"} and not args.evidence:
        raise ValueError("验证或完成状态需要附上实际证据。")
    event = {
        "id": args.event_id or uuid4().hex, "task": args.task, "status": args.status,
        "title": text(args.title, 200), "agent": text(args.agent, 120),
        "summary": text(args.summary, 4000),
    }
    if args.project:
        event["project"] = args.project
    if args.next:
        event["next"] = text(args.next, 4000)
    if args.document:
        if not args.document.lower().endswith(".md"):
            raise ValueError("请引用管理目录内的 Markdown 文档。")
        require_existing(root, args.document)
        event["document"] = args.document
    if args.evidence:
        if len(args.evidence) > 20:
            raise ValueError("单条进展最多附上 20 条证据。")
        event["evidence"] = [text(item, 1000) for item in args.evidence]
    staging = root / ".workbench"
    directory(staging)
    directory(staging / "events")
    target = staging / "events" / (event["id"] + ".json")
    event["at"] = datetime.now(timezone.utc).isoformat(timespec="microseconds")
    try:
        publish(target, event)
    except FileExistsError:
        if target.is_symlink():
            raise ValueError("事件不能通过符号链接读取。") from None
        existing = json.loads(target.read_text(encoding="utf-8"))
        if not isinstance(existing, dict):
            raise ValueError("已有记录格式无效。")
        event["at"] = existing.get("at")
        if existing != event:
            raise ValueError(f"事件标识已使用，且内容不同：{args.event_id}") from None
    print(target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init")
    init.add_argument("directory", type=Path)
    init.add_argument("--title", required=True)
    init.add_argument("--project", nargs=3, action="append", default=[], metavar=("ID", "TITLE", "PATH"))
    add = commands.add_parser("record")
    add.add_argument("directory", type=Path)
    add.add_argument("--task", type=identifier, required=True)
    add.add_argument("--title", required=True)
    add.add_argument("--agent", required=True)
    add.add_argument("--status", required=True,
                     choices=STATES + tuple(ALIASES))
    add.add_argument("--summary", required=True)
    add.add_argument("--event-id", type=identifier)
    add.add_argument("--project", type=identifier)
    add.add_argument("--next")
    add.add_argument("--evidence-file", action="append", help="Existing, non-empty file relative to the management directory")
    add.add_argument("--document")
    add.add_argument("--evidence", action="append")
    args = parser.parse_args()
    try:
        root = args.directory.expanduser()
        if root.is_symlink():
            raise ValueError("管理目录不能为符号链接。")
        (initialize if args.command == "init" else record)(args, root.resolve())
    except (argparse.ArgumentTypeError, OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
