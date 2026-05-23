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
    query_shape: str
    errors: list[ValidationIssue] = field(default_factory=list)
    warnings: list[ValidationIssue] = field(default_factory=list)
    references: dict[str, list[str]] = field(default_factory=dict)
    repair_context: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "passed": self.status == "passed",
            "normalized_dax": self.normalized_dax,
            "query_shape": self.query_shape,
            "errors": [asdict(error) for error in self.errors],
            "warnings": [asdict(warning) for warning in self.warnings],
            "references": self.references,
            "repair_context": self.repair_context,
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


def strip_dax_comments(dax: str) -> str:
    without_block_comments = re.sub(r"/\*.*?\*/", "", dax, flags=re.DOTALL)
    without_dash_comments = re.sub(r"(?m)--.*$", "", without_block_comments)
    without_slash_comments = re.sub(r"(?m)//.*$", "", without_dash_comments)
    return without_slash_comments.strip()


def mask_double_quoted_strings(text: str) -> str:
    return re.sub(r'"(?:[^"]|"")*"', '""', text)


def is_markdown_wrapped(dax: str) -> bool:
    stripped = dax.strip()
    return stripped.startswith("```") or stripped.endswith("```")


def has_multiple_statements(dax: str) -> bool:
    commentless = strip_dax_comments(dax)
    masked = mask_double_quoted_strings(commentless).strip()

    if masked.endswith(";"):
        masked = masked[:-1].strip()

    return ";" in masked


def extract_column_references(dax: str) -> list[tuple[str, str, int, int]]:
    references: list[tuple[str, str, int, int]] = []

    quoted_pattern = re.compile(r"'([^']+)'\s*\[([^\]]+)\]")
    for match in quoted_pattern.finditer(dax):
        references.append((match.group(1), match.group(2), match.start(), match.end()))

    # Unquoted table-column references must be tight like Sales[Amount].
    # Do not allow whitespace here, otherwise ORDER BY [Measure] is incorrectly
    # parsed as table "BY" + column "[Measure]".
    unquoted_pattern = re.compile(r"(?<!')\b([A-Za-z_][A-Za-z0-9_]*)\[([^\]]+)\]")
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


def get_evaluate_expression(dax: str) -> str:
    expression = re.sub(r"^\s*EVALUATE\s+", "", dax, flags=re.IGNORECASE).strip()
    expression = re.split(r"\bORDER\s+BY\b", expression, maxsplit=1, flags=re.IGNORECASE)[0].strip()
    return expression


def detect_direct_table_expression(dax: str) -> str | None:
    expression = get_evaluate_expression(dax)
    match = re.fullmatch(r"'?([A-Za-z_][A-Za-z0-9_ ]*)'?", expression)

    if not match:
        return None

    return match.group(1).strip()


def extract_bare_table_references(dax: str) -> list[tuple[str, str]]:
    references: list[tuple[str, str]] = []

    direct_table = detect_direct_table_expression(dax)
    if direct_table:
        references.append((direct_table, "direct_evaluate"))

    context_patterns = [
        (
            re.compile(
                r"\b(?:FILTER|ALL|VALUES|DISTINCT)\s*\(\s*'?([A-Za-z_][A-Za-z0-9_ ]*)'?(?=\s*(?:,|\)))",
                flags=re.IGNORECASE,
            ),
            "table_function",
        ),
        (
            re.compile(
                r"\bTOPN\s*\(\s*(?:\d+|[A-Za-z_][A-Za-z0-9_]*)\s*,\s*'?([A-Za-z_][A-Za-z0-9_ ]*)'?(?=\s*(?:,|\)))",
                flags=re.IGNORECASE,
            ),
            "topn_table_argument",
        ),
    ]

    for pattern, context in context_patterns:
        for match in pattern.finditer(dax):
            table_name = match.group(1).strip()
            if table_name:
                references.append((table_name, context))

    unique: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()

    for item in references:
        if item not in seen:
            unique.append(item)
            seen.add(item)

    return unique


