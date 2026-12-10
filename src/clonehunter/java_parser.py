from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

import tree_sitter_java
from tree_sitter import Language, Parser


@dataclass
class JavaMethod:
    method_id: str
    relative_path: str
    package_name: str
    class_name: str
    method_name: str
    signature: str
    parameters: str
    return_type: str
    modifiers: str
    source_code: str
    start_line: int
    end_line: int

    def metadata(self):
        result = asdict(self)
        result.pop("source_code")
        return result


@dataclass
class ParseResult:
    methods: list[JavaMethod] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    files_scanned: int = 0


def parse_source(source: str, relative_path: str = "Query.java") -> ParseResult:
    data = source.encode("utf-8")
    tree = Parser(Language(tree_sitter_java.language())).parse(data)
    result = ParseResult(files_scanned=1)

    def text(node):
        return data[node.start_byte : node.end_byte].decode("utf-8") if node else ""

    if tree.root_node.has_error:
        result.warnings.append(f"{relative_path}: Java syntax errors; damaged methods skipped.")
    package = next(
        (
            text(n).removeprefix("package").removesuffix(";").strip()
            for n in tree.root_node.named_children
            if n.type == "package_declaration"
        ),
        "",
    )
    class_types = {
        "class_declaration",
        "interface_declaration",
        "enum_declaration",
        "record_declaration",
        "annotation_type_declaration",
    }

    def walk(node, classes):
        if node.type in class_types:
            classes = [*classes, text(node.child_by_field_name("name"))]
        if node.type in {
            "method_declaration",
            "constructor_declaration",
            "compact_constructor_declaration",
        }:
            body = node.child_by_field_name("body")
            if body and not node.has_error:
                name = text(node.child_by_field_name("name"))
                params = node.child_by_field_name("parameters")
                types = []
                if params:
                    for param in params.named_children:
                        if param.type not in {
                            "formal_parameter",
                            "spread_parameter",
                            "receiver_parameter",
                        }:
                            continue
                        type_node = param.child_by_field_name("type")
                        # Varargs grammar has no type field in some grammar versions.
                        if type_node is None:
                            type_node = next(
                                (
                                    c
                                    for c in param.named_children
                                    if c.type
                                    not in {"modifiers", "variable_declarator", "identifier"}
                                ),
                                None,
                            )
                        param_type = re.sub(r"\s+", "", text(type_node))
                        if param.type == "spread_parameter":
                            param_type += "..."
                        dims = param.child_by_field_name("dimensions")
                        param_type += re.sub(r"\s+", "", text(dims))
                        types.append(param_type)
                signature = f"{name}({','.join(types)})"
                class_name = ".".join(filter(None, [package, *classes]))
                modifiers = next((text(c) for c in node.children if c.type == "modifiers"), "")
                result.methods.append(
                    JavaMethod(
                        method_id=f"{relative_path}::{class_name}::{signature}",
                        relative_path=relative_path,
                        package_name=package,
                        class_name=class_name,
                        method_name=name,
                        signature=signature,
                        parameters=text(params),
                        return_type=text(node.child_by_field_name("type")) or "<constructor>",
                        modifiers=modifiers,
                        source_code=text(node),
                        start_line=node.start_point.row + 1,
                        end_line=node.end_point.row + 1,
                    )
                )
        for child in node.named_children:
            walk(child, classes)

    walk(tree.root_node, [])
    return result


def parse_repository(root: Path) -> ParseResult:
    root = root.resolve()
    if not root.is_dir():
        raise ValueError(f"Repository directory does not exist: {root}")
    result = ParseResult()
    for file in sorted(root.rglob("*.java")):
        if file.is_symlink():
            result.warnings.append(f"{file.name}: symbolic link skipped.")
            continue
        relative = file.relative_to(root).as_posix()
        try:
            parsed = parse_source(file.read_text(encoding="utf-8"), relative)
            result.methods.extend(parsed.methods)
            result.warnings.extend(parsed.warnings)
            result.files_scanned += 1
        except (OSError, UnicodeError):
            result.files_scanned += 1
            result.warnings.append(f"{relative}: could not read UTF-8 Java source.")
    return result


def select_method(
    file: Path, method_name: str, root: Path | None = None, signature: str | None = None
) -> JavaMethod:
    file = file.resolve()
    relative = file.relative_to(root.resolve()).as_posix() if root else file.name
    parsed = parse_source(file.read_text(encoding="utf-8"), relative)
    matches = [
        m
        for m in parsed.methods
        if m.method_name == method_name and (signature is None or m.signature == signature)
    ]
    if not matches:
        raise ValueError(f"No parseable method {method_name!r} in {file.name}.")
    if len(matches) > 1:
        choices = ", ".join(m.signature for m in matches)
        raise ValueError(f"Ambiguous method; use --signature with one of: {choices}")
    return matches[0]
