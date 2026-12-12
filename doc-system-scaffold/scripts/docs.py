"""Audit project documentation, or create missing guides with explicit --apply."""
import argparse
from datetime import date
import json
import os
from pathlib import Path, PurePosixPath
import posixpath
import re
from urllib.parse import unquote, quote

TEMPLATES = Path(__file__).resolve().parents[1] / "templates"
# Role, preferred path, template, other names that can already serve the role.
CORE = [
    ("readme", "README.md", "README.md.md", ["README.rst", "README", "README.adoc", "README.org"]),
    ("agents", "AGENTS.md", "Agents.md.md", ["AGENTS.override.md"]),
]
STANDARD = [
    ("commands", "c.md", "c.md.md", ["docs/commands.md", "docs/runbook.md"]),
    ("blueprint", "docs/specs/BLUEPRINT.md", "BLUEPRINT.md.md", ["docs/BLUEPRINT.md", "BLUEPRINT.md"]),
    ("architecture", "docs/specs/ARCHITECTURE.md", "ARCHITECTURE.md.md",
     ["docs/ARCHITECTURE.md", "ARCHITECTURE.md", "docs/architecture/index.md"]),
    ("roadmap", "docs/specs/ROADMAP.md", "ROADMAP.md.md", ["docs/ROADMAP.md", "ROADMAP.md"]),
    ("jobs", "docs/jobs/README.md", "jobs-README.md.md", ["docs/jobs/INDEX.md"]),
    ("legacy", "docs/legacy/README.md", "legacy-README.md.md", ["docs/legacy/INDEX.md"]),
    ("reports", "docs/reports/INDEX.md", "reports-INDEX.md.md", ["docs/reports/README.md"]),
    ("work-notes", "docs/work-notes/INDEX.md", "work-notes-INDEX.md.md", ["docs/work-notes/README.md"]),
]
WORKSPACE = [
    ("projects", "docs/specs/PROJECTS.md", "PROJECTS.md.md", ["PROJECTS.md", "docs/PROJECTS.md"]),
    ("status", "docs/specs/STATUS.md", "STATUS.md.md", ["STATUS.md", "docs/STATUS.md"]),
]
EXTRA = [
    ("theory", "docs/theory/README.md", "theory-README.md.md", ["docs/theory/INDEX.md"]),
    ("validation", "VALIDATION.md", "VALIDATION.md.md", ["docs/VALIDATION.md", "docs/validation/README.md"]),
    ("decisions", "docs/decisions/README.md", "decisions.md.md", ["docs/adr/README.md", "docs/decisions/INDEX.md"]),
    ("gitignore", ".gitignore", "gitignore.template", []),
]
RULES = {row[0]: row[1:] for row in CORE + STANDARD + WORKSPACE + EXTRA}
SKIP = {".git", ".hg", ".svn", ".venv", "node_modules", "__pycache__", ".cache", ".tox", ".next"}
FENCE = re.compile(r"^ {0,3}(\x60{3,}|~{3,})")
LINK = re.compile(r"\]\(\s*(?:<([^>]+)>|([^\s)]+))(?:\s+[\"'][^)]*[\"'])?\s*\)")
MAX_SIZE = 1024 * 1024


def clean(name):
    if not isinstance(name, str) or any(x in name for x in ("\\", "\0", "\n", "\r", ":")):
        return False
    return all(part not in ("", ".", "..", ".git") for part in name.split("/"))


def inventory(root):
    files, skipped, dirs = {}, [], set()
    def fail(err):
        raise err
    for here, subdirs, names in os.walk(root, onerror=fail):
        folder = Path(here)
        for sub in sorted(subdirs):
            path = folder / sub
            rel = path.relative_to(root).as_posix()
            dirs.add(rel)
            if sub in SKIP or path.is_symlink() or (path / ".git").exists():
                skipped.append(rel)
                subdirs.remove(sub)
        for name in sorted(names):
            if name == ".git":
                continue
            path = folder / name
            rel = path.relative_to(root).as_posix()
            if path.is_symlink() or not path.is_file():
                skipped.append(rel)
                continue
            files[rel] = {"size": path.stat().st_size}
    return files, skipped, dirs


def load_source(args):
    if args.snapshot:
        if args.root or args.mode != "audit":
            raise ValueError("A snapshot is read-only. Use audit --snapshot FILE without a root.")
        obj = json.loads(args.snapshot.read_text(encoding="utf-8"))
        if not isinstance(obj, dict) or obj.get("complete") is not True:
            raise ValueError("Expected a complete path inventory for the selected revision.")
        files = obj.get("files")
        if not isinstance(files, dict) or any(not clean(n) or not isinstance(v, dict)
                                              for n, v in files.items()):
            raise ValueError("Invalid files map or non-relative path.")
        for field in ("project", "revision"):
            if not isinstance(obj.get(field), str) or not obj[field].strip():
                raise ValueError("Snapshot needs project and revision.")
        return None, obj["project"], obj["revision"], files, [], set()
    if not args.root:
        raise ValueError("Supply an existing directory or --snapshot FILE.")
    root = args.root.resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Expected a directory.")
    return root, root.name, None, *inventory(root)


