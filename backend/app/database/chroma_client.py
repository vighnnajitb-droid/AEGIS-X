"""Optional ChromaDB semantic vector store client interface."""

from dataclasses import dataclass

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class VectorServiceStatus:
    """Connection status for ChromaDB vector intelligence store."""

    configured: bool
    connected: bool
    endpoint: str
    detail: str


class ChromaClient:
    """Interface for ChromaDB semantic retrieval (optional in Phase 0)."""

    def __init__(self, host: str, port: int, persist_dir: str) -> None:
        self.host = host
        self.port = port
        self.persist_dir = persist_dir

    async def check_status(self) -> VectorServiceStatus:
        """Verify ChromaDB availability without blocking application startup."""
        endpoint = f"{self.host}:{self.port}"
        try:
            import chromadb  # type: ignore[import-not-found]
        except ImportError:
            return VectorServiceStatus(
                configured=bool(self.host),
                connected=False,
                endpoint=endpoint,
                detail="chromadb package not installed; optional in Phase 0.",
            )

        try:
            client = chromadb.HttpClient(host=self.host, port=self.port)
            client.heartbeat()
            return VectorServiceStatus(
                configured=True,
                connected=True,
                endpoint=endpoint,
                detail="Connected to ChromaDB.",
            )
        except Exception as exc:
            logger.debug("ChromaDB unavailable: %s", exc)
            return VectorServiceStatus(
                configured=True,
                connected=False,
                endpoint=endpoint,
                detail=f"ChromaDB unreachable: {exc}",
            )


def get_chroma_client() -> ChromaClient:
    """Factory returning a ChromaClient configured from settings."""
    settings = get_settings()
    return ChromaClient(
        host=settings.chroma_host,
        port=settings.chroma_port,
        persist_dir=settings.chroma_persist_dir,
    )
