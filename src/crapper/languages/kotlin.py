"""Kotlin functions, methods, and cyclomatic complexity.

Decision points follow the same structural rule as crap4java: `if`, each
`when` branch (including `else`), `for`, `while`, `do`, `catch`, `&&` / `||`,
`?:`, and the safe call `?.`, as in TypeScript. `!!` only asserts, so it is not
a decision. Functions with a body are entries, including extension, `suspend`,
`@Composable`, object, and companion functions. `expect`, abstract, and
interface signatures have no body. A local function, accessor, constructor,
`init` block, lambda, or anonymous object stays inside its owner. The
namespace is the package plus the class chain (`pkg.Outer.Inner`); a file
without a package uses its module path.

The grammar cannot read an annotation in front of a function type
(`content: @Composable () -> Unit`). It recovers by swallowing the functions
after it, so those annotations are blanked out before parsing. They are
replaced by spaces of the same byte length, which leaves every line and offset
where it was, and an annotation is never a decision point.
"""

import re

from crapper.languages.treesitter import (
    child_of_type,
    complexity,
    descendants,
    end_line,
    has_ancestor,
    module_namespace,
    node_text,
    parse,
    start_line,
    warn_if_incomplete,
)
from crapper.model import Function

_DECISIONS = {
    "if_expression",
    "when_entry",
    "for_statement",
    "while_statement",
    "do_while_statement",
    "catch_block",
    "&&",
    "||",
    "?:",
    "?.",
}
_OWNERS = {
    "function_declaration",
    "anonymous_function",
    "secondary_constructor",
    "anonymous_initializer",
    "getter",
    "setter",
    "object_literal",
}
_TYPES = {"class_declaration", "object_declaration"}


_FUNCTION_TYPE_ANNOTATIONS = re.compile(
    r"(?P<before>[:<,(]\s*)"
    r"(?P<annotations>(?>@[A-Za-z_]\w*(?:\.\w+)*(?>\((?:[^()]|\([^()]*\))*\))?\s*)+)"
    r"(?=(?:suspend\s+)?\()"
)
# The groups are atomic so `@SerialName("x") val` cannot backtrack into
# `@SerialName` followed by `("x")`, which would blank a plain annotation.


def _blank(text: str) -> str:
    return "".join(c if c == "\n" else " " * len(c.encode()) for c in text)


def _without_function_type_annotations(source: str) -> str:
    return _FUNCTION_TYPE_ANNOTATIONS.sub(
        lambda m: m.group("before") + _blank(m.group("annotations")), source
    )


def _is_decision(node) -> bool:
    return node.type in _DECISIONS


def _skip(_node) -> bool:
    return False


def _package_name(data: bytes, root) -> str | None:
    header = child_of_type(root, "package_header")
    if header is None:
        return None
    ident = child_of_type(header, "identifier")
    return node_text(data, ident) if ident is not None else None


def _type_chain(data: bytes, node) -> list[str]:
    names: list[str] = []
    current = node.parent
    while current is not None:
        if current.type in _TYPES:
            ident = child_of_type(current, "type_identifier")
            if ident is not None:
                names.append(node_text(data, ident))
        current = current.parent
    names.reverse()
    return names


def functions_in_source(
    source: str, path: str, project_root: str | None = None
) -> list[Function]:
    del project_root
    data, tree = parse(_without_function_type_annotations(source), "kotlin")
    warn_if_incomplete(tree, path)
    base = _package_name(data, tree.root_node) or module_namespace(path, ".kt")
    found: list[Function] = []
    for node in descendants(tree.root_node):
        if node.type != "function_declaration" or has_ancestor(node, _OWNERS):
            continue
        ident = child_of_type(node, "simple_identifier")
        if child_of_type(node, "function_body") is None or ident is None:
            continue
        found.append(
            Function(
                name=node_text(data, ident),
                namespace=".".join([base, *_type_chain(data, node)]),
                complexity=complexity(node, _is_decision, _skip),
                start_line=start_line(node),
                end_line=end_line(node),
                path=path,
                language="kotlin",
            )
        )
    return found
