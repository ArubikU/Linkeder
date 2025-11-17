"""
CV optimization and analysis module
"""

import json
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import cohere
from PyPDF2 import PdfReader
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from linkeder.core.config import config
from linkeder.core.data_store import data_store, Application, CVVersion
from linkeder.core.logger import logger


class CVOptimizer:
    """CV optimization and analysis engine"""
    
    def __init__(self, cv_path: Optional[str] = None):
        """
        Initialize CV optimizer
        
        Args:
            cv_path: Path to CV PDF file
        """
        self.cv_path = cv_path or config.cv_path
        self.cv_text = ""
        self.cohere_client = None
        
        # Initialize Cohere if API key is available
        api_key = config.cohere_api_key
        if api_key:
            self.cohere_client = cohere.Client(api_key)
            logger.info("Cohere client initialized")
        else:
            logger.warning("Cohere API key not found. AI features will be limited.")
    
    def load_cv(self, cv_path: Optional[str] = None) -> str:
        """
        Load CV from PDF file
        
        Args:
            cv_path: Path to CV PDF file
            
        Returns:
            Extracted text from CV
        """
        path = cv_path or self.cv_path
        
        try:
            reader = PdfReader(path)
            text = ""
            for page in reader.pages:
                text += page.extract_text() + "\n"
            
            self.cv_text = text.strip()
            logger.info(f"Loaded CV from {path} ({len(self.cv_text)} characters)")
            return self.cv_text
            
        except Exception as e:
            logger.error(f"Failed to load CV: {e}")
            raise
    
    def analyze_job_match(self, job_description: str) -> Dict:
        """
        Analyze CV match against job description
        
        Args:
            job_description: Job description text
            
        Returns:
            Dictionary with match analysis
        """
        if not self.cv_text:
            self.load_cv()
        
        # Calculate similarity score
        vectorizer = TfidfVectorizer()
        tfidf_matrix = vectorizer.fit_transform([self.cv_text, job_description])
        similarity = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:2])[0][0]
        
        # Extract skills from job description
        job_skills = self._extract_skills(job_description)
        cv_skills = self._extract_skills(self.cv_text)
        
        # Find missing skills
        missing_skills = set(job_skills) - set(cv_skills)
        matching_skills = set(job_skills) & set(cv_skills)
        
        analysis = {
            'match_score': round(similarity * 100, 2),
            'total_job_skills': len(job_skills),
            'matching_skills': list(matching_skills),
            'missing_skills': list(missing_skills),
            'skill_match_rate': round(len(matching_skills) / max(len(job_skills), 1) * 100, 2)
        }
        
        logger.info(f"Match score: {analysis['match_score']}%")
        return analysis
    
    def _extract_skills(self, text: str) -> List[str]:
        """
        Extract technical skills from text (simplified version)
        
        Args:
            text: Text to extract skills from
            
        Returns:
            List of identified skills
        """
        # Common tech skills (this should be expanded significantly)
        common_skills = [
            'python', 'java', 'javascript', 'typescript', 'c++', 'c#', 'go', 'rust',
            'react', 'angular', 'vue', 'node.js', 'django', 'flask', 'fastapi',
            'sql', 'postgresql', 'mysql', 'mongodb', 'redis',
            'aws', 'azure', 'gcp', 'docker', 'kubernetes',
            'machine learning', 'deep learning', 'tensorflow', 'pytorch',
            'git', 'ci/cd', 'agile', 'scrum',
            'rest api', 'graphql', 'microservices'
        ]
        
        text_lower = text.lower()
        found_skills = [skill for skill in common_skills if skill in text_lower]
        
        return found_skills
    
    def generate_suggestions(self, job_description: str) -> List[str]:
        """
        Generate CV improvement suggestions based on job description
        
        Args:
            job_description: Job description text
            
        Returns:
            List of suggestions
        """
        analysis = self.analyze_job_match(job_description)
        suggestions = []
        
        # Suggest adding missing skills
        if analysis['missing_skills']:
            suggestions.append(
                f"Consider adding these skills to your CV: {', '.join(analysis['missing_skills'][:5])}"
            )
        
        # Suggest improving match score
        if analysis['match_score'] < 70:
            suggestions.append(
                "Your CV has a low match score. Consider tailoring it more closely to the job requirements."
            )
        
        # Use Cohere for AI-powered suggestions
        if self.cohere_client:
            try:
                ai_suggestions = self._generate_ai_suggestions(job_description)
                suggestions.extend(ai_suggestions)
            except Exception as e:
                logger.warning(f"Failed to generate AI suggestions: {e}")
        
        return suggestions
    
    def _generate_ai_suggestions(self, job_description: str) -> List[str]:
        """
        Generate AI-powered suggestions using Cohere
        
        Args:
            job_description: Job description text
            
        Returns:
            List of AI-generated suggestions
        """
        prompt = f"""
Based on the following CV and job description, provide 3-5 specific suggestions 
to improve the CV's match with this job.

CV:
{self.cv_text[:2000]}

Job Description:
{job_description[:1000]}

Provide actionable suggestions:
"""
        
        response = self.cohere_client.generate(
            prompt=prompt,
            max_tokens=300,
            temperature=0.7
        )
        
        # Parse suggestions from response
        suggestions_text = response.generations[0].text.strip()
        suggestions = [s.strip() for s in suggestions_text.split('\n') if s.strip()]
        
        return suggestions[:5]
    
    def generate_cv_version(
        self,
        profile_type: str,
        output_dir: Optional[str] = None
    ) -> str:
        """
        Generate optimized CV version for specific profile type
        
        Args:
            profile_type: Type of profile (technical, data_science, etc.)
            output_dir: Output directory for CV version
            
        Returns:
            Path to generated CV version
        """
        if not self.cohere_client:
            raise RuntimeError("Cohere API key required for CV generation")
        
        if not self.cv_text:
            self.load_cv()
        
        output_dir = output_dir or config.cv_versions_dir
        Path(output_dir).mkdir(parents=True, exist_ok=True)
        
        logger.info(f"Generating CV version for {profile_type}")
        
        # Generate optimized CV using Cohere
        prompt = f"""
Rewrite the following CV to optimize it for {profile_type} positions.
Highlight relevant skills, experience, and achievements.
Keep the same factual information but reorganize and emphasize key points.

Original CV:
{self.cv_text}

Optimized CV for {profile_type}:
"""
        
        response = self.cohere_client.generate(
            prompt=prompt,
            max_tokens=2000,
            temperature=0.5
        )
        
        optimized_text = response.generations[0].text.strip()
        
        # Save to file
        output_path = Path(output_dir) / f"cv_{profile_type}.txt"
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(optimized_text)
        
        # Store in database
        session = data_store.get_session()
        try:
            cv_version = CVVersion(
                version_name=profile_type,
                file_path=str(output_path),
                profile_type=profile_type
            )
            session.add(cv_version)
            session.commit()
            logger.info(f"Generated CV version: {output_path}")
        finally:
            session.close()
        
        return str(output_path)
    
    def analyze_all_applications(self) -> Dict:
        """
        Analyze CV match against all stored applications
        
        Returns:
            Dictionary with analysis results
        """
        if not self.cv_text:
            self.load_cv()
        
        session = data_store.get_session()
        try:
            applications = session.query(Application).all()
            
            results = {
                'total_applications': len(applications),
                'avg_match_score': 0.0,
                'top_matches': [],
                'low_matches': []
            }
            
            scores = []
            for app in applications:
                # Construir texto de la oferta usando información disponible
                # Si no hay descripción, usar título + empresa + ubicación + skills
                job_text = f"{app.title or ''} {app.company or ''} {app.location or ''} {app.description or ''} {app.requirements or ''} {app.skills or ''}".strip()
                
                if job_text:
                    analysis = self.analyze_job_match(job_text)
                    score = analysis['match_score']
                    scores.append(score)
                    
                    # Update application match score
                    app.match_score = score
                    
                    # Track top and low matches
                    if score >= 70:
                        results['top_matches'].append({
                            'title': app.title,
                            'company': app.company,
                            'score': score
                        })
                    elif score < 40:
                        results['low_matches'].append({
                            'title': app.title,
                            'company': app.company,
                            'score': score
                        })
            
            if scores:
                results['avg_match_score'] = round(sum(scores) / len(scores), 2)
            
            session.commit()
            logger.info(f"Analyzed {len(applications)} applications")
            return results
            
        finally:
            session.close()
