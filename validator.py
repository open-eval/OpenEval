"""Validate OpenEval v1 items against ``item_schema.json``."""

import argparse
import json
import os
import re
import sys
from typing import Any


_SCHEMA_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "item_schema.json"
)
_EXAMPLES_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "item_examples.json"
)
_schema_cache: dict | None = None

_TYPE_MAP = {
    "str": str,
    "dict": dict,
    "int": int,
    "float": float,
    "bool": bool,
}

# These mapping fields may be omitted entirely when they do not apply.
_OPTIONAL_DICT_KEYS = {"response_contributor"}

# The schema represents arrays of objects with a one-element template.
_NON_EMPTY_LIST_KEYS = {"responses", "scores"}


def _load_schema() -> dict:
    global _schema_cache
    if _schema_cache is None:
        with open(_SCHEMA_PATH, encoding="utf-8") as schema_file:
            _schema_cache = json.load(schema_file)
    return _schema_cache


def _parse_constraints(schema_str: str) -> list[str]:
    """Extract a field's dtype and presence requirement from its description."""
    match = re.match(r"\[((?:[^\[\]]|\[[^\[\]]*\])+)\]", schema_str)
    if not match:
        return ["str", "required"]
    parts = [part.strip() for part in match.group(1).split("|")]
    dtype = parts[0]
    presence = parts[1] if len(parts) > 1 else "required"
    return [dtype, presence]


def _type_ok(value: Any, dtype: str) -> bool:
    """Return whether *value* matches one of the types in *dtype*."""
    if dtype == "any":
        return True
    if dtype.startswith("list[") and dtype.endswith("]"):
        return isinstance(value, list)

    for type_name in (part.strip() for part in dtype.split(",")):
        if type_name == "bool":
            if isinstance(value, bool):
                return True
        elif type_name == "int":
            if isinstance(value, int) and not isinstance(value, bool):
                return True
        elif type_name == "float":
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                return True
        elif type_name in _TYPE_MAP and isinstance(value, _TYPE_MAP[type_name]):
            return True
    return False


def _is_empty(value: Any) -> bool:
    """Return whether a supported container or string has no contents."""
    return isinstance(value, (str, list, dict)) and len(value) == 0


def _violation(field: str, description: Any, error_type: type) -> dict:
    return {
        "field": field,
        "field_desc": description,
        "violation_type": error_type,
    }


def _validate(
    data: Any,
    schema: dict,
    violations: list[dict],
    path: str = "",
) -> None:
    """Recursively walk the schema and collect violations in *data*."""
    if not isinstance(data, dict):
        violations.append(
            _violation(path or "/", "OPENEVAL ITEM IN JSON FORMAT", TypeError)
        )
        return

    for schema_key, schema_value in schema.items():
        field_path = f"{path}.{schema_key}" if path else schema_key

        # Scalar or list-valued field described by a schema string.
        if isinstance(schema_value, str):
            dtype, presence = _parse_constraints(schema_value)

            if presence == "auto":
                continue

            if presence == "optional":
                if schema_key not in data:
                    continue
                value = data[schema_key]
                if value is None:
                    continue
                if not _type_ok(value, dtype):
                    violations.append(_violation(field_path, schema_value, TypeError))
                    continue
            else:
                if schema_key not in data:
                    violations.append(_violation(field_path, schema_value, KeyError))
                    continue

                value = data[schema_key]
                if value is None:
                    if presence == "non-empty":
                        violations.append(
                            _violation(field_path, schema_value, ValueError)
                        )
                    # A required null value means the field is present but not applicable.
                    continue

                if not _type_ok(value, dtype):
                    violations.append(_violation(field_path, schema_value, TypeError))
                    continue

                if presence == "non-empty" and _is_empty(value):
                    violations.append(_violation(field_path, schema_value, ValueError))
                    continue

            if dtype.startswith("list[") and dtype.endswith("]"):
                inner_dtype = dtype[5:-1]
                for index, element in enumerate(value):
                    if not _type_ok(element, inner_dtype):
                        violations.append(
                            _violation(
                                f"{field_path}[{index}]", schema_value, TypeError
                            )
                        )

        # Nested mapping.
        elif isinstance(schema_value, dict):
            if schema_key not in data:
                if schema_key in _OPTIONAL_DICT_KEYS:
                    continue
                violations.append(_violation(field_path, schema_value, KeyError))
                continue
            if not isinstance(data[schema_key], dict):
                violations.append(_violation(field_path, schema_value, TypeError))
                continue
            _validate(data[schema_key], schema_value, violations, field_path)

        # List whose first element describes the element shape.
        elif isinstance(schema_value, list) and schema_value:
            if schema_key not in data:
                violations.append(_violation(field_path, schema_value, KeyError))
                continue
            value = data[schema_key]
            if not isinstance(value, list):
                violations.append(_violation(field_path, schema_value, TypeError))
                continue

            template = schema_value[0]
            if isinstance(template, str):
                dtype, presence = _parse_constraints(template)
                if (
                    presence == "non-empty" or schema_key in _NON_EMPTY_LIST_KEYS
                ) and not value:
                    violations.append(_violation(field_path, template, ValueError))
                for index, element in enumerate(value):
                    element_path = f"{field_path}[{index}]"
                    if element is None:
                        violations.append(_violation(element_path, template, ValueError))
                    elif not _type_ok(element, dtype):
                        violations.append(_violation(element_path, template, TypeError))
            elif isinstance(template, dict):
                if schema_key in _NON_EMPTY_LIST_KEYS and not value:
                    violations.append(_violation(field_path, template, ValueError))
                for index, element in enumerate(value):
                    _validate(element, template, violations, f"{field_path}[{index}]")


