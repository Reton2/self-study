#!/usr/bin/env python3
"""Format and lint program.yaml and courses/*.yaml files against JSON Schemas.

Usage:
  python3 scripts/yaml_tool.py format   # Format YAML files in place
  python3 scripts/yaml_tool.py check    # Verify formatting and JSON Schema compliance
"""

from __future__ import annotations

import argparse
import difflib
import json
import pathlib
import sys
from typing import Any
from urllib.parse import urlparse

import yaml
from jsonschema import Draft202012Validator, FormatChecker

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCHEMAS_DIR = ROOT / "schemas"


class FormattedDumper(yaml.SafeDumper):
    """Consistent 2-space indented YAML dumper matching js-yaml defaults."""

    def increase_indent(self, flow: bool = False, indentless: bool = False) -> None:
        return super().increase_indent(flow, False)


def discover_files(root: pathlib.Path) -> tuple[list[pathlib.Path], list[pathlib.Path]]:
    programs = sorted(p for p in root.rglob("program.yaml") if ".git" not in p.parts)
    courses: list[pathlib.Path] = []
    for pf in programs:
        courses_dir = pf.parent / "courses"
        if courses_dir.is_dir():
            courses.extend(sorted(courses_dir.glob("*.yaml")))
    return programs, courses


def format_yaml_text(data: Any) -> str:
    return yaml.dump(
        data,
        Dumper=FormattedDumper,
        sort_keys=False,
        allow_unicode=True,
        default_flow_style=False,
        indent=2,
        width=80,
    )


def build_format_checker() -> FormatChecker:
    checker = FormatChecker()

    @checker.checks("uri", ValueError)
    def is_uri(value: object) -> bool:
        if not isinstance(value, str):
            return True
        parsed = urlparse(value)
        return bool(parsed.scheme and parsed.netloc)

    return checker


def load_validator(schema_name: str) -> Draft202012Validator:
    schema_path = SCHEMAS_DIR / schema_name
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    return Draft202012Validator(schema, format_checker=build_format_checker())


def cmd_format(root: pathlib.Path) -> int:
    programs, courses = discover_files(root)
    targets = programs + courses
    if not targets:
        print("No program.yaml or course YAML files found.", file=sys.stderr)
        return 1

    changed = 0
    for path in targets:
        raw = path.read_text(encoding="utf-8")
        data = yaml.safe_load(raw)
        formatted = format_yaml_text(data)
        if formatted != raw:
            path.write_text(formatted, encoding="utf-8")
            print(f"Formatted {path.relative_to(root)}")
            changed += 1

    print(f"Done. {changed}/{len(targets)} file(s) updated.")
    return 0


def validate_schema(
    rel: pathlib.Path,
    data: Any,
    validator: Draft202012Validator,
) -> list[str]:
    errors: list[str] = []
    for err in sorted(
        validator.iter_errors(data), key=lambda e: [str(p) for p in e.path]
    ):
        loc = ".".join(str(p) for p in err.path) or "<root>"
        errors.append(f"{rel} [{loc}]: {err.message}")
    return errors


def check_formatting(rel: pathlib.Path, data: Any, raw: str) -> bool:
    expected = format_yaml_text(data)
    if expected == raw:
        return True
    diff = difflib.unified_diff(
        raw.splitlines(keepends=True),
        expected.splitlines(keepends=True),
        fromfile=f"{rel} (current)",
        tofile=f"{rel} (formatted)",
        n=2,
    )
    print("".join(diff))
    return False


def check_file(
    path: pathlib.Path,
    root: pathlib.Path,
    validator: Draft202012Validator,
) -> tuple[list[str], bool | None]:
    rel = path.relative_to(root)
    raw = path.read_text(encoding="utf-8")
    try:
        data = yaml.safe_load(raw)
    except yaml.YAMLError as exc:
        return [f"{rel}: invalid YAML: {exc}"], None

    schema_errors = validate_schema(rel, data, validator)
    is_formatted = check_formatting(rel, data, raw)
    return schema_errors, is_formatted


def cmd_check(root: pathlib.Path) -> int:
    programs, courses = discover_files(root)
    if not programs:
        print("Error: No program.yaml files found.", file=sys.stderr)
        return 1

    program_validator = load_validator("program.schema.json")
    course_validator = load_validator("course.schema.json")

    targets = [
        *((path, program_validator) for path in programs),
        *((path, course_validator) for path in courses),
    ]

    errors: list[str] = []
    format_issues = 0

    for path, validator in targets:
        file_errors, is_formatted = check_file(path, root, validator)
        errors.extend(file_errors)
        if is_formatted is False:
            format_issues += 1

    if format_issues:
        errors.append(
            f"{format_issues} file(s) are not formatted. "
            "Run: python3 scripts/yaml_tool.py format"
        )

    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1

    print(
        f"OK: {len(programs)} program(s) and {len(courses)} course(s) "
        "passed formatting and schema validation."
    )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Format and validate self-study program/course YAML files."
    )
    parser.add_argument(
        "command",
        choices=["format", "check"],
        help="format: rewrite files in place; check: fail on lint/format issues without editing",
    )
    args = parser.parse_args()

    if args.command == "format":
        return cmd_format(ROOT)
    return cmd_check(ROOT)


if __name__ == "__main__":
    raise SystemExit(main())
