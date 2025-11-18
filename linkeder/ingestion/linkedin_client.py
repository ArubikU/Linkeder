"""
LinkedIn client for web scraping and API interactions
"""

import asyncio
import json
from datetime import datetime
from typing import Dict, List, Optional

from playwright.async_api import async_playwright, Browser, BrowserContext, Page, Playwright
from bs4 import BeautifulSoup

from linkeder.core.config import config
from linkeder.core.logger import logger


class LinkedInClient:
    """LinkedIn automation client using Playwright"""
    
    def __init__(self, user_data_dir: str = "./browser_data"):
        """Initialize LinkedIn client
        
        Args:
            user_data_dir: Path to directory for browser profile persistence
        """
        self.playwright: Optional[Playwright] = None
        self.browser: Optional[BrowserContext] = None
        self.page: Optional[Page] = None
        self.is_authenticated = False
        self.user_data_dir = user_data_dir
    
    async def __aenter__(self):
        """Async context manager entry"""
        await self.start()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        await self.close()
    
    async def start(self):
        """Start browser with persistent context to maintain session"""
        self.playwright = await async_playwright().start()
        
        browser_type = config.browser_type
        headless = config.headless
        
        logger.info(f"Starting {browser_type} browser with persistent context (headless={headless})")
        logger.info(f"User data directory: {self.user_data_dir}")
        
        # Usar launch_persistent_context para mantener cookies y sesión
        if browser_type == 'chromium':
            self.browser = await self.playwright.chromium.launch_persistent_context(
                self.user_data_dir,
                headless=headless,
                args=['--disable-blink-features=AutomationControlled']
            )
        elif browser_type == 'firefox':
            self.browser = await self.playwright.firefox.launch_persistent_context(
                self.user_data_dir,
                headless=headless
            )
        elif browser_type == 'webkit':
            self.browser = await self.playwright.webkit.launch_persistent_context(
                self.user_data_dir,
                headless=headless
            )
        else:
            raise ValueError(f"Unsupported browser type: {browser_type}")
        
        # Con persistent context, la primera página ya existe
        if len(self.browser.pages) > 0:
            self.page = self.browser.pages[0]
        else:
            self.page = await self.browser.new_page()
        
        logger.info("Browser started successfully with persistent context")
        
        # Verificar si ya hay una sesión activa
        try:
            await self.page.goto('https://www.linkedin.com/feed/', wait_until='domcontentloaded', timeout=10000)
            await asyncio.sleep(2)
            current_url = self.page.url
            
            # Si estamos en feed/jobs/mynetwork, ya estamos autenticados
            if 'feed' in current_url or 'mynetwork' in current_url or 'jobs' in current_url:
                self.is_authenticated = True
                logger.info("Session restored - already authenticated")
            else:
                logger.info("No active session found - login required")
        except Exception as e:
            logger.debug(f"Session check failed: {e}")
    
    async def close(self):
        """Close browser and cleanup"""
        try:
            if self.page:
                await self.page.close()
        except Exception as e:
            logger.warning(f"Error closing page: {e}")
        
        try:
            if self.browser:
                await self.browser.close()
        except Exception as e:
            logger.warning(f"Error closing browser: {e}")
        
        try:
            if self.playwright:
                await self.playwright.stop()
        except Exception as e:
            logger.warning(f"Error stopping playwright: {e}")
        
        logger.info("Browser cleanup completed")
    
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
            
            # Wait for navigation with longer timeout and better error handling
            try:
                await self.page.wait_for_url('https://www.linkedin.com/feed/**', timeout=60000)
                self.is_authenticated = True
                logger.info("Successfully logged in to LinkedIn")
            except Exception as nav_error:
                # Puede requerir verificación 2FA o captcha
                logger.warning(f"Navigation timeout or verification required: {nav_error}")
                
                # Verificar si estamos en alguna página de LinkedIn
                current_url = self.page.url
                if 'linkedin.com' in current_url:
                    # Si estamos en LinkedIn pero no en feed, puede ser verificación
                    if 'checkpoint' in current_url or 'challenge' in current_url:
                        logger.warning("LinkedIn requiere verificación. Por favor completa manualmente.")
                        logger.warning(f"URL actual: {current_url}")
                        # Esperar más tiempo para verificación manual
                        await asyncio.sleep(30)
                        # Verificar si ahora estamos autenticados
                        current_url = self.page.url
                        if 'feed' in current_url or 'mynetwork' in current_url or 'jobs' in current_url:
                            self.is_authenticated = True
                            logger.info("Autenticación completada después de verificación")
                        else:
                            raise Exception("Verificación requerida. No se pudo completar login automáticamente.")
                    elif 'feed' in current_url or 'mynetwork' in current_url:
                        # Ya estamos dentro de LinkedIn
                        self.is_authenticated = True
                        logger.info("Login exitoso (ya autenticado)")
                    else:
                        raise nav_error
                else:
                    raise nav_error
            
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
    
    async def search_jobs(self, keywords: str, location: str = '', limit: int = 100, filters: Optional[Dict] = None) -> List[Dict]:
        """
        Search for jobs on LinkedIn
        
        Args:
            keywords: Search keywords
            location: Job location
            limit: Maximum number of results
            filters: Optional filters dictionary with:
                - date_posted: Date range filter (r86400, r604800, r2592000)
                - experience_levels: List of experience levels
                - job_type: Type of job
                - remote: Remote work filter
            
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
            
            # Agregar filtros si existen
            if filters:
                if filters.get('date_posted'):
                    search_url += f"&f_TPR={filters['date_posted']}"
                
                if filters.get('experience_levels'):
                    # LinkedIn usa códigos numéricos para niveles
                    exp_map = {
                        'Practicante': '1',
                        'Junior': '2',
                        'Semi-Senior': '3',
                        'Senior': '4',
                        'Lead/Principal': '5,6'
                    }
                    exp_codes = []
                    for level in filters['experience_levels']:
                        if level in exp_map:
                            exp_codes.append(exp_map[level])
                    if exp_codes:
                        search_url += f"&f_E={','.join(exp_codes)}"
                
                if filters.get('remote'):
                    search_url += "&f_WT=2"  # Remote filter
            
            logger.debug(f"Search URL: {search_url}")
            
            await self.page.goto(search_url, wait_until='domcontentloaded')
            await asyncio.sleep(5)  # Tiempo inicial para que cargue
            
            # Scroll gradual en la lista de trabajos para cargar más resultados
            # piece6.mdml línea 4: div.scaffold-layout__list es el contenedor con scroll
            for i in range(8):
                await self.page.evaluate('''
                    const jobsList = document.querySelector('.scaffold-layout__list');
                    if (jobsList) {
                        jobsList.scrollBy(0, 500);
                    }
                ''')
                await asyncio.sleep(1.5)
            
            # Parse results - primero obtener lista de job IDs
            content = await self.page.content()
            soup = BeautifulSoup(content, 'lxml')
            
            # piece6.mdml línea 1194: li con data-occludable-job-id
            job_cards = soup.find_all('li', attrs={'data-occludable-job-id': True})[:limit]
            job_ids = [card.get('data-occludable-job-id', '') for card in job_cards if card.get('data-occludable-job-id')]
            
            logger.debug(f"Found {len(job_ids)} job IDs to process")
            
            # Procesar cada trabajo individualmente haciendo clic
            for idx, job_id in enumerate(job_ids):
                try:
                    logger.debug(f"Processing job {idx+1}/{len(job_ids)}: {job_id}")
                    
                    # Hacer clic en la tarjeta por su data-occludable-job-id
                    try:
                        await self.page.click(f'li[data-occludable-job-id="{job_id}"] a.job-card-list__title--link', timeout=5000)
                    except:
                        # Si falla el selector específico, intentar con el contenedor
                        await self.page.click(f'li[data-occludable-job-id="{job_id}"]', timeout=5000)
                    
                    await asyncio.sleep(1)  # Esperar 1 segundo para que cargue la vista de detalles
                    
                    # Hacer scroll dentro del panel de detalles para cargar la descripción completa
                    # piece6.mdml línea 1371: div.jobs-search__job-details es el contenedor con scroll
                    for scroll_idx in range(4):
                        await self.page.evaluate('''
                            const detailsPanel = document.querySelector('.jobs-search__job-details');
                            if (detailsPanel) {
                                detailsPanel.scrollBy(0, 400);
                            }
                        ''')
                        await asyncio.sleep(0.5)
                    
                    # Extraer toda la información del panel de detalles cargado
                    details_content = await self.page.content()
                    details_soup = BeautifulSoup(details_content, 'lxml')
                    
                    # Parsear el trabajo desde el panel de detalles
                    job_data = self._parse_job_details(details_soup, job_id)
                    
                    if job_data:
                        jobs.append(job_data)
                        logger.debug(f"Job {idx+1} extracted: {job_data['title']} - {len(job_data.get('description', ''))} chars")
                    
                except Exception as e:
                    logger.warning(f"Failed to process job {job_id}: {e}")
                    continue
            
            logger.info(f"Found {len(jobs)} jobs")
            return jobs
            
        except Exception as e:
            logger.error(f"Job search failed: {e}")
            raise
    
    def _parse_search_result(self, card) -> Optional[Dict]:
        """Parse job search result card from piece6.mdml structure"""
        try:
            # Extraer job ID del atributo data-occludable-job-id (piece6.mdml línea 1194)
            job_id = card.get('data-occludable-job-id', '')
            
            if not job_id:
                return None
            
            # Buscar el título del trabajo - piece6.mdml línea 126: strong dentro de un link
            title_link = card.find('a', class_=lambda x: x and 'job-card-list__title--link' in x if x else False)
            if not title_link:
                return None
            
            title_elem = title_link.find('strong')
            title = title_elem.get_text(strip=True) if title_elem else ''
            
            # Extraer URL del trabajo
            url = title_link.get('href', '')
            if url and not url.startswith('http'):
                url = f"https://www.linkedin.com{url.split('?')[0]}"  # Limpiar parámetros
            
            # Buscar empresa - piece6.mdml línea 135: buscar por artdeco-entity-lockup__subtitle
            company_elem = card.find('div', class_=lambda x: x and 'artdeco-entity-lockup__subtitle' in x if x else False)
            company = company_elem.get_text(strip=True) if company_elem else ''
            
            # Buscar ubicación - piece6.mdml línea 142: ul.job-card-container__metadata-wrapper
            metadata_ul = card.find('ul', class_=lambda x: x and 'job-card-container__metadata-wrapper' in x if x else False)
            location = ''
            if metadata_ul:
                location_li = metadata_ul.find('li')
                if location_li:
                    location = location_li.get_text(strip=True)
            
            if not title:
                return None
            
            return {
                'title': title,
                'company': company,
                'location': location,
                'url': url,
                'job_id': job_id,
                'description': ''
            }
        except Exception as e:
            logger.warning(f"Error parsing search result: {e}")
            return None
    
    def _parse_job_details(self, soup, job_id: str) -> Optional[Dict]:
        """
        Parsear detalles completos del trabajo desde el panel de detalles cargado
        
        Args:
            soup: BeautifulSoup del HTML completo con el panel de detalles visible
            job_id: ID del trabajo
            
        Returns:
            Dict con datos completos del trabajo
        """
        try:
            # Buscar título - piece6.mdml línea 1474: div.job-details-jobs-unified-top-card__job-title > h1
            title_elem = soup.find('div', class_=lambda x: x and 'job-details-jobs-unified-top-card__job-title' in x if x else False)
            title = ''
            if title_elem:
                h1 = title_elem.find('h1')
                if h1:
                    # El título puede estar en un link o directamente en el h1
                    link = h1.find('a')
                    title = link.get_text(strip=True) if link else h1.get_text(strip=True)
            
            # Buscar empresa - piece6.mdml línea 1419: div.job-details-jobs-unified-top-card__company-name
            company_elem = soup.find('div', class_=lambda x: x and 'job-details-jobs-unified-top-card__company-name' in x if x else False)
            company = company_elem.get_text(strip=True) if company_elem else ''
            
            # Buscar ubicación - generalmente está en el top card
            location = ''
            # Intentar buscar en metadata del top card
            primary_desc = soup.find('div', class_=lambda x: x and 'job-details-jobs-unified-top-card__primary-description' in x if x else False)
            if primary_desc:
                location_span = primary_desc.find('span', class_=lambda x: x and 't-black--light' in x if x else False)
                if location_span:
                    location = location_span.get_text(strip=True)
            
            # Buscar descripción - piece6.mdml línea 1853: div.jobs-description__content
            description = ''
            desc_container = soup.find('div', class_=lambda x: x and 'jobs-description__content' in x if x else False)
            if desc_container:
                # Buscar el contenido HTML específico
                desc_html = desc_container.find('div', class_=lambda x: x and 'jobs-box__html-content' in x if x else False)
                if desc_html:
                    description = desc_html.get_text(strip=True)
            
            # Construir URL
            url = f"https://www.linkedin.com/jobs/view/{job_id}/"
            
            if not title:
                logger.warning(f"No title found for job {job_id}")
                return None
            
            return {
                'title': title,
                'company': company,
                'location': location,
                'url': url,
                'job_id': job_id,
                'description': description
            }
        except Exception as e:
            logger.warning(f"Error parsing job details for {job_id}: {e}")
            return None
    
    async def search_posts(self, keywords: str, limit: int = 20) -> List[Dict]:
        """
        Buscar en publicaciones/posts de LinkedIn que puedan contener oportunidades laborales
        
        Args:
            keywords: Keywords de búsqueda
            limit: Número máximo de resultados
            
        Returns:
            Lista de posts con posibles oportunidades
        """
        if not self.is_authenticated:
            raise RuntimeError("Not authenticated. Call login() first.")
        
        logger.info(f"Searching posts for: '{keywords}'")
        posts = []
        
        try:
            # Buscar en el contenido general de LinkedIn
            search_url = f"https://www.linkedin.com/search/results/content/?keywords={keywords}"
            
            await self.page.goto(search_url, wait_until='networkidle')
            await asyncio.sleep(3)
            
            # Scroll para cargar más contenido
            scroll_count = min(limit // 10, 5)
            for _ in range(scroll_count):
                await self.page.evaluate('window.scrollTo(0, document.body.scrollHeight)')
                await asyncio.sleep(2)
            
            # Parsear resultados
            content = await self.page.content()
            soup = BeautifulSoup(content, 'lxml')
            
            # Buscar posts/publicaciones
            # LinkedIn usa diferentes clases para posts en búsqueda
            post_containers = soup.find_all('div', {'class': 'feed-shared-update-v2'})
            
            if not post_containers:
                # Intentar con selector alternativo
                post_containers = soup.find_all('div', attrs={'data-id': True})
            
            logger.info(f"Found {len(post_containers)} posts in search results")
            
            for container in post_containers[:limit]:
                try:
                    post_data = self._parse_post(container)
                    if post_data and post_data.get('text'):
                        posts.append(post_data)
                except Exception as e:
                    logger.warning(f"Failed to parse post: {e}")
                    continue
            
            logger.info(f"Parsed {len(posts)} posts successfully")
            return posts
            
        except Exception as e:
            logger.error(f"Post search failed: {e}")
            return posts  # Retornar lo que se haya encontrado hasta ahora
    
    def _parse_post(self, container) -> Optional[Dict]:
        """
        Parsear un post/publicación de LinkedIn
        
        Args:
            container: BeautifulSoup element del post
            
        Returns:
            Dict con datos del post o None
        """
        try:
            # ID del post
            post_id = container.get('data-id', '')
            if not post_id:
                # Intentar extraer de otros atributos
                urn = container.get('data-urn', '')
                post_id = urn.split(':')[-1] if urn else f"post_{hash(str(container)[:100])}"
            
            # Autor del post
            author_elem = container.find('span', {'class': 'feed-shared-actor__name'})
            if not author_elem:
                author_elem = container.find('a', {'class': 'app-aware-link'})
            author = author_elem.get_text(strip=True) if author_elem else 'Unknown'
            
            # Texto del post
            text_elem = container.find('div', {'class': 'feed-shared-text'})
            if not text_elem:
                text_elem = container.find('span', {'dir': 'ltr'})
            text = text_elem.get_text(separator=' ', strip=True) if text_elem else ''
            
            # URL del post
            link_elem = container.find('a', href=True)
            url = link_elem.get('href', '') if link_elem else ''
            if url and not url.startswith('http'):
                url = f"https://www.linkedin.com{url}"
            
            # Solo retornar si hay texto
            if not text:
                return None
            
            return {
                'post_id': post_id,
                'author': author,
                'title': text[:100],  # Primeros 100 caracteres como título
                'text': text[:2000],  # Limitar texto a 2000 caracteres
                'url': url,
                'type': 'post'
            }
            
        except Exception as e:
            logger.warning(f"Error parsing post: {e}")
            return None
    
    async def search_posts_smart(self, queries: List[str], limit: int = 20) -> List[Dict]:
        """
        Búsqueda inteligente de posts usando múltiples queries combinadas
        
        Args:
            queries: Lista de queries optimizados para búsqueda
            limit: Número máximo de posts totales a devolver
            
        Returns:
            Lista de posts únicos encontrados
        """
        if not self.is_authenticated:
            raise RuntimeError("Not authenticated. Call login() first.")
        
        logger.info(f"Smart post search with {len(queries)} queries")
        all_posts = []
        seen_ids = set()
        posts_per_query = max(1, limit // len(queries)) if queries else limit
        
        for query in queries:
            try:
                logger.info(f"Searching posts with query: '{query}'")
                posts = await self.search_posts(query, limit=posts_per_query)
                
                # Deduplicar por post_id
                for post in posts:
                    post_id = post.get('post_id', '')
                    if post_id and post_id not in seen_ids:
                        seen_ids.add(post_id)
                        all_posts.append(post)
                        
                # Detener si ya tenemos suficientes
                if len(all_posts) >= limit:
                    break
                    
                # Esperar entre queries para no saturar
                await asyncio.sleep(2)
                
            except Exception as e:
                logger.warning(f"Query '{query}' failed: {e}")
                continue
        
        logger.info(f"Smart search found {len(all_posts)} unique posts from {len(queries)} queries")
        return all_posts[:limit]
    
    async def get_user_profile_context(self, profile_url: Optional[str] = None) -> Dict:
        """
        Obtener contexto completo del perfil del usuario: bio, experiencia, posts recientes
        
        Args:
            profile_url: URL del perfil de LinkedIn (opcional, usa /in/me/ si no se provee)
            
        Returns:
            Dictionary con información del perfil
        """
        if not self.is_authenticated:
            raise RuntimeError("Not authenticated. Call login() first.")
        
        # Determinar URL del perfil
        if profile_url:
            # Limpiar URL si es necesario
            profile_url = profile_url.strip().rstrip('/')
            if not profile_url.startswith('http'):
                profile_url = f'https://www.linkedin.com/in/{profile_url}/'
        else:
            profile_url = 'https://www.linkedin.com/in/me/'
        
        logger.info(f"Fetching user profile context from: {profile_url}")
        profile_data = {
            'name': '',
            'headline': '',
            'about': '',
            'experience': [],
            'skills': [],
            'recent_posts': []
        }
        
        try:
            # Navegar al perfil del usuario
            await self.page.goto(profile_url, wait_until='domcontentloaded')
            await asyncio.sleep(5)  # Tiempo inicial de carga
            
            # Hacer scroll gradual para forzar carga de contenido lazy-loaded
            for i in range(10):
                await self.page.evaluate(f'window.scrollBy(0, {300 + i * 100})')
                await asyncio.sleep(1.5)
            
            content = await self.page.content()
            soup = BeautifulSoup(content, 'lxml')
            
            # Extraer nombre - piece4.mdml línea 86: h1 con clase inline break-words
            name_elem = soup.find('h1', class_=lambda x: x and 'inline' in x and 'break-words' in x if x else False)
            if name_elem:
                profile_data['name'] = name_elem.get_text(strip=True)
                logger.debug(f"Found name: {profile_data['name']}")
            
            # Extraer headline/título - piece4.mdml línea 125: div con data-generated-suggestion-target cerca del h1
            headline_elem = soup.find('div', {
                'class': lambda x: x and 'text-body-medium' in x and 'break-words' in x if x else False,
                'data-generated-suggestion-target': True
            })
            if headline_elem:
                profile_data['headline'] = headline_elem.get_text(separator=' ', strip=True)[:300]
                logger.debug(f"Found headline: {profile_data['headline'][:70]}...")
            
            # Extraer sección "Acerca de" - piece4.mdml línea 1048: div con data-generated-suggestion-target que contiene el texto largo
            # Buscar todos los divs con data-generated-suggestion-target
            about_candidates = soup.find_all('div', {'data-generated-suggestion-target': True})
            
            for candidate in about_candidates:
                # Buscar el div con clase inline-show-more-text dentro
                about_text_container = candidate.find('div', class_=lambda x: x and 'inline-show-more-text' in x if x else False)
                if about_text_container:
                    # Extraer el span visible (aria-hidden="true")
                    about_span = about_text_container.find('span', {'aria-hidden': 'true'})
                    if about_span:
                        # Convertir <br> a espacios y extraer texto
                        for br in about_span.find_all('br'):
                            br.replace_with(' ')
                        about_text = about_span.get_text(separator=' ', strip=True)
                        # Solo considerar si el texto es suficientemente largo (el About real tiene >500 chars)
                        if len(about_text) > 200:
                            profile_data['about'] = about_text[:2500]
                            logger.debug(f"Found about section: {len(profile_data['about'])} chars")
                            break
            
            # Extraer experiencia - piece4.mdml línea 2501: div#experience
            exp_section = soup.find('div', {'id': 'experience'})
            if not exp_section:
                exp_section = soup.find('section', lambda tag: tag.find('div', {'id': 'experience'}))
            
            if exp_section:
                logger.debug("Found experience section")
                
                # Buscar todos los img con alt que contiene "Logotipo de" (company logos)
                # piece4.mdml línea 2605: <img alt="Logotipo de MiLuca">
                company_logos = exp_section.find_all('img', alt=lambda x: x and 'Logotipo de' in x if x else False)
                logger.debug(f"Found {len(company_logos)} company logos in experience section")
                
                for logo in company_logos:
                    # Navegar hacia arriba para encontrar el contenedor li
                    li_container = logo.find_parent('li')
                    if li_container:
                        # Buscar el título dentro de este contenedor
                        # piece4.mdml línea 2625: div con hoverable-link-text t-bold
                        title_div = li_container.find('div', class_=lambda x: x and 'hoverable-link-text' in x and 't-bold' in x if x else False)
                        if title_div:
                            title_span = title_div.find('span', {'aria-hidden': 'true'})
                            if title_span:
                                exp_text = title_span.get_text(strip=True)
                                if exp_text and len(exp_text) > 2:
                                    # Extraer nombre de empresa del alt del logo
                                    company_name = logo.get('alt', '').replace('Logotipo de ', '').strip()
                                    full_exp = f"{exp_text} at {company_name}"
                                    profile_data['experience'].append(full_exp[:250])
                                    logger.debug(f"Found experience: {full_exp[:50]}")
                
                logger.debug(f"Total experiences found: {len(profile_data['experience'])}")
            else:
                logger.warning("Experience section not found in profile")
            
            # Extraer habilidades/skills - piece4.mdml línea 1190: buscar por el ícono SVG de skills (data-test-icon="skills-medium")
            skills_text = None
            
            # Buscar el SVG con aria-label que contiene "aptitudes" o similar
            skills_icon = soup.find('svg', {'data-test-icon': 'skills-medium'})
            if skills_icon:
                # Navegar al contenedor padre que tiene toda la info de skills
                skills_container = skills_icon.find_parent('li', class_=lambda x: x and 'pvs-list' in x if x else False)
                if not skills_container:
                    skills_container = skills_icon.find_parent('div', attrs={'data-view-name': True})
                
                if skills_container:
                    # Buscar el div con t-14 t-normal que contiene el texto con •
                    skills_div = skills_container.find('div', class_=lambda x: x and 't-14' in x and 't-normal' in x if x else False)
                    if skills_div:
                        skills_span = skills_div.find('span', {'aria-hidden': 'true'})
                        if skills_span:
                            skills_text = skills_span.get_text(strip=True)
            
            if skills_text and '•' in skills_text:
                # Separar por •
                skills_list = [s.strip() for s in skills_text.split('•') if s.strip()]
                profile_data['skills'] = skills_list[:15]
                logger.debug(f"Found {len(profile_data['skills'])} skills")
            
            # Obtener posts recientes
            logger.info("Fetching recent posts...")
            
            # Construir URL de actividad reciente
            if '/in/me/' in profile_url:
                activity_url = 'https://www.linkedin.com/in/me/recent-activity/all/'
            else:
                # Extraer username del profile_url
                activity_url = f"{profile_url.rstrip('/')}/recent-activity/all/"
            
            await self.page.goto(activity_url, wait_until='domcontentloaded')
            # Tiempo inicial de espera para que carguen los posts
            await asyncio.sleep(4)
            
            # Hacer scroll gradual para cargar más posts (pequeños incrementos)
            for i in range(8):
                await self.page.evaluate(f'window.scrollBy(0, {400 + i * 50})')
                await asyncio.sleep(1)
            
            content = await self.page.content()
            soup = BeautifulSoup(content, 'lxml')
            
            # Buscar posts según piece5.mdml - feed-shared-update-v2__control-menu-container
            post_containers = soup.find_all('div', class_=lambda x: x and 'feed-shared-update-v2__control-menu-container' in x if x else False)
            
            # Limitar a 12 posts
            post_containers = post_containers
            logger.debug(f"Found {len(post_containers)} post containers")
            
            for container in post_containers:
                try:
                    # Verificar si es un repost - piece5.mdml línea 128 tiene "ha compartido esto"
                    # Buscar el header del post para ver si es compartido
                    header = container.find('div', class_=lambda x: x and 'update-components-header' in x if x else False)
                    if header:
                        header_text = header.get_text(strip=True)
                        # Si contiene "compartido", "reposted", "shared", es un repost
                        if any(word in header_text.lower() for word in ['compartido', 'reposted', 'shared', 'ha compartido']):
                            logger.debug("Skipping reposted content")
                            continue
                    
                    # Buscar texto del post - según piece5.mdml línea 251 (div.update-components-text)
                    # Primero buscar el contenedor feed-shared-inline-show-more-text
                    show_more_div = container.find('div', class_=lambda x: x and 'feed-shared-inline-show-more-text' in x if x else False)
                    
                    if show_more_div:
                        # Dentro de este div, buscar update-components-text
                        post_text_div = show_more_div.find('div', class_=lambda x: x and 'update-components-text' in x if x else False)
                        
                        if post_text_div:
                            # Buscar el span con class="break-words" que contiene el texto real
                            break_words_span = post_text_div.find('span', class_=lambda x: x and 'break-words' in x if x else False)
                            if break_words_span:
                                # Extraer span con dir="ltr" que tiene el contenido
                                content_span = break_words_span.find('span', {'dir': 'ltr'})
                                if content_span:
                                    # Convertir <br> a espacios
                                    for br in content_span.find_all('br'):
                                        br.replace_with(' ')
                                    # Extraer texto eliminando enlaces y hashtags si quieres solo el texto
                                    post_text = content_span.get_text(separator=' ', strip=True)
                                    
                                    # Limpiar texto de posts
                                    if post_text and len(post_text) > 15:
                                        # Remover botones y elementos de UI
                                        post_text = post_text.replace('… más', '').replace('ver más', '').strip()
                                        if post_text:  # Verificar que no esté vacío después de limpiar
                                            profile_data['recent_posts'].append(post_text[:700])
                                            logger.debug(f"Found original post: {post_text[:50]}...")
                            
                except Exception as e:
                    logger.debug(f"Failed to parse post: {e}")
                    continue
            
            logger.info(f"Profile context extracted: {profile_data['name']}, " +
                       f"{len(profile_data['experience'])} experiences, " +
                       f"{len(profile_data['skills'])} skills, " +
                       f"{len(profile_data['recent_posts'])} posts")
            
            return profile_data
            
        except Exception as e:
            logger.error(f"Failed to fetch profile context: {e}")
            return profile_data  # Retornar lo que se haya podido extraer
