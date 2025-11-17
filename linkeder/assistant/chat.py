"""
AI Assistant module for conversational interactions
"""

from typing import List, Dict, Optional
import cohere

from linkeder.core.config import config
from linkeder.core.logger import logger


class Assistant:
    """AI-powered assistant for job search guidance"""
    
    def __init__(self):
        """Initialize AI assistant"""
        self.max_length = config.get('assistant.max_length', 512)
        self.temperature = config.get('assistant.temperature', 0.7)
        self.conversation_history: List[Dict[str, str]] = []
        self.history_limit = config.get('assistant.conversation_history_limit', 10)
        
        logger.info("Initializing AI assistant with Cohere")
        
        try:
            # Initialize Cohere client
            api_key = config.cohere_api_key
            if not api_key:
                raise ValueError("Cohere API key not found in configuration")
            
            self.cohere_client = cohere.Client(api_key)
            logger.info("AI assistant initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to load AI assistant: {e}")
            self.cohere_client = None
    
    def chat(self, user_message: str) -> str:
        """
        Chat with the assistant
        
        Args:
            user_message: User's message
            
        Returns:
            Assistant's response
        """
        if not self.cohere_client:
            return "Sorry, the AI assistant is not available. Please configure Cohere API key."
        
        # Add to conversation history
        self.conversation_history.append({
            'role': 'user',
            'content': user_message
        })
        
        # Build prompt from conversation history
        prompt = self._build_prompt()
        
        try:
            # Generate response using Cohere
            response = self.cohere_client.generate(
                prompt=prompt,
                max_tokens=self.max_length,
                temperature=self.temperature,
                stop_sequences=["User:", "Assistant:"]
            )
            
            # Extract assistant's response
            assistant_message = response.generations[0].text.strip()
            
            # Add to conversation history
            self.conversation_history.append({
                'role': 'assistant',
                'content': assistant_message
            })
            
            # Trim history if needed
            if len(self.conversation_history) > self.history_limit * 2:
                self.conversation_history = self.conversation_history[-(self.history_limit * 2):]
            
            return assistant_message
            
        except Exception as e:
            logger.error(f"Failed to generate response: {e}")
            return "I'm sorry, I encountered an error processing your request."
    
    def _build_prompt(self) -> str:
        """Build conversation prompt from history"""
        prompt = "You are a helpful job search assistant specialized in career guidance, LinkedIn optimization, CV improvement, and job hunting strategies. Provide practical, actionable advice.\n\n"
        
        for entry in self.conversation_history[-10:]:  # Last 5 turns
            role = entry['role'].capitalize()
            content = entry['content']
            prompt += f"{role}: {content}\n"
        
        prompt += "Assistant:"
        return prompt
    
    def generate_networking_message(
        self,
        contact_name: str,
        company: str,
        job_title: Optional[str] = None
    ) -> str:
        """
        Generate a networking message
        
        Args:
            contact_name: Contact's name
            company: Company name
            job_title: Job title if applicable
            
        Returns:
            Generated message
        """
        if job_title:
            prompt = f"Write a professional LinkedIn networking message to {contact_name} at {company} about the {job_title} position."
        else:
            prompt = f"Write a professional LinkedIn networking message to {contact_name} at {company} expressing interest in opportunities."
        
        return self.chat(prompt)
    
    def get_interview_tips(self, job_title: str, company: str) -> str:
        """
        Get interview preparation tips
        
        Args:
            job_title: Job title
            company: Company name
            
        Returns:
            Interview tips
        """
        prompt = f"Provide interview preparation tips for a {job_title} position at {company}."
        return self.chat(prompt)
    
    def optimize_cv_section(self, section_text: str, job_description: str) -> str:
        """
        Get suggestions to optimize a CV section
        
        Args:
            section_text: Current CV section text
            job_description: Target job description
            
        Returns:
            Optimization suggestions
        """
        prompt = f"""
Suggest improvements for this CV section to better match this job description:

CV Section:
{section_text}

Job Description:
{job_description[:500]}

Suggestions:
"""
        return self.chat(prompt)
    
    def clear_history(self):
        """Clear conversation history"""
        self.conversation_history = []
        logger.info("Conversation history cleared")
    
    def get_history(self) -> List[Dict[str, str]]:
        """Get conversation history"""
        return self.conversation_history.copy()
