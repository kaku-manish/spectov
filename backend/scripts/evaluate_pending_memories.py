"""Read-only Phase 4 CLI scanner for evaluating existing pending_review memories in Neo4j."""

import argparse
import json
from pathlib import Path
import sys

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from backend.config import load_settings
from backend.database.neo4j_db import Neo4jDatabase
from backend.repositories.conflict_repository import ConflictRepository
from backend.repositories.decision_repository import DecisionRepository
from backend.repositories.entity_repository import EntityRepository
from backend.repositories.memory_repository import MemoryRepository
from backend.repositories.source_repository import SourceRepository
from backend.services.policy_service import PolicyService
from backend.services.reasoning_service import ReasoningService


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Evaluate pending_review memories using Phase 4 reasoning (non-destructive dry-run by default)."
    )
    parser.add_argument("--limit", type=int, default=50, help="Maximum pending_review items to inspect")
    parser.add_argument("--json", action="store_true", help="Output structured JSON report")
    args = parser.parse_args()

    settings = load_settings()
    neo4j_db = Neo4jDatabase(
        uri=settings.neo4j_uri,
        username=settings.neo4j_username,
        password=settings.neo4j_password,
        database=settings.neo4j_database,
    )
    neo4j_db.initialize()
    try:
        status = neo4j_db.check_connection()
        if status.status.value != "connected":
            msg = f"Neo4j unavailable ({status.status.value}): {status.message}"
            if args.json:
                print(json.dumps({"error": msg, "total": 0, "items": []}, indent=2))
            else:
                print(msg)
            return 1

        reasoning = ReasoningService(
            policy_service=PolicyService(settings),
            memory_repo=MemoryRepository(neo4j_db),
            entity_repo=EntityRepository(neo4j_db),
            source_repo=SourceRepository(neo4j_db),
            conflict_repo=ConflictRepository(neo4j_db),
            decision_repo=DecisionRepository(neo4j_db),
        )
        res = reasoning.evaluate_pending_memories(limit=args.limit)
        if args.json:
            print(res.model_dump_json(indent=2))
            return 0

        print(f"Pending review items scanned: {len(res.items)} (total in graph: {res.total})")
        for item in res.items:
            m = item.memory
            d = item.decision
            print(
                f" - {m.memory_id} | {m.entity}.{m.property}={m.value} -> "
                f"{d.recommended_action.value} ({d.conflict_type.value}) "
                f"[conf={d.confidence.confidence_score:.2f} {d.confidence.strength_band}]"
            )
        return 0
    finally:
        neo4j_db.close()


if __name__ == "__main__":
    raise SystemExit(main())
