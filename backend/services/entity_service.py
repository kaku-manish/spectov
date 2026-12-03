"""Deterministic entity management and dependency relationship service."""

from uuid import uuid4

from backend.models.entity import (
    DependencyCreateRequest,
    DependencyItemResponse,
    EntityCreateRequest,
    EntityDependenciesResponse,
    EntityListResponse,
    EntityResponse,
    normalize_entity_name,
)
from backend.repositories.entity_repository import EntityRepository
from backend.services.audit_service import AuditService
from backend.utils.exceptions import (
    DuplicateResourceError,
    NotFoundError,
    ValidationDomainError,
)
from backend.utils.status_helpers import utc_now_iso


class EntityService:
    """Handles canonical entity creation, deterministic normalization, and dependencies."""

    def __init__(
        self,
        entity_repo: EntityRepository,
        audit_service: AuditService | None = None,
    ) -> None:
        self._repo = entity_repo
        self._audit = audit_service

    @staticmethod
    def _new_entity_id() -> str:
        return f"ENT-{uuid4().hex[:12].upper()}"

    def create_entity(self, payload: EntityCreateRequest) -> EntityResponse:
        """Register a new canonical entity while preventing duplicate IDs or canonical matches."""
        normalized = normalize_entity_name(payload.canonical_name)
        if payload.entity_id:
            existing_by_id = self._repo.get_by_id(payload.entity_id)
            if existing_by_id is not None:
                raise DuplicateResourceError(
                    f"Entity with entity_id '{payload.entity_id}' already exists."
                )

        existing_by_name = self._repo.find_by_normalized_or_alias(normalized)
        if existing_by_name is not None:
            raise DuplicateResourceError(
                f"Entity '{payload.canonical_name}' matches existing canonical entity "
                f"'{existing_by_name.canonical_name}' ({existing_by_name.entity_id})."
            )

        normalized_aliases = []
        for alias in payload.aliases:
            norm_alias = normalize_entity_name(alias)
            if norm_alias and norm_alias != normalized and norm_alias not in normalized_aliases:
                normalized_aliases.append(norm_alias)

        entity_id = payload.entity_id or self._new_entity_id()
        return self._repo.create(
            entity_id=entity_id,
            canonical_name=payload.canonical_name,
            normalized_name=normalized,
            entity_type=payload.entity_type,
            aliases=payload.aliases,
            normalized_aliases=normalized_aliases,
            description=payload.description,
            created_at=utc_now_iso(),
        )

    def resolve_or_create_entity(
        self,
        *,
        entity_name: str,
        entity_id: str | None = None,
        entity_type: str = "concept",
    ) -> EntityResponse:
        """Deterministically resolve an entity by ID or normalized exact match, or create one."""
        normalized = normalize_entity_name(entity_name)

        if entity_id:
            existing_by_id = self._repo.get_by_id(entity_id)
            if existing_by_id is not None:
                alias_norms = {normalize_entity_name(a) for a in existing_by_id.aliases}
                if (
                    existing_by_id.normalized_name != normalized
                    and normalized not in alias_norms
                ):
                    raise ValidationDomainError(
                        f"Provided entity_id '{entity_id}' belongs to '{existing_by_id.canonical_name}', "
                        f"which does not match '{entity_name}'."
                    )
                return existing_by_id

        existing = self._repo.find_by_normalized_or_alias(normalized)
        if existing is not None:
            return existing

        resolved_id = entity_id or self._new_entity_id()
        return self._repo.create(
            entity_id=resolved_id,
            canonical_name=entity_name.strip(),
            normalized_name=normalized,
            entity_type=entity_type,
            aliases=[],
            normalized_aliases=[],
            description=None,
            created_at=utc_now_iso(),
        )

    def get_entity(self, entity_id: str) -> EntityResponse:
        """Retrieve an entity by ID or raise NotFoundError."""
        entity = self._repo.get_by_id(entity_id)
        if entity is None:
            raise NotFoundError(f"Entity '{entity_id}' not found.")
        return entity

    def register_alias(self, entity_id: str, alias: str) -> EntityResponse:
        """Explicitly attach an alias to an existing canonical entity after confirmation."""
        cleaned = alias.strip()
        if not cleaned:
            raise ValidationDomainError("Alias must not be empty.")
        self.get_entity(entity_id)
        norm_alias = normalize_entity_name(cleaned)
        updated = self._repo.add_alias(entity_id, cleaned, norm_alias)
        if updated is None:
            raise NotFoundError(f"Entity '{entity_id}' not found.")
        return updated

    def list_entities(
        self,
        *,
        search: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> EntityListResponse:
        """Return paginated entities."""
        items, total = self._repo.list_entities(search=search, limit=limit, offset=offset)
        return EntityListResponse(items=items, total=total, limit=limit, offset=offset)

    def add_dependency(
        self,
        source_entity_id: str,
        payload: DependencyCreateRequest,
    ) -> DependencyItemResponse:
        """Create a directed DEPENDS_ON relationship between two existing entities."""
        if source_entity_id == payload.target_entity_id:
            raise ValidationDomainError("An entity cannot depend on itself.")

        source_entity = self.get_entity(source_entity_id)
        target_entity = self.get_entity(payload.target_entity_id)

        if self._repo.dependency_exists(source_entity.entity_id, target_entity.entity_id):
            raise DuplicateResourceError(
                f"Dependency '{source_entity.canonical_name} DEPENDS_ON {target_entity.canonical_name}' already exists."
            )

        created = self._repo.create_dependency(
            source_entity_id=source_entity.entity_id,
            target_entity_id=target_entity.entity_id,
            relationship_type=payload.relationship_type,
            description=payload.description,
            created_at=utc_now_iso(),
        )
        if created is None:
            raise DuplicateResourceError("Dependency relationship already exists.")

        if self._audit is not None:
            self._audit.record_relationship_event(
                target_id=source_entity.entity_id,
                reason=f"{source_entity.canonical_name} DEPENDS_ON {target_entity.canonical_name}",
                new_state={
                    "relationship_type": payload.relationship_type,
                    "source_entity_id": source_entity.entity_id,
                    "target_entity_id": target_entity.entity_id,
                },
            )
        return created

    def get_dependencies(self, entity_id: str) -> EntityDependenciesResponse:
        """Retrieve bounded direct and transitive dependencies for an entity."""
        result = self._repo.get_dependencies(entity_id)
        if result is None:
            raise NotFoundError(f"Entity '{entity_id}' not found.")
        return result
