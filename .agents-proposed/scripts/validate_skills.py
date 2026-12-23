#!/usr/bin/env python3
"""Zero-dependency high-temperature validator for Agent Skills, Agents, Workflows, Links & Governance.

Checks (all stdlib only — zero external packages required):
1. No deprecated .agents/workflows/ directory exists.
2. AGENTS.md stays within Antigravity (24,000 B hard) and recommended (<=150 lines / 8,192 B) budgets.
3. AGENTS-MICRO.md (if present) stays <=25 lines for small/free models.
4. .agents/skills/<name>/SKILL.md complies with https://agentskills.io/specification.
5. .github/agents/*.agent.md has required YAML fields, valid Copilot tool names, and <=30,000-char body.
6. .agents/agents/*.md has required YAML fields and valid Antigravity tool names (ERROR if invalid).
7. All relative markdown links across ALL *.md files resolve (fenced/inline code & <placeholders> skipped).
8. .agents/skills/PROVENANCE.md covers every skill directory and all referenced THIRD_PARTY_LICENSES/* exist.
9. .github/workflows/*.yml|yaml: SHA-pinned Actions, top-level permissions, no github.event.* in run:, no pipe-to-shell.
10. .github/ruleset-main.json required_status_checks match actual workflow job names (prevents stuck PRs!).
11. Secret-token pattern scan across text files (skips .git and THIRD_PARTY_LICENSES).
12. Freshness stamps present in PROVENANCE.md and PROVIDER-APPENDIX.md.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
MAX_SKILL_LINES = 500
MAX_NAME_LEN = 64
MAX_DESC_LEN = 1024
MAX_COPILOT_PROMPT_CHARS = 30_000
MAX_AGENTS_MD_BYTES = 24_000
RECOMMENDED_AGENTS_MD_BYTES = 8_192
MAX_MICRO_LINES = 25

SHA40_RE = re.compile(r"^[0-9a-f]{40}$")
DATE_RE = re.compile(r"\b20\d{2}-\d{2}-\d{2}\b")
MD_LINK_RE = re.compile(r"\]\((?!https?://|#|mailto:)([^)]+)\)")
PIPE_SHELL_RE = re.compile(r"\b(curl|wget)\b[^\n|]*\|\s*(sh|bash|zsh)\b", re.IGNORECASE)

# Assemble secret-like patterns dynamically so this file never triggers its own scanner.
SECRET_PATTERNS = [
    ("GitHub classic token", re.compile("gh" + "p_[A-Za-z0-9]{20,}")),
    ("GitHub fine-grained token", re.compile("github_" + "pat_[A-Za-z0-9_]{20,}")),
    ("AWS access key id", re.compile("AK" + "IA[0-9A-Z]{16}")),
    ("OpenAI-style key", re.compile("sk-" + "[A-Za-z0-9]{20,}")),
    ("PEM private key header", re.compile("-----BEGIN " + r"(?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
]

# Verified against https://antigravity.google/docs/subagents/ (2026-12-21)
VALID_AGY_TOOLS = {
    "read_file",
    "edit_file",
    "write_file",
    "run_command",
    "send_message",
    "search_files",
    "list_dir",
    "view_file",
    "replace_file_content",
    "google_search",
}

# Verified against https://docs.github.com/en/copilot/reference/custom-agents-configuration (2026-12-21)
VALID_COPILOT_TOOLS = {"execute", "read", "edit", "search", "agent", "web", "todo"}

SKIP_WALK_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__", ".pytest_cache"}

READ_ONLY_ROLES: frozenset[str] = frozenset({"stack-skeptic", "security-license-auditor", "reviewer"})
NO_EXEC_ROLES: frozenset[str] = frozenset(
    {"coordinator", "product-domain-framer", "principal-architect", "contract-data-engineer"}
)
MUTATING_TOOLS: frozenset[str] = frozenset({"edit", "edit_file", "write_file", "replace_file_content"})
EXEC_TOOLS: frozenset[str] = frozenset({"execute", "run_command"})

VENDOR_NEUTRAL_RE: re.Pattern[str] = re.compile(
    r"\b("
    r"claude|codex|smolswarm|arena\.ai|arena ai|z\.ai|ollama|llama\.cpp|"
    r"vllm|sglang|chatgpt|gemini|copilot|antigravity|openai|anthropic"
    r")\b",
    re.IGNORECASE,
)


def parse_inline_tool_list(val: str, key: str = "tools") -> list[str]:
    """Parse a YAML inline list like '[\"read\", \"edit\"]' (allowing trailing '# comment')."""
    stripped = val.strip()
    in_quote: str | None = None
    for idx, ch in enumerate(stripped):
        if ch in ('"', "'"):
            in_quote = None if in_quote == ch else (ch if in_quote is None else in_quote)
        elif ch == "#" and in_quote is None:
            stripped = stripped[:idx].rstrip()
            break
    if not (stripped.startswith("[") and stripped.endswith("]")):
        raise ValueError(f"{key} must be a YAML inline list (got {val!r})")
    inner = stripped[1:-1].strip()
    if not inner:
        return []
    return [item.strip().strip('"').strip("'") for item in inner.split(",") if item.strip()]


def strip_yaml_frontmatter(text: str) -> str:
    """Strip leading YAML frontmatter fence ('---\\n...\\n---\\n') when present."""
    if not text.startswith("---\n"):
        return text
    end = text.find("\n---\n", 4)
    if end == -1:
        return text
    return text[end + 5 :]


def check_role_permissions(role_name: str, tools: list[str], path_label: str) -> list[str]:
    """Enforce least-privilege tool isolation for read-only and no-exec roles."""
    errs: list[str] = []
    if role_name in READ_ONLY_ROLES:
        bad = sorted(t for t in tools if t in MUTATING_TOOLS)
        if bad:
            errs.append(f"{path_label}: read-only role '{role_name}' must not declare mutating tool(s) {bad}")
    if role_name in NO_EXEC_ROLES:
        bad = sorted(t for t in tools if t in EXEC_TOOLS)
        if bad:
            errs.append(f"{path_label}: governance/design role '{role_name}' must not declare execution tool(s) {bad}")
    return errs


def iter_vendor_neutral_targets(root: Path) -> list[tuple[Path, bool]]:
    """Return (path, is_markdown) pairs for core methodology files requiring vendor neutrality."""
    targets: list[tuple[Path, bool]] = []
    for rel in ("AGENTS.md", "AGENTS-MICRO.md", "GOVERNANCE.md", "SANDBOX-PLAYBOOK.md", "docs/pre-code-gate-template.md"):
        p = root / rel
        if p.is_file():
            targets.append((p, True))
    roles_dir = root / ".agents" / "roles"
    if roles_dir.is_dir():
        for p in sorted(roles_dir.glob("*.md")):
            targets.append((p, True))
    skills_dir = root / ".agents" / "skills"
    if skills_dir.is_dir():
        for p in sorted(skills_dir.glob("*/SKILL.md")):
            targets.append((p, True))
        for p in sorted(skills_dir.glob("*/references/*.md")):
            targets.append((p, True))
    templates_dir = root / "docs" / "templates"
    if templates_dir.is_dir():
        for p in sorted(templates_dir.glob("*.md")):
            targets.append((p, True))
        for p in sorted(templates_dir.glob("*.yaml")):
            targets.append((p, False))
    return targets



def parse_frontmatter(text: str) -> tuple[dict[str, str], list[str], str]:
    """Minimal stdlib YAML frontmatter parser returning (scalars, tools_list, body)."""
    if not text.startswith("---\n"):
        raise ValueError("Missing opening YAML frontmatter marker '---'")
    end = text.find("\n---\n", 4)
    if end == -1:
        raise ValueError("Missing closing YAML frontmatter marker '---'")
    header = text[4:end].splitlines()
    body = text[end + 5 :]
    scalars: dict[str, str] = {}
    tools_list: list[str] = []
    in_tools_block = False
    for raw in header:
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        if in_tools_block:
            if raw.lstrip().startswith("- "):
                tools_list.append(raw.lstrip()[2:].strip().strip('"').strip("'"))
                continue
            in_tools_block = False
        if raw.startswith((" ", "\t")):
            continue
        if ":" not in raw:
            continue
        k, v = raw.split(":", 1)
        key = k.strip()
        val = v.strip()
        if key == "tools":
            if val == "":
                in_tools_block = True
            elif val.startswith("[") and val.endswith("]"):
                inner = val[1:-1].strip()
                if inner:
                    tools_list = [x.strip().strip('"').strip("'") for x in inner.split(",")]
            scalars[key] = val
        else:
            scalars[key] = val.strip('"').strip("'")
    return scalars, tools_list, body


def strip_code_from_markdown(text: str) -> str:
    """Strip fenced code blocks and inline code spans before scanning links."""
    out_lines: list[str] = []
    in_fence = False
    fence_char = ""
    for line in text.splitlines():
        stripped = line.lstrip()
        if not in_fence and (stripped.startswith("```") or stripped.startswith("~~~")):
            in_fence = True
            fence_char = stripped[:3]
            continue
        if in_fence:
            if stripped.startswith(fence_char):
                in_fence = False
            continue
        # Remove inline backtick spans so example paths aren't misread as links
        cleaned = re.sub(r"`[^`]*`", "", line)
        out_lines.append(cleaned)
    return "\n".join(out_lines)


def parse_workflow_jobs_and_runs(text: str) -> tuple[set[str], list[tuple[int, str]], list[tuple[int, str]], bool]:
    """Extract job names/ids, uses: refs, run: lines, and top-level permissions presence."""
    job_contexts: set[str] = set()
    uses_refs: list[tuple[int, str]] = []
    run_lines: list[tuple[int, str]] = []
    has_permissions = False

    in_jobs = False
    current_job_indent: int | None = None
    in_run_block = False
    run_indent = 0

    for lineno, raw in enumerate(text.splitlines(), start=1):
        if raw.startswith("permissions:"):
            has_permissions = True
        if raw.startswith("jobs:"):
            in_jobs = True
            continue
        if in_jobs and raw and not raw[0].isspace() and not raw.startswith("#"):
            in_jobs = False
            current_job_indent = None

        indent = len(raw) - len(raw.lstrip(" "))
        stripped = raw.strip()

        if in_run_block:
            if not stripped:
                continue
            if indent > run_indent:
                run_lines.append((lineno, stripped))
                continue
            in_run_block = False

        if not stripped or stripped.startswith("#"):
            continue

        if in_jobs:
            m_job = re.match(r"^([A-Za-z0-9_-]+):\s*$", stripped)
            if m_job and (indent == 2):
                current_job_indent = indent
                job_contexts.add(m_job.group(1))
            elif current_job_indent == 2 and indent == 4 and stripped.startswith("name:"):
                jname = stripped.split(":", 1)[1].strip().strip('"').strip("'")
                if jname:
                    job_contexts.add(jname)

        m_uses = re.match(r"^(?:-\s+)?uses:\s*([^\s#]+)", stripped)
        if m_uses:
            uses_refs.append((lineno, m_uses.group(1).strip('"').strip("'")))

        m_run = re.match(r"^(?:-\s+)?run:\s*(.*)$", stripped)
        if m_run:
            rest = m_run.group(1).strip()
            if rest in ("|", "|-", "|+", ">", ">-", ">+"):
                in_run_block = True
                run_indent = indent
            elif rest:
                run_lines.append((lineno, rest))

    return job_contexts, uses_refs, run_lines, has_permissions


def validate_root(root: Path) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []

    # 1. Check deprecated .agents/workflows/
    workflows_dir = root / ".agents" / "workflows"
    if workflows_dir.exists():
        errors.append(f"{workflows_dir}: deprecated in Antigravity; migrate to .agents/skills/<name>/SKILL.md")

    # 2. Check AGENTS.md budget
    agents_md = root / "AGENTS.md"
    if agents_md.is_file():
        data = agents_md.read_bytes()
        lines = data.decode("utf-8").count("\n") + 1
        if len(data) > MAX_AGENTS_MD_BYTES:
            errors.append(f"{agents_md}: {len(data)} bytes exceeds Antigravity 24,000-byte per-file cap")
        elif len(data) > RECOMMENDED_AGENTS_MD_BYTES or lines > 150:
            warnings.append(f"{agents_md}: {lines} lines / {len(data)} bytes (target <=150 lines / <=8,192 bytes)")
    else:
        errors.append(f"{agents_md}: missing root AGENTS.md")

    # 3. Check AGENTS-MICRO.md budget (when present)
    micro_md = root / "AGENTS-MICRO.md"
    if micro_md.is_file():
        micro_lines = micro_md.read_text(encoding="utf-8").rstrip("\n").splitlines()
        if len(micro_lines) > MAX_MICRO_LINES:
            errors.append(f"{micro_md}: {len(micro_lines)} lines exceeds {MAX_MICRO_LINES}-line micro kernel cap")

    # 4. Validate .agents/skills/*/SKILL.md
    skills_dir = root / ".agents" / "skills"
    skill_dirs: list[Path] = []
    skill_count = 0
    if not skills_dir.is_dir():
        errors.append(f"{skills_dir}: directory missing")
    else:
        skill_dirs = sorted(p for p in skills_dir.iterdir() if p.is_dir() and p.name != "THIRD_PARTY_LICENSES")
        for d in skill_dirs:
            skill_md = d / "SKILL.md"
            if not skill_md.is_file():
                errors.append(f"{d}: missing SKILL.md")
                continue
            skill_count += 1
            text = skill_md.read_text(encoding="utf-8")
            line_count = text.count("\n") + 1
            if line_count > MAX_SKILL_LINES:
                errors.append(f"{skill_md}: {line_count} lines exceeds {MAX_SKILL_LINES}-line Agent Skills guideline")
            try:
                fm, _, _ = parse_frontmatter(text)
            except ValueError as exc:
                errors.append(f"{skill_md}: {exc}")
                continue
            name = fm.get("name", "")
            desc = fm.get("description", "")
            if not name or len(name) > MAX_NAME_LEN or not NAME_RE.match(name):
                errors.append(f"{skill_md}: invalid name '{name}'")
            elif name != d.name:
                errors.append(f"{skill_md}: name '{name}' does not match directory '{d.name}'")
            if not desc or len(desc) > MAX_DESC_LEN:
                errors.append(f"{skill_md}: description missing or > {MAX_DESC_LEN} chars")

    # 5. Validate PROVENANCE.md coverage & THIRD_PARTY_LICENSES existence & freshness stamps
    prov_md = skills_dir / "PROVENANCE.md"
    if prov_md.is_file():
        prov_text = prov_md.read_text(encoding="utf-8")
        if not DATE_RE.search(prov_text) or "Verified" not in prov_text:
            errors.append(f"{prov_md}: missing 'Verified' date stamp (YYYY-MM-DD)")
        for d in skill_dirs:
            if d.name not in prov_text:
                errors.append(f"{prov_md}: missing provenance entry for skill '{d.name}'")
        for m in re.finditer(r"THIRD_PARTY_LICENSES/[A-Za-z0-9._-]+", prov_text):
            lic_path = skills_dir / m.group(0)
            if not lic_path.is_file():
                errors.append(f"{prov_md}: referenced license file missing: {m.group(0)}")
    else:
        errors.append(f"{prov_md}: missing PROVENANCE.md")

    provider_md = root / "PROVIDER-APPENDIX.md"
    if provider_md.is_file():
        pt = provider_md.read_text(encoding="utf-8")
        if "Verified:" not in pt or not DATE_RE.search(pt) or "Re-verify:" not in pt:
            errors.append(f"{provider_md}: must include 'Verified: YYYY-MM-DD' and 'Re-verify: YYYY-MM-DD' stamps")

    # 6. Validate .github/agents/*.agent.md (GitHub Copilot schema)
    copilot_dir = root / ".github" / "agents"
    copilot_count = 0
    if copilot_dir.is_dir():
        for f in sorted(copilot_dir.glob("*.agent.md")):
            copilot_count += 1
            text = f.read_text(encoding="utf-8")
            try:
                fm, tools, body = parse_frontmatter(text)
            except ValueError as exc:
                errors.append(f"{f}: {exc}")
                continue
            if not fm.get("name"):
                errors.append(f"{f}: missing name")
            if not fm.get("description"):
                errors.append(f"{f}: missing description")
            if len(body) > MAX_COPILOT_PROMPT_CHARS:
                errors.append(f"{f}: body {len(body)} chars exceeds Copilot 30,000-char limit")
            bad_tools = [t for t in tools if t not in VALID_COPILOT_TOOLS]
            if bad_tools:
                errors.append(f"{f}: unknown Copilot tool(s) {bad_tools}")
            stem_name = f.stem.removesuffix(".agent")
            for candidate_name in dict.fromkeys(n for n in (fm.get("name", ""), stem_name) if n):
                errors.extend(check_role_permissions(candidate_name, tools, str(f.relative_to(root))))

    # 7. Validate .agents/agents/*.md (Google Antigravity schema)
    agy_dir = root / ".agents" / "agents"
    agy_count = 0
    if agy_dir.is_dir():
        for f in sorted(agy_dir.glob("*.md")):
            agy_count += 1
            text = f.read_text(encoding="utf-8")
            try:
                fm, tools, _ = parse_frontmatter(text)
            except ValueError as exc:
                errors.append(f"{f}: {exc}")
                continue
            if not fm.get("name"):
                errors.append(f"{f}: missing name")
            if not fm.get("description"):
                errors.append(f"{f}: missing description")
            unknown = [t for t in tools if t not in VALID_AGY_TOOLS]
            if unknown:
                errors.append(
                    f"{f}: invalid Antigravity tool name(s) {unknown} "
                    "(invalid tool names can hang subagents per antigravity.google/docs/subagents/)"
                )
            for candidate_name in dict.fromkeys(n for n in (fm.get("name", ""), f.stem) if n):
                errors.extend(check_role_permissions(candidate_name, tools, str(f.relative_to(root))))

    # 7b. Validate canonical .agents/roles/*.md tool-permission isolation
    roles_dir = root / ".agents" / "roles"
    if roles_dir.is_dir():
        for f in sorted(roles_dir.glob("*.md")):
            text = f.read_text(encoding="utf-8")
            try:
                fm, _, _ = parse_frontmatter(text)
            except ValueError as exc:
                errors.append(f"{f}: {exc}")
                continue
            combined_tools: list[str] = []
            parse_failed = False
            for key in ("copilot_tools", "agy_tools"):
                try:
                    combined_tools.extend(parse_inline_tool_list(fm.get(key, ""), key=key))
                except ValueError as exc:
                    errors.append(f"{f.relative_to(root)}: {exc}")
                    parse_failed = True
            if parse_failed:
                continue
            for candidate_name in dict.fromkeys(n for n in (fm.get("name", ""), f.stem) if n):
                errors.extend(check_role_permissions(candidate_name, combined_tools, str(f.relative_to(root))))

    # 7c. Vendor-neutrality lint across core methodology files only
    for target_path, is_md in iter_vendor_neutral_targets(root):
        raw_text = target_path.read_text(encoding="utf-8")
        scan_text = strip_yaml_frontmatter(raw_text) if is_md else raw_text
        match = VENDOR_NEUTRAL_RE.search(scan_text)
        if match:
            errors.append(
                f"{target_path.relative_to(root)}: forbidden vendor/model reference '{match.group(0)}' "
                "(keep vendor specifics in PROVIDER-APPENDIX.md only)"
            )

    # 8. Relative markdown link check across ALL *.md files
    md_files = sorted(
        p for p in root.rglob("*.md") if not any(part in SKIP_WALK_DIRS for part in p.relative_to(root).parts)
    )
    for md in md_files:
        cleaned = strip_code_from_markdown(md.read_text(encoding="utf-8"))
        for match in MD_LINK_RE.finditer(cleaned):
            raw_target = match.group(1).strip()
            if not raw_target or "<" in raw_target or ">" in raw_target or "*" in raw_target:
                continue
            rel_path = raw_target.split("#", 1)[0].split(" ", 1)[0]
            if not rel_path:
                continue
            target = (md.parent / rel_path).resolve()
            if not target.exists():
                errors.append(f"{md.relative_to(root)}: broken relative link '{raw_target}'")

    # 9. GitHub Actions workflow security & job-name collection
    all_job_contexts: set[str] = set()
    wf_dir = root / ".github" / "workflows"
    wf_files: list[Path] = []
    if wf_dir.is_dir():
        wf_files = sorted(list(wf_dir.glob("*.yml")) + list(wf_dir.glob("*.yaml")))
        for wf in wf_files:
            wf_text = wf.read_text(encoding="utf-8")
            jctx, uses_refs, run_lines, has_perms = parse_workflow_jobs_and_runs(wf_text)
            all_job_contexts |= jctx
            if not has_perms:
                errors.append(f"{wf.relative_to(root)}: missing top-level 'permissions:' block (use contents: read)")
            for lineno, ref in uses_refs:
                if ref.startswith("./"):
                    continue
                if "@" not in ref:
                    errors.append(f"{wf.relative_to(root)}:{lineno}: Action '{ref}' must be pinned to a 40-char SHA")
                    continue
                _, version = ref.rsplit("@", 1)
                if not SHA40_RE.match(version):
                    errors.append(
                        f"{wf.relative_to(root)}:{lineno}: Action '{ref}' uses non-SHA pin '{version}' "
                        "(pin full 40-char lowercase commit SHA)"
                    )
            for lineno, line in run_lines:
                if "${{ github.event." in line:
                    errors.append(
                        f"{wf.relative_to(root)}:{lineno}: unsafe direct interpolation of github.event.* inside run: "
                        "(pass via env: to prevent shell injection)"
                    )
                if PIPE_SHELL_RE.search(line):
                    errors.append(f"{wf.relative_to(root)}:{lineno}: pipe-to-shell pattern forbidden inside run:")

    # 10. Ruleset required_status_checks <-> workflow job-name parity
    ruleset_path = root / ".github" / "ruleset-main.json"
    if ruleset_path.is_file() and wf_files:
        try:
            ruleset = json.loads(ruleset_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"{ruleset_path.relative_to(root)}: invalid JSON ({exc})")
        else:
            for rule in ruleset.get("rules", []):
                if rule.get("type") == "required_status_checks":
                    for check in rule.get("parameters", {}).get("required_status_checks", []):
                        ctx = check.get("context", "")
                        if ctx and ctx not in all_job_contexts:
                            errors.append(
                                f"{ruleset_path.relative_to(root)}: required status check '{ctx}' does not match "
                                f"any workflow job name/id ({sorted(all_job_contexts)}) — PRs would hang forever!"
                            )

    # 11. Secret-token pattern scan across text files
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        rel_parts = p.relative_to(root).parts
        if any(part in SKIP_WALK_DIRS for part in rel_parts) or "THIRD_PARTY_LICENSES" in rel_parts:
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for label, pat in SECRET_PATTERNS:
            if pat.search(text):
                errors.append(f"{p.relative_to(root)}: potential secret detected ({label})")

    if not errors:
        print(
            f"OK: validated {skill_count} skills, {copilot_count} Copilot agents, {agy_count} Antigravity agents, "
            f"{len(md_files)} markdown file(s), {len(wf_files)} workflow(s) under {root}"
        )
    return errors, warnings


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate Agent Skills, Agents, Workflows, Links & Governance.")
    parser.add_argument("--root", type=Path, default=Path("."), help="Repository or scaffold root")
    args = parser.parse_args()
    errors, warnings = validate_root(args.root.resolve())
    for w in warnings:
        print(f"WARN: {w}", file=sys.stderr)
    if errors:
        for e in errors:
            print(f"ERROR: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
