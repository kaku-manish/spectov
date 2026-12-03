"""Neo4j repository for Entity nodes and DEPENDS_ON relationships."""

from backend.database import graph_queries
from backend.database.neo4j_db import Neo4jDatabase
from backend.models.entity import (
    DependencyItemResponse,
    EntityDependenciesResponse,
    EntityResponse,
)
from backend.repositories._decoders import decode_entity_node


class EntityRepository:
    """Data access layer for Entity records and entity dependencies in Neo4j."""

    def __init__(self, db: Neo4jDatabase) -> None:
        self._db = db

    def get_by_id(self, entity_id: str) -> EntityResponse | None:
        def _work(tx):
            rec = tx.run(graph_queries.FIND_ENTITY_BY_ID, entity_id=entity_id).single()
            if not rec:
                return None
            return decode_entity_node(rec["e"], rec["memory_count"])

        return self._db.execute_read(_work)

    def find_by_normalized_or_alias(self, normalized_name: str) -> EntityResponse | None:
        def _work(tx):
            rec = tx.run(
                graph_queries.FIND_ENTITY_BY_NORMALIZED_OR_ALIAS,
                normalized_name=normalized_name,
            ).single()
            if not rec:
                return None
            return decode_entity_node(rec["e"], rec["memory_count"])

        return self._db.execute_read(_work)

    def create(
        self,
        *,
        entity_id: str,
        canonical_name: str,
        normalized_name: str,
        entity_type: str,
        aliases: list[str],
        normalized_aliases: list[str],
        description: str | None,
        created_at: str,
    ) -> EntityResponse:
        def _work(tx):
            rec = tx.run(
                graph_queries.CREATE_ENTITY,
                entity_id=entity_id,
                canonical_name=canonical_name,
                normalized_name=normalized_name,
                entity_type=entity_type,
                aliases=aliases,
                normalized_aliases=normalized_aliases,
                description=description,
                created_at=created_at,
            ).single()
            return decode_entity_node(rec["e"], rec["memory_count"])

        return self._db.execute_write(_work)

    def list_entities(
        self,
        *,
        search: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[EntityResponse], int]:
        def _work(tx):
            count_rec = tx.run(graph_queries.COUNT_ENTITIES, search=search).single()
            total = int(count_rec["total"]) if count_rec else 0
            rows = tx.run(
                graph_queries.LIST_ENTITIES,
                search=search,
                limit=limit,
                offset=offset,
            )
            items = [decode_entity_node(r["e"], r["memory_count"]) for r in rows]
            return items, total

        return self._db.execute_read(_work)

    def dependency_exists(self, source_entity_id: str, target_entity_id: str) -> bool:
        def _work(tx):
            rec = tx.run(
                graph_queries.CHECK_DEPENDENCY_EXISTS,
                source_entity_id=source_entity_id,
                target_entity_id=target_entity_id,
            ).single()
            return bool(rec["exists"]) if rec else False

        return self._db.execute_read(_work)

    def add_alias(
        self, entity_id: str, alias: str, normalized_alias: str
    ) -> EntityResponse | None:
        def _work(tx):
            rec = tx.run(
                graph_queries.ADD_ENTITY_ALIAS,
                entity_id=entity_id,
                alias=alias,
                normalized_alias=normalized_alias,
            ).single()
            if not rec:
                return None
            return decode_entity_node(rec["e"], 0)

        return self._db.execute_write(_work)

    def create_dependency(
        self,
        *,
        source_entity_id: str,
        target_entity_id: str,
        relationship_type: str,
        description: str | None,
        created_at: str,
    ) -> DependencyItemResponse | None:
        def _work(tx):
            rec = tx.run(
                graph_queries.CREATE_ENTITY_DEPENDENCY,
                source_entity_id=source_entity_id,
                target_entity_id=target_entity_id,
                relationship_type=relationship_type,
                description=description,
                created_at=created_at,
            ).single()
            if not rec:
                return None
            return DependencyItemResponse(
                source_entity_id=rec["source_entity_id"],
                source_name=rec["source_name"],
                target_entity_id=rec["target_entity_id"],
                target_name=rec["target_name"],
                relationship_type=rec["relationship_type"],
                depth=1,
                description=rec["description"],
            )

        return self._db.execute_write(_work)

    def get_dependencies(self, entity_id: str) -> EntityDependenciesResponse | None:
        def _work(tx):
            entity_rec = tx.run(graph_queries.FIND_ENTITY_BY_ID, entity_id=entity_id).single()
            if not entity_rec:
                return None
            entity_name = entity_rec["e"]["canonical_name"]

            outgoing_rows = tx.run(graph_queries.GET_OUTGOING_DEPENDENCIES, entity_id=entity_id)
            incoming_rows = tx.run(graph_queries.GET_INCOMING_DEPENDENCIES, entity_id=entity_id)

            depends_on = [
                DependencyItemResponse(
                    source_entity_id=r["source_entity_id"],
                    source_name=r["source_name"],
                    target_entity_id=r["target_entity_id"],
                    target_name=r["target_name"],
                    relationship_type=r["relationship_type"],
                    depth=int(r["depth"]),
                    description=r["description"],
                )
                for r in outgoing_rows
            ]
            depended_by = [
                DependencyItemResponse(
                    source_entity_id=r["source_entity_id"],
                    source_name=r["source_name"],
                    target_entity_id=r["target_entity_id"],
                    target_name=r["target_name"],
                    relationship_type=r["relationship_type"],
                    depth=int(r["depth"]),
                    description=r["description"],
                )
                for r in incoming_rows
            ]
            return EntityDependenciesResponse(
                entity_id=entity_id,
                canonical_name=entity_name,
                depends_on=depends_on,
                depended_by=depended_by,
            )

        return self._db.execute_read(_work)