def resolve_roles(files, maps, required, issue):
    byname = {}
    for path in files:
        byname.setdefault(path.casefold(), []).append(path)
    mapped = {}
    for entry in maps:
        role, _, path = entry.partition("=")
        if role not in RULES or role in mapped or path not in files or not clean(path):
            raise ValueError("Provide one existing file per --map ROLE=relative/path.")
        mapped[role] = path
    roles = {}
    for role, (dest, _, aliases) in RULES.items():
        paths = [p for name in [dest, *aliases] for p in byname.get(name.casefold(), [])]
        if role in mapped:
            paths = [mapped[role]]
        if paths:
            roles[role] = paths[0]
            if len(paths) > 1:
                issue("review", "multiple-entries", paths[0], candidates=paths, role=role)
            if role == "agents" and paths[0].casefold() == dest.casefold() and paths[0] != dest:
                issue("review", "agent-discovery", paths[0])
        elif role in required:
            issue("gap", "missing-role", dest, role=role)
    return roles


def audit_links(path, data, known, excluded, issue):
    fence = None
    for line_no, line in enumerate(data.splitlines(), 1):
        marker = FENCE.match(line)
        if marker:
            delim = marker.group(1)
            if fence is None:
                fence = delim
            elif delim.startswith(fence) and not line[marker.end():].strip():
                fence = None
            continue
        if fence or line.startswith(("    ", "\t")):
            continue
        line = re.sub(r"(\x60+).*?\1", "", line)
        for m in LINK.finditer(line):
            href = m.group(1) or m.group(2)
            if href.startswith(("/", "#", "?")) or re.match(r"^[a-zA-Z][\w+.-]*:", href):
                continue
            rel = unquote(href.split("#")[0].split("?")[0])
            if not rel or "(" in rel or "{" in rel:
                continue
            target = posixpath.normpath(posixpath.join(posixpath.dirname(path), rel))
            if target in known:
                continue
            outside = target == ".." or target.startswith("../") or any(
                target == p or target.startswith(p + "/") for p in excluded)
            issue("review" if outside else "error", "outside-scope" if outside else "broken-link",
                  path, line=line_no, target=target)


def audit(args):
    root, name, revision, files, skipped, dirs = load_source(args)
    required = [x[0] for x in CORE]
    if args.profile in ("standard", "workspace"):
        required.extend(x[0] for x in STANDARD)
    if args.profile == "workspace":
        required.extend(x[0] for x in WORKSPACE)
    if args.profile == "output":
        required.clear()
    required.extend(dict.fromkeys(args.include))
    findings = []
    def issue(level, code, path, **extra):
        findings.append(dict(level=level, code=code, path=path, **extra))
    for path in files:
        dirs.update(p.as_posix() for p in PurePosixPath(path).parents)
    known = set(files) | dirs | {"."}
    def read(path):
        if files[path].get("size", 0) > MAX_SIZE:
            return None
        if root is None:
            return files[path].get("text")
        try:
            return (root / path).read_text(encoding="utf-8")
        except UnicodeError:
            return None
    configured = {}
    config_name = ".doc-system-scaffold.json"
    if config_name in files:
        raw = read(config_name)
        if raw is None:
            if root is not None:
                raise ValueError("Cannot read the project role map.")
            issue("review", "unread-role-map", config_name)
        else:
            configured = json.loads(raw)
            if not isinstance(configured, dict) or any(
                    k not in RULES or not clean(v) for k, v in configured.items()):
                raise ValueError("Expected a JSON object mapping role names to existing paths.")
    overrides = {entry.partition("=")[0] for entry in args.map}
    maps = [f"{key}={path}" for key,path in configured.items() if key not in overrides]
    roles = resolve_roles(files, maps + args.map, required, issue)
    checked, unread, jobs = [], [], []
    for p in sorted(files):
        if not p.lower().endswith((".md", ".markdown")):
            continue
        data = read(p)
        if not isinstance(data, str) or len(data.encode("utf-8")) > MAX_SIZE:
            unread.append(p)
            continue
        checked.append(p)
        if not data.strip():
            issue("review", "empty-document", p)
        if p in roles.values() and re.search(r"\{(?:待补充|项目名|项目简述|date|待命名)[^}]*\}", data):
            issue("review", "unfinished-template", p)
        audit_links(p, data, known, skipped, issue)
        if p.startswith("docs/jobs/") and PurePosixPath(p).stem.lower() not in ("readme", "index"):
            jobs.append(p)
    if args.max_active is not None and len(jobs) > args.max_active:
        issue("review", "job-count", "docs/jobs", count=len(jobs), limit=args.max_active)
    for p in sorted(files):
        if p.startswith(("docs/.workbench/events/", ".workbench/events/")) and p.endswith(".json"):
            raw = read(p)
            if raw is None:
                issue("review", "unread-event", p)
                continue
            try:
                event = json.loads(raw)
                if not isinstance(event, dict):
                    raise ValueError()
                status = event["status"]
                evidence = event.get("evidence", [])
                if (status not in ("running", "blocked", "interrupted", "review", "verified",
                                   "completed", "doing", "done") or not isinstance(evidence, list)
                        or any(not isinstance(e, str) or not e.strip() for e in evidence)):
                    raise ValueError()
                if status in ("verified", "completed", "done") and not evidence:
                    issue("error", "missing-evidence", p)
                targets = [e[5:] for e in evidence if e.startswith("file:")]
                if "document" in event:
                    targets.append(event["document"])
                prefix = p.split(".workbench/events/")[0]
                for target in targets:
                    if not clean(target):
                        raise ValueError()
                    ref = prefix + target
                    if ref not in files or files[ref].get("size") == 0:
                        issue("review", "unresolved-event-reference", p, target=ref)
            except (TypeError, KeyError, ValueError):
                issue("error", "invalid-event", p)
        if p not in ("docs/workbench.json", "workbench.json"):
            continue
        value = read(p)
        if value is None:
            issue("review", "unread-index", p)
            continue
        try:
            index = json.loads(value)
            if not isinstance(index, dict) or index.get("schemaVersion") != 1 or not isinstance(index.get("projects"), list):
                raise ValueError()
            ids = set()
            for item in index["projects"]:
                key, dest = item["id"], item["path"]
                if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", key) or key in ids or (dest != "." and not clean(dest)):
                    raise ValueError()
                ids.add(key)
                if dest != "." and dest not in dirs:
                    issue("review" if revision else "error", "unresolved-project", p, project=key, target=dest)
        except (TypeError, KeyError, ValueError):
            issue("error", "invalid-index", p)
    plan = {r: RULES[r][0] for r in required if r not in roles}
    result = dict(project=args.title or name, revision=revision, profile=args.profile, file_count=len(files),
                  roles=roles, markdown_checked=checked, markdown_unread=unread, excluded=sorted(skipped),
                  jobs=jobs, findings=findings, proposed=plan, created=[])
    if args.apply:
        if args.mode == "audit" or root is None or args.profile == "output":
            raise ValueError("Read-only mode. Use init or adopt with a local project.")
        if args.mode == "init" and (files or any(p != ".git" for p in skipped) or dirs - {".", ".git"}):
            raise ValueError("Non-empty project. Review an adopt plan first.")
        if any(f["code"] == "multiple-entries" for f in findings):
            raise ValueError("Resolve ambiguous roles with --map before applying.")
        occupied = {p.casefold() for p in skipped}
        for role, dst in plan.items():
            if any(p.casefold() in occupied for p in [dst, *RULES[role][2]]):
                raise ValueError(f"Inspect the excluded path for {role} before creating a new guide.")
        result["created"] = create(root, result["project"], {**roles, **plan}, plan)
    return result


