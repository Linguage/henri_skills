"""Regression checks. Run with python3 scripts/test_docs.py."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent


class DocsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.docs = self.root / "docs"

    def call(self, *args, rc=0, script="docs.py"):
        result = subprocess.run([sys.executable, "-B", HERE / script, *args],
                                cwd=self.root, text=True, capture_output=True)
        self.assertEqual(result.returncode, rc, result.stderr + result.stdout)
        self.assertNotIn("Traceback", result.stderr)
        if script == "docs.py" and result.stdout:
            return json.loads(result.stdout)

    def bench(self, *args, rc=0):
        self.call(*args, script="workbench.py", rc=rc)

    def register(self, folder=".", rc=0):
        self.bench("init", "docs", "--title", "Notes", "--project", "notes", "Notes", folder, rc=rc)

    def event(self, state, *args, rc=0):
        self.bench("record", "docs", "--agent", "Editor", "--summary", "Review",
                   "--task", "edit", "--title", "Edit", "--project", "notes",
                   "--event-id", "revision-1", "--status", state, *args, rc=rc)

    def test_dry_run(self):
        for mode in ("audit", "init", "adopt"):
            result = self.call(mode, ".")
            self.assertEqual(set(result["proposed"]), {"readme", "agents"})
        self.call("audit", ".", "--apply", rc=2)
        self.assertFalse(list(self.root.iterdir()))

    def test_profiles(self):
        flags = ["--profile", "workspace", "--include", "validation", "--include", "theory",
                 "--include", "decisions", "--include", "gitignore"]
        plan = self.call("init", ".", *flags, "--apply")
        self.assertEqual(len(plan["created"]), 16)
        self.assertEqual(self.call("adopt", ".", *flags, "--apply")["created"], [])
        check = self.call("audit", ".", *flags, "--strict")
        self.assertFalse(check["proposed"])
        self.assertTrue(any(f["code"] == "unfinished-template" for f in check["findings"]))

    def test_output(self):
        self.assertEqual(self.call("audit", ".", "--profile", "output")["findings"], [])
        self.call("adopt", ".", "--profile", "output", "--apply", rc=2)

    def test_equivalent_paths(self):
        self.docs.mkdir()
        (self.docs / "architecture.md").write_text("Existing")
        (self.root / "Agents.md").write_text("Existing rules")
        (self.root / "My Guide.md").write_text("Commands")
        flags = ["--profile", "standard", "--map", "commands=My Guide.md"]
        self.call("init", ".", *flags, "--apply", rc=2)
        self.call("adopt", ".", *flags, "--apply")
        roles = self.call("audit", ".", *flags, "--strict")["roles"]
        self.assertEqual(roles["architecture"], "docs/architecture.md")
        self.assertEqual(roles["agents"], "Agents.md")
        self.assertIn("My%20Guide.md", (self.root / "README.md").read_text())
        self.assertFalse((self.docs / "specs/ARCHITECTURE.md").exists())
        self.assertEqual((self.root / "Agents.md").read_text(), "Existing rules")

    def test_ambiguous_roles(self):
        for path in ("README.md", "README.rst"):
            (self.root / path).write_text("Guide")
        self.call("adopt", ".", "--apply", rc=2)
        self.call("adopt", ".", "--map", "readme=README.rst", "--apply")

    def test_links(self):
        (self.root / "README.md").write_text(
            "[bad](absent.md)\n[ok](README.md#title)\n~~~\n[example](fake.md)\n~~~\n")
        result = self.call("audit", ".", "--strict", rc=1)
        self.assertEqual([f["target"] for f in result["findings"] if "target" in f], ["absent.md"])

    def test_snapshot(self):
        obj = dict(project="Sample", revision="r1", complete=True,
                   files={"README.md": {"text": "[Ref](ref.md)"}, "ref.md": {}})
        path = self.root / "tree.json"
        path.write_text(json.dumps(obj))
        self.assertEqual(self.call("audit", "--snapshot", path)["markdown_unread"], ["ref.md"])
        self.call("adopt", "--snapshot", path, "--apply", rc=2)
        obj["complete"] = False
        path.write_text(json.dumps(obj))
        self.call("audit", "--snapshot", path, rc=2)

    def test_nested_boundary(self):
        (self.docs / ".git").mkdir(parents=True)
        self.call("adopt", ".", "--profile", "standard", "--apply", rc=2)
        self.assertFalse((self.root / "AGENTS.md").exists())

    def test_symlink(self):
        (self.root / "outside").mkdir()
        self.docs.symlink_to("outside", target_is_directory=True)
        self.call("adopt", ".", "--profile", "standard", "--apply", rc=2)
        self.assertFalse(list((self.root / "outside").iterdir()))

    def test_project_registry(self):
        self.register("absent", rc=1)
        self.assertFalse(self.docs.exists())
        self.register()
        self.register()
        self.register("docs", rc=1)
        self.assertFalse(any(f["level"] == "error" for f in self.call("audit", ".", "--strict")["findings"]))

    def test_record(self):
        self.register()
        self.event("done", rc=1)
        self.event("running", "--document", "jobs/missing.md", rc=1)
        self.event("done", "--evidence-file", "missing.txt", rc=1)
        self.event("verified", "--evidence", "file:missing.txt", rc=1)
        doc = self.docs / "ARCHITECTURE.md"
        doc.write_text("")
        self.event("verified", "--evidence-file", doc.name, rc=1)
        doc.write_text("Checked")
        args = ["--document", doc.name, "--evidence-file", doc.name]
        self.event("done", *args)
        self.event("completed", *args)
        self.event("doing", rc=1)
        events = list(self.docs.glob(".workbench/events/*.json"))
        self.assertEqual(len(events), 1)
        self.assertEqual(json.loads(events[0].read_text())["status"], "completed")

    def test_persistent_mappings(self):
        (self.root / "Team Guide.md").write_text("Guide")
        config = self.root / ".doc-system-scaffold.json"
        config.write_text(json.dumps({"agents": "Team Guide.md", "readme": "Team Guide.md"}))
        plan = self.call("adopt", ".", "--apply")
        self.assertFalse(plan["created"])
        self.assertFalse(self.call("audit", ".")["findings"])
        config.write_text(json.dumps({"agents": "../elsewhere"}))
        self.call("adopt", ".", "--apply", rc=2)

    def test_legacy_history(self):
        directory = self.docs / ".workbench/events"
        directory.mkdir(parents=True)
        path = directory / "test.json"
        path.write_text(json.dumps({"status": "done", "document": "jobs/retired.md"}))
        result = self.call("audit", ".", "--strict", rc=1)
        self.assertTrue({"missing-evidence", "unresolved-event-reference"}.issubset(
            {f["code"] for f in result["findings"]}))

    def test_mapped_noncode(self):
        (self.root / "handbook.md").write_text("Editorial conventions")
        result = self.call("adopt", ".", "--map", "agents=handbook.md",
                           "--map", "readme=handbook.md", "--apply")
        self.assertFalse(result["created"])

    def test_agent_symlink_variant(self):
        (self.root / "team.md").write_text("Keep this")
        (self.root / "Agents.md").symlink_to("team.md")
        self.call("adopt", ".", "--apply", rc=2)
        self.assertFalse((self.root / "README.md").exists())

    def test_invalid_index(self):
        self.docs.mkdir()
        (self.docs / "workbench.json").write_text('{"schemaVersion":1,"projects":[null]}')
        self.call("audit", ".", "--strict", rc=1)
        self.event("running", rc=1)


if __name__ == "__main__":
    unittest.main()
