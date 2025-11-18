"""
CV optimization and analysis module
"""

import json
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import cohere
from PyPDF2 import PdfReader
try:
    import fitz  # PyMuPDF para edición de PDFs
    PYMUPDF_AVAILABLE = True
except ImportError:
    PYMUPDF_AVAILABLE = False
    
try:
    from docx import Document  # python-docx para edición de Word
    DOCX_AVAILABLE = True
except ImportError:
    DOCX_AVAILABLE = False
    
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
        Load CV from PDF or Word file
        
        Args:
            cv_path: Path to CV file (PDF or DOCX)
            
        Returns:
            Extracted text from CV
        """
        path = cv_path or self.cv_path
        file_ext = Path(path).suffix.lower()
        
        try:
            if file_ext == '.docx':
                text = self._load_docx(path)
            elif file_ext == '.pdf':
                text = self._load_pdf(path)
            else:
                raise ValueError(f"Unsupported file format: {file_ext}. Use .pdf or .docx")
            
            self.cv_text = text.strip()
            logger.info(f"Loaded CV from {path} ({len(self.cv_text)} characters)")
            return self.cv_text
            
        except Exception as e:
            logger.error(f"Failed to load CV: {e}")
            raise
    
    def _load_pdf(self, path: str) -> str:
        """Load text from PDF file"""
        reader = PdfReader(path)
        text = ""
        for page in reader.pages:
            text += page.extract_text() + "\n"
        return text
    
    def _load_docx(self, path: str) -> str:
        """Load text from Word document"""
        if not DOCX_AVAILABLE:
            raise RuntimeError("python-docx not installed. Install with: pip install python-docx")
        
        doc = Document(path)
        text = "\n".join([paragraph.text for paragraph in doc.paragraphs])
        return text
    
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
    
    def replace_text_in_pdf(
        self,
        replacements: Dict[str, str],
        output_path: Optional[str] = None
    ) -> str:
        """
        Reemplazar texto en PDF sin reescribirlo completamente
        
        Args:
            replacements: Diccionario con {texto_original: texto_nuevo}
            output_path: Ruta del PDF de salida
            
        Returns:
            Ruta del PDF modificado
            
        Example:
            optimizer.replace_text_in_pdf({
                "Software Developer": "Senior Backend Engineer",
                "Python": "Python, Go, Rust"
            })
        """
        if not PYMUPDF_AVAILABLE:
            raise RuntimeError("PyMuPDF not installed. Install with: pip install PyMuPDF")
        
        input_path = self.cv_path
        if not output_path:
            # Generar nombre automático
            base = Path(input_path)
            output_path = str(base.parent / f"{base.stem}_modified{base.suffix}")
        
        logger.info(f"Replacing text in PDF: {input_path}")
        logger.info(f"Number of replacements: {len(replacements)}")
        
        # Abrir el PDF
        doc = fitz.open(input_path)
        
        total_replacements = 0
        
        # Procesar cada página
        for page_num in range(len(doc)):
            page = doc[page_num]
            
            # Hacer cada reemplazo
            for old_text, new_text in replacements.items():
                # Buscar todas las instancias del texto en la página
                text_instances = page.search_for(old_text)
                
                for inst in text_instances:
                    # Redactar (tapar) el texto viejo
                    page.add_redact_annot(inst, fill=(255, 255, 255))  # Fondo blanco
                    
                    # Aplicar la redacción
                    page.apply_redactions()
                    
                    # Insertar el texto nuevo en la misma posición
                    page.insert_text(
                        inst.tl,  # Top-left corner
                        new_text,
                        fontsize=inst.height * 0.8,  # Ajustar tamaño de fuente
                        color=(0, 0, 0)  # Negro
                    )
                    
                    total_replacements += 1
                    logger.debug(f"Replaced '{old_text}' with '{new_text}' at page {page_num + 1}")
        
        # Guardar el PDF modificado
        doc.save(output_path)
        doc.close()
        
        logger.info(f"PDF saved with {total_replacements} replacements: {output_path}")
        return output_path
    
    def replace_text_in_docx(
        self,
        replacements: Dict[str, str],
        output_path: Optional[str] = None,
        case_sensitive: bool = False
    ) -> str:
        """
        Reemplazar texto en Word preservando TODOS los estilos y formatos
        
        Args:
            replacements: Diccionario con {texto_original: texto_nuevo}
            output_path: Ruta del archivo de salida
            case_sensitive: Si es sensible a mayúsculas/minúsculas
            
        Returns:
            Ruta del documento modificado
            
        Example:
            optimizer.replace_text_in_docx({
                "Desarrollador de Software": "Ingeniero de Software Senior",
                "Python, Java": "Python, Java, Go, Kubernetes"
            })
        """
        if not DOCX_AVAILABLE:
            raise RuntimeError("python-docx not installed. Install with: pip install python-docx")
        
        input_path = self.cv_path
        if not output_path:
            base = Path(input_path)
            output_path = str(base.parent / f"{base.stem}_modified{base.suffix}")
        
        logger.info(f"Replacing text in Word document: {input_path}")
        logger.info(f"Number of replacements: {len(replacements)}")
        
        # Abrir el documento
        doc = Document(input_path)
        
        total_replacements = 0
        
        # Función para reemplazar en un run manteniendo formato
        def replace_in_run(run, old_text, new_text, case_sensitive):
            """Reemplaza texto en un run preservando todo el formato"""
            text = run.text
            if case_sensitive:
                if old_text in text:
                    run.text = text.replace(old_text, new_text)
                    return text.count(old_text)
            else:
                # Case insensitive usando regex
                pattern = re.compile(re.escape(old_text), re.IGNORECASE)
                matches = pattern.findall(text)
                if matches:
                    run.text = pattern.sub(new_text, text)
                    return len(matches)
            return 0
        
        # Reemplazar en párrafos
        for paragraph in doc.paragraphs:
            for old_text, new_text in replacements.items():
                for run in paragraph.runs:
                    count = replace_in_run(run, old_text, new_text, case_sensitive)
                    if count > 0:
                        total_replacements += count
                        logger.debug(f"Replaced '{old_text}' with '{new_text}' ({count} times) in paragraph")
        
        # Reemplazar en tablas
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    for paragraph in cell.paragraphs:
                        for old_text, new_text in replacements.items():
                            for run in paragraph.runs:
                                count = replace_in_run(run, old_text, new_text, case_sensitive)
                                if count > 0:
                                    total_replacements += count
                                    logger.debug(f"Replaced '{old_text}' with '{new_text}' ({count} times) in table")
        
        # Reemplazar en headers y footers
        for section in doc.sections:
            # Header
            header = section.header
            for paragraph in header.paragraphs:
                for old_text, new_text in replacements.items():
                    for run in paragraph.runs:
                        count = replace_in_run(run, old_text, new_text, case_sensitive)
                        if count > 0:
                            total_replacements += count
            
            # Footer
            footer = section.footer
            for paragraph in footer.paragraphs:
                for old_text, new_text in replacements.items():
                    for run in paragraph.runs:
                        count = replace_in_run(run, old_text, new_text, case_sensitive)
                        if count > 0:
                            total_replacements += count
        
        # Guardar el documento modificado
        doc.save(output_path)
        
        logger.info(f"Word document saved with {total_replacements} replacements: {output_path}")
        return output_path
    
    def optimize_cv_for_job(
        self,
        job_title: str,
        job_description: str,
        output_path: Optional[str] = None
    ) -> Tuple[str, Dict[str, str]]:
        """
        Optimizar CV para un trabajo específico usando reemplazo de texto
        Detecta automáticamente si es PDF o Word y usa el método apropiado
        
        Args:
            job_title: Título del trabajo objetivo
            job_description: Descripción del trabajo
            output_path: Ruta del archivo optimizado
            
        Returns:
            Tupla de (ruta_archivo, diccionario_reemplazos)
        """
        if not self.cohere_client:
            logger.warning("Cohere not available. Using basic optimization.")
            return self._basic_optimization(job_title, job_description, output_path)
        
        if not self.cv_text:
            self.load_cv()
        
        # Detectar tipo de archivo
        file_ext = Path(self.cv_path).suffix.lower()
        
        # Usar IA para generar sugerencias de reemplazo
        prompt = f"""
