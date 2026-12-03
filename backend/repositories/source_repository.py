"""Neo4j repository for provenance Source nodes."""

from backend.database import graph_queries
from backend.database.neo4j_db import Neo4jDatabase
from backend.models.source import SourceResponse
from backend.repositories._decoders import decode_source_node


class SourceRepository:
    """Data access layer for Source provenance nodes in Neo4j."""

    def __init__(self, db: Neo4jDatabase) -> None:
        self._db = db

    def get_by_id(self, source_id: str) -> SourceResponse | None:
        def _work(tx):
            rec = tx.run(graph_queries.FIND_SOURCE_BY_ID, source_id=source_id).single()
            if not rec:
                return None
            return decode_source_node(rec["s"], rec["memory_count"])

        return self._db.execute_read(_work)

    def create(
        self,
        *,
        source_id: str,
        source_name: str,
        source_type: str,
        reliability_score: float | None,
        verified: bool,
        description: str | None,
        created_at: str,
    ) -> SourceResponse:
        def _work(tx):
            rec = tx.run(
                graph_queries.CREATE_SOURCE,
                source_id=source_id,
                source_name=source_name,
                source_type=source_type,
                reliability_score=reliability_score,
                verified=verified,
                description=description,
                created_at=created_at,
            ).single()
            return decode_source_node(rec["s"], rec["memory_count"])

        return self._db.execute_write(_work)

    def list_sources(self) -> list[SourceResponse]:
        def _work(tx):
            rows = tx.run(graph_queries.LIST_SOURCES)
            return [decode_source_node(r["s"], r["memory_count"]) for r in rows]

        return self._db.execute_read(_work)
