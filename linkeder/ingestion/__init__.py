"""Ingestion module initialization"""

from linkeder.ingestion.linkedin_client import LinkedInClient
from linkeder.ingestion.ingestion_service import IngestionService, sync_applications

__all__ = ["LinkedInClient", "IngestionService", "sync_applications"]