Given this CV and job description, suggest specific text replacements to better match the job.
Provide ONLY a JSON object with key-value pairs where key is the text to replace and value is the new text.
Keep replacements concise and factual. Focus on rephrasing existing skills/experience, not inventing new ones.

CV (excerpt):
{self.cv_text[:1500]}

Target Job: {job_title}
Job Description (excerpt):
{job_description[:800]}

Respond with ONLY a valid JSON object like:
{{"old phrase 1": "new phrase 1", "old phrase 2": "new phrase 2"}}
"""
        
        try:
            response = self.cohere_client.chat(
                message=prompt,
                temperature=0.3,
                max_tokens=500
            )
            
            # Extraer JSON de la respuesta
            response_text = response.text.strip()
            
            # Buscar JSON en la respuesta
            json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
            if json_match:
                replacements = json.loads(json_match.group())
                logger.info(f"AI generated {len(replacements)} replacement suggestions")
            else:
                logger.warning("Could not parse AI response as JSON")
                replacements = {}
                
        except Exception as e:
            logger.error(f"AI optimization failed: {e}")
            replacements = {}
        
        # Si no hay reemplazos de IA, usar básicos
        if not replacements:
            return self._basic_optimization(job_title, job_description, output_path)
        
        # Aplicar reemplazos según el tipo de archivo
        if file_ext == '.docx':
            output_path = self.replace_text_in_docx(replacements, output_path)
        elif file_ext == '.pdf':
            output_path = self.replace_text_in_pdf(replacements, output_path)
        else:
            raise ValueError(f"Unsupported file format: {file_ext}")
        
        return output_path, replacements
    
    def _basic_optimization(
        self,
        job_title: str,
        job_description: str,
        output_path: Optional[str] = None
    ) -> Tuple[str, Dict[str, str]]:
        """
        Optimización básica sin IA (fallback)
        """
        # Extraer skills del job description
        job_skills = self._extract_skills(job_description)
        
        # Crear reemplazos simples si el CV no menciona skills clave
        replacements = {}
        
        # Ejemplo: Si el CV dice "Developer" y el job requiere título específico
        if "developer" in self.cv_text.lower() and job_title.lower() != "developer":
            # Buscar patrón común y sugerir reemplazo
            pass
        
        logger.info("Using basic optimization (no AI)")
        
        if not replacements:
            # Si no hay nada que reemplazar, solo copiar el archivo
            input_path = Path(self.cv_path)
            if not output_path:
                output_path = str(input_path.parent / f"{input_path.stem}_optimized{input_path.suffix}")
            
            import shutil
            shutil.copy(input_path, output_path)
            logger.info(f"No replacements needed. CV copied to: {output_path}")
        
        return output_path, replacements