def extract_topn_values(dax: str) -> list[int]:
    values: list[int] = []

    for match in re.finditer(r"\bTOPN\s*\(\s*(\d+)", dax, flags=re.IGNORECASE):
        values.append(int(match.group(1)))

    return values


def suggest_table(table_name: str, index: SchemaIndex) -> str | None:
    matches = get_close_matches(table_name, list(index.tables.values()), n=1, cutoff=0.65)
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
    matches = get_close_matches(measure_name, list(index.measures.values()), n=1, cutoff=0.65)
    return f"[{matches[0]}]" if matches else None


def validate_structure(
    raw_dax: str,
    parse_dax: str,
    limits: dict[str, Any],
) -> list[ValidationIssue]:
    errors: list[ValidationIssue] = []

    if not parse_dax:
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

    if limits.get("require_evaluate", True) and not parse_dax.upper().startswith("EVALUATE"):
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

    upper_dax = parse_dax.upper()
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
    parse_dax: str,
    index: SchemaIndex,
) -> tuple[list[ValidationIssue], dict[str, list[str]]]:
    errors: list[ValidationIssue] = []
    referenced_tables: set[str] = set()
    referenced_columns: set[str] = set()
    referenced_measures: set[str] = set()

    column_refs = extract_column_references(parse_dax)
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

    measure_refs = extract_measure_references(parse_dax, column_spans)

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

    for table_name, context in extract_bare_table_references(parse_dax):
        canonical_table = index.tables.get(table_name.lower())

        if not canonical_table:
            errors.append(
                ValidationIssue(
                    code="UNKNOWN_TABLE",
                    message=f"Unknown table reference in {context}: {table_name}",
                    suggestion=suggest_table(table_name, index),
                )
            )
            continue

        referenced_tables.add(canonical_table)

    references = {
        "tables": sorted(referenced_tables),
        "columns": sorted(referenced_columns),
        "measures": sorted(referenced_measures),
    }

    return errors, references


def detect_query_shape(parse_dax: str) -> str:
    upper_dax = parse_dax.upper()

    if detect_direct_table_expression(parse_dax):
        return "direct_table_export"

    if re.search(r"\bTOPN\s*\(", upper_dax):
        return "topn"

    if re.search(r"\bSUMMARIZECOLUMNS\s*\(", upper_dax):
        return "summarizecolumns"

    if re.search(r"\bROW\s*\(", upper_dax):
        return "single_row"

    return "unknown"


def validate_safety(
    parse_dax: str,
    index: SchemaIndex,
    limits: dict[str, Any],
) -> tuple[list[ValidationIssue], list[ValidationIssue]]:
    errors: list[ValidationIssue] = []
    warnings: list[ValidationIssue] = []

    direct_table = detect_direct_table_expression(parse_dax)
    if direct_table:
        canonical_table = index.tables.get(direct_table.lower())
        if canonical_table:
            errors.append(
                ValidationIssue(
                    code="UNBOUNDED_TABLE_EXPORT",
                    message=f"Direct full-table export is not allowed: {canonical_table}",
                    suggestion="Use TOPN, SUMMARIZECOLUMNS, or ROW to keep results bounded.",
                )
            )

    max_top_n = int(limits.get("max_top_n", 100))
    for top_n in extract_topn_values(parse_dax):
        if top_n <= 0:
            errors.append(
                ValidationIssue(
                    code="INVALID_TOPN_VALUE",
                    message=f"TOPN value must be positive, received {top_n}.",
                    suggestion="Use a positive TOPN value such as 5, 10, or 20.",
                )
            )
        elif top_n > max_top_n:
            errors.append(
                ValidationIssue(
                    code="TOPN_LIMIT_EXCEEDED",
                    message=f"TOPN value {top_n} exceeds configured max_top_n {max_top_n}.",
                    suggestion=f"Use TOPN({max_top_n}, ...) or lower.",
                )
            )

    upper_dax = parse_dax.upper()
    if "SUMMARIZECOLUMNS" in upper_dax and "TOPN(" not in upper_dax:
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

    if "ORDER BY" in upper_dax and not any(token in upper_dax for token in ["TOPN(", "SUMMARIZECOLUMNS", "ROW("]):
        warnings.append(
            ValidationIssue(
                code="ORDER_BY_WITH_UNKNOWN_SHAPE",
                message="ORDER BY is present, but the query shape is not one of the preferred bounded patterns.",
                severity="warning",
                suggestion="Prefer ORDER BY with TOPN or SUMMARIZECOLUMNS.",
            )
        )

    return errors, warnings