def validate_entry(entry: dict) -> tuple[bool, list[dict]]:
    """Validate one OpenEval v1 item.

    Returns ``(is_valid, violations)``. Each violation includes a dot-path
    ``field``, its schema ``field_desc``, and a ``violation_type`` class:
    ``KeyError`` for missing fields, ``ValueError`` for empty nonempty fields,
    or ``TypeError`` for invalid types.
    """
    violations: list[dict] = []
    _validate(entry, _load_schema(), violations)
    return not violations, violations


def _load_examples(file_path: str) -> list[dict]:
    """Load examples from JSON or JSONL without an extra dependency."""
    if file_path.lower().endswith(".jsonl"):
        with open(file_path, encoding="utf-8") as examples_file:
            return [json.loads(line) for line in examples_file if line.strip()]
    with open(file_path, encoding="utf-8") as examples_file:
        examples = json.load(examples_file)
    return examples if isinstance(examples, list) else [examples]


def _print_violations(label: str, violations: list[dict]) -> None:
    print(label)
    for number, violation in enumerate(violations, start=1):
        print(f"{number}. {violation}")
    print()


def _validate_file(file_path: str, *, quiet: bool = False) -> tuple[int, int, int]:
    """Validate all items in a JSON or JSONL file.

    Returns ``(total_items, invalid_items, file_errors)``.
    """
    total_items = 0
    invalid_items = 0

    try:
        if file_path.lower().endswith(".jsonl"):
            with open(file_path, encoding="utf-8") as input_file:
                for line_no, raw_line in enumerate(input_file, start=1):
                    if not raw_line.strip():
                        continue
                    item_index = total_items
                    total_items += 1
                    try:
                        entry = json.loads(raw_line)
                    except json.JSONDecodeError as exc:
                        invalid_items += 1
                        print(
                            f"Error: {file_path} (line {line_no}): invalid JSON: {exc}",
                            file=sys.stderr,
                        )
                        continue
                    is_valid, violations = validate_entry(entry)
                    if not is_valid:
                        invalid_items += 1
                        if not quiet:
                            _print_violations(
                                f"{file_path} (line {line_no}, item #{item_index})",
                                violations,
                            )
            return total_items, invalid_items, 0

        with open(file_path, encoding="utf-8") as input_file:
            data = json.load(input_file)
    except (OSError, UnicodeDecodeError) as exc:
        print(f"Error: {file_path}: {exc}", file=sys.stderr)
        return total_items, invalid_items, 1
    except json.JSONDecodeError as exc:
        print(f"Error: {file_path}: invalid JSON: {exc}", file=sys.stderr)
        return total_items, invalid_items, 1

    entries = data if isinstance(data, list) else [data]
    for item_index, entry in enumerate(entries):
        total_items += 1
        is_valid, violations = validate_entry(entry)
        if not is_valid:
            invalid_items += 1
            if not quiet:
                _print_violations(f"{file_path} (item #{item_index})", violations)

    return total_items, invalid_items, 0


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for validating OpenEval JSON/JSONL files."""
    parser = argparse.ArgumentParser(
        description="Validate OpenEval v1 JSON/JSONL files against item_schema.json."
    )
    parser.add_argument(
        "paths",
        nargs="*",
        help="JSON or JSONL file(s) to validate (default: item_examples.json).",
    )
    parser.add_argument(
        "-q",
        "--quiet",
        action="store_true",
        help="Suppress per-item violation details and print only errors and summary.",
    )
    args = parser.parse_args(argv)
    paths = args.paths or [_EXAMPLES_PATH]

    total_items = 0
    invalid_items = 0
    file_errors = 0

    for file_path in paths:
        file_total, file_invalid, file_err = _validate_file(
            file_path, quiet=args.quiet
        )
        total_items += file_total
        invalid_items += file_invalid
        file_errors += file_err

    summary = f"Done! {invalid_items}/{total_items} items invalid."
    if file_errors:
        summary = f"Done! {invalid_items}/{total_items} items invalid, {file_errors} file error(s)."
    print(summary)
    return 1 if (invalid_items or file_errors) else 0


if __name__ == "__main__":
    raise SystemExit(main())
