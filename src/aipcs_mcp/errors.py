"""Structured, safe public error envelopes."""

from __future__ import annotations

from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError


class PublicModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ErrorCode(StrEnum):
    INVALID_REQUEST = "invalid_request"
    INVALID_IDENTIFIER = "invalid_identifier"
    VALIDATION_FAILED = "validation_failed"
    RETIRED_FIELD = "retired_field"
    MANIFEST_VERSION_UNSUPPORTED = "manifest_version_unsupported"
    LEGACY_IMPORT_REQUIRED = "legacy_import_required"
    NOT_FOUND = "not_found"
    ALREADY_EXISTS = "already_exists"
    INVALID_STATE = "invalid_state"
    UNSUPPORTED_OPERATION = "unsupported_operation"
    CONFLICT = "conflict"
    UNSUPPORTED_TRANSITION = "unsupported_transition"
    STALE_REVISION = "stale_revision"
    STALE_RECORD_VERSION = "stale_record_version"
    STALE_BRANCH_REVISION = "stale_branch_revision"
    CHANGED_FINGERPRINT = "changed_fingerprint"
    CONSTRAINT_VIOLATION = "constraint_violation"
    OPERATION_IN_PROGRESS = "operation_in_progress"
    RECOVERY_REQUIRED = "recovery_required"
    STORAGE_BUSY = "storage_busy"
    STORAGE_MIGRATION_REQUIRED = "storage_migration_required"
    OPERATION_UNCERTAIN = "operation_uncertain"
    STORAGE_UNAVAILABLE = "storage_unavailable"
    FORBIDDEN = "forbidden"
    TRANSPORT_NOT_SUPPORTED = "transport_not_supported"
    INTERNAL_ERROR = "internal_error"


# Data-runtime operations intentionally use this closed vocabulary.  Lifecycle
# compatibility errors remain defined above because those existing tools retain
# their already-published behaviour.
DATA_ERROR_CODES = frozenset(
    {
        ErrorCode.VALIDATION_FAILED,
        ErrorCode.NOT_FOUND,
        ErrorCode.ALREADY_EXISTS,
        ErrorCode.CHANGED_FINGERPRINT,
        ErrorCode.STALE_RECORD_VERSION,
        ErrorCode.STALE_BRANCH_REVISION,
        ErrorCode.CONSTRAINT_VIOLATION,
        ErrorCode.STORAGE_MIGRATION_REQUIRED,
        ErrorCode.STORAGE_BUSY,
        ErrorCode.OPERATION_UNCERTAIN,
        ErrorCode.STORAGE_UNAVAILABLE,
        ErrorCode.INTERNAL_ERROR,
    }
)


class ErrorIssue(PublicModel):
    code: str = Field(min_length=1, max_length=96)
    path: str = Field(min_length=1, max_length=240)
    message: str = Field(min_length=1, max_length=500)
    remediation: str | None = Field(default=None, max_length=500)


class ErrorDetail(PublicModel):
    code: ErrorCode
    message: str = Field(min_length=1, max_length=500)
    issues: list[ErrorIssue] = Field(default_factory=list, max_length=32)
    retryable: bool = False


class SuccessEnvelope(PublicModel):
    ok: Literal[True] = True
    result: dict[str, Any]
    error: None = None


class FailureEnvelope(PublicModel):
    ok: Literal[False] = False
    result: None = None
    error: ErrorDetail


class AipcsContractError(ValueError):
    """A boundary failure that can be safely returned to MCP or the CLI."""

    def __init__(
        self,
        code: ErrorCode,
        message: str,
        *,
        issues: list[ErrorIssue] | None = None,
        retryable: bool = False,
    ) -> None:
        self.code = code
        self.message = _bounded_message(message)
        self.issues = issues or []
        self.retryable = retryable
        super().__init__(self.message)

    def envelope(self) -> FailureEnvelope:
        return FailureEnvelope(
            error=ErrorDetail(
                code=self.code,
                message=self.message,
                issues=self.issues,
                retryable=self.retryable,
            )
        )