def repair_hints_for_errors(errors: list[ValidationIssue]) -> list[str]:
    hints: list[str] = []

    for error in errors:
        if error.code == "MISSING_EVALUATE":
            hints.append("Start the query with EVALUATE.")
        elif error.code == "UNKNOWN_COLUMN":
            hints.append("Replace fake columns with exact schema allow-list columns.")
        elif error.code == "UNKNOWN_MEASURE":
            hints.append("Replace fake measures with exact schema allow-list measures.")
        elif error.code == "UNKNOWN_TABLE":
            hints.append("Use only tables from the model card.")
        elif error.code == "UNBOUNDED_TABLE_EXPORT":
            hints.append("Avoid EVALUATE TableName. Use TOPN, ROW, or SUMMARIZECOLUMNS.")
        elif error.code == "TOPN_LIMIT_EXCEEDED":
            hints.append("Lower TOPN to the configured max_top_n value.")
        elif error.code == "MARKDOWN_NOT_ALLOWED":
            hints.append("Return raw DAX only, without markdown fences.")
        elif error.code == "MULTI_STATEMENT_NOT_ALLOWED":
            hints.append("Return exactly one DAX query statement.")

    deduped: list[str] = []
    seen: set[str] = set()

    for hint in hints:
        if hint not in seen:
            deduped.append(hint)
            seen.add(hint)

    return deduped


def build_repair_context(
    errors: list[ValidationIssue],
    warnings: list[ValidationIssue],
    references: dict[str, list[str]],
    limits: dict[str, Any],
    query_shape: str,
) -> dict[str, Any]:
    suggested_replacements = [
        {
            "code": error.code,
            "message": error.message,
            "suggestion": error.suggestion,
        }
        for error in errors
        if error.suggestion
    ]

    return {
        "can_attempt_repair": bool(errors),
        "max_repair_attempts": int(limits.get("max_repair_attempts", 2)),
        "query_shape": query_shape,
        "error_codes": [error.code for error in errors],
        "warning_codes": [warning.code for warning in warnings],
        "suggested_replacements": suggested_replacements,
        "hints": repair_hints_for_errors(errors),
        "references_detected": references,
        "policy": {
            "require_evaluate": bool(limits.get("require_evaluate", True)),
            "allow_multiple_statements": bool(limits.get("allow_multiple_statements", False)),
            "allow_measure_definitions": bool(limits.get("allow_measure_definitions", False)),
            "max_rows": int(limits.get("max_rows", 500)),
            "max_top_n": int(limits.get("max_top_n", 100)),
        },
    }


def validate_dax(dax: str) -> ValidationResult:
    model_card = load_model_card()
    limits = load_execute_limits()
    index = build_schema_index(model_card)

    normalized_dax = normalize_dax(dax)
    parse_dax = strip_dax_comments(normalized_dax)

    errors: list[ValidationIssue] = []
    warnings: list[ValidationIssue] = []

    errors.extend(validate_structure(dax, parse_dax, limits))

    reference_errors, references = validate_references(parse_dax, index)
    errors.extend(reference_errors)

    safety_errors, safety_warnings = validate_safety(parse_dax, index, limits)
    errors.extend(safety_errors)
    warnings.extend(safety_warnings)

    query_shape = detect_query_shape(parse_dax)
    status = "passed" if not errors else "failed"

    repair_context = build_repair_context(
        errors=errors,
        warnings=warnings,
        references=references,
        limits=limits,
        query_shape=query_shape,
    )

    return ValidationResult(
        status=status,
        normalized_dax=normalized_dax,
        query_shape=query_shape,
        errors=errors,
        warnings=warnings,
        references=references,
        repair_context=repair_context,
    )
