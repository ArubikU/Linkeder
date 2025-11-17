"""
Opportunities discovery and recommendation module
"""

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
    
    def __init__(self):
        """Initialize opportunity finder"""
        self.similarity_threshold = config.get('opportunities.similarity_threshold', 0.75)
        self.recommendation_limit = config.get('opportunities.recommendation_limit', 20)
        self.cohere_client = None
        
        # Initialize Cohere if API key is available
        api_key = config.cohere_api_key
        if api_key:
            self.cohere_client = cohere.Client(api_key)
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
        experience_level = search_params.get('experience_level', 'Cualquiera')
        job_type = search_params.get('job_type', 'Cualquiera')
        modalities = search_params.get('modalities', [])
        date_posted = search_params.get('date_posted')
        use_ai = search_params.get('use_ai', True)
        search_posts = search_params.get('search_posts', True)
        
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
        
        # Buscar oportunidades
        client = LinkedInClient()
        session = data_store.get_session()
        
        try:
            async with client:
                await client.login()
                
                total_discovered = 0
                all_opportunities = []
                
                # Buscar por cada keyword
                for keyword in optimized_keywords[:5]:  # Limitar a 5 keywords principales
                    keyword = keyword.strip()
                    if not keyword:
                        continue
                    
                    logger.info(f"Searching for: {keyword}")
                    
                    # Construir filtros de búsqueda
                    search_filters = {
                        'location': location,
                        'date_posted': date_posted,
                        'experience_level': experience_level if experience_level != 'Cualquiera' else None,
                        'job_type': job_type if job_type != 'Cualquiera' else None,
                        'remote': 'remote' in modalities if modalities else None,
                    }
                    
                    # Buscar ofertas formales de trabajo
                    jobs = await client.search_jobs(
                        keyword, 
                        filters=search_filters,
                        limit=20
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
                            session.add(opportunity)
                            total_discovered += 1
                            all_opportunities.append({
                                'title': opportunity.title,
                                'company': opportunity.company,
                                'location': opportunity.location,
                                'score': round(similarity_score * 100, 2)
                            })
                    
                    # Buscar en publicaciones/posts si está habilitado
                    if search_posts:
                        logger.info(f"Searching posts for: {keyword}")
                        posts = await client.search_posts(keyword, limit=10)
                        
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
                                    session.add(opportunity)
                                    total_discovered += 1
                                    all_opportunities.append({
                                        'title': opportunity.title,
                                        'company': opportunity.company,
                                        'location': opportunity.location,
                                        'score': round(similarity_score * 100, 2),
                                        'type': 'post'
                                    })
                
                session.commit()
                logger.info(f"Discovered {total_discovered} new opportunities")
                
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
        try:
            
            # Crear prompt para Cohere
            prompt = f"""
Basado en el siguiente CV y las preferencias del usuario, genera una lista de 5-8 keywords/términos de búsqueda
optimizados para encontrar las mejores oportunidades laborales en LinkedIn.

CV (extracto):
{cv_text[:1500]}

Keywords base del usuario: {base_keywords}

Preferencias del usuario: {preferences}

Genera keywords específicos, relevantes y variados que capturen:
1. Tecnologías y habilidades principales del CV
2. Roles y posiciones que encajan con el perfil
3. Preferencias mencionadas por el usuario

Devuelve solo la lista de keywords separados por comas, sin explicaciones adicionales.
"""
            
            response = self.cohere_client.generate(
                prompt=prompt,
                max_tokens=150,
                temperature=0.7
            )
            
            # Parsear respuesta
            keywords_text = response.generations[0].text.strip()
            keywords = [k.strip() for k in keywords_text.split(',')]
            
            # Combinar con keywords base
            if base_keywords:
                base_list = [k.strip() for k in base_keywords.split(',')]
                keywords = list(set(base_list + keywords))
            
            return keywords[:8]  # Limitar a 8
            
        except Exception as e:
            logger.warning(f"Failed to generate AI keywords: {e}")
            # Fallback a keywords base
            return [k.strip() for k in base_keywords.split(',')] if base_keywords else []
    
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
            
            # Usar Cohere para análisis de similitud
            prompt = f"""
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
Responde solo con un número del 0 al 100.
"""
            
            response = self.cohere_client.generate(
                prompt=prompt,
                max_tokens=10,
                temperature=0.3
            )
            
            # Extraer score
            score_text = response.generations[0].text.strip()
            score = float(''.join(filter(str.isdigit, score_text)))
            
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
    
    def get_recommendations(self, cv_text: str) -> List[Dict]:
        """
        Get recommended opportunities based on CV
        
        Args:
            cv_text: CV text content
            
        Returns:
            List of recommended opportunities with scores
        """
        session = data_store.get_session()
        try:
            opportunities = session.query(Opportunity).filter_by(
                is_applied=False
            ).all()
            
            if not opportunities:
                logger.warning("No opportunities available")
                return []
            
            # Calculate similarity scores
            recommendations = []
            for opp in opportunities:
                job_text = f"{opp.title} {opp.description or ''}"
                score = self._calculate_similarity(cv_text, job_text)
                
                if score >= self.similarity_threshold:
                    recommendations.append({
                        'id': opp.id,
                        'title': opp.title,
                        'company': opp.company,
                        'location': opp.location,
                        'url': opp.url,
                        'similarity_score': round(score * 100, 2)
                    })
                    
                    # Update score in database
                    opp.similarity_score = score
            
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
