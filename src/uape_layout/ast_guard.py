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


def validate_stem_ast(code: str) -> None:
    """
    Parses `code` and rejects forbidden module imports, dangerous builtins,
    and dunder attribute traversal before worker execution.
    """
    try:
        tree = ast.parse(code, mode="exec")
    except SyntaxError as exc:
        raise StemSecurityViolation(f"Syntax error in STEM block: {exc.msg} (line {exc.lineno})") from exc

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top_pkg = alias.name.split(".", 1)[0]
                if top_pkg not in ALLOWED_TOP_LEVEL_MODULES:
                    raise StemSecurityViolation(
                        f"Disallowed module import '{alias.name}' in STEM block."
                    )

        elif isinstance(node, ast.ImportFrom):
            if node.level and node.level > 0:
                raise StemSecurityViolation("Relative imports are disallowed in STEM blocks.")
            if not node.module:
                raise StemSecurityViolation("Empty 'from ... import' is disallowed.")
            top_pkg = node.module.split(".", 1)[0]
            if top_pkg not in ALLOWED_TOP_LEVEL_MODULES:
                raise StemSecurityViolation(
                    f"Disallowed module import '{node.module}' in STEM block."
                )

        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in FORBIDDEN_CALL_NAMES:
                raise StemSecurityViolation(
                    f"Disallowed builtin call '{node.func.id}()' in STEM block."
                )

        elif isinstance(node, ast.Attribute):
            if node.attr.startswith("__") and node.attr.endswith("__"):
                raise StemSecurityViolation(
                    f"Disallowed dunder attribute access '{node.attr}' in STEM block."
                )
