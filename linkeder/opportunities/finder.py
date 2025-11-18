"""
Opportunities discovery and recommendation module
"""

import json
import os
from typing import List, Dict, Optional
from datetime import datetime

import cohere
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from linkeder.core.config import config
from linkeder.core.data_store import data_store, Application, Opportunity
from linkeder.core.logger import logger
from linkeder.ingestion.linkedin_client import LinkedInClient
from linkeder.cv_optimizer.optimizer import CVOptimizer


class OpportunityFinder:
    """Service for discovering and recommending job opportunities"""
    
    PROGRESS_FILE = "./data/search_progress.json"
    
    def __init__(self):
        """Initialize opportunity finder"""
        self.similarity_threshold = config.get('opportunities.similarity_threshold', 0.75)
        self.recommendation_limit = config.get('opportunities.recommendation_limit', 20)
        self.cohere_client = None
        
        # Initialize Cohere if API key is available
        api_key = config.cohere_api_key
        if api_key:
            self.cohere_client = cohere.Client(api_key)
    
    def _save_progress(self, keywords: List[str], current_index: int):
        """
        Guardar progreso de búsqueda
        
        Args:
            keywords: Lista completa de keywords
            current_index: Índice del último keyword procesado
        """
        try:
            os.makedirs(os.path.dirname(self.PROGRESS_FILE), exist_ok=True)
            progress = {
                'keywords': keywords,
                'current_index': current_index,
                'timestamp': datetime.now().isoformat()
            }
            with open(self.PROGRESS_FILE, 'w', encoding='utf-8') as f:
                json.dump(progress, f, indent=2, ensure_ascii=False)
            logger.info(f"Progress saved: {current_index + 1}/{len(keywords)} keywords processed")
        except Exception as e:
            logger.warning(f"Could not save progress: {e}")
    
    def _load_progress(self, keywords: List[str]) -> int:
        """
        Cargar progreso de búsqueda guardado
        
        Args:
            keywords: Lista completa de keywords actuales
            
        Returns:
            Índice desde donde continuar (0 si no hay progreso o keywords diferentes)
        """
        try:
            if not os.path.exists(self.PROGRESS_FILE):
                return 0
            
            with open(self.PROGRESS_FILE, 'r', encoding='utf-8') as f:
                progress = json.load(f)
            
            saved_keywords = progress.get('keywords', [])
            saved_index = progress.get('current_index', -1)
            
            # Verificar si los keywords son los mismos
            if saved_keywords == keywords and saved_index >= 0:
                next_index = saved_index + 1
                if next_index < len(keywords):
                    logger.info(f"Resuming from keyword {next_index + 1}/{len(keywords)}: '{keywords[next_index]}'")
                    return next_index
                else:
                    logger.info("All keywords already processed")
                    return len(keywords)  # Ya terminó
            
            return 0
        except Exception as e:
            logger.warning(f"Could not load progress: {e}")
            return 0
    
    def _clear_progress(self):
        """Limpiar archivo de progreso"""
        try:
            if os.path.exists(self.PROGRESS_FILE):
                os.remove(self.PROGRESS_FILE)
                logger.info("Progress file cleared")
        except Exception as e:
            logger.warning(f"Could not clear progress: {e}")
            logger.info("Cohere client initialized for AI-powered discovery")
    
    async def discover_opportunities_with_ai(self, search_params: Dict) -> Dict:
        """
        Discover job opportunities using AI and user preferences
        
        Args:
            search_params: Dictionary with search parameters from UI
                - keywords: User-provided keywords
                - preferences: User preferences and priorities
                - location: Job location
                - experience_level: Desired experience level
                - job_type: Type of employment
                - modalities: List of work modalities (remote, hybrid, onsite)
                - date_posted: Date range filter
                - search_posts: Whether to search in posts/publications
                - use_ai: Whether to use AI for smart analysis
            
        Returns:
            Dictionary with search results
        """
        logger.info("Discovering opportunities with AI-powered search...")
        
        keywords = search_params.get('keywords', '')
        preferences = search_params.get('preferences', '')
        location = search_params.get('location', '')
        experience_levels = search_params.get('experience_levels', [])  # Lista de niveles
        job_type = search_params.get('job_type', 'Cualquiera')
        modalities = search_params.get('modalities', [])
        date_posted = search_params.get('date_posted')
        use_ai = search_params.get('use_ai', True)
        search_posts = search_params.get('search_posts', False)  # Por defecto NO buscar en posts
        ignore_saved = search_params.get('ignore_saved', False)
        limit_per_keyword = search_params.get('limit_per_keyword', 100)
        
        # Cargar CV para análisis contextual
        cv_text = ""
        if use_ai:
            try:
                optimizer = CVOptimizer()
                cv_text = optimizer.load_cv()
                logger.info("CV loaded for AI analysis")
            except Exception as e:
                logger.warning(f"Could not load CV: {e}")
        
        # Si usa IA, generar keywords inteligentes basados en CV y preferencias
        if use_ai and self.cohere_client and cv_text:
            optimized_keywords = await self._generate_ai_keywords(keywords, preferences, cv_text)
            logger.info(f"AI-generated keywords: {optimized_keywords}")
        else:
            optimized_keywords = [k.strip() for k in keywords.split(',')] if keywords else []
        
        # Determinar desde qué keyword continuar
        if ignore_saved:
            self._clear_progress()
            start_index = 0
            logger.info("Ignoring saved progress, starting from beginning")
        else:
            start_index = self._load_progress(optimized_keywords)
        
        # Si ya se procesaron todos los keywords
        if start_index >= len(optimized_keywords):
            logger.info("All keywords already processed. Use --ignore-saved to start over.")
            return {'total': 0, 'opportunities': []}
        
        # Buscar oportunidades
        client = LinkedInClient()
        session = data_store.get_session()
        
        try:
            async with client:
                await client.login()
                
                total_discovered = 0
                all_opportunities = []
                
                # Buscar por cada keyword desde el índice guardado
                for idx, keyword in enumerate(optimized_keywords[start_index:10], start=start_index):
                    keyword = keyword.strip()
                    if not keyword:
                        continue
                    
                    logger.info(f"Searching for: {keyword} ({idx + 1}/{min(len(optimized_keywords), 10)})")
                    
                    # Construir filtros de búsqueda
                    search_filters = {
                        'location': location,
                        'date_posted': date_posted,
                        'experience_levels': experience_levels if experience_levels else None,
                        'job_type': job_type if job_type != 'Cualquiera' else None,
                        'remote': 'remote' in modalities if modalities else None,
                    }
                    
                    # Buscar ofertas formales de trabajo con límite customizable
                    jobs = await client.search_jobs(
                        keyword, 
                        filters=search_filters,
                        limit=limit_per_keyword
                    )
                    
                    for job_data in jobs:
                        # Verificar si ya existe
                        job_id = job_data.get('job_id', '')
                        
                        existing_app = session.query(Application).filter_by(job_id=job_id).first()
                        existing_opp = session.query(Opportunity).filter_by(job_id=job_id).first()
                        
                        if not existing_app and not existing_opp and job_id:
                            # Calcular score de similitud con IA si está habilitado
                            similarity_score = 0.0
                            if use_ai and self.cohere_client and cv_text:
                                similarity_score = await self._ai_match_score(
                                    job_data,
                                    cv_text,
                                    keywords,
                                    preferences
                                )
                            else:
                                # Score básico sin IA
                                similarity_score = 0.5
                            
                            opportunity = Opportunity(
                                job_id=job_id,
                                title=job_data.get('title', ''),
                                company=job_data.get('company', ''),
                                location=job_data.get('location', ''),
                                description=job_data.get('description', ''),
                                skills=job_data.get('skills', ''),
                                url=job_data.get('url', ''),
                                similarity_score=similarity_score
                            )
                            try:
                                session.add(opportunity)
                                session.flush()  # Detectar duplicados inmediatamente
                                total_discovered += 1
                                all_opportunities.append({
                                    'title': opportunity.title,
                                    'company': opportunity.company,
                                    'location': opportunity.location,
                                    'score': round(similarity_score * 100, 2)
                                })
                            except Exception as e:
                                session.rollback()
                                logger.warning(f"Duplicate job {job_id}, skipping: {e}")
                                continue
                    
                    # Guardar progreso después de procesar cada keyword
                    self._save_progress(optimized_keywords, idx)
                
                # Buscar en publicaciones/posts de forma inteligente (al final, no por cada keyword)
                if search_posts and total_discovered < 50:  # Solo si no hemos encontrado suficientes ofertas
                    logger.info("Searching posts with intelligent keyword combination...")
                    
                    # Combinar keywords más relevantes para búsqueda de posts
                    post_search_queries = self._build_post_search_queries(
                        optimized_keywords, 
                        preferences, 
                        experience_levels
                    )
                    
                    # Usar búsqueda inteligente con todas las queries a la vez
                    logger.info(f"Executing smart search with {len(post_search_queries)} optimized queries")
                    posts = await client.search_posts_smart(post_search_queries, limit=30)
                    
                    logger.info(f"Found {len(posts)} unique posts to analyze")
                    for post_data in posts:
                        post_id = post_data.get('post_id', '')
                        
                        # Verificar si el post menciona oportunidades
                        if self._is_job_related_post(post_data.get('text', '')):
                            existing_opp = session.query(Opportunity).filter_by(job_id=post_id).first()
                            
                            if not existing_opp and post_id:
                                similarity_score = 0.0
                                if use_ai and self.cohere_client and cv_text:
                                    similarity_score = await self._ai_match_score(
                                        post_data,
                                        cv_text,
                                        keywords,
                                        preferences
                                    )
                                    
                                    opportunity = Opportunity(
                                        job_id=post_id,
                                        title=post_data.get('title', 'Publicación'),
                                        company=post_data.get('author', ''),
                                        location=location,
                                        description=post_data.get('text', ''),
                                        url=post_data.get('url', ''),
                                        similarity_score=similarity_score
                                    )
                                    try:
                                        session.add(opportunity)
                                        session.flush()  # Detectar duplicados inmediatamente
                                        total_discovered += 1
                                        all_opportunities.append({
                                            'title': opportunity.title,
                                            'company': opportunity.company,
                                            'location': opportunity.location,
                                            'score': round(similarity_score * 100, 2),
                                            'type': 'post'
                                        })
                                    except Exception as e:
                                        session.rollback()
                                        logger.warning(f"Duplicate post {post_id}, skipping: {e}")
                                        continue
                
                session.commit()
                logger.info(f"Discovered {total_discovered} new opportunities")
                
                # Limpiar progreso si se completaron todos los keywords
                if start_index + len(optimized_keywords[start_index:10]) >= min(len(optimized_keywords), 10):
                    self._clear_progress()
                    logger.info("All keywords processed - progress cleared")
                
                # Ordenar por score
                all_opportunities.sort(key=lambda x: x['score'], reverse=True)
                
                return {
                    'total': total_discovered,
                    'opportunities': all_opportunities[:20]  # Top 20
                }
                
        except Exception as e:
            session.rollback()
            logger.error(f"Failed to discover opportunities: {e}")
            raise
        finally:
            session.close()
    
    async def _generate_ai_keywords(self, base_keywords: str, preferences: str, cv_text: str) -> List[str]:
        """
        Generar keywords inteligentes usando IA basándose en CV y preferencias
        
        Args:
            base_keywords: Keywords base del usuario
            preferences: Preferencias adicionales del usuario
            cv_text: Texto del CV del usuario
            
        Returns:
            Lista de keywords optimizados
        """
        # Primero extraer keywords del CV usando TF-IDF
        cv_keywords = self._extract_keywords_from_cv(cv_text)
        logger.info(f"Extracted {len(cv_keywords)} keywords from CV: {cv_keywords[:5]}")
        
        try:
            
            # Crear prompt para Cohere Chat API
            user_message = f"""
Basado en el siguiente CV y las preferencias del usuario, genera una lista completa de 12-15 keywords/términos de búsqueda
optimizados para encontrar las mejores oportunidades laborales en LinkedIn.

CV (extracto):
{cv_text[:1500]}

Keywords base del usuario: {base_keywords}

Preferencias del usuario: {preferences}

Genera keywords ESPECÍFICOS, VARIADOS y COMPLETOS que incluyan:
1. Tecnologías y lenguajes de programación mencionados en el CV (Python, JavaScript, React, Node.js, etc.)
2. Frameworks y herramientas técnicas (Django, Flask, Docker, Kubernetes, AWS, etc.)
3. Roles y títulos de trabajo relacionados (Developer, Engineer, Architect, Full Stack, Backend, Frontend, etc.)
4. Niveles de experiencia si corresponde (Junior, Senior, Lead, etc.)
5. Áreas de especialización (Machine Learning, Data Science, DevOps, Cloud, etc.)
6. Metodologías y prácticas (Agile, Scrum, CI/CD, etc.)
7. Preferencias específicas del usuario
8. Variaciones de términos en español e inglés cuando sea relevante

IMPORTANTE: Genera entre 12-15 keywords para maximizar cobertura de búsqueda.
Devuelve SOLO la lista de keywords separados por comas, sin numeración ni explicaciones.
Ejemplo: Python Developer, React, Machine Learning, Senior Engineer, Data Science, AWS, Docker, Full Stack, DevOps, Node.js, Backend, API Development, Microservices
"""
            
            response = self.cohere_client.chat(
                message=user_message,
                model="command-a-03-2025",
                temperature=0.7,
                max_tokens=200
            )
            
            # Parsear respuesta del Chat API
            keywords_text = response.text.strip()
            
            # Limpiar el texto de posibles prefijos o sufijos
            keywords_text = keywords_text.replace('Keywords:', '').replace('Lista:', '').strip()
            
            # Extraer keywords separados por comas
            keywords = [k.strip() for k in keywords_text.split(',') if k.strip()]
            
            # Combinar keywords de múltiples fuentes
            all_keywords = []
            
            # 1. Keywords del usuario
            if base_keywords:
                base_list = [k.strip() for k in base_keywords.split(',') if k.strip()]
                all_keywords.extend(base_list)
            
            # 2. Keywords generados por IA
            all_keywords.extend(keywords)
            
            # 3. Keywords extraídos del CV (los más relevantes)
            all_keywords.extend(cv_keywords[:5])
            
            # Eliminar duplicados manteniendo el orden
            seen = set()
            unique_keywords = []
            for kw in all_keywords:
                kw_lower = kw.lower()
                if kw_lower not in seen and len(kw) > 2:
                    seen.add(kw_lower)
                    unique_keywords.append(kw)
            
            logger.info(f"Combined keywords from CV, user input and AI: {unique_keywords[:10]}")
            return unique_keywords[:15]  # Limitar a 15 para búsquedas más profundas
            
        except Exception as e:
            logger.warning(f"Failed to generate AI keywords: {e}")
            # Fallback: combinar keywords base + CV keywords
            fallback_keywords = []
            if base_keywords:
                fallback_keywords.extend([k.strip() for k in base_keywords.split(',') if k.strip()])
            fallback_keywords.extend(cv_keywords[:8])
            return list(set(fallback_keywords))[:15]
    
    async def _ai_match_score(self, job_data: Dict, cv_text: str, keywords: str, preferences: str) -> float:
        """
        Calcular score de match usando IA
        
        Args:
            job_data: Datos de la oferta o post
            cv_text: Texto del CV del usuario
            keywords: Keywords del usuario
            preferences: Preferencias del usuario
            
        Returns:
            Score de 0-1
        """
        try:
            
            job_text = f"{job_data.get('title', '')} {job_data.get('company', '')} {job_data.get('description', '')}"
            
            # Usar Cohere Chat API para análisis de similitud
            user_message = f"""
Analiza qué tan bien coincide este trabajo con el perfil del candidato.

CV del candidato (extracto):
{cv_text[:1000]}

Keywords de interés: {keywords}
Preferencias: {preferences}

Oferta de trabajo:
Título: {job_data.get('title', '')}
Empresa: {job_data.get('company', '')}
Descripción: {job_data.get('description', '')[:500]}

En una escala de 0 a 100, ¿qué tan bien coincide esta oferta con el candidato?
Responde SOLO con un número del 0 al 100, sin texto adicional.
"""
            
            response = self.cohere_client.chat(
                message=user_message,
                model="command-a-03-2025",
                temperature=0.3,
                max_tokens=20
            )
            
            # Extraer score del texto de respuesta
            score_text = response.text.strip()
            # Extraer el primer número encontrado
            import re
            score_match = re.search(r'\d+', score_text)
            score = float(score_match.group()) if score_match else 50.0
            
            return min(score / 100.0, 1.0)  # Normalizar a 0-1
            
        except Exception as e:
            logger.warning(f"Failed to calculate AI match score: {e}")
            return 0.5  # Score neutro en caso de error
    
    async def discover_similar_opportunities(self) -> int:
        """
        Discover job opportunities similar to existing applications
        
        Returns:
            Number of opportunities discovered
        """
        logger.info("Discovering similar opportunities...")
        
        session = data_store.get_session()
        try:
            # Get existing applications
            applications = session.query(Application).all()
            
            if not applications:
                logger.warning("No applications found. Run sync first.")
                return 0
            
            # Extract common keywords from applications
            keywords = self._extract_common_keywords(applications)
            logger.info(f"Search keywords: {keywords}")
            
            # Search for similar jobs
            client = LinkedInClient()
            async with client:
                await client.login()
                
                total_discovered = 0
                for keyword in keywords[:3]:  # Limit to top 3 keywords
                    jobs = await client.search_jobs(
                        keyword,
                        limit=self.recommendation_limit
                    )
                    
                    # Store opportunities
                    for job_data in jobs:
                        # Check if already applied or discovered
                        existing_app = session.query(Application).filter_by(
                            job_id=job_data.get('job_id')
                        ).first()
                        
                        existing_opp = session.query(Opportunity).filter_by(
                            job_id=job_data.get('job_id')
                        ).first()
                        
                        if not existing_app and not existing_opp:
                            opportunity = Opportunity(
                                job_id=job_data.get('job_id', ''),
                                title=job_data.get('title', ''),
                                company=job_data.get('company', ''),
                                location=job_data.get('location', ''),
                                url=job_data.get('url', ''),
                                similarity_score=0.0  # Will be calculated later
                            )
                            session.add(opportunity)
                            total_discovered += 1
                
                session.commit()
                logger.info(f"Discovered {total_discovered} new opportunities")
                return total_discovered
                
        except Exception as e:
            session.rollback()
            logger.error(f"Failed to discover opportunities: {e}")
            raise
        finally:
            session.close()
    
    def _extract_common_keywords(self, applications: List[Application]) -> List[str]:
        """
        Extract common keywords from applications
        
        Args:
            applications: List of applications
            
        Returns:
            List of common keywords
        """
        # Combine all job titles and descriptions
        texts = []
        for app in applications:
            text = f"{app.title} {app.description or ''}"
            texts.append(text)
        
        if not texts:
            return []
        
        # Use TF-IDF to find important terms
        vectorizer = TfidfVectorizer(max_features=10, stop_words='english')
        try:
            vectorizer.fit_transform(texts)
            keywords = vectorizer.get_feature_names_out().tolist()
            return keywords
        except:
            # Fallback: extract from titles
            titles = [app.title for app in applications[:5]]
            return titles
    
    def get_recommendations(self, cv_text: str = None) -> List[Dict]:
        """
        Get recommended opportunities based on CV
        
        Args:
            cv_text: CV text content (optional, uses stored scores if not provided)
            
        Returns:
            List of recommended opportunities with scores
        """
        session = data_store.get_session()
        try:
            # Obtener todas las oportunidades no aplicadas
            opportunities = session.query(Opportunity).filter_by(
                is_applied=False
            ).all()
            
            if not opportunities:
                logger.warning("No opportunities available")
                return []
            
            # Si ya tienen similarity_score calculado (por IA), usarlo
            recommendations = []
            for opp in opportunities:
                # Si tiene score guardado, usarlo directamente
                if opp.similarity_score and opp.similarity_score > 0:
                    score = opp.similarity_score
                elif cv_text:
                    # Calcular similarity solo si se proporciona CV y no hay score
                    job_text = f"{opp.title} {opp.description or ''}"
                    score = self._calculate_similarity(cv_text, job_text)
                    opp.similarity_score = score
                else:
                    # Sin score ni CV, usar score neutral
                    score = 0.5
                
                if score >= self.similarity_threshold or opp.similarity_score > 0:
                    recommendations.append({
                        'id': opp.id,
                        'title': opp.title,
                        'company': opp.company,
                        'location': opp.location,
                        'url': opp.url,
                        'similarity_score': round(score * 100, 2)
                    })
            
            session.commit()
            
            # Sort by score
            recommendations.sort(key=lambda x: x['similarity_score'], reverse=True)
            
            logger.info(f"Found {len(recommendations)} recommended opportunities")
            return recommendations[:self.recommendation_limit]
            
        finally:
            session.close()
    
    def _calculate_similarity(self, text1: str, text2: str) -> float:
        """
        Calculate cosine similarity between two texts
        
        Args:
            text1: First text
            text2: Second text
            
        Returns:
            Similarity score (0-1)
        """
        if not text1 or not text2:
            return 0.0
        
        try:
            vectorizer = TfidfVectorizer()
            tfidf_matrix = vectorizer.fit_transform([text1, text2])
            similarity = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:2])[0][0]
            return similarity
        except:
            return 0.0
    
    def _build_post_search_queries(self, keywords: List[str], preferences: str, experience_levels: List[str]) -> List[str]:
        """
        Construir queries de búsqueda inteligentes para posts combinando keywords
        
        Args:
            keywords: Lista de keywords
            preferences: Preferencias del usuario
            experience_levels: Niveles de experiencia buscados
            
        Returns:
            Lista de queries optimizados para buscar en posts
        """
        queries = []
        
        # 1. Combinar tecnologías principales con palabras de oportunidad laboral
        job_terms = ['hiring', 'contratando', 'buscamos', 'vacante', 'oportunidad', 'job opening']
        tech_keywords = [k for k in keywords[:5] if any(tech in k.lower() for tech in 
            ['python', 'java', 'react', 'node', 'developer', 'engineer', 'data', 'machine learning'])]
        
        for tech in tech_keywords[:3]:
            for term in job_terms[:2]:
                queries.append(f"{tech} {term}")
        
        # 2. Combinar nivel de experiencia con términos de trabajo
        if experience_levels:
            for level in experience_levels[:2]:
                queries.append(f"{level} developer hiring")
                queries.append(f"{level} engineer opportunity")
        
        # 3. Keywords directos más relevantes con filtro de empleo
        for kw in keywords[:3]:
            queries.append(f"{kw} #hiring")
            queries.append(f"{kw} job")
        
        # 4. Si hay preferencias específicas, usarlas
        if preferences and len(preferences) > 20:
            # Extraer primeras palabras clave de preferencias
            pref_words = preferences.lower().split()[:50]
            if 'startup' in pref_words or 'innovadora' in pref_words:
                queries.append("startup hiring engineer")
            if 'remoto' in pref_words or 'remote' in pref_words:
                queries.append("remote developer opportunity")
        
        # Limitar y deduplicar
        unique_queries = []
        seen = set()
        for q in queries:
            q_lower = q.lower()
            if q_lower not in seen and len(q) > 5:
                seen.add(q_lower)
                unique_queries.append(q)
        
        logger.info(f"Built {len(unique_queries[:8])} intelligent post search queries")
        return unique_queries[:8]  # Top 8 queries más relevantes
    
    def _extract_keywords_from_cv(self, cv_text: str) -> List[str]:
        """
        Extraer keywords técnicos del CV usando procesamiento de texto
        
        Args:
            cv_text: Texto del CV
            
        Returns:
            Lista de keywords relevantes extraídos del CV
        """
        if not cv_text or len(cv_text) < 50:
            return []
        
        try:
            # Lista de tecnologías y términos técnicos comunes
            tech_terms = {
                # Lenguajes
                'python', 'javascript', 'typescript', 'java', 'c++', 'c#', 'go', 'rust', 'ruby', 'php',
                'kotlin', 'swift', 'scala', 'r', 'matlab', 'sql', 'html', 'css',
                # Frameworks web
                'react', 'angular', 'vue', 'django', 'flask', 'fastapi', 'node.js', 'express',
                'spring', 'laravel', 'rails', 'asp.net', 'next.js', 'nuxt', 'svelte',
                # Mobile
                'react native', 'flutter', 'android', 'ios', 'xamarin',
                # Data & ML
                'pandas', 'numpy', 'scikit-learn', 'tensorflow', 'pytorch', 'keras',
                'machine learning', 'deep learning', 'data science', 'artificial intelligence',
                'nlp', 'computer vision', 'neural networks',
                # DevOps & Cloud
                'docker', 'kubernetes', 'aws', 'azure', 'gcp', 'terraform', 'ansible',
                'jenkins', 'gitlab', 'github actions', 'ci/cd', 'devops',
                # Bases de datos
                'postgresql', 'mysql', 'mongodb', 'redis', 'elasticsearch', 'cassandra',
                'dynamodb', 'oracle', 'sql server',
                # Otros
                'microservices', 'api', 'rest', 'graphql', 'websocket', 'grpc',
                'agile', 'scrum', 'kanban', 'jira', 'git', 'linux', 'bash'
            }
            
            cv_lower = cv_text.lower()
            found_keywords = []
            
            # Buscar términos técnicos en el CV
            for term in tech_terms:
                if term in cv_lower:
                    # Capitalizar apropiadamente
                    if term in ['python', 'java', 'typescript', 'javascript']:
                        found_keywords.append(term.capitalize())
                    elif term in ['aws', 'gcp', 'sql', 'api', 'rest', 'ci/cd', 'nlp']:
                        found_keywords.append(term.upper())
                    elif ' ' in term:
                        found_keywords.append(term.title())
                    else:
                        found_keywords.append(term)
            
            # Usar TF-IDF para encontrar términos importantes adicionales
            try:
                from sklearn.feature_extraction.text import TfidfVectorizer
                
                # Configurar vectorizador para extraer bigramas y trigramas técnicos
                vectorizer = TfidfVectorizer(
                    max_features=20,
                    stop_words='english',
                    ngram_range=(1, 2),  # Unigramas y bigramas
                    min_df=1
                )
                
                tfidf_matrix = vectorizer.fit_transform([cv_text])
                feature_names = vectorizer.get_feature_names_out()
                
                # Obtener los términos con mayor TF-IDF
                tfidf_scores = tfidf_matrix.toarray()[0]
                top_indices = tfidf_scores.argsort()[-10:][::-1]
                
                for idx in top_indices:
                    term = str(feature_names[idx])
                    # Filtrar términos muy cortos o genéricos
                    if len(term) > 2 and term not in ['experience', 'work', 'project', 'team', 'developed']:
                        found_keywords.append(term.title())
                        
            except Exception as e:
                logger.debug(f"TF-IDF extraction skipped: {e}")
            
            # Eliminar duplicados
            unique_keywords = []
            seen = set()
            for kw in found_keywords:
                if kw.lower() not in seen:
                    seen.add(kw.lower())
                    unique_keywords.append(kw)
            
            return unique_keywords[:20]  # Top 20 keywords del CV
            
        except Exception as e:
            logger.warning(f"Failed to extract keywords from CV: {e}")
            return []
    
    def _is_job_related_post(self, post_text: str) -> bool:
        """
        Detectar si un post está relacionado con oportunidades de trabajo
        
        Args:
            post_text: Texto del post
            
        Returns:
            True si parece estar relacionado con trabajos
        """
        job_keywords = [
            'hiring', 'contratando', 'buscamos', 'vacante', 'oportunidad',
            'opening', 'position', 'job', 'trabajo', 'empleo', 'únete',
            'join us', 'apply', 'postular', 'solicitar', 'candidato',
            'team', 'equipo', 'developer', 'engineer', 'desarrollador',
            'ingeniero', 'practicante', 'intern', 'junior', 'senior'
        ]
        
        post_lower = post_text.lower()
        return any(keyword in post_lower for keyword in job_keywords)
    
    def mark_as_applied(self, opportunity_id: int):
        """
        Mark opportunity as applied
        
        Args:
            opportunity_id: ID of opportunity
        """
        session = data_store.get_session()
        try:
            opportunity = session.query(Opportunity).filter_by(id=opportunity_id).first()
            if opportunity:
                opportunity.is_applied = True
                session.commit()
                logger.info(f"Marked opportunity {opportunity_id} as applied")
        finally:
            session.close()
