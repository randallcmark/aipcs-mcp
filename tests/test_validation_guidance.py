"""SYNTHETIC_FIXTURE. Public correction hints for client input mistakes."""

import pytest
from fixtures import valid_design_request
from pydantic import BaseModel, ValidationError, field_validator

from aipcs_mcp.contracts import parse_public_design, parse_service_list, parse_service_seed
from aipcs_mcp.data_requests import parse_record_create, parse_record_search
from aipcs_mcp.errors import AipcsContractError, ErrorCode, error_from_validation


def rejected(parse, args):
    with pytest.raises(AipcsContractError) as caught:
        parse(args)
    error = caught.value
    assert error.code == ErrorCode.VALIDATION_FAILED and not error.retryable
    (issue,) = error.issues
    assert "private" not in str(error.envelope())
    return issue


@pytest.mark.parametrize(
    ("value", "expected"), [("1", "integer"), (101, "at most 100"), (0, "at least 1")]
)
def test_page_limits(value, expected):
    issue = rejected(parse_service_list, {"limit": value})
    assert issue.path == "limit" and expected in issue.message


@pytest.mark.parametrize(
    ("field", "value", "hint"),
    [
        ("domain_name", "Private!", "lowercase"),
        ("domain_class", "private" * 10, "64 characters"),
        ("intent_description", "", "at least 1 character."),
    ],
)
def test_seed_constraints(field, value, hint):
    seed = dict(
        domain_name="test",
        domain_class="project",
        intent_description="test",
        idempotency_key="private",
    )
    seed[field] = value
    issue = rejected(parse_service_seed, seed)
    assert issue.path == field and hint in issue.message


@pytest.mark.parametrize(
    ("change", "code", "path", "hint"),
    [
        ({"type": "private"}, "invalid_value", "6.type", "string_list"),
        ({"name": "id"}, "duplicate_attribute", "6.name", "Rename"),
        (
            {"retrieval_mode": "annotation", "type": "integer"},
            "annotation_requires_string",
            "6.retrieval_mode",
            "disables search",
        ),
        ({"primary_key": True}, "invalid_primary_key", "6.primary_key", "Remove"),
        ({"allowed_values": [1]}, "incompatible_allowed_values", "6.allowed_values", "compatible"),
    ],
)
def test_attribute_rules(change, code, path, hint):
    request = valid_design_request()
    request["schema"]["entities"][0]["attributes"][6].update(change)
    issue = rejected(parse_public_design, request)
    assert issue.path == "schema.entities.0.attributes." + path
    assert issue.code == code and hint in str(issue)


def test_reference_points_to_array_position_without_echoing_the_name():
    request = valid_design_request()
    request["schema"]["indices"][0]["fields"].append("private_name")
    issue = rejected(parse_public_design, request)
    assert issue.code == "unknown_attribute" and issue.path == "schema.indices.0.fields.1"


@pytest.mark.parametrize(
    ("args", "path", "code"),
    [
        ({"filters": {"private": ["private"]}}, "filters", "invalid_filter"),
        (
            {"filters": {"private": "private"}, "branch_role": "primary"},
            "branch_id",
            "incomplete_branch_scope",
        ),
        ({"record": {"id": "private"}}, "record.id", "managed_field"),
        ({"record": {"private": ["private", "private"]}}, "record", "duplicate_list_member"),
        ({"record": {"private": {"private": 1}}}, "record", "invalid_record_value"),
    ],
)
def test_data_input_rules(args, path, code):
    parse = parse_record_search
    if "record" in args:
        parse = parse_record_create
        args = {**args, "idempotency_key": "private"}
    issue = rejected(
        parse, dict(service_id=valid_design_request()["service_id"], entity_name="project", **args)
    )
    assert issue.path == path and issue.code == code and issue.remediation


@pytest.mark.parametrize(
    ("value", "hint"),
    [
        ("x" * 16385, "16 KiB"),
        ([""], "1 to 256"),
        (["private"] * 257, "256 values"),
        (2**63, "signed-64"),
    ],
)
def test_domain_bounds_do_not_echo_values(value, hint):
    issue = rejected(
        parse_record_create,
        dict(
            service_id=valid_design_request()["service_id"],
            entity_name="project",
            record={"private": value},
            idempotency_key="private",
        ),
    )
    assert issue.path == "record" and hint in issue.message
    assert "x" * 100 not in str(issue)


def test_duplicate_entity_names_are_explained_without_echoing_them():
    request = valid_design_request()
    entity = request["schema"]["entities"][0]
    entity["name"] = "private"
    request["schema"]["entities"].append(entity)
    issue = rejected(parse_public_design, request)
    assert issue.code == "duplicate_name" and "Entity names" in issue.message


def test_unrecognised_validator_stays_redacted_and_bounded():
    class Example(BaseModel):
        value: str

        @field_validator("value")
        @classmethod
        def reject(cls, value):
            raise ValueError("private internal detail")

    with pytest.raises(ValidationError) as caught:
        Example(value="private input")
    error = error_from_validation(caught.value)
    assert error.issues[0].code == "invalid_value"
    assert "private" not in str(error.envelope())
    with pytest.raises(AipcsContractError) as many:
        parse_service_seed({f"extra_{i}": "private" for i in range(40)})
    assert len(many.value.issues) == 32
    assert "private" not in str(many.value.envelope())
