"""
Contact mapping and discovery module
"""

from typing import List, Dict, Optional
from datetime import datetime

from linkeder.core.config import config
from linkeder.core.data_store import data_store, Application, Contact
from linkeder.core.logger import logger
from linkeder.ingestion.linkedin_client import LinkedInClient


class ContactMapper:
    """Service for discovering and mapping professional contacts"""
    
    def __init__(self):
        """Initialize contact mapper"""
        self.target_roles = config.get('contacts.target_roles', [
            'Recruiter', 'HR Partner', 'Talent Acquisition', 'Hiring Manager'
        ])
        self.max_per_company = config.get('contacts.max_contacts_per_company', 5)
    
    async def discover_contacts_for_applications(self) -> int:
        """
        Discover recruiters and hiring managers for companies where user applied
        
        Returns:
            Number of contacts discovered
        """
        logger.info("Discovering contacts for applications...")
        
        session = data_store.get_session()
        try:
            # Get unique companies from applications
            applications = session.query(Application).all()
            companies = list(set([app.company for app in applications if app.company]))
            
            if not companies:
                logger.warning("No companies found in applications")
                return 0
            
            logger.info(f"Searching contacts at {len(companies)} companies")
            
            # Search for contacts at each company
            client = LinkedInClient()
            async with client:
                await client.login()
                
                total_contacts = 0
                for company in companies[:10]:  # Limit to first 10 companies
                    contacts = await self._search_company_contacts(client, company)
                    
                    # Store contacts
                    for contact_data in contacts[:self.max_per_company]:
                        existing = session.query(Contact).filter_by(
                            linkedin_id=contact_data.get('linkedin_id', '')
                        ).first()
                        
                        if not existing:
                            contact = Contact(**contact_data)
                            session.add(contact)
                            total_contacts += 1
                
                session.commit()
                logger.info(f"Discovered {total_contacts} new contacts")
                return total_contacts
                
        except Exception as e:
            session.rollback()
            logger.error(f"Failed to discover contacts: {e}")
            raise
        finally:
            session.close()
    
    async def _search_company_contacts(
        self,
        client: LinkedInClient,
        company: str
    ) -> List[Dict]:
        """
        Search for contacts at a specific company
        
        Args:
            client: LinkedIn client instance
            company: Company name
            
        Returns:
            List of contact data dictionaries
        """
        contacts = []
        
        try:
            # Search for people at company with target roles
            for role in self.target_roles:
                search_query = f"{role} at {company}"
                
                # Note: LinkedIn people search requires additional implementation
                # This is a placeholder for the actual search logic
                # In practice, you'd navigate to people search and parse results
                
                logger.debug(f"Searching: {search_query}")
                
                # Placeholder - would need actual implementation
                # results = await client.search_people(search_query)
                
        except Exception as e:
            logger.warning(f"Failed to search contacts at {company}: {e}")
        
        return contacts
    
    def get_contacts_by_company(self, company: str) -> List[Dict]:
        """
        Get all discovered contacts for a company
        
        Args:
            company: Company name
            
        Returns:
            List of contacts
        """
        session = data_store.get_session()
        try:
            contacts = session.query(Contact).filter_by(company=company).all()
            
            return [{
                'id': c.id,
                'name': c.name,
                'role': c.role,
                'company': c.company,
                'connection_level': c.connection_level,
                'profile_url': c.profile_url
            } for c in contacts]
            
        finally:
            session.close()
    
    def get_all_contacts(self) -> List[Dict]:
        """
        Get all discovered contacts
        
        Returns:
            List of all contacts
        """
        session = data_store.get_session()
        try:
            contacts = session.query(Contact).all()
            
            return [{
                'id': c.id,
                'name': c.name,
                'role': c.role,
                'company': c.company,
                'connection_level': c.connection_level,
                'profile_url': c.profile_url,
                'added_date': c.added_date
            } for c in contacts]
            
        finally:
            session.close()
    
    def generate_networking_message(
        self,
        contact_name: str,
        company: str,
        role: str,
        job_title: Optional[str] = None
    ) -> str:
        """
        Generate a networking message template
        
        Args:
            contact_name: Contact's name
            company: Company name
            role: Contact's role
            job_title: Specific job title if applicable
            
        Returns:
            Message template
        """
        if job_title:
            message = f"""Hi {contact_name},

I noticed you work as a {role} at {company}. I recently applied for the {job_title} position and I'm very excited about the opportunity to contribute to your team.

I'd love to learn more about the role and {company}'s culture. Would you be open to a brief conversation?

Thank you for your time!

Best regards"""
        else:
            message = f"""Hi {contact_name},

I'm reaching out because I'm very interested in opportunities at {company}. I see you work as a {role} there.

I'd appreciate any insights you could share about working at {company} and current openings that might be a good fit.

Thank you!

Best regards"""
        
        return message
