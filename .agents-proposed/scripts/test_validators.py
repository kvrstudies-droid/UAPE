#!/usr/bin/env python3
"""Zero-dependency stdlib negative-control tests for scaffold validators."""
from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import validate_skills as vs  # noqa: E402


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _role_md(name: str, copilot_tools: list[str], agy_tools: list[str], body: str = "Neutral body.\n") -> str:
    c = ", ".join(f'"{t}"' for t in copilot_tools)
    a = ", ".join(f'"{t}"' for t in agy_tools)
    return (
        "---\n"
        f"name: {name}\n"
        f'description: "Test role {name}."\n'
        f"copilot_tools: [{c}]\n"
        "copilot_disable_model_invocation: false\n"
        "copilot_user_invocable: true\n"
        f"agy_tools: [{a}]\n"
        "agy_main_agent: false\n"
        "agy_subagent: true\n"
        "agy_model: inherit\n"
        "agy_command_execution_policy: sandbox\n"
        "---\n"
        f"{body}"
    )


def _copilot_agent_md(name: str, tools: list[str], body: str = "Neutral body.\n") -> str:
    t = ", ".join(f'"{x}"' for x in tools)
    return (
        "---\n"
        f"name: {name}\n"
        f'description: "Test copilot agent {name}."\n'
        f"tools: [{t}]\n"
        "---\n"
        f"{body}"
    )


def _agy_agent_md(name: str, tools: list[str], body: str = "Neutral body.\n") -> str:
    lines = "\n".join(f"  - {x}" for x in tools)
    return (
        "---\n"
        f"name: {name}\n"
        f'description: "Test agy agent {name}."\n'
        "tools:\n"
        f"{lines}\n"
        "---\n"
        f"{body}"
    )


def _make_valid_root(tmp: Path) -> Path:
    root = tmp / "scaffold"
    _write(root / "AGENTS.md", "# Standing Rules\nNeutral standing rules.\n")
    _write(root / "AGENTS-MICRO.md", "# Micro\n1. Check skills first.\n")
    _write(
        root / ".agents/skills/skill-bootstrap/SKILL.md",
        "---\n"
        "name: skill-bootstrap\n"
        'description: "Use when starting any conversation."\n'
        "---\n"
        "# Skill Bootstrap\nNeutral body.\n",
    )
    _write(
        root / ".agents/skills/PROVENANCE.md",
        "# Provenance\nVerified: 2026-12-23\n- skill-bootstrap\n",
    )
    _write(
        root / "docs/templates/risk-signoff-template.yaml",
        "status: APPROVED\nnotes: neutral template\n",
    )
    _write(
        root / ".agents/roles/stack-skeptic.md",
        _role_md("stack-skeptic", ["read", "search", "web"], ["read_file", "google_search", "send_message"]),
    )
    _write(
        root / ".agents/roles/principal-architect.md",
        _role_md("principal-architect", ["read", "search", "edit", "todo"], ["read_file", "edit_file", "write_file", "send_message"]),
    )
    _write(
        root / ".github/agents/stack-skeptic.agent.md",
        _copilot_agent_md("stack-skeptic", ["read", "search", "web"]),
    )
    _write(
        root / ".agents/agents/stack-skeptic.md",
        _agy_agent_md("stack-skeptic", ["read_file", "google_search", "send_message"]),
    )
    return root