def success(result: dict[str, Any]) -> SuccessEnvelope:
    return SuccessEnvelope(result=result)


class PublicValidationError(ValueError):
    """A rule with public wording. Use only contract constants and array positions."""

    def __init__(
        self, code: str, message: str, remediation: str | None = None, *suffix: str | int
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.remediation = remediation
        self.suffix = suffix


def error_from_validation(error: ValidationError) -> AipcsContractError:
    """Remove Pydantic internals and input echoes from validation output."""

    items = error.errors(include_input=False, include_url=False)
    return AipcsContractError(
        ErrorCode.VALIDATION_FAILED,
        "Check the indicated request fields.",
        issues=[_safe_issue(item) for item in items[:32]],
    )


_EXPECTED_TYPES = {
    "int_type": "an integer",
    "int_parsing": "an integer",
    "string_type": "a string",
    "bool_type": "a boolean",
    "bool_parsing": "a boolean",
    "list_type": "an array",
    "dict_type": "an object",
    "model_type": "an object",
}


def _safe_issue(item: dict[str, Any]) -> ErrorIssue:
    """Only explicit public rules and schema constants may supply details."""

    kind = item["type"]
    loc = item["loc"]
    ctx = item.get("ctx", {})
    rule = ctx.get("error")
    if kind == "value_error" and type(rule) is PublicValidationError:
        return ErrorIssue(
            code=rule.code,
            path=_safe_path((*loc, *rule.suffix)),
            message=rule.message,
            remediation=rule.remediation,
        )

    path = _safe_path(loc)
    if kind == "missing":
        code, message, remediation = (
            "field_required",
            "Required field missing.",
            "Supply this field.",
        )
    elif kind == "extra_forbidden":
        code, message, remediation = "unknown_field", "Unsupported field.", "Remove this field."
    elif kind in _EXPECTED_TYPES:
        code, message, remediation = "invalid_type", f"Expected {_EXPECTED_TYPES[kind]}.", None
    elif kind == "literal_error":
        code, message, remediation = "invalid_value", f"Expected {ctx['expected']}.", None
    elif kind in ("greater_than_equal", "less_than_equal"):
        bound = f"at least {ctx['ge']}" if "ge" in ctx else f"at most {ctx['le']}"
        code, message, remediation = "out_of_range", f"Use a value of {bound}.", None
    elif kind in ("string_too_long", "string_too_short", "too_long", "too_short"):
        maximum = "max_length" in ctx
        count = ctx["max_length" if maximum else "min_length"]
        bound = "at most" if maximum else "at least"
        unit = "character" if kind.startswith("string") else "item"
        if count != 1:
            unit += "s"
        code, message, remediation = "invalid_length", f"Use {bound} {count} {unit}.", None
        if kind == "too_short" and path.endswith(".attributes"):
            remediation = (
                "Include all six server-managed attributes from the service design example."
            )
    elif kind == "string_pattern_mismatch":
        code, message, remediation = "invalid_format", f"Use the pattern {ctx['pattern']}.", None
        if ctx["pattern"] == r"^[a-z][a-z0-9_]{0,62}$":
            message = "Start with a lowercase ASCII letter. Use a-z, 0-9 and underscores."
    else:
        code, message, remediation = (
            "invalid_value",
            "Invalid value.",
            "Check the tool input schema for this field.",
        )
    return ErrorIssue(code=code, path=path, message=message, remediation=remediation)


def _safe_path(location: object) -> str:
    parts: list[str] = []
    if isinstance(location, (tuple, list)):
        for part in location:
            if isinstance(part, int):
                parts.append(str(part))
                continue
            text = str(part)
            parts.append(text if text.isidentifier() and len(text) <= 64 else "<field>")
    path = ".".join(parts) or "request"
    return path[:240]


def _bounded_message(message: object) -> str:
    normalised = " ".join(str(message).split())
    return (normalised or "The request could not be processed.")[:500]
