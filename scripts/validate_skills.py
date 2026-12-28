#!/usr/bin/env python3
"""Zero-dependency validator for UAPE active agent skills & legacy playbooks.

Validates:
1. Every `.agents/skills/<name>/SKILL.md` complies with the Agent Skills spec:
   - YAML frontmatter with `name` (kebab-case, <= 64 chars, matches directory name)
   - `description` (non-empty, <= 1024 chars)
   - Total lines <= 500
2. `.agents/skills/PROVENANCE.md` exists, carries a `YYYY-MM-DD` freshness stamp,
   and lists every active skill directory under `.agents/skills/`.
3. Every relative markdown link inside `.agents/skills/**/*.md` and `skills/**/*.md`
   resolves to an existing path on disk.
4. No secret-token patterns appear in `.agents/skills/` or `skills/`.
5. Legacy `skills/*/SKILL.md` playbooks retain valid frontmatter (`name` + `description`).
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
DATE_RE = re.compile(r"\b20\d{2}-\d{2}-\d{2}\b")
MD_LINK_RE = re.compile(r"\]\((?!https?://|#|mailto:)([^)\s]+)\)")
FENCED_BLOCK_RE = re.compile(r"```.*?```", re.DOTALL)
INLINE_CODE_RE = re.compile(r"`[^`]+`")

MAX_SKILL_LINES = 500
MAX_NAME_LEN = 64
MAX_DESC_LEN = 1024

SECRET_PATTERNS = [
    ("GitHub classic token", re.compile("gh" + "p_[A-Za-z0-9]{20,}")),
    ("GitHub fine-grained token", re.compile("github_" + "pat_[A-Za-z0-9_]{20,}")),
    ("AWS access key id", re.compile("AK" + "IA[0-9A-Z]{16}")),
    ("OpenAI-style key", re.compile("sk-" + "[A-Za-z0-9]{20,}")),
    ("PEM private key header", re.compile("-----BEGIN " + r"(?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
]


def _parse_frontmatter(text: str) -> dict[str, str]:
    if not text.startswith("---\n"):
        return {}
    end = text.find("\n---\n", 4)
    if end == -1:
        return {}
    block = text[4:end]
    fields: dict[str, str] = {}
    current_key: str | None = None
    for raw_line in block.splitlines():
        if not raw_line.strip() or raw_line.lstrip().startswith("#"):
            continue
        if raw_line[0].isspace() and current_key is not None:
            if current_key == "description":
                fields[current_key] = (fields[current_key] + " " + raw_line.strip()).strip()
            continue
        if ":" not in raw_line:
            continue
        key, val = raw_line.split(":", 1)
        key = key.strip()
        val = val.strip()
        if val in (">", "|", ">-", "|-"):
            val = ""
        elif len(val) >= 2 and val[0] == val[-1] and val[0] in ('"', "'"):
            val = val[1:-1]
        fields[key] = val
        current_key = key
    return fields


def _strip_code(text: str) -> str:
    no_fences = FENCED_BLOCK_RE.sub("", text)
    return INLINE_CODE_RE.sub("", no_fences)


def validate_repo(root: Path) -> list[str]:
    errors: list[str] = []
    agents_skills = root / ".agents" / "skills"
    if not agents_skills.is_dir():
        return [f"missing active skills directory: {agents_skills}"]

    provenance_path = agents_skills / "PROVENANCE.md"
    provenance_text = ""
    if not provenance_path.is_file():
        errors.append("missing .agents/skills/PROVENANCE.md")
    else:
        provenance_text = provenance_path.read_text(encoding="utf-8")
        if not DATE_RE.search(provenance_text):
            errors.append(".agents/skills/PROVENANCE.md missing YYYY-MM-DD freshness stamp")

    skill_dirs = sorted(p for p in agents_skills.iterdir() if p.is_dir())
    if not skill_dirs:
        errors.append("no skill directories found under .agents/skills/")

    for skill_dir in skill_dirs:
        skill_md = skill_dir / "SKILL.md"
        if not skill_md.is_file():
            errors.append(f"{skill_dir.relative_to(root)}: missing SKILL.md")
            continue
        text = skill_md.read_text(encoding="utf-8")
        lines = text.splitlines()
        if len(lines) > MAX_SKILL_LINES:
            errors.append(f"{skill_md.relative_to(root)}: {len(lines)} lines exceeds {MAX_SKILL_LINES}")
        fm = _parse_frontmatter(text)
        name = fm.get("name", "")
        desc = fm.get("description", "")
        if not name or not NAME_RE.match(name) or len(name) > MAX_NAME_LEN:
            errors.append(f"{skill_md.relative_to(root)}: invalid skill name {name!r}")
        elif name != skill_dir.name:
            errors.append(f"{skill_md.relative_to(root)}: frontmatter name {name!r} != dir {skill_dir.name!r}")
        if not desc or len(desc) > MAX_DESC_LEN:
            errors.append(f"{skill_md.relative_to(root)}: invalid or missing description")
        if provenance_text and f"`{skill_dir.name}`" not in provenance_text:
            errors.append(f".agents/skills/PROVENANCE.md does not cover active skill `{skill_dir.name}`")

    legacy_skills = root / "skills"
    if legacy_skills.is_dir():
        for skill_md in sorted(legacy_skills.glob("*/SKILL.md")):
            text = skill_md.read_text(encoding="utf-8")
            if text.startswith("---\n"):
                fm = _parse_frontmatter(text)
                if not fm.get("name") or not fm.get("description"):
                    errors.append(f"{skill_md.relative_to(root)}: legacy playbook missing name/description")

    for base in (agents_skills, legacy_skills):
        if not base.is_dir():
            continue
        for md_file in sorted(base.rglob("*.md")):
            content = md_file.read_text(encoding="utf-8")
            for label, pat in SECRET_PATTERNS:
                if pat.search(content):
                    errors.append(f"{md_file.relative_to(root)}: potential {label} detected")
            for match in MD_LINK_RE.finditer(_strip_code(content)):
                rel_target = match.group(1).split("#", 1)[0]
                if not rel_target or (rel_target.startswith("<") and rel_target.endswith(">")):
                    continue
                resolved = (md_file.parent / rel_target).resolve()
                if not resolved.exists():
                    errors.append(f"{md_file.relative_to(root)}: broken relative link {rel_target!r}")

    workflows_dir = root / ".github" / "workflows"
    if workflows_dir.is_dir():
        sha40_uses_re = re.compile(r"uses:\s*([A-Za-z0-9_.-]+/[A-Za-z0-9_./-]+)@([^\s#]+)")
        pipe_shell_re = re.compile(r"\b(curl|wget)\b[^\n|]*\|\s*(sh|bash|zsh)\b", re.IGNORECASE)
        sha40_re = re.compile(r"^[0-9a-f]{40}$")
        for wf in sorted(workflows_dir.glob("*.y*ml")):
            wf_text = wf.read_text(encoding="utf-8")
            rel = wf.relative_to(root)
            if not re.search(r"^permissions:\s*$", wf_text, re.MULTILINE):
                errors.append(f"{rel}: missing top-level permissions block")
            for m in sha40_uses_re.finditer(wf_text):
                action, ref = m.group(1), m.group(2)
                if not sha40_re.match(ref):
                    errors.append(f"{rel}: action {action}@{ref} must be pinned to a 40-char commit SHA")
            if pipe_shell_re.search(wf_text):
                errors.append(f"{rel}: pipe-to-shell detected")
            in_run = False
            run_indent = 0
            for raw_line in wf_text.splitlines():
                stripped = raw_line.lstrip()
                indent = len(raw_line) - len(stripped)
                if stripped.startswith(("run:", "- run:")):
                    in_run = True
                    run_indent = indent
                    if "github.event." in stripped:
                        errors.append(f"{rel}: untrusted github.event.* interpolation in run:")
                    continue
                if in_run:
                    if stripped and indent <= run_indent and not stripped.startswith("#"):
                        in_run = False
                    elif "github.event." in stripped:
                        errors.append(f"{rel}: untrusted github.event.* interpolation in run:")

    return errors


def main() -> int:
    ap = argparse.ArgumentParser(description="Validate UAPE active skills & legacy playbooks")
    ap.add_argument("--root", default=".", help="repository root")
    args = ap.parse_args()
    errs = validate_repo(Path(args.root).resolve())
    if errs:
        for err in errs:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1
    print("validate_skills: OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
