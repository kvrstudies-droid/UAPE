import ast
from typing import FrozenSet

# Strict allowlist of scientific/plotting top-level modules permitted inside STEM fences
ALLOWED_TOP_LEVEL_MODULES: FrozenSet[str] = frozenset(
    {
        "cmath",
        "collections",
        "decimal",
        "fractions",
        "functools",
        "itertools",
        "math",
        "matplotlib",
        "mpl_toolkits",
        "numpy",
        "pandas",
        "polars",
        "random",
        "scipy",
        "statistics",
        "sympy",
    }
)

# Builtins capable of filesystem, process, network, or dynamic code escape
FORBIDDEN_CALL_NAMES: FrozenSet[str] = frozenset(
    {
        "__import__",
        "breakpoint",
        "compile",
        "delattr",
        "eval",
        "exec",
        "getattr",
        "globals",
        "input",
        "locals",
        "open",
        "setattr",
        "vars",
    }
)


class StemSecurityViolation(ValueError):
    """Raised when a STEM code block violates static AST safety rules."""


# Plugin worker scripts (engine-generated, never user code) may import the
# renderer extras; everything dangerous stays forbidden.  Defense-in-depth:
# the OS sandbox (bwrap/prlimit) is the security boundary (mission 5F).
PLUGIN_WORKER_MODULES: FrozenSet[str] = frozenset(
    {
        "cmath",
        "collections",
        "functools",
        "itertools",
        "math",
        "matplotlib",
        "mpl_toolkits",
        "numpy",
        "os",
        "pathlib",
        "PIL",
        "random",
        "rdkit",
        "schemdraw",
        "statistics",
        "sys",
    }
)


def _validate_ast_common(tree: ast.AST, allowed_modules: FrozenSet[str], label: str) -> None:
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top_pkg = alias.name.split(".", 1)[0]
                if top_pkg not in allowed_modules:
                    raise StemSecurityViolation(
                        f"Disallowed module import '{alias.name}' in {label}."
                    )

        elif isinstance(node, ast.ImportFrom):
            if node.level and node.level > 0:
                raise StemSecurityViolation(f"Relative imports are disallowed in {label}.")
            if not node.module:
                raise StemSecurityViolation(f"Empty 'from ... import' is disallowed in {label}.")
            top_pkg = node.module.split(".", 1)[0]
            if top_pkg not in allowed_modules:
                raise StemSecurityViolation(
                    f"Disallowed module import '{node.module}' in {label}."
                )

        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in FORBIDDEN_CALL_NAMES:
                raise StemSecurityViolation(
                    f"Disallowed builtin call '{node.func.id}()' in {label}."
                )

        elif isinstance(node, ast.Attribute):
            if node.attr.startswith("__") and node.attr.endswith("__"):
                raise StemSecurityViolation(
                    f"Disallowed dunder attribute access '{node.attr}' in {label}."
                )


def validate_plugin_worker_ast(code: str) -> None:
    """Validate an engine-generated plugin worker script.

    Applies the same dangerous-builtin and dunder restrictions as
    :func:`validate_stem_ast`, with the plugin renderer module allowlist.
    """
    try:
        tree = ast.parse(code, mode="exec")
    except SyntaxError as exc:
        raise StemSecurityViolation(f"Syntax error in plugin worker: {exc.msg} (line {exc.lineno})") from exc
    _validate_ast_common(tree, PLUGIN_WORKER_MODULES, "plugin worker")


def validate_stem_ast(code: str) -> None:
    """
    Parses `code` and rejects forbidden module imports, dangerous builtins,
    and dunder attribute traversal before worker execution.
    """
    try:
        tree = ast.parse(code, mode="exec")
    except SyntaxError as exc:
        raise StemSecurityViolation(f"Syntax error in STEM block: {exc.msg} (line {exc.lineno})") from exc
    _validate_ast_common(tree, ALLOWED_TOP_LEVEL_MODULES, "STEM block")
