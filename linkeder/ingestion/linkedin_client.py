"""
LinkedIn client for web scraping and API interactions
"""

import asyncio
import json
from datetime import datetime
from typing import Dict, List, Optional

from playwright.async_api import async_playwright, Browser, Page, Playwright
from bs4 import BeautifulSoup

from linkeder.core.config import config
from linkeder.core.logger import logger


class LinkedInClient:
    """LinkedIn automation client using Playwright"""
    
    def __init__(self):
        """Initialize LinkedIn client"""
        self.playwright: Optional[Playwright] = None
        self.browser: Optional[Browser] = None
        self.page: Optional[Page] = None
        self.is_authenticated = False
    
    async def __aenter__(self):
        """Async context manager entry"""
        await self.start()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        await self.close()
    
    async def start(self):
        """Start browser and initialize session"""
        self.playwright = await async_playwright().start()
        
        browser_type = config.browser_type
        headless = config.headless
        
        logger.info(f"Starting {browser_type} browser (headless={headless})")
        
        if browser_type == 'chromium':
            self.browser = await self.playwright.chromium.launch(headless=headless)
        elif browser_type == 'firefox':
            self.browser = await self.playwright.firefox.launch(headless=headless)
        elif browser_type == 'webkit':
            self.browser = await self.playwright.webkit.launch(headless=headless)
        else:
            raise ValueError(f"Unsupported browser type: {browser_type}")
        
        self.page = await self.browser.new_page()
        logger.info("Browser started successfully")
    
    async def close(self):
        """Close browser and cleanup"""
        if self.page:
            await self.page.close()
        if self.browser:
            await self.browser.close()
        if self.playwright:
            await self.playwright.stop()
        logger.info("Browser closed")
    
    async def login(self, email: Optional[str] = None, password: Optional[str] = None):
        """
        Login to LinkedIn
        
        Args:
            email: LinkedIn email (uses config if not provided)
            password: LinkedIn password (uses config if not provided)
        """
        if not self.page:
            raise RuntimeError("Browser not started. Call start() first.")
        
        email = email or config.linkedin_email
        password = password or config.linkedin_password
        
        if not email or not password:
            raise ValueError("LinkedIn credentials not provided")
        
        logger.info("Logging in to LinkedIn...")
        
        try:
            # Navigate to LinkedIn login page
            await self.page.goto('https://www.linkedin.com/login', wait_until='networkidle')
            
            # Fill in credentials
            await self.page.fill('input[name="session_key"]', email)
            await self.page.fill('input[name="session_password"]', password)
            
            # Click login button
            await self.page.click('button[type="submit"]')
            
            # Wait for navigation
            await self.page.wait_for_url('https://www.linkedin.com/feed/**', timeout=30000)
            
            self.is_authenticated = True
            logger.info("Successfully logged in to LinkedIn")
            
        except Exception as e:
            logger.error(f"Login failed: {e}")
            raise
    
    async def get_applications(self) -> List[Dict]:
        """
        Scrape user's job applications from LinkedIn (all tabs: Saved, Active, Applied, Archived)
        
        Returns:
            List of application data dictionaries
        """
        if not self.is_authenticated:
            raise RuntimeError("Not authenticated. Call login() first.")
        
        logger.info("Fetching job applications...")
        applications = []
        
        # Define tabs to scrape (based on actual LinkedIn structure)
        # Map tab names to proper status values
        tabs_to_scrape = [
            ('Guardado', 'saved'),
            ('En curso', 'interview'),  # "En curso" típicamente significa en proceso de entrevista
            ('Solicitados', 'applied'),
            ('Archivado', 'rejected')  # "Archivado" típicamente significa rechazado o descartado
        ]
        
        try:
            # Navigate to main jobs page once
            base_url = 'https://www.linkedin.com/my-items/saved-jobs/'
            await self.page.goto(base_url, wait_until='networkidle')
            await asyncio.sleep(3)
            
            for tab_name, status_tag in tabs_to_scrape:
                logger.info(f"Scraping tab: {tab_name}")
                
                # Click on the tab button (LinkedIn carga contenido dinámicamente, no recarga página)
                try:
                    tab_button = await self.page.query_selector(f'button:has-text("{tab_name}")')
                    if tab_button:
                        await tab_button.click()
                        await asyncio.sleep(3)  # Esperar a que cargue el contenido
                    else:
                        logger.warning(f"No se encontró el botón del tab {tab_name}")
                        continue
                except Exception as e:
                    logger.warning(f"Error al hacer clic en tab {tab_name}: {e}")
                    continue
                
                # Obtener contenido para determinar número de páginas
                content = await self.page.content()
                soup = BeautifulSoup(content, 'lxml')
                
                # Buscar botones de paginación para determinar cuántas páginas hay
                pagination_buttons = soup.select('.artdeco-pagination__indicator--number button')
                max_pages = len(pagination_buttons) if pagination_buttons else 1
                logger.info(f"Total de páginas en {tab_name}: {max_pages}")
                
                # Limitar a 5 páginas máximo
                max_pages = min(max_pages, 5)
                
                for page_num in range(1, max_pages + 1):
                    logger.info(f"Procesando página {page_num} de {max_pages} en tab {tab_name}")
                    
                    # Si no estamos en la página 1, hacer clic en el botón de página correspondiente
                    if page_num > 1:
                        try:
                            page_button_selector = f'li[data-test-pagination-page-btn="{page_num}"] button'
                            page_button = await self.page.query_selector(page_button_selector)
                            if page_button:
                                await page_button.click()
                                await asyncio.sleep(2)
                            else:
                                logger.warning(f"No se encontró botón para página {page_num}")
                                break
                        except Exception as e:
                            logger.warning(f"Error al navegar a página {page_num}: {e}")
                            break
                    
                    # Obtener contenido actualizado
                    content = await self.page.content()
                    soup = BeautifulSoup(content, 'lxml')
                    
                    # Parse job cards usando estructura real de LinkedIn
                    job_cards = soup.find_all('div', {'data-chameleon-result-urn': True})
                    
                    if not job_cards:
                        logger.info(f"No se encontraron ofertas en página {page_num} de {tab_name}")
                        break
                    
                    logger.info(f"Encontradas {len(job_cards)} ofertas en página {page_num}")
                    
                    for idx, card in enumerate(job_cards):
                        try:
                            app_data = self._parse_job_card(card, status_tag)
                            if app_data:
                                # Evitar duplicados
                                if not any(app['job_id'] == app_data['job_id'] for app in applications):
                                    # Obtener descripción completa si tiene URL
                                    if app_data.get('url'):
                                        logger.info(f"Obteniendo descripción {idx+1}/{len(job_cards)}: {app_data['title'][:50]}...")
                                        job_details = await self._fetch_job_description(app_data['url'])
                                        app_data.update(job_details)
                                        await asyncio.sleep(1)  # Evitar sobrecarga
                                    
                                    applications.append(app_data)
                        except Exception as e:
                            logger.warning(f"Error al parsear tarjeta de empleo: {e}")
                            continue
            
            logger.info(f"Found {len(applications)} total applications across all tabs")
            return applications
            
        except Exception as e:
            logger.error(f"Failed to fetch applications: {e}")
            raise
    
    async def _fetch_job_description(self, job_url: str) -> Dict[str, str]:
        """
        Fetch full job description by opening the job page
        
        Args:
            job_url: URL of the job posting
            
        Returns:
            Dictionary with description, requirements, skills, seniority
        """
        result = {
            'description': '',
            'requirements': '',
            'skills': '',
            'seniority': ''
        }
        
        try:
            # Abrir la página de la oferta en una nueva tab
            page = await self.browser.new_page()
            await page.goto(job_url, wait_until='domcontentloaded', timeout=15000)
            await asyncio.sleep(2)
            
            # Obtener el contenido HTML
            content = await page.content()
            soup = BeautifulSoup(content, 'lxml')
            
            # Extraer descripción del trabajo
            # LinkedIn usa diferentes selectores dependiendo del tipo de página
            desc_selectors = [
                'div#job-details',
                'div.jobs-box__html-content',
                'div.description__text',
                'div.show-more-less-html__markup',
                'div.jobs-description__content',
                'article.jobs-description'
            ]
            
            description_text = ''
            for selector in desc_selectors:
                desc_elem = soup.select_one(selector)
                if desc_elem:
                    description_text = desc_elem.get_text(separator='\n', strip=True)
                    break
            
            if description_text:
                result['description'] = description_text[:5000]  # Limitar a 5000 caracteres
                
                # Intentar extraer seniority level
                seniority_keywords = ['junior', 'senior', 'mid-level', 'lead', 'principal', 'staff']
                desc_lower = description_text.lower()
                for keyword in seniority_keywords:
                    if keyword in desc_lower:
                        result['seniority'] = keyword.capitalize()
                        break
            
            await page.close()
            logger.debug(f"Fetched description for {job_url} ({len(result['description'])} chars)")
            
        except Exception as e:
            logger.warning(f"Failed to fetch job description from {job_url}: {e}")
            if 'page' in locals():
                await page.close()
        
        return result
    
    def _parse_job_card(self, card, status: str = 'applied') -> Optional[Dict]:
        """
        Parse job card HTML to extract application data (updated for actual LinkedIn structure)
        
        Args:
            card: BeautifulSoup tag for job card
            status: Job status (saved, active, applied, archived)
            
        Returns:
            Application data dictionary or None
        """
        try:
            # Extract job URN (unique identifier)
            job_urn = card.get('data-chameleon-result-urn', '')
            job_id = job_urn.split(':')[-1] if job_urn else ''
            
            if not job_id:
                return None
            
            # Extract job title (with actual class names from piece1.html)
            title_elem = card.find('a', {'class': 'snmTdJdvsTJqNCAysVtfjHoYqRrN'})
            if not title_elem:
                return None
            
            title = title_elem.get_text(strip=True)
            # Remove "Verificado" suffix if present
            title = title.replace(', Verificado', '').strip()
            
            # Extract URL
            url = title_elem.get('href', '')
            if url and not url.startswith('http'):
                url = f"https://www.linkedin.com{url}"
            
            # Extract company name
            company_elem = card.find('div', {'class': 'BZaUUsZSFlSpMdSQncGELVmXTHfejvkv'})
            company = company_elem.get_text(strip=True) if company_elem else ''
            
            # Extract location
            location_elem = card.find('div', {'class': 'AmOmvGeSekmtixRgQMDfMulCUlsfdBk'})
            location = location_elem.get_text(strip=True) if location_elem else ''
            
            # Extract time info (when applied/viewed)
            time_elem = card.find('span', {'class': 'yHKXoMKuvHKfEWmnjXsAsKDydGVSjhEg'})
            time_text = time_elem.get_text(strip=True) if time_elem else ''
            
            # Determinar el status final basado en el tab y si fue vista
            # Si hay evidencia de que la aplicación fue vista, cambiar status a "viewed"
            final_status = status
            if 'vista' in time_text.lower() or 'descargado' in time_text.lower():
                final_status = 'viewed'
            
            return {
                'job_id': job_id,
                'title': title,
                'company': company,
                'location': location,
                'url': url,
                'applied_date': datetime.utcnow(),  # Could parse time_text for actual date
                'status': final_status,
                'description': '',  # Would need to visit job page for full description
                'requirements': '',
                'skills': '',
                'seniority': ''
            }
        except Exception as e:
            logger.warning(f"Error parsing job card: {e}")
            return None
    
    async def search_jobs(self, keywords: str, location: str = '', limit: int = 100) -> List[Dict]:
        """
        Search for jobs on LinkedIn
        
        Args:
            keywords: Search keywords
            location: Job location
            limit: Maximum number of results
            
        Returns:
            List of job data dictionaries
        """
        if not self.is_authenticated:
            raise RuntimeError("Not authenticated. Call login() first.")
        
        logger.info(f"Searching jobs: '{keywords}' in '{location}'")
        jobs = []
        
        try:
            # Build search URL
            search_url = f"https://www.linkedin.com/jobs/search/?keywords={keywords}"
            if location:
                search_url += f"&location={location}"
            
            await self.page.goto(search_url, wait_until='networkidle')
            await asyncio.sleep(2)
            
            # Scroll and load more results
            scroll_count = min(limit // 25, 10)
            for _ in range(scroll_count):
                await self.page.evaluate('window.scrollTo(0, document.body.scrollHeight)')
                await asyncio.sleep(1)
            
            # Parse results
            content = await self.page.content()
            soup = BeautifulSoup(content, 'lxml')
            
            job_cards = soup.find_all('div', {'class': 'base-card'})[:limit]
            
            for card in job_cards:
                try:
                    job_data = self._parse_search_result(card)
                    if job_data:
                        jobs.append(job_data)
                except Exception as e:
                    logger.warning(f"Failed to parse job: {e}")
                    continue
            
            logger.info(f"Found {len(jobs)} jobs")
            return jobs
            
        except Exception as e:
            logger.error(f"Job search failed: {e}")
            raise
    
    def _parse_search_result(self, card) -> Optional[Dict]:
        """Parse job search result card"""
        try:
            title_elem = card.find('h3', {'class': 'base-search-card__title'})
            company_elem = card.find('h4', {'class': 'base-search-card__subtitle'})
            location_elem = card.find('span', {'class': 'job-search-card__location'})
            link_elem = card.find('a', {'class': 'base-card__full-link'})
            
            if not title_elem:
                return None
            
            return {
                'title': title_elem.text.strip() if title_elem else '',
                'company': company_elem.text.strip() if company_elem else '',
                'location': location_elem.text.strip() if location_elem else '',
                'url': link_elem.get('href', '') if link_elem else '',
                'job_id': link_elem.get('href', '').split('/')[-1] if link_elem else ''
            }
        except Exception as e:
            logger.warning(f"Error parsing search result: {e}")
            return None
