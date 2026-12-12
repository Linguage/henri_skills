---
name: doc-system-scaffold
description: "审查、搭建和维护项目文档。用于目录体检、旧项目接入、多仓库管理、同步进度、任务归档及可选的 DSH 工作台登记。Use for project documentation audits, scaffolding and handoffs."
metadata:
  author: Henri
  created: "2026-04-12"
  last_updated: "2026-12-12"
  version: "2.0.0"
---

> **单一来源** · Maintain the source in `henri_skills/doc-system-scaffold`. Reconcile the private Skills entry before editing. Treat installed copies and symlinks as distribution targets.
> Version 2.0.0 · Author Henri · Created 2026-04-12 · Updated 2026-12-12

# Project documentation lifecycle

Infer the requested operation from the user's verbs. Default to a read-only audit for questions about current state, adequacy, recommendations or readiness. Use the user's language for deliverables. Use Python 3.10+ and the standard library for the bundled commands. Set `SKILL_DIR` to the directory containing this file, and `ROOT` to the chosen project directory.

## Select scope before writing

1. Inspect applicable instructions, top-level paths, manifests, existing guides, contribution rules and task tracker. Identify the actual owner of each fact. Preserve unrelated work and naming conventions. Ask only when an unresolved choice affects the requested changes.
2. Distinguish a workspace from a repository, a nested repository, an experiment, a dataset and a published artifact. Inspect each relevant root separately. For Git projects read [repository safeguards](references/repository.md). Never infer local working-tree state from remote history.
3. Choose the smallest useful profile. Use **light** for a small tool, prototype or non-code project, **standard** for an ongoing project with independent plans and tasks, **workspace** for a coordinating directory, **output** for publication-only repositories. A workspace can contain projects of different profiles. Do not copy workspace governance into every member.
4. Treat roles as responsibilities. Map equivalent documents, including a single file covering several roles, with `--map`. Recognize external issue trackers, wikis and release systems manually. Record their stable links instead of generating parallel backlogs. Treat missing roles as suggestions until checked. Add validation, decisions or theory only on evidence of need. See [paths and profiles](references/profiles.md).

## Audit

Run `python3 "$SKILL_DIR/scripts/docs.py" audit "$ROOT" --profile light` with appropriate options. Use [snapshot mode](references/profiles.md) for a complete remote path inventory. Use a bounded manual review with explicit limitations when paths or Python are unavailable. Never create scaffolding, events or markers in an audited project. Put requested reports outside the reviewed tree unless directed otherwise.

- Read the identified documents and classify each as current, historical, placeholder or unclear. Check entry points and Markdown links, duplicate or inconsistent instructions, ownership, current work, acceptance criteria and retrieval of older decisions. Review skipped paths and unexamined text before asserting absence.
- Compare at least one material claim per active component with a current independent source such as a manifest, workflow, test, configuration, dataset or implementation. Inspect consumers of existing file paths before recommending moves. Compare source and published revisions where possible. Do not execute untrusted project code.
- Distinguish a demo, an implemented feature, a recorded historical result and a result independently reproduced now. For regulated or experimental work follow [evidence guidance](references/lifecycle.md). Do not require research artifacts from unrelated projects.
- Report scope with dates/revisions, role coverage, supported findings, confidence, impact, proposed repairs and acceptance checks. Separate mechanical results from interpretation. Rank by consequence. Avoid percentage scores based on filenames. State what was changed and what remains unverified.

## Initialize or adopt

Run `docs.py init` for an empty directory or `docs.py adopt` for a populated one, with the same arguments as audit. Review the JSON plan first. Use `--apply` only for requested changes after resolving overlaps. For a subset, a nonstandard path layout, a different language or external ownership, adapt only the necessary templates manually. Keep existing content and links. Use `AGENTS.md` for new Codex projects. Check existing variants and overrides before adding instructions.

Populate drafts from observed facts in the same task. Remove irrelevant boilerplate and unresolved template tokens. Explicitly label unknowns. Preserve historical evidence. Review the diff and rerun audit, link and applicable project checks. Report creations, updates, retained alternatives and remaining decisions. No automatic Git initialization, commits or deletion.

## Sync or archive

Use these as agent workflows, not CLI subcommands. Read [lifecycle](references/lifecycle.md). For sync, compare live evidence to current statements and make focused, authorized edits at the owning source. For archive, verify completion and inbound references, preserve history, then recheck navigation. Follow local retention rules. Use [workbench](references/workbench.md) only for projects that use that integration. For an audit, never publish progress events inside the reviewed tree.
