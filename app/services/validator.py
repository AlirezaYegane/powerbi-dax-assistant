from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from difflib import get_close_matches
from pathlib import Path
from typing import Any

from app.services.schema_service import load_model_card


PROJECT_ROOT = Path(__file__).resolve().parents[2]
EXECUTE_LIMITS_PATH = PROJECT_ROOT / "schema" / "execute_limits.json"


@dataclass(frozen=True)
class ValidationIssue:
    code: str
    message: str
    severity: str = "error"
    suggestion: str | None = None


@dataclass
class ValidationResult:
    status: str
    normalized_dax: str
    errors: list[ValidationIssue] = field(default_factory=list)
    warnings: list[ValidationIssue] = field(default_factory=list)
    references: dict[str, list[str]] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "passed": self.status == "passed",
            "normalized_dax": self.normalized_dax,
            "errors": [asdict(error) for error in self.errors],
            "warnings": [asdict(warning) for warning in self.warnings],
            "references": self.references,
        }


@dataclass(frozen=True)
class SchemaIndex:
    tables: dict[str, str]
    columns: dict[tuple[str, str], tuple[str, str]]
    measures: dict[str, str]


def load_execute_limits(path: Path | None = None) -> dict[str, Any]:
    limits_path = path or EXECUTE_LIMITS_PATH

    if not limits_path.exists():
        raise FileNotFoundError(f"Execute limits file not found: {limits_path}")

    return json.loads(limits_path.read_text(encoding="utf-8"))


def build_schema_index(model_card: dict[str, Any]) -> SchemaIndex:
    tables: dict[str, str] = {}
    columns: dict[tuple[str, str], tuple[str, str]] = {}
    measures: dict[str, str] = {}

    for table_name, table in model_card["tables"].items():
        tables[table_name.lower()] = table_name

        for column in table["columns"]:
            column_name = column["name"]
            columns[(table_name.lower(), column_name.lower())] = (table_name, column_name)

    for measure in model_card["measures"]:
        measure_name = measure if isinstance(measure, str) else measure["name"]
        measures[measure_name.lower()] = measure_name

    return SchemaIndex(tables=tables, columns=columns, measures=measures)


def normalize_dax(dax: str) -> str:
    normalized = dax.strip()

    if normalized.endswith(";"):
        normalized = normalized[:-1].strip()

    return normalized


def is_markdown_wrapped(dax: str) -> bool:
    stripped = dax.strip()
    return stripped.startswith("```") or stripped.endswith("```")


def has_multiple_statements(dax: str) -> bool:
    stripped = dax.strip()

    if stripped.endswith(";"):
        stripped = stripped[:-1]

    return ";" in stripped


def extract_column_references(dax: str) -> list[tuple[str, str, int, int]]:
    references: list[tuple[str, str, int, int]] = []

    quoted_pattern = re.compile(r"'([^']+)'\s*\[([^\]]+)\]")
    for match in quoted_pattern.finditer(dax):
        references.append((match.group(1), match.group(2), match.start(), match.end()))

    unquoted_pattern = re.compile(r"(?<!')\b([A-Za-z_][A-Za-z0-9_]*)\s*\[([^\]]+)\]")
    for match in unquoted_pattern.finditer(dax):
        references.append((match.group(1), match.group(2), match.start(), match.end()))

    return references


def extract_measure_references(
    dax: str,
    column_spans: list[tuple[int, int]],
) -> list[tuple[str, int, int]]:
    references: list[tuple[str, int, int]] = []

    for match in re.finditer(r"\[([^\]]+)\]", dax):
        start, end = match.start(), match.end()

        if any(col_start <= start and end <= col_end for col_start, col_end in column_spans):
            continue

        references.append((match.group(1), start, end))

    return references


def suggest_table(table_name: str, index: SchemaIndex) -> str | None:
    matches = get_close_matches(table_name, index.tables.values(), n=1, cutoff=0.65)
    return matches[0] if matches else None


def suggest_column(table_name: str, column_name: str, index: SchemaIndex) -> str | None:
    canonical_table = index.tables.get(table_name.lower())
    if not canonical_table:
        return None

    available_columns = [
        column
        for (table_key, _), (_, column) in index.columns.items()
        if table_key == canonical_table.lower()
    ]

    matches = get_close_matches(column_name, available_columns, n=1, cutoff=0.65)
    if not matches:
        return None

    return f"'{canonical_table}'[{matches[0]}]"


def suggest_measure(measure_name: str, index: SchemaIndex) -> str | None:
    matches = get_close_matches(measure_name, index.measures.values(), n=1, cutoff=0.65)
    return f"[{matches[0]}]" if matches else None


