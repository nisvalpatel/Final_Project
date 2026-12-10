import json

import pytest

from clonehunter.java_parser import parse_repository, parse_source, select_method

from .conftest import TOY


def test_basic_and_lines():
    source = (
        "package demo;\nclass Thing {\n  public int add(int a, int b) {\n    return a+b;\n  }\n}\n"
    )
    result = parse_source(source, "src/Thing.java")
    assert not result.warnings
    (method,) = result.methods
    assert method.signature == "add(int,int)"
    assert method.class_name == "demo.Thing"
    assert method.return_type == "int"
    assert method.modifiers == "public"
    assert (method.start_line, method.end_line) == (3, 5)
    assert method.source_code == "\n".join(source.splitlines()[2:5]).strip()
    assert method.method_id == "src/Thing.java::demo.Thing::add(int,int)"


def test_multiline_nested_comments_strings_lambda_and_annotations():
    source = """class Example {
  @Deprecated
  public String render(
      String text,
      int[] values
  ) {
    // } a misleading brace
    String literal = "{ }";
    Runnable r = () -> { System.out.println(literal); };
    if (text != null) { for (int x : values) { r.run(); } }
    return text;
  }
}"""
    result = parse_source(source)
    assert not result.warnings
    (method,) = result.methods
    assert method.signature == "render(String,int[])"
    assert (method.start_line, method.end_line) == (2, 12)
    assert method.source_code.endswith("return text;\n  }")


def test_constructors_nested_classes_abstract_and_overloads():
    result = parse_source("""package p;
abstract class Outer {
  Outer(int n) {}
  abstract void ignored();
  static class Inner {
    void work(int n) {}
    void work(String s) {}
    void many(String... names) {}
  }
}""")
    assert len(result.methods) == 4
    assert result.methods[0].return_type == "<constructor>"
    assert result.methods[1].class_name == "p.Outer.Inner"
    assert result.methods[-1].signature == "many(String...)"
    assert len({m.method_id for m in result.methods}) == 4


def test_malformed_file_does_not_kill_repository(tmp_path):
    (tmp_path / "Broken.java").write_text("class Broken { int fail( { return ;", encoding="utf-8")
    (tmp_path / "Good.java").write_text("class Good { int ok() { return 1; } }", encoding="utf-8")
    result = parse_repository(tmp_path)
    assert result.files_scanned == 2
    assert any("Broken.java" in w for w in result.warnings)
    assert any(m.method_name == "ok" for m in result.methods)


def test_toy_contract_pairs_exist_and_paths_are_relative():
    parsed = parse_repository(TOY)
    assert not parsed.warnings
    assert len(parsed.methods) == 16
    methods = {m.method_id for m in parsed.methods}
    expected = json.loads((TOY / "expected_matches.json").read_text())
    for category in ("positive_pairs", "different_pairs"):
        for pair in expected[category]:
            assert pair["left"] in methods
            assert pair["right"] in methods
    for method in parsed.methods:
        assert not method.relative_path.startswith("/")
        lines = (TOY / method.relative_path).read_text().splitlines()
        assert (
            method.source_code == "\n".join(lines[method.start_line - 1 : method.end_line]).strip()
        )


def test_overload_requires_signature(tmp_path):
    file = tmp_path / "Over.java"
    file.write_text("class Over { void f(int x) {} void f(String x) {} }")
    with pytest.raises(ValueError, match="Ambiguous"):
        select_method(file, "f")
    assert select_method(file, "f", signature="f(int)").signature == "f(int)"


def test_unicode_and_invalid_encoding(tmp_path):
    (tmp_path / "Unicode.java").write_text('class Unicode { String name() { return "café"; } }')
    (tmp_path / "Bad.java").write_bytes(b"\xff")
    result = parse_repository(tmp_path)
    assert len(result.methods) == 1
    assert '"café"' in result.methods[0].source_code
    assert len(result.warnings) == 1


def test_array_dimensions_after_parameter_name_are_in_id():
    result = parse_source("class A { int f(int x[]) { return 1; } }")
    assert result.methods[0].signature == "f(int[])"
