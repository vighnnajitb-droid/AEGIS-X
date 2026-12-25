"""Optional Neo4j temporal and relationship graph client interface."""

from dataclasses import dataclass
from typing import Any

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class GraphServiceStatus:
    """Connection status for Neo4j graph store."""

    configured: bool
    connected: bool
    uri: str
    detail: str


class Neo4jClient:
    """Interface for Neo4j graph intelligence operations (optional in Phase 0)."""

    def __init__(self, uri: str, username: str, password: str) -> None:
        self.uri = uri
        self.username = username
        self.password = password
        self._driver: Any = None

    def is_configured(self) -> bool:
        return bool(self.uri and self.password)

    async def check_status(self) -> GraphServiceStatus:
        """Check whether Neo4j driver and server are reachable without failing startup."""
        if not self.is_configured():
            return GraphServiceStatus(
                configured=False,
                connected=False,
                uri=self.uri,
                detail="Neo4j credentials not configured; optional in Phase 0.",
            )
        try:
            from neo4j import AsyncGraphDatabase  # type: ignore[import-not-found]
        except ImportError:
            return GraphServiceStatus(
                configured=True,
                connected=False,
                uri=self.uri,
                detail="neo4j Python driver not installed.",
            )

        try:
            driver = AsyncGraphDatabase.driver(
                self.uri, auth=(self.username, self.password)
            )
            await driver.verify_connectivity()
            await driver.close()
            return GraphServiceStatus(
                configured=True,
                connected=True,
                uri=self.uri,
                detail="Connected to Neo4j.",
            )
        except Exception as exc:
            logger.debug("Neo4j unavailable: %s", exc)
            return GraphServiceStatus(
                configured=True,
                connected=False,
                uri=self.uri,
                detail=f"Neo4j unreachable: {exc}",
            )


def get_neo4j_client() -> Neo4jClient:
    """Factory returning a Neo4jClient configured from settings."""
    settings = get_settings()
    return Neo4jClient(
        uri=settings.neo4j_uri,
        username=settings.neo4j_username,
        password=settings.neo4j_password,
    )
