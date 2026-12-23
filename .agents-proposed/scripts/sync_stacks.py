#!/usr/bin/env python3
"""Zero-dependency stack-drift detector and Dependabot generator.

Design rule (security):
  DETECT -> FAIL CLOSED -> PROPOSE DIFF -> HUMAN-APPROVED PR.
  This script NEVER commits, pushes, or silently edits ci.yml on main.

Modes:
  --check       (default) Exit 1 if stack-manifest.json or .github/dependabot.yml
                is missing/stale for any detected stack.
  --write       Regenerate stack-manifest.json and .github/dependabot.yml from detected
                manifests and print proposed CI snippets for human review in a PR.
  --print-ci    Print ready-to-paste GitHub Actions snippets for detected stacks.
  --max-depth N Maximum directory depth to scan (default: 4).

Dependabot YAML values verified against:
  https://docs.github.com/en/code-security/reference/supply-chain-security/supported-ecosystems-and-repositories
  and SchemaStore dependabot-2.0.json (checked 2026-12-21).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

SKIP_DIRS = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "target",
    "dist",
    "build",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".agents-proposed",
}

DEFAULT_MAX_SCAN_DEPTH = 4
DOCKERFILE_RE = re.compile(r"^Dockerfile(\.[A-Za-z0-9_-]+)?$")
COMPOSE_FILES = ("docker-compose.yml", "docker-compose.yaml", "compose.yml", "compose.yaml")
REQUIREMENTS_RE = re.compile(r"^requirements.*\.txt$")


@dataclass(frozen=True)
class StackFinding:
    stack: str
    directory: str  # posix relative path, "/" for repo root
    marker: str
    dependabot_ecosystem: str | None
    ci_hint: str
    license_tool: str


CI_SNIPPETS: dict[str, str] = {
    "python-pip": "ruff check . && pytest -q && pip-licenses --format=markdown",
    "python-uv": "uv run ruff check . && uv run pytest -q && uv run pip-licenses --format=markdown",
    "node": "npm ci && npm run lint && npm test && npx license-checker --summary",
    "bun": "bun install --frozen-lockfile && bun test",
    "deno": "deno lint && deno check . && deno test",
    "go": "go vet ./... && go test ./... && go-licenses check ./...",
    "rust": "cargo clippy -- -D warnings && cargo test && cargo deny check licenses",
    "java-maven": "mvn -B verify",
    "java-gradle": "./gradlew check",
    "ruby": "bundle exec rspec",
    "php": "composer validate && composer test",
    "dotnet": "dotnet test",
    "docker": "docker build --check .  # or hadolint Dockerfile",
    "docker-compose": "docker compose config --quiet",
    "github-actions": "python3 scripts/validate_skills.py && python3 scripts/sync_agents.py --check  # + gitleaks git + osv-scanner",
    "pre-commit": "pre-commit validate-config",
    "devcontainers": "json-check .devcontainer/devcontainer.json",
    "terraform": "terraform fmt -check && terraform validate",
    "static-web": "python3 scripts/validate_skills.py  # + html/link check",
}

LICENSE_TOOLS: dict[str, str] = {
    "python-pip": "pip-licenses",
    "python-uv": "pip-licenses (via uv)",
    "node": "license-checker",
    "bun": "license-checker (via bunx)",
    "deno": "deno info / manual SPDX check",
    "go": "go-licenses",
    "rust": "cargo-deny",
    "java-maven": "license-maven-plugin",
    "java-gradle": "gradle-license-report",
    "ruby": "license_finder",
    "php": "composer licenses",
    "dotnet": "dotnet-project-licenses",
    "docker": "trivy fs/image",
    "docker-compose": "review pinned image digests & licenses",
    "github-actions": "PROVENANCE.md + SHA pin",
    "pre-commit": "manual SPDX check",
    "devcontainers": "manual SPDX check",
    "terraform": "manual provider license check",
    "static-web": "manual asset/font LICENSE check",
}


def rel_dir(root: Path, directory: Path) -> str:
    rel = directory.relative_to(root).as_posix()
    return "/" if rel in ("", ".") else f"/{rel}"


def should_skip(rel_parts: tuple[str, ...], root_is_proposed: bool) -> bool:
    for part in rel_parts:
        if part == ".agents-proposed" and root_is_proposed:
            continue
        if part in SKIP_DIRS:
            return True
    return False


def detect_stacks(root: Path, max_depth: int = DEFAULT_MAX_SCAN_DEPTH) -> tuple[list[StackFinding], list[str]]:
    findings: list[StackFinding] = []
    warnings: list[str] = []
    seen_keys: set[tuple[str, str]] = set()
    root_is_proposed = root.name == ".agents-proposed"

    def add(stack: str, d: Path, marker: str, eco: str | None) -> None:
        rdir = rel_dir(root, d)
        key = (stack, rdir)
        if key in seen_keys:
            return
        seen_keys.add(key)
        findings.append(
            StackFinding(
                stack=stack,
                directory=rdir,
                marker=marker,
                dependabot_ecosystem=eco,
                ci_hint=CI_SNIPPETS[stack],
                license_tool=LICENSE_TOOLS[stack],
            )
        )

    for dirpath, dirnames, filenames in os.walk(root):
        d = Path(dirpath)
        rel_parts = d.relative_to(root).parts
        if should_skip(rel_parts, root_is_proposed):
            dirnames[:] = []
            continue

        filtered_dirs = sorted(
            n for n in dirnames if not (n in SKIP_DIRS and not (n == ".agents-proposed" and root_is_proposed))
        )
        if len(rel_parts) >= max_depth:
            if filtered_dirs:
                warnings.append(
                    f"{rel_dir(root, d)}: skipped {len(filtered_dirs)} subdirectory(ies) deeper than --max-depth={max_depth}"
                )
            dirnames[:] = []
        else:
            dirnames[:] = filtered_dirs

        fset = set(filenames)
        # Check GitHub Actions workflows
        if rel_parts == (".github", "workflows") and any(f.endswith((".yml", ".yaml")) for f in fset):
            add("github-actions", root, ".github/workflows/*.yml", "github-actions")
            continue

        # Check Devcontainers
        if rel_parts == (".devcontainer",) and "devcontainer.json" in fset:
            add("devcontainers", d, "devcontainer.json", "devcontainers")

        # Python (uv vs pip — note: Dependabot supports both 'uv' and 'pip';
        # requirements*.txt alongside pyproject.toml shares the same 'pip' ecosystem)
        if "uv.lock" in fset:
            add("python-uv", d, "uv.lock", "uv")
        elif "pyproject.toml" in fset or "Pipfile" in fset or any(REQUIREMENTS_RE.match(f) for f in fset):
            marker = (
                "pyproject.toml"
                if "pyproject.toml" in fset
                else ("Pipfile" if "Pipfile" in fset else sorted(f for f in fset if REQUIREMENTS_RE.match(f))[0])
            )
            add("python-pip", d, marker, "pip")

        # JS/TS
        if "bun.lock" in fset:
            add("bun", d, "bun.lock", "bun")
        elif "bun.lockb" in fset:
            warnings.append(
                f"{rel_dir(root, d)}/bun.lockb: binary bun.lockb is NOT supported by Dependabot; "
                "migrate to text bun.lock (Bun >=1.1.39)."
            )
        if "deno.json" in fset or "deno.jsonc" in fset:
            marker = "deno.json" if "deno.json" in fset else "deno.jsonc"
            add("deno", d, marker, "deno")
        if "package.json" in fset and "deno.json" not in fset and "deno.jsonc" not in fset:
            add("node", d, "package.json", "npm")

        # Other languages
        if "go.mod" in fset:
            add("go", d, "go.mod", "gomod")
        if "Cargo.toml" in fset:
            add("rust", d, "Cargo.toml", "cargo")
        if "pom.xml" in fset:
            add("java-maven", d, "pom.xml", "maven")
        if "build.gradle" in fset or "build.gradle.kts" in fset:
            add("java-gradle", d, "build.gradle" if "build.gradle" in fset else "build.gradle.kts", "gradle")
        if "Gemfile" in fset:
            add("ruby", d, "Gemfile", "bundler")
        if "composer.json" in fset:
            add("php", d, "composer.json", "composer")
        csproj = sorted(f for f in fset if f.endswith((".csproj", ".fsproj", ".vbproj")))
        if csproj:
            add("dotnet", d, csproj[0], "nuget")

        # Containers / Tooling / Infra
        dockerfiles = sorted(f for f in fset if DOCKERFILE_RE.match(f))
        if dockerfiles:
            add("docker", d, dockerfiles[0], "docker")
        compose_hits = [f for f in COMPOSE_FILES if f in fset]
        if compose_hits:
            add("docker-compose", d, compose_hits[0], "docker-compose")
        if ".pre-commit-config.yaml" in fset and d == root:
            add("pre-commit", d, ".pre-commit-config.yaml", "pre-commit")
        if any(f.endswith(".tf") for f in fset):
            add("terraform", d, "*.tf", "terraform")

        # Static web fallback (only when no JS/Python/Go/Rust/Java manifest in same dir)
        app_markers = {
            "package.json",
            "pyproject.toml",
            "go.mod",
            "Cargo.toml",
            "pom.xml",
            "build.gradle",
            "build.gradle.kts",
        }
        if "index.html" in fset and not (fset & app_markers):
            add("static-web", d, "index.html", None)

    findings.sort(key=lambda x: (x.dependabot_ecosystem or "zzz", x.directory, x.stack))
    return findings, warnings


def render_dependabot(findings: list[StackFinding]) -> str:
    lines = [
        "# GENERATED BY scripts/sync_stacks.py --write (review diffs in a PR; do not edit blindly).",
        "# Ecosystem values verified against GitHub Docs & SchemaStore dependabot-2.0.json (2026-12-21).",
        "version: 2",
        "updates:",
    ]
    seen: set[tuple[str, str]] = set()
    entries: list[tuple[str, str]] = []
    for f in findings:
        if not f.dependabot_ecosystem:
            continue
        key = (f.dependabot_ecosystem, f.directory)
        if key not in seen:
            seen.add(key)
            entries.append(key)

    if not entries:
        lines.append('  - package-ecosystem: "github-actions"')
        lines.append('    directory: "/"')
        lines.append("    schedule:")
        lines.append('      interval: "weekly"')
        return "\n".join(lines) + "\n"

    for eco, directory in entries:
        safe_group = re.sub(r"[^a-z0-9]+", "-", f"{eco}-{directory.strip('/') or 'root'}".lower()).strip("-")
        lines.extend(
            [
                f'  - package-ecosystem: "{eco}"',
                f'    directory: "{directory}"',
                "    schedule:",
                '      interval: "weekly"',
                "    open-pull-requests-limit: 5",
                "    groups:",
                f"      {safe_group}:",
                '        patterns: ["*"]',
            ]
        )
    return "\n".join(lines) + "\n"


def render_manifest(findings: list[StackFinding]) -> str:
    payload = {
        "schema_version": 1,
        "generated_by": "scripts/sync_stacks.py",
        "policy": "detect-fail-closed-propose-pr",
        "stacks": [asdict(f) for f in findings],
    }
    return json.dumps(payload, indent=2) + "\n"


def parse_dependabot_pairs(text: str) -> set[tuple[str, str]]:
    """Minimal stdlib parser extracting (package-ecosystem, directory) pairs."""
    pairs: set[tuple[str, str]] = set()
    eco: str | None = None
    directory: str | None = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        m_eco = re.match(r'^-?\s*package-ecosystem:\s*["\']?([^"\'\s#]+)["\']?', line)
        if m_eco:
            if eco is not None:
                pairs.add((eco, directory or "/"))
            eco = m_eco.group(1)
            directory = None
            continue
        m_dir = re.match(r'^directory:\s*["\']?([^"\'\s#]+)["\']?', line)
        if m_dir and eco is not None:
            directory = m_dir.group(1)
    if eco is not None:
        pairs.add((eco, directory or "/"))
    return pairs


def print_ci_snippets(findings: list[StackFinding]) -> None:
    print("# Proposed CI checks per detected stack (review and merge via PR):")
    for f in findings:
        print(f"- {f.stack} ({f.directory}, marker: {f.marker})")
        print(f"    test/lint: {f.ci_hint}")
        print(f"    licenses:  {f.license_tool}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Detect stack drift and sync Dependabot + stack-manifest.json.")
    parser.add_argument("--root", type=Path, default=Path("."), help="Repository root")
    parser.add_argument(
        "--max-depth",
        type=int,
        default=DEFAULT_MAX_SCAN_DEPTH,
        help=f"Maximum directory scan depth (default: {DEFAULT_MAX_SCAN_DEPTH})",
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--check", action="store_true", help="Fail closed if manifest or dependabot.yml drifted (default)")
    group.add_argument("--write", action="store_true", help="Write stack-manifest.json and .github/dependabot.yml")
    group.add_argument("--print-ci", action="store_true", help="Print proposed CI commands for detected stacks")
    args = parser.parse_args()

    if args.max_depth < 1:
        print("ERROR: --max-depth must be >= 1", file=sys.stderr)
        return 2

    root = args.root.resolve()
    findings, warnings = detect_stacks(root, max_depth=args.max_depth)
    for w in warnings:
        print(f"WARN: {w}", file=sys.stderr)

    if args.print_ci:
        print_ci_snippets(findings)
        return 0

    manifest_path = root / "stack-manifest.json"
    dependabot_path = root / ".github" / "dependabot.yml"

    if args.write:
        manifest_path.write_text(render_manifest(findings), encoding="utf-8")
        dependabot_path.parent.mkdir(parents=True, exist_ok=True)
        dependabot_path.write_text(render_dependabot(findings), encoding="utf-8")
        print(f"UPDATED: {manifest_path} and {dependabot_path} ({len(findings)} stack finding(s)).")
        print("NOTE: ci.yml was NOT modified automatically (security rule). Proposed CI checks:")
        print_ci_snippets(findings)
        return 0

    # --check mode (default, fail-closed!)
    errors: list[str] = []
    expected_manifest = render_manifest(findings)
    if not manifest_path.is_file():
        errors.append(f"Missing {manifest_path.name}. Run: python3 scripts/sync_stacks.py --write")
    elif manifest_path.read_text(encoding="utf-8") != expected_manifest:
        errors.append(
            f"{manifest_path.name} is out of sync with detected repository stacks. "
            "Run: python3 scripts/sync_stacks.py --write and commit via PR."
        )

    required_pairs = {
        (f.dependabot_ecosystem, f.directory) for f in findings if f.dependabot_ecosystem
    }
    if not dependabot_path.is_file():
        if required_pairs:
            errors.append(f"Missing .github/dependabot.yml for detected ecosystems: {sorted(required_pairs)}")
    else:
        actual_pairs = parse_dependabot_pairs(dependabot_path.read_text(encoding="utf-8"))
        missing_pairs = sorted(required_pairs - actual_pairs)
        if missing_pairs:
            errors.append(
                f".github/dependabot.yml is missing detected ecosystem(s): {missing_pairs}. "
                "Run: python3 scripts/sync_stacks.py --write and review the PR diff."
            )

    if errors:
        print("FAIL: stack drift detected (fail-closed — no silent skips allowed):", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        print("\nProposed CI snippets for currently detected stacks:", file=sys.stderr)
        for f in findings:
            print(f"  - {f.stack} ({f.directory}): {f.ci_hint} | license: {f.license_tool}", file=sys.stderr)
        return 1

    print(f"OK: stack-manifest.json and .github/dependabot.yml cover all {len(findings)} detected stack(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
