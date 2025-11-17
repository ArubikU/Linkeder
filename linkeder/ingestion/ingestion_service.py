"""
Ingestion service for fetching and storing LinkedIn data
"""

import asyncio
from datetime import datetime
from typing import List, Optional

from linkeder.core.data_store import data_store, Application
from linkeder.core.logger import logger
from linkeder.ingestion.linkedin_client import LinkedInClient


class IngestionService:
    """Service for ingesting LinkedIn job application data"""
    
    def __init__(self):
        """Initialize ingestion service"""
        self.client = LinkedInClient()
    
    async def sync_applications(self) -> int:
        """
        Sync job applications from LinkedIn to database
        
        Returns:
            Number of applications synced
        """
        logger.info("Starting application sync...")
        
        async with self.client:
            # Login to LinkedIn
            await self.client.login()
            
            # Fetch applications
            applications_data = await self.client.get_applications()
            
            # Store in database
            count = 0
            session = data_store.get_session()
            
            try:
                for app_data in applications_data:
                    # Check if application already exists
                    existing = session.query(Application).filter_by(
                        job_id=app_data.get('job_id')
                    ).first()
                    
                    if existing:
                        # Update existing application
                        for key, value in app_data.items():
                            setattr(existing, key, value)
                        existing.last_updated = datetime.utcnow()
                        logger.debug(f"Updated application: {existing.title}")
                    else:
                        # Create new application
                        application = Application(**app_data)
                        session.add(application)
                        logger.debug(f"Added new application: {application.title}")
                    
                    count += 1
                
                session.commit()
                logger.info(f"Synced {count} applications")
                
            except Exception as e:
                session.rollback()
                logger.error(f"Failed to sync applications: {e}")
                raise
            finally:
                session.close()
            
            return count
    
    async def discover_opportunities(
        self,
        keywords: str,
        location: str = '',
        limit: int = 100
    ) -> int:
        """
        Discover new job opportunities
        
        Args:
            keywords: Search keywords
            location: Job location
            limit: Maximum number of results
            
        Returns:
            Number of opportunities discovered
        """
        logger.info(f"Discovering opportunities: {keywords}")
        
        async with self.client:
            await self.client.login()
            
            # Search jobs
            jobs_data = await self.client.search_jobs(keywords, location, limit)
            
            # Store opportunities (implementation similar to sync_applications)
            # This would use the Opportunity model
            
            return len(jobs_data)
    
    def export_applications_csv(self, output_path: str = './data/applications.csv'):
        """
        Export applications to CSV
        
        Args:
            output_path: Path to output CSV file
        """
        data_store.export_to_csv('applications', output_path)
        logger.info(f"Exported applications to {output_path}")


# Convenience function
async def sync_applications() -> int:
    """Sync applications from LinkedIn"""
    service = IngestionService()
    return await service.sync_applications()
