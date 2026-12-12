# Optional DSH integration

Keep the management directory directly under the workspace root. The default is `docs/`. Use stable IDs, one per actual project, and paths relative to the management directory's **parent**. Use `.` for that parent. The directories must already exist. Do not invent paths for remote-only projects. Keep these in the human project register until mounted. Register projects only when the integration is requested or already configured.

```sh
python3 "$SKILL_DIR/scripts/workbench.py" init "$ROOT/docs" --title "Example" --project app "Application" apps/app
python3 "$SKILL_DIR/scripts/workbench.py" record "$ROOT/docs" --task check-guide --project app --title "Check guide" --agent "Editor" --status running --summary "Checking examples" --document jobs/check-guide.md
python3 "$SKILL_DIR/scripts/workbench.py" record "$ROOT/docs" --task check-guide --project app --title "Check guide" --agent "Editor" --status verified --summary "Examples ran" --evidence-file reports/check-guide.md --document jobs/check-guide.md --event-id check-guide-v1
```

Use the actual guides, evidence and task state. The examples assume these files exist. An identical registration is safe to repeat. For a changed index, reconcile existing IDs and paths before making an authorized edit. Preserve schemaVersion 1. Verify the resulting index against actual directories.

Publish relevant start, progress, blocker, review, verification, completion or interruption events in a configured workspace. Include `--next` for resumable work. Reuse the same task ID. Retry identical events with the same `--event-id`. The coordinating agent owns aggregate updates. Do not emit events during a read-only review.

- `--document` accepts an existing Markdown file relative to the management directory, including existing names such as `ARCHITECTURE.md`. For external material use a local index note. Check the host viewer before relying on custom paths.
- `--evidence-file` checks a nonempty local file under the management directory. `--evidence` accepts a factual observation such as a command and its measured outcome or a stable external reference. The reserved prefix `file:` enforces the same local file check. Evaluate the contents independently. A string or file's existence alone does not prove the claim.
- Use running, blocked, interrupted, review, verified or completed. Old inputs doing and done map to running and completed. Verification and completion require evidence. Historical JSON under `.workbench/events/` remains immutable. Never store secrets or raw private data there.
