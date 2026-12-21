"""Strict, backend-neutral public manifest-v2 models."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictFloat,
    StrictInt,
    StrictStr,
    model_validator,
)

from .errors import PublicValidationError
from .numeric_domain import is_exact_number, is_signed_64_integer

MAX_ENTITIES = 32
MAX_ATTRIBUTES_PER_ENTITY = 64
MAX_RELATIONSHIPS = 128
MAX_INDICES = 128
MAX_QUERY_PATTERNS = 32
MAX_DISCOVERY_FACETS = 64
IDENTIFIER_PATTERN = r"^[a-z][a-z0-9_]{0,62}$"

# These fields are visible in every manifest for portable inspection, but record
# create/update input must not provide their values. V1-08 adds CAS semantics for
# record_version; its declaration is already part of the public manifest shape.
SERVER_MANAGED_FIELDS: dict[str, dict[str, object]] = {
    "id": {"type": "uuid", "required": True, "primary_key": True},
    "owner_id": {"type": "string", "required": True, "primary_key": False},
    "created_at": {"type": "datetime", "required": True, "primary_key": False},
    "updated_at": {"type": "datetime", "required": True, "primary_key": False},
    "created_via": {"type": "string", "required": True, "primary_key": False},
    "record_version": {"type": "integer", "required": True, "primary_key": False},
}
RETIRED_INPUT_FIELDS = frozenset(
    {
        "tool_definitions",
        "tools",
        "aliases",
        "classification_confidence",
        "parent_service_id",
        "session_count",
        "endpoint",
        "endpoints",
        "database_url",
        "database_path",
        "dsn",
        "sqlite_path",
        "storage_path",
        "materialisation",
        "materialization",
    }
)

AllowedValue = StrictStr | StrictInt | StrictFloat | StrictBool
MigrationOperation = Annotated[StrictStr, Field(min_length=1, max_length=240)]


class PublicModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, serialize_by_alias=True)


class AttributeDefinition(PublicModel):
    name: str = Field(pattern=IDENTIFIER_PATTERN)
    type: Literal["string", "integer", "number", "boolean", "datetime", "uuid", "string_list"]
    required: bool = False
    primary_key: bool = False
    description: str | None = Field(default=None, max_length=500)
    allowed_values: list[AllowedValue] | None = Field(default=None, min_length=1, max_length=32)
    retrieval_mode: Literal["annotation", "membership"] | None = None

    @model_validator(mode="after")
    def validate_type_metadata(self) -> AttributeDefinition:
        if self.primary_key and not self.required:
            raise PublicValidationError(
                "invalid_primary_key",
                "Only the required id field can be the primary key.",
                "Set required on id and omit primary_key on other fields.",
                "primary_key",
            )
        if self.allowed_values is not None:
            typed_values = [(type(value), value) for value in self.allowed_values]
            if len(typed_values) != len(set(typed_values)):
                raise PublicValidationError(
                    "duplicate_allowed_value",
                    "allowed_values must be distinct.",
                    "Remove duplicate entries.",
                    "allowed_values",
                )
            if self.type == "number" and any(
                type(value) is float and not is_exact_number(value) for value in self.allowed_values
            ):
                raise PublicValidationError(
                    "invalid_value", "Numeric allowed_values must be finite."
                )
            if not all(
                _allowed_value_matches_type(value, self.type) for value in self.allowed_values
            ):
                raise PublicValidationError(
                    "incompatible_allowed_values",
                    "allowed_values must be compatible with the attribute type.",
                    "Omit allowed_values for uuid and datetime."
                    if self.type in ("uuid", "datetime")
                    else "Use individual strings."
                    if self.type == "string_list"
                    else f"Use only {self.type} values.",
                    "allowed_values",
                )
            if any(
                isinstance(value, str) and (not value or len(value) > 96)
                for value in self.allowed_values
            ):
                raise PublicValidationError(
                    "invalid_length", "String allowed_values must contain 1 to 96 characters."
                )
            if any(type(value) is str and "\x00" in value for value in self.allowed_values):
                raise PublicValidationError(
                    "invalid_value", "String allowed_values must not contain NUL characters."
                )
        if self.retrieval_mode == "membership" and self.type != "string_list":
            raise PublicValidationError(
                "membership_requires_string_list",
                "membership requires string_list.",
                "Omit retrieval_mode for exact scalar lookup.",
                "retrieval_mode",
            )
        if self.retrieval_mode == "annotation" and self.type != "string":
            raise PublicValidationError(
                "annotation_requires_string",
                "annotation requires a string and disables search.",
                "Omit retrieval_mode for scalars or use membership for string_list search.",
                "retrieval_mode",
            )
        return self


class EntityDefinition(PublicModel):
    name: str = Field(pattern=IDENTIFIER_PATTERN)
    attributes: list[AttributeDefinition] = Field(
        min_length=6, max_length=MAX_ATTRIBUTES_PER_ENTITY
    )
    description: str | None = Field(default=None, max_length=1_000)

    @model_validator(mode="after")
    def validate_server_managed_fields(self) -> EntityDefinition:
        by_name = {}
        for i, attribute in enumerate(self.attributes):
            if attribute.name in by_name:
                raise PublicValidationError(
                    "duplicate_attribute",
                    "Attribute names must be unique within an entity.",
                    "Rename or remove the duplicate.",
                    "attributes",
                    i,
                    "name",
                )
            by_name[attribute.name] = attribute
        for name, expected in SERVER_MANAGED_FIELDS.items():
            actual = by_name.get(name)
            if (
                actual is None
                or actual.type != expected["type"]
                or actual.required is not expected["required"]
                or actual.primary_key is not expected["primary_key"]
                or actual.description is not None
                or actual.allowed_values is not None
                or actual.retrieval_mode is not None
            ):
                raise PublicValidationError(
                    "managed_attribute",
                    f"Declare {name} as a required {expected['type']} field.",
                    "Use primary_key only for id. Omit other metadata.",
                    "attributes",
                )
        for i, attribute in enumerate(self.attributes):
            if attribute.primary_key and attribute.name != "id":
                raise PublicValidationError(
                    "invalid_primary_key",
                    "id is the only supported primary key.",
                    "Remove primary_key from this field.",
                    "attributes",
                    i,
                    "primary_key",
                )
        return self


class RelationshipEndpoint(PublicModel):
    entity: str = Field(pattern=IDENTIFIER_PATTERN)
    field: str = Field(pattern=IDENTIFIER_PATTERN)


class RelationshipDefinition(PublicModel):
    name: str = Field(pattern=IDENTIFIER_PATTERN, max_length=48)
    from_: RelationshipEndpoint = Field(alias="from", serialization_alias="from")
    to: RelationshipEndpoint
    on_delete: Literal["restrict"]


class IndexDefinition(PublicModel):
    name: str = Field(pattern=IDENTIFIER_PATTERN, max_length=48)
    entity: str = Field(pattern=IDENTIFIER_PATTERN)
    fields: list[Annotated[str, Field(pattern=IDENTIFIER_PATTERN)]] = Field(
        min_length=1, max_length=8
    )
    unique: bool = False

    @model_validator(mode="after")
    def validate_distinct_fields(self) -> IndexDefinition:
        if len(self.fields) != len(set(self.fields)):
            raise PublicValidationError(
                "duplicate_field",
                "Index fields must be distinct.",
                "Remove duplicate fields.",
                "fields",
            )
        return self


class DiscoveryFacet(PublicModel):
    entity: str = Field(pattern=IDENTIFIER_PATTERN)
    field: str = Field(pattern=IDENTIFIER_PATTERN)


class MigrationHistoryEntry(PublicModel):
    from_schema_version: int = Field(ge=1)
    to_schema_version: int = Field(ge=1)
    operations: list[MigrationOperation] = Field(min_length=1, max_length=32)

    @model_validator(mode="after")
    def validate_version_direction(self) -> MigrationHistoryEntry:
        if self.to_schema_version <= self.from_schema_version:
            raise PublicValidationError(
                "invalid_value",
                "Migration history must advance schema_version.",
                "Set to_schema_version one above from_schema_version.",
                "to_schema_version",
            )
        return self


class ManifestV2(PublicModel):
    """The complete public schema document; manifest v1 never validates here."""

    manifest_version: Literal[2]
    schema_version: int = Field(ge=1, le=65)
    entities: list[EntityDefinition] = Field(min_length=1, max_length=MAX_ENTITIES)
    relationships: list[RelationshipDefinition] = Field(
        default_factory=list, max_length=MAX_RELATIONSHIPS
    )
    indices: list[IndexDefinition] = Field(default_factory=list, max_length=MAX_INDICES)
    query_patterns: list[Annotated[str, Field(min_length=1, max_length=240)]] = Field(
        default_factory=list, max_length=MAX_QUERY_PATTERNS
    )
    discovery_facets: list[DiscoveryFacet] = Field(
        default_factory=list, max_length=MAX_DISCOVERY_FACETS
    )
    retrieval_guidance: str | None = Field(default=None, max_length=2_000)
    migration_history: list[MigrationHistoryEntry] = Field(default_factory=list, max_length=64)

    @model_validator(mode="after")
    def validate_references(self) -> ManifestV2:
        expected_history_length = self.schema_version - 1
        if len(self.migration_history) != expected_history_length:
            raise PublicValidationError(
                "invalid_value",
                "migration_history needs one entry per schema transition.",
                "Start at schema_version 1 with empty history. Append one entry per evolution.",
                "migration_history",
            )
        for expected_from, entry in enumerate(self.migration_history, start=1):
            if (
                entry.from_schema_version != expected_from
                or entry.to_schema_version != expected_from + 1
            ):
                raise PublicValidationError(
                    "invalid_value",
                    "migration_history must advance one version at a time.",
                    "Use consecutive transitions starting at version 1.",
                    "migration_history",
                    expected_from - 1,
                )

        entities = {entity.name: entity for entity in self.entities}
        if len(entities) != len(self.entities):
            raise PublicValidationError("duplicate_name", "Entity names must be unique.")
        if any(_is_sqlite_reserved(name) for name in entities):
            raise PublicValidationError(
                "reserved_name",
                "Entity names must not use SQLite-reserved names.",
                "Choose a name without the sqlite_ prefix.",
                "entities",
            )
        relation_names = [relationship.name for relationship in self.relationships]
        index_names = [index.name for index in self.indices]
        if len(relation_names) != len(set(relation_names)):
            raise PublicValidationError("duplicate_name", "Relationship names must be unique.")
        if len(index_names) != len(set(index_names)):
            raise PublicValidationError("duplicate_name", "Index names must be unique.")
        if any(_is_sqlite_reserved(name) for name in index_names):
            raise PublicValidationError(
                "reserved_name",
                "Index names must not use SQLite-reserved names.",
                "Choose a name without the sqlite_ prefix.",
                "indices",
            )
        if set(entities).intersection(index_names):
            raise PublicValidationError(
                "duplicate_name", "Entity and index names must not collide."
            )
        index_definitions = [
            (index.entity, tuple(index.fields), index.unique) for index in self.indices
        ]
        if len(index_definitions) != len(set(index_definitions)):
            raise PublicValidationError(
                "duplicate_definition", "Duplicate index definitions are not allowed."
            )
        relationship_definitions = [
            (
                relationship.from_.entity,
                relationship.from_.field,
                relationship.to.entity,
                relationship.to.field,
                relationship.on_delete,
            )
            for relationship in self.relationships
        ]
        if len(relationship_definitions) != len(set(relationship_definitions)):
            raise PublicValidationError(
                "duplicate_definition", "Duplicate relationship definitions are not allowed."
            )
        relationship_sources = [
            (relationship.from_.entity, relationship.from_.field)
            for relationship in self.relationships
        ]
        if len(relationship_sources) != len(set(relationship_sources)):
            raise PublicValidationError(
                "duplicate_definition", "Relationship source endpoints must be unique."
            )
        facet_definitions = [(facet.entity, facet.field) for facet in self.discovery_facets]
        if len(facet_definitions) != len(set(facet_definitions)):
            raise PublicValidationError(
                "duplicate_definition", "Duplicate discovery facets are not allowed."
            )
        for i, facet in enumerate(self.discovery_facets):
            _attribute_for(entities, facet.entity, facet.field, "discovery_facets", i)
        for i, index in enumerate(self.indices):
            for j, field in enumerate(index.fields):
                attribute = _attribute_for(
                    entities, index.entity, field, "indices", i, field_index=j
                )
                if attribute.type == "string_list":
                    raise PublicValidationError(
                        "string_list_not_indexable",
                        "Indexes cannot target string_list.",
                        "Remove this index. For list search use membership on the attribute.",
                        "indices",
                        i,
                        "fields",
                        j,
                    )
        required_relationship_edges: set[tuple[str, str]] = set()
        for i, relationship in enumerate(self.relationships):
            source = _attribute_for(
                entities,
                relationship.from_.entity,
                relationship.from_.field,
                "relationships",
                i,
                "from",
            )
            target = _attribute_for(
                entities, relationship.to.entity, relationship.to.field, "relationships", i, "to"
            )
            if source.primary_key or relationship.from_.field in SERVER_MANAGED_FIELDS:
                raise PublicValidationError(
                    "invalid_relationship_source",
                    "Relationship sources must be agent-declared non-primary-key fields.",
                    "Use a domain uuid attribute.",
                    "relationships",
                    i,
                    "from",
                    "field",
                )
            if source.type != "uuid":
                raise PublicValidationError(
                    "invalid_relationship_source",
                    "Relationship sources require a uuid field.",
                    "Declare a uuid attribute on the source entity.",
                    "relationships",
                    i,
                    "from",
                    "field",
                )
            if relationship.to.field != "id" or target.type != "uuid" or not target.primary_key:
                raise PublicValidationError(
                    "invalid_relationship_target",
                    "Relationships must reference the target id.",
                    "Set the target field to id.",
                    "relationships",
                    i,
                    "to",
                    "field",
                )
            if relationship.from_ == relationship.to:
                raise ValueError(
                    "A relationship may not use the identical source and target field."
                )
            if source.required:
                required_relationship_edges.add((relationship.from_.entity, relationship.to.entity))
        if _has_directed_cycle(required_relationship_edges):
            raise PublicValidationError(
                "relationship_cycle",
                "Required relationships form a directed cycle.",
                "Remove an edge or make a source field optional.",
                "relationships",
            )
        return self

    def to_public_dict(self) -> dict[str, object]:
        """Serialize aliases so relationship source always appears as JSON key `from`."""

        return self.model_dump(mode="json", by_alias=True)


def _attribute_for(
    entities: dict[str, EntityDefinition],
    entity_name: str,
    field_name: str,
    *location: str | int,
    field_index: int | None = None,
) -> AttributeDefinition:
    entity = entities.get(entity_name)
    if entity is None:
        raise PublicValidationError(
            "unknown_entity",
            "Unknown entity reference.",
            "Use an entity name declared in this schema.",
            *location,
            "entity",
        )
    for attribute in entity.attributes:
        if attribute.name == field_name:
            return attribute
    target = ("field",) if field_index is None else ("fields", field_index)
    raise PublicValidationError(
        "unknown_attribute",
        "Unknown field reference.",
        "Use an attribute declared on the referenced entity.",
        *location,
        *target,
    )


def _allowed_value_matches_type(value: AllowedValue, attribute_type: str) -> bool:
    if attribute_type in {"string", "string_list"}:
        return type(value) is str
    if attribute_type == "integer":
        return is_signed_64_integer(value)
    if attribute_type == "number":
        return is_exact_number(value)
    if attribute_type == "boolean":
        return type(value) is bool
    return False


def _is_sqlite_reserved(name: str) -> bool:
    return name.casefold().startswith("sqlite_")


def _has_directed_cycle(edges: set[tuple[str, str]]) -> bool:
    adjacency: dict[str, set[str]] = {}
    for source, target in edges:
        adjacency.setdefault(source, set()).add(target)

    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(node: str) -> bool:
        if node in visiting:
            return True
        if node in visited:
            return False
        visiting.add(node)
        if any(visit(target) for target in sorted(adjacency.get(node, ()))):
            return True
        visiting.remove(node)
        visited.add(node)
        return False

    return any(visit(node) for node in sorted(adjacency))