def create(root, title, roles, plan):
    pending = {}
    if not title.strip() or "\n" in title or "\r" in title:
        raise ValueError("Use a single-line project title.")
    for role, path in plan.items():
        dest = root / path
        for candidate in (dest, *(root / parent for parent in dest.relative_to(root).parents)):
            if candidate.is_symlink() or (candidate == dest and candidate.exists()):
                raise ValueError(f"Occupied or symlinked destination: {path}")
            if candidate != dest and candidate.exists() and not candidate.is_dir():
                raise ValueError(f"Parent is a file: {path}")
            if candidate not in (root, dest) and (candidate / ".git").exists():
                raise ValueError(f"Nested repository: {path}")
        template = (TEMPLATES / RULES[role][1]).read_text(encoding="utf-8")
        nav = "\n".join(f"- [{k}]({quote(v,safe='/.-_')})" for k,v in roles.items()
                        if k not in (role, "gitignore"))
        pending[dest] = (template.replace("{navigation}", nav).replace("{date}", date.today().isoformat())
                         .replace("{项目名}", title))
    created = []
    for dest, content in pending.items():
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("x", encoding="utf-8") as stream:
            stream.write(content)
        created.append(dest.relative_to(root).as_posix())
    return created


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("mode", choices=("audit", "init", "adopt"))
    cli.add_argument("root", type=Path, nargs="?")
    cli.add_argument("--snapshot", type=Path, help="complete JSON inventory with optional per-file text")
    cli.add_argument("--profile", choices=("light", "standard", "workspace", "output"), default="light")
    cli.add_argument("--include", choices=[x[0] for x in EXTRA], action="append", default=[])
    cli.add_argument("--map", action="append", default=[], metavar="ROLE=PATH")
    cli.add_argument("--max-active", type=int)
    cli.add_argument("--title")
    cli.add_argument("--apply", action="store_true")
    cli.add_argument("--strict", action="store_true", help="exit 1 on structural errors")
    args = cli.parse_args()
    try:
        if args.max_active is not None and args.max_active < 0:
            raise ValueError("--max-active must be nonnegative")
        result = audit(args)
    except (OSError, ValueError, TypeError) as error:
        cli.error(str(error))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if args.strict and any(f["level"] == "error" for f in result["findings"]):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
