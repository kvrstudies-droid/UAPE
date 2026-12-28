"""Phase 2 governance tests for active `.agents/skills/` and `skills/` playbooks."""
from __future__ import annotations

import shutil
from pathlib import Path

from scripts.validate_skills import validate_repo

ROOT = Path(__file__).resolve().parent.parent


def _copy_minimal_skills_repo(tmp_path: Path) -> Path:
    shutil.copytree(ROOT / ".agents", tmp_path / ".agents")
    shutil.copytree(ROOT / "skills", tmp_path / "skills")
    return tmp_path


def test_live_repo_skills_and_provenance_valid() -> None:
    assert validate_repo(ROOT) == []


def test_negative_control_invalid_skill_name_rejected(tmp_path: Path) -> None:
    repo = _copy_minimal_skills_repo(tmp_path)
    bad_dir = repo / ".agents" / "skills" / "Bad_Name"
    bad_dir.mkdir(parents=True)
    (bad_dir / "SKILL.md").write_text("---\nname: Bad_Name\ndescription: invalid\n---\n# Bad\n", encoding="utf-8")
    errs = validate_repo(repo)
    assert any("invalid skill name" in e for e in errs)


def test_negative_control_missing_provenance_rejected(tmp_path: Path) -> None:
    repo = _copy_minimal_skills_repo(tmp_path)
    extra = repo / ".agents" / "skills" / "untracked-skill"
    extra.mkdir(parents=True)
    (extra / "SKILL.md").write_text("---\nname: untracked-skill\ndescription: ok\n---\n# Ok\n", encoding="utf-8")
    errs = validate_repo(repo)
    assert any("PROVENANCE.md does not cover active skill `untracked-skill`" in e for e in errs)


def test_negative_control_broken_relative_link_rejected(tmp_path: Path) -> None:
    repo = _copy_minimal_skills_repo(tmp_path)
    target = repo / ".agents" / "skills" / "doc-grounding" / "SKILL.md"
    target.write_text(target.read_text(encoding="utf-8") + "\nSee [missing](references/nope.md).\n", encoding="utf-8")
    errs = validate_repo(repo)
    assert any("broken relative link 'references/nope.md'" in e for e in errs)


def test_negative_control_secret_pattern_rejected(tmp_path: Path) -> None:
    repo = _copy_minimal_skills_repo(tmp_path)
    target = repo / ".agents" / "skills" / "doc-grounding" / "SKILL.md"
    fake_tok = "gh" + "p_" + "A1b2C3d4E5f6G7h8I9j0K1L2"
    target.write_text(target.read_text(encoding="utf-8") + f"\n{fake_tok}\n", encoding="utf-8")
    errs = validate_repo(repo)
    assert any("GitHub classic token" in e for e in errs)


def test_negative_control_workflow_missing_permissions_and_unpinned_action(tmp_path: Path) -> None:
    repo = _copy_minimal_skills_repo(tmp_path)
    wf_dir = repo / ".github" / "workflows"
    wf_dir.mkdir(parents=True)
    (wf_dir / "bad.yml").write_text(
        "name: Bad\non: push\njobs:\n  j:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n",
        encoding="utf-8",
    )
    errs = validate_repo(repo)
    assert any("missing top-level permissions block" in e for e in errs)
    assert any("must be pinned to a 40-char commit SHA" in e for e in errs)