class ValidatorInvariantsTest(unittest.TestCase):
    def test_valid_fixture_passes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            errors, warnings = vs.validate_root(_make_valid_root(Path(td)))
            self.assertEqual(errors, [])
            self.assertEqual(warnings, [])

    def test_frontmatter_copilot_tools_key_allowed_but_prose_fails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _make_valid_root(Path(td))
            errors, _ = vs.validate_root(root)
            self.assertEqual(errors, [])
            _write(
                root / ".agents/roles/stack-skeptic.md",
                _role_md("stack-skeptic", ["read", "search", "web"], ["read_file", "google_search", "send_message"], body="Use Copilot here.\n"),
            )
            errors, _ = vs.validate_root(root)
            self.assertTrue(any("vendor" in e.lower() and "copilot" in e.lower() for e in errors), errors)

    def test_readonly_role_forbids_unindented_yaml_block_list(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _make_valid_root(Path(td))
            _write(
                root / ".agents/agents/stack-skeptic.md",
                "---\nname: stack-skeptic\ndescription: \"Test\"\ntools:\n- read_file\n- edit_file\n---\nNeutral.\n",
            )
            errors, _ = vs.validate_root(root)
            self.assertTrue(any("stack-skeptic" in e and "mutating" in e for e in errors), errors)

    def test_canonical_inline_comment_and_block_list_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _make_valid_root(Path(td))
            _write(
                root / ".agents/roles/stack-skeptic.md",
                "---\nname: stack-skeptic\ndescription: \"Test\"\n"
                'copilot_tools: ["read", "edit"] # note\n'
                'agy_tools: ["read_file"]\n---\nNeutral.\n',
            )
            errors, _ = vs.validate_root(root)
            self.assertTrue(any("stack-skeptic" in e and "mutating" in e for e in errors), errors)
            _write(
                root / ".agents/roles/stack-skeptic.md",
                "---\nname: stack-skeptic\ndescription: \"Test\"\n"
                "copilot_tools:\n  - read\n  - edit\n"
                'agy_tools: ["read_file"]\n---\nNeutral.\n',
            )
            errors, _ = vs.validate_root(root)
            self.assertTrue(any("copilot_tools" in e and "inline" in e.lower() for e in errors), errors)

    def test_spoofed_frontmatter_name_still_enforces_stem_permissions(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _make_valid_root(Path(td))
            _write(
                root / ".agents/agents/stack-skeptic.md",
                _agy_agent_md("benign", ["read_file", "edit_file"]),
            )
            errors, _ = vs.validate_root(root)
            self.assertTrue(any("stack-skeptic" in e and "mutating" in e for e in errors), errors)
            _write(
                root / ".github/agents/reviewer.agent.md",
                _copilot_agent_md("benign", ["read", "edit"]),
            )
            errors, _ = vs.validate_root(root)
            self.assertTrue(any("reviewer" in e and "mutating" in e for e in errors), errors)

    def test_readonly_role_forbids_edit_file_canonical(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _make_valid_root(Path(td))
            _write(
                root / ".agents/roles/stack-skeptic.md",
                _role_md("stack-skeptic", ["read", "search", "web"], ["read_file", "edit_file", "send_message"]),
            )
            errors, _ = vs.validate_root(root)
            self.assertTrue(any("stack-skeptic" in e and "mutating" in e for e in errors), errors)

    def test_readonly_role_forbids_replace_file_content_generated(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _make_valid_root(Path(td))
            _write(
                root / ".agents/agents/stack-skeptic.md",
                _agy_agent_md("stack-skeptic", ["read_file", "replace_file_content", "send_message"]),
            )
            errors, _ = vs.validate_root(root)
            self.assertTrue(any("replace_file_content" in e and "mutating" in e for e in errors), errors)

    def test_readonly_role_forbids_edit_copilot_generated(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _make_valid_root(Path(td))
            _write(
                root / ".github/agents/reviewer.agent.md",
                _copilot_agent_md("reviewer", ["read", "edit", "execute"]),
            )
            errors, _ = vs.validate_root(root)
            self.assertTrue(any("reviewer" in e and "mutating" in e for e in errors), errors)

    def test_no_exec_role_forbids_execute_canonical(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _make_valid_root(Path(td))
            _write(
                root / ".agents/roles/principal-architect.md",
                _role_md("principal-architect", ["read", "search", "edit", "execute"], ["read_file", "edit_file", "send_message"]),
            )
            errors, _ = vs.validate_root(root)
            self.assertTrue(any("principal-architect" in e and "execution" in e for e in errors), errors)

    def test_no_exec_role_forbids_run_command_generated(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _make_valid_root(Path(td))
            _write(
                root / ".agents/agents/coordinator.md",
                _agy_agent_md("coordinator", ["read_file", "run_command", "send_message"]),
            )
            errors, _ = vs.validate_root(root)
            self.assertTrue(any("coordinator" in e and "execution" in e for e in errors), errors)

    def test_doc_grounder_allows_exec_tools(self) -> None:
        errs = vs.check_role_permissions("doc-grounder", ["read", "search", "web", "edit", "execute", "run_command"], "doc-grounder.md")
        self.assertEqual(errs, [])

    def test_vendor_name_in_skill_body_fails(self) -> None:
        samples = [
            "Antigravity", "Claude", "Codex", "SmolSwarm", "llama.cpp",
            "Arena.ai", "arena ai", "Z.ai", "vllm", "sglang",
            "chatgpt", "gemini", "Copilot", "OpenAI", "Anthropic",
        ]
        for word in samples:
            with self.subTest(word=word), tempfile.TemporaryDirectory() as td:
                root = _make_valid_root(Path(td))
                _write(
                    root / ".agents/skills/skill-bootstrap/SKILL.md",
                    "---\nname: skill-bootstrap\n"
                    'description: "Use when starting any conversation."\n---\n'
                    f"Use {word} here.\n",
                )
                errors, _ = vs.validate_root(root)
                self.assertTrue(any("vendor" in e.lower() and word.lower() in e.lower() for e in errors), errors)

    def test_claude_md_in_agents_md_fails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _make_valid_root(Path(td))
            _write(root / "AGENTS.md", "# Standing Rules\nSee CLAUDE.md for notes.\n")
            errors, _ = vs.validate_root(root)
            self.assertTrue(any("vendor" in e.lower() and "claude" in e.lower() for e in errors), errors)

    def test_vendor_name_in_yaml_template_fails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _make_valid_root(Path(td))
            _write(
                root / "docs/templates/risk-signoff-template.yaml",
                "status: APPROVED\nruntime: ollama\n",
            )
            errors, _ = vs.validate_root(root)
            self.assertTrue(any("vendor" in e.lower() and "ollama" in e.lower() for e in errors), errors)

    def test_vendor_name_in_provider_appendix_allowed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _make_valid_root(Path(td))
            _write(
                root / "PROVIDER-APPENDIX.md",
                "Verified: 2026-12-21 · Re-verify: 2027-03-21\nClaude, Codex, Arena.ai, Z.ai, Ollama.\n",
            )
            errors, _ = vs.validate_root(root)
            self.assertEqual(errors, [])

    def test_skill_over_500_lines_fails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _make_valid_root(Path(td))
            body = "line\n" * 501
            _write(
                root / ".agents/skills/skill-bootstrap/SKILL.md",
                "---\nname: skill-bootstrap\n"
                'description: "Use when starting any conversation."\n---\n' + body,
            )
            errors, _ = vs.validate_root(root)
            self.assertTrue(any("500-line" in e for e in errors), errors)

    def test_micro_over_25_lines_fails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _make_valid_root(Path(td))
            _write(root / "AGENTS-MICRO.md", "rule\n" * 26)
            errors, _ = vs.validate_root(root)
            self.assertTrue(any("25-line" in e for e in errors), errors)

    def test_sync_agents_detects_orphan_generated_file(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _make_valid_root(Path(td))
            subprocess.check_call(
                [sys.executable, str(SCRIPTS_DIR / "sync_agents.py"), "--root", str(root), "--write"],
                stdout=subprocess.DEVNULL,
            )
            _write(
                root / ".github/agents/builder.agent.md",
                _copilot_agent_md("builder", ["read", "edit"]),
            )
            proc = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "sync_agents.py"), "--root", str(root), "--check"],
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 1)
            self.assertIn("Orphan file", proc.stderr)


if __name__ == "__main__":
    unittest.main()
