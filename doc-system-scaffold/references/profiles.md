# Profiles, planning and snapshots

Use the same profile and role mappings before and after a change. Start with the project's own vocabulary.

| Profile | Plan if missing |
| --- | --- |
| light (default) | Project entry and collaboration instructions. For a solo non-code project a single guide can cover both. |
| standard | Light plus command guide, blueprint, architecture, roadmap, active tasks, completed work, reports and chronological notes. |
| workspace | Standard plus project inventory and current status. Keep detailed tasks and acceptance records with their owners. |
| output | Read-only inventory and link review. Check provenance, regeneration and rollback from the source repository. |

The roles are `readme agents commands blueprint architecture roadmap jobs legacy reports work-notes projects status`. Use repeatable `--include validation|theory|decisions|gitignore` to enable optional roles. Existing roles are recognized even when optional. For `commands`, map a contributor guide only after checking it includes the needed instructions. Choose the project language and adapt the included Chinese templates as appropriate.

```sh
python3 "$SKILL_DIR/scripts/docs.py" audit "$ROOT" --profile standard --map commands=CONTRIBUTING.md
python3 "$SKILL_DIR/scripts/docs.py" adopt "$ROOT" --profile light --map agents=Team.md
python3 "$SKILL_DIR/scripts/docs.py" init "$ROOT" --title "Example" --profile workspace --include decisions
```

For repeated audits the project can keep a root `.doc-system-scaffold.json` with just a role-to-path map, for example `{"commands":"Operations Guide.md","architecture":"design/current.md"}`. Preserve that file during review. Create it only for an authorized change. Command-line mappings override individual keys. Entries must name existing files inside the project. For remote audits include its text when present. Review non-Markdown guides and tracker links manually.

Review `proposed` before repeating an init/adopt command with `--apply`. Missing entries refer to the pre-write state. The writer preflights paths, creates files exclusively and never rolls back by deleting files. If interrupted, rerun an audit before resuming. It does not create a Git repository, a tracker or a workbench index. Templates for new agents and README files link to the resolved role paths. Check navigation manually after alternative mappings.

Use `--max-active N` only when a project has a limit. The job file count is a review hint, not a count of all open tasks. With `--strict`, structural errors exit 1. Gaps and review items alone exit 0. Invalid arguments and input failures exit 2.

## Remote inventories

For each verified revision, collect all file paths, including non-text assets. Reject partial, truncated or mixed-revision inventories. Include selected UTF-8 Markdown, the workbench index when present, and no secrets. Store temporary snapshots outside the project. For example, from a complete listing of a tiny project:

```json
{"project":"example","revision":"v1","complete":true,"files":{"README.md":{"text":"[Guide](docs/guide.md)"},"docs/guide.md":{"text":"# Guide"},"banner.png":{"size":42}}}
```

Run `python3 "$SKILL_DIR/scripts/docs.py" audit --snapshot "$SNAPSHOT" --profile light`. Inspect any `markdown_unread` paths. Each key is a repository-relative POSIX file path. Exclude symlink contents. Metadata such as a blob hash is optional. Verify fetched text against the revision at collection time. The scanner reads no paths from a snapshot on disk.

The checker covers simple inline relative Markdown links and images. Review reference links, embedded HTML, nested parentheses, anchors, root-relative routes and external URLs separately. Local scans skip symlinks, nested repositories, common caches and dependency trees. They include untracked files and may include generated folders. Text over 1 MiB or outside UTF-8 needs separate review. Reconcile source-controlled paths separately when needed.
