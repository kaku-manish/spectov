"""Neo4j graph database connection and transaction manager."""

import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any, TypeVar
from urllib.parse import urlparse

from neo4j import Driver, GraphDatabase, ManagedTransaction, Session
from neo4j.exceptions import (
    AuthError,
    ConfigurationError as Neo4jConfigurationError,
    Neo4jError,
    ServiceUnavailable,
)

from backend.models.status import ServiceStatusEnum, ServiceStatusResponse
from backend.utils.exceptions import ServiceUnavailableError
from backend.utils.logger import get_logger
from backend.utils.status_helpers import (
    build_service_status,
    elapsed_ms,
    sanitize_error_message,
)

logger = get_logger("neo4j")

T = TypeVar("T")

_TRUSTSTORE_INJECTED = False


def _ensure_os_truststore() -> None:
    """Inject OS trust store into ssl once so Windows TLS verification works for Neo4j AuraDB."""
    global _TRUSTSTORE_INJECTED
    if _TRUSTSTORE_INJECTED:
        return
    try:
        import truststore

        truststore.inject_into_ssl()
    except Exception:
        pass
    finally:
        _TRUSTSTORE_INJECTED = True


class Neo4jDatabase:
    """Manages the Neo4j driver lifecycle, health verification, and managed transactions."""

    def __init__(
        self,
        uri: str | None,
        username: str = "neo4j",
        password: str | None = None,
        database: str | None = None,
        connection_timeout: float = 5.0,
    ) -> None:
        self._uri = uri.strip() if uri and uri.strip() else None
        self._username = username.strip() if username and username.strip() else "neo4j"
        self._password = password.strip() if password and password.strip() else None
        self._database = database.strip() if database and database.strip() else None
        self._connection_timeout = connection_timeout
        self._driver: Driver | None = None
        self._init_error: str | None = None

    @property
    def is_configured(self) -> bool:
        """Return True when URI, username, and password are all configured."""
        return bool(self._uri and self._username and self._password)

    @property
    def database_name(self) -> str | None:
        """Return target Neo4j database name (None uses driver home database)."""
        return self._database

    def _safe_host_label(self) -> str | None:
        if not self._uri:
            return None
        parsed = urlparse(self._uri)
        return parsed.hostname or self._uri

    def _redaction_secrets(self) -> list[str]:
        """Collect credentials, full URIs, and remote hostnames to mask in error strings."""
        candidates: list[str] = []
        for item in (self._password, self._uri):
            if item:
                candidates.append(item)
        if self._uri:
            parsed = urlparse(self._uri)
            for host_part in (parsed.netloc, parsed.hostname):
                if host_part and host_part not in candidates:
                    candidates.append(host_part)
        return candidates

    def initialize(self) -> None:
        """Create the Neo4j driver if credentials are configured."""
        if not self.is_configured:
            logger.info("Neo4j credentials not configured; skipping driver initialization")
            return

        if self._driver is not None:
            return

        try:
            _ensure_os_truststore()
            self._driver = GraphDatabase.driver(
                self._uri,  # type: ignore[arg-type]
                auth=(self._username, self._password),  # type: ignore[arg-type]
                connection_timeout=self._connection_timeout,
                max_transaction_retry_time=4.0,
            )
            self._init_error = None
            logger.info(
                "Neo4j driver initialized",
                extra={
                    "service": "neo4j",
                    "host": self._safe_host_label(),
                    "database": self._database or "default",
                },
            )
        except (Neo4jConfigurationError, ValueError, Exception) as exc:
            self._driver = None
            self._init_error = sanitize_error_message(str(exc), secrets=self._redaction_secrets())
            logger.warning(
                "Neo4j driver initialization failed",
                extra={"service": "neo4j", "error": self._init_error},
            )

    def close(self) -> None:
        """Close the Neo4j driver cleanly on application shutdown."""
        if self._driver is not None:
            try:
                self._driver.close()
                logger.info("Neo4j driver closed", extra={"service": "neo4j"})
            except Exception as exc:
                logger.warning(
                    "Error while closing Neo4j driver",
                    extra={"service": "neo4j", "error": sanitize_error_message(str(exc))},
                )
            finally:
                self._driver = None

    def _require_driver(self) -> Driver:
        if not self.is_configured:
            raise ServiceUnavailableError(
                "Neo4j is not configured. Configure NEO4J_URI, NEO4J_USERNAME, and NEO4J_PASSWORD."
            )
        if self._driver is None:
            self.initialize()
        if self._driver is None:
            raise ServiceUnavailableError(
                self._init_error or "Neo4j driver could not be initialized."
            )
        return self._driver

    @contextmanager
    def session(self) -> Iterator[Session]:
        """Open a Neo4j session bound to the configured database."""
        driver = self._require_driver()
        with driver.session(database=self._database) as db_session:
            yield db_session

    def execute_read(
        self,
        work: Callable[..., T],
        *args: Any,
        **kwargs: Any,
    ) -> T:
        """Execute a read unit of work inside a managed Neo4j read transaction."""
        secrets = self._redaction_secrets()
        try:
            with self.session() as db_session:
                return db_session.execute_read(work, *args, **kwargs)
        except ServiceUnavailableError:
            raise
        except AuthError as exc:
            raise ServiceUnavailableError("Neo4j authentication failed.") from exc
        except (ServiceUnavailable, TimeoutError, OSError, ConnectionError) as exc:
            raise ServiceUnavailableError(
                f"Neo4j instance is unreachable: {sanitize_error_message(str(exc), secrets=secrets)}"
            ) from exc
        except Neo4jError as exc:
            raise RuntimeError(
                f"Neo4j query error: {sanitize_error_message(str(exc), secrets=secrets)}"
            ) from exc

    def execute_write(
        self,
        work: Callable[..., T],
        *args: Any,
        **kwargs: Any,
    ) -> T:
        """Execute a write unit of work inside an atomic Neo4j write transaction."""
        secrets = self._redaction_secrets()
        try:
            with self.session() as db_session:
                return db_session.execute_write(work, *args, **kwargs)
        except ServiceUnavailableError:
            raise
        except AuthError as exc:
            raise ServiceUnavailableError("Neo4j authentication failed.") from exc
        except (ServiceUnavailable, TimeoutError, OSError, ConnectionError) as exc:
            raise ServiceUnavailableError(
                f"Neo4j instance is unreachable: {sanitize_error_message(str(exc), secrets=secrets)}"
            ) from exc
        except Neo4jError as exc:
            raise RuntimeError(
                f"Neo4j transaction error: {sanitize_error_message(str(exc), secrets=secrets)}"
            ) from exc

    def run_schema_statement(self, cypher: str) -> None:
        """Execute a single DDL constraint/index statement safely."""
        driver = self._require_driver()
        with driver.session(database=self._database) as db_session:
            db_session.run(cypher).consume()

    def check_connection(self) -> ServiceStatusResponse:
        """Verify Neo4j connectivity using driver verification and RETURN 1."""
        if not self.is_configured:
            return build_service_status(
                service="neo4j",
                display_name="Neo4j Graph Database",
                status=ServiceStatusEnum.NOT_CONFIGURED,
                configured=False,
                available=False,
                message="Neo4j connection is not configured.",
                error="Set NEO4J_URI, NEO4J_USERNAME, and NEO4J_PASSWORD in backend/.env.",
            )

        secrets = self._redaction_secrets()
        safe_details = {"host": self._safe_host_label(), "database": self._database or "default"}

        if self._driver is None:
            self.initialize()

        if self._driver is None:
            return build_service_status(
                service="neo4j",
                display_name="Neo4j Graph Database",
                status=ServiceStatusEnum.ERROR,
                configured=True,
                available=False,
                message="Neo4j configuration is invalid.",
                error=self._init_error or "Invalid Neo4j URI or driver configuration.",
                details=safe_details,
            )

        start = time.perf_counter()
        try:
            self._driver.verify_connectivity()
            with self._driver.session(database=self._database) as session:
                record = session.run("RETURN 1 AS ok").single()
            if not record or record.get("ok") != 1:
                raise RuntimeError("Neo4j health query returned an unexpected result.")

            latency = elapsed_ms(start)
            logger.info(
                "Neo4j connectivity check succeeded",
                extra={"service": "neo4j", "latency_ms": latency},
            )
            return build_service_status(
                service="neo4j",
                display_name="Neo4j Graph Database",
                status=ServiceStatusEnum.CONNECTED,
                configured=True,
                available=True,
                latency_ms=latency,
                message="Connected to Neo4j database.",
                details=safe_details,
            )
        except AuthError:
            latency = elapsed_ms(start)
            logger.warning("Neo4j authentication failed", extra={"service": "neo4j"})
            return build_service_status(
                service="neo4j",
                display_name="Neo4j Graph Database",
                status=ServiceStatusEnum.ERROR,
                configured=True,
                available=False,
                latency_ms=latency,
                message="Neo4j authentication failed.",
                error="Invalid Neo4j username or password.",
                details=safe_details,
            )
        except (ServiceUnavailable, TimeoutError, OSError, ConnectionError) as exc:
            latency = elapsed_ms(start)
            error_msg = sanitize_error_message(str(exc), secrets=secrets)
            logger.warning(
                "Neo4j instance unavailable",
                extra={"service": "neo4j", "error": error_msg},
            )
            return build_service_status(
                service="neo4j",
                display_name="Neo4j Graph Database",
                status=ServiceStatusEnum.DISCONNECTED,
                configured=True,
                available=False,
                latency_ms=latency,
                message="Neo4j instance is unreachable.",
                error=f"Unable to reach Neo4j server: {error_msg}",
                details=safe_details,
            )
        except (Neo4jConfigurationError, ValueError) as exc:
            latency = elapsed_ms(start)
            error_msg = sanitize_error_message(str(exc), secrets=secrets)
            logger.warning(
                "Neo4j configuration error",
                extra={"service": "neo4j", "error": error_msg},
            )
            return build_service_status(
                service="neo4j",
                display_name="Neo4j Graph Database",
                status=ServiceStatusEnum.ERROR,
                configured=True,
                available=False,
                latency_ms=latency,
                message="Invalid Neo4j connection configuration.",
                error=error_msg,
                details=safe_details,
            )
        except (Neo4jError, Exception) as exc:
            latency = elapsed_ms(start)
            error_msg = sanitize_error_message(str(exc), secrets=secrets)
            logger.error(
                "Unexpected Neo4j health check error",
                extra={"service": "neo4j", "error": error_msg},
            )
            return build_service_status(
                service="neo4j",
                display_name="Neo4j Graph Database",
                status=ServiceStatusEnum.ERROR,
                configured=True,
                available=False,
                latency_ms=latency,
                message="Neo4j connectivity check failed.",
                error=error_msg,
                details=safe_details,
            )