def validate_structure(
    raw_dax: str,
    normalized_dax: str,
    limits: dict[str, Any],
) -> list[ValidationIssue]:
    errors: list[ValidationIssue] = []

    if not normalized_dax:
        errors.append(
            ValidationIssue(
                code="EMPTY_DAX",
                message="DAX query is empty.",
            )
        )
        return errors

    if is_markdown_wrapped(raw_dax):
        errors.append(
            ValidationIssue(
                code="MARKDOWN_NOT_ALLOWED",
                message="Validator expects raw DAX only, not markdown code fences.",
                suggestion="Return only the DAX query text.",
            )
        )

    if limits.get("require_evaluate", True) and not normalized_dax.upper().startswith("EVALUATE"):
        errors.append(
            ValidationIssue(
                code="MISSING_EVALUATE",
                message="DAX query must start with EVALUATE.",
                suggestion="Start the query with EVALUATE.",
            )
        )

    if not limits.get("allow_multiple_statements", False) and has_multiple_statements(raw_dax):
        errors.append(
            ValidationIssue(
                code="MULTI_STATEMENT_NOT_ALLOWED",
                message="Only one DAX query statement is allowed.",
            )
        )

    upper_dax = normalized_dax.upper()
    for pattern in limits.get("blocked_patterns", []):
        if pattern.upper() in upper_dax:
            errors.append(
                ValidationIssue(
                    code="BLOCKED_PATTERN",
                    message=f"Blocked DAX pattern found: {pattern.strip()}",
                )
            )

    if not limits.get("allow_measure_definitions", False):
        if re.search(r"\bDEFINE\s+MEASURE\b", upper_dax):
            errors.append(
                ValidationIssue(
                    code="MEASURE_DEFINITION_NOT_ALLOWED",
                    message="Measure definitions are not allowed in executable user queries.",
                )
            )

    return errors


def validate_references(
    normalized_dax: str,
    index: SchemaIndex,
) -> tuple[list[ValidationIssue], dict[str, list[str]]]:
    errors: list[ValidationIssue] = []
    referenced_tables: set[str] = set()
    referenced_columns: set[str] = set()
    referenced_measures: set[str] = set()

    column_refs = extract_column_references(normalized_dax)
    column_spans = [(start, end) for _, _, start, end in column_refs]

    for table_name, column_name, _, _ in column_refs:
        canonical_table = index.tables.get(table_name.lower())

        if not canonical_table:
            errors.append(
                ValidationIssue(
                    code="UNKNOWN_TABLE",
                    message=f"Unknown table reference: {table_name}",
                    suggestion=suggest_table(table_name, index),
                )
            )
            continue

        referenced_tables.add(canonical_table)

        canonical_column = index.columns.get((canonical_table.lower(), column_name.lower()))
        if not canonical_column:
            errors.append(
                ValidationIssue(
                    code="UNKNOWN_COLUMN",
                    message=f"Unknown column reference: '{canonical_table}'[{column_name}]",
                    suggestion=suggest_column(canonical_table, column_name, index),
                )
            )
            continue

        real_table, real_column = canonical_column
        referenced_columns.add(f"'{real_table}'[{real_column}]")

    measure_refs = extract_measure_references(normalized_dax, column_spans)

    for measure_name, _, _ in measure_refs:
        canonical_measure = index.measures.get(measure_name.lower())

        if not canonical_measure:
            errors.append(
                ValidationIssue(
                    code="UNKNOWN_MEASURE",
                    message=f"Unknown measure reference: [{measure_name}]",
                    suggestion=suggest_measure(measure_name, index),
                )
            )
            continue

        referenced_measures.add(f"[{canonical_measure}]")

    references = {
        "tables": sorted(referenced_tables),
        "columns": sorted(referenced_columns),
        "measures": sorted(referenced_measures),
    }

    return errors, references


def validate_safety(
    normalized_dax: str,
    index: SchemaIndex,
    limits: dict[str, Any],
) -> tuple[list[ValidationIssue], list[ValidationIssue]]:
    errors: list[ValidationIssue] = []
    warnings: list[ValidationIssue] = []

    after_evaluate = re.sub(r"^\s*EVALUATE\s+", "", normalized_dax, flags=re.IGNORECASE).strip()
    after_evaluate_lower = after_evaluate.lower().strip("'")

    for table_name in index.tables.values():
        if after_evaluate_lower == table_name.lower():
            errors.append(
                ValidationIssue(
                    code="UNBOUNDED_TABLE_EXPORT",
                    message=f"Direct full-table export is not allowed: {table_name}",
                    suggestion="Use TOPN, SUMMARIZECOLUMNS, or ROW to keep results bounded.",
                )
            )

    if "SUMMARIZECOLUMNS" in normalized_dax.upper() and "TOPN" not in normalized_dax.upper():
        warnings.append(
            ValidationIssue(
                code="POTENTIALLY_UNBOUNDED_GROUPING",
                message=(
                    "SUMMARIZECOLUMNS can return many rows. "
                    f"Consider TOPN or a row limit. Configured max_rows is {limits.get('max_rows')}."
                ),
                severity="warning",
            )
        )

    return errors, warnings


def validate_dax(dax: str) -> ValidationResult:
    model_card = load_model_card()
    limits = load_execute_limits()
    index = build_schema_index(model_card)

    normalized_dax = normalize_dax(dax)

    errors: list[ValidationIssue] = []
    warnings: list[ValidationIssue] = []

    errors.extend(validate_structure(dax, normalized_dax, limits))

    reference_errors, references = validate_references(normalized_dax, index)
    errors.extend(reference_errors)

    safety_errors, safety_warnings = validate_safety(normalized_dax, index, limits)
    errors.extend(safety_errors)
    warnings.extend(safety_warnings)

    status = "passed" if not errors else "failed"

    return ValidationResult(
        status=status,
        normalized_dax=normalized_dax,
        errors=errors,
        warnings=warnings,
        references=references,
    )
