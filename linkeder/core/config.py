"""
Configuration module for Linkeder
Loads settings from .env and config.yaml
"""

import os
from pathlib import Path
from typing import Any, Dict

import yaml
from dotenv import load_dotenv


class Config:
    """Configuration manager for Linkeder application"""
    
    def __init__(self, config_path: str = "config.yaml"):
        """
        Initialize configuration
        
        Args:
            config_path: Path to YAML configuration file
        """
        # Load environment variables
        load_dotenv()
        
        # Load YAML config
        self.config_path = Path(config_path)
        self._config: Dict[str, Any] = {}
        
        if self.config_path.exists():
            with open(self.config_path, 'r', encoding='utf-8') as f:
                self._config = yaml.safe_load(f) or {}
    
    def get(self, key: str, default: Any = None) -> Any:
        """
        Get configuration value by dot-notation key
        
        Args:
            key: Configuration key (e.g., 'app.name')
            default: Default value if key not found
            
        Returns:
            Configuration value
        """
        keys = key.split('.')
        value = self._config
        
        for k in keys:
            if isinstance(value, dict):
                value = value.get(k)
            else:
                return default
        
        return value if value is not None else default
    
    @property
    def linkedin_email(self) -> str:
        """Get LinkedIn email from environment"""
        return os.getenv('LINKEDIN_EMAIL', '')
    
    @property
    def linkedin_password(self) -> str:
        """Get LinkedIn password from environment"""
        return os.getenv('LINKEDIN_PASSWORD', '')
    
    @property
    def cohere_api_key(self) -> str:
        """Get Cohere API key from environment"""
        return os.getenv('COHERE_API_KEY', '')
    
    @property
    def database_url(self) -> str:
        """Get database URL from environment"""
        return os.getenv('DATABASE_URL', 'sqlite:///./data/linkeder.db')
    
    @property
    def log_level(self) -> str:
        """Get log level from environment"""
        return os.getenv('LOG_LEVEL', 'INFO')
    
    @property
    def log_file(self) -> str:
        """Get log file path from environment"""
        return os.getenv('LOG_FILE', './logs/linkeder.log')
    
    @property
    def dashboard_host(self) -> str:
        """Get dashboard host from environment"""
        return os.getenv('DASHBOARD_HOST', '127.0.0.1')
    
    @property
    def dashboard_port(self) -> int:
        """Get dashboard port from environment"""
        return int(os.getenv('DASHBOARD_PORT', '8050'))
    
    @property
    def headless(self) -> bool:
        """Get headless browser mode from environment"""
        return os.getenv('HEADLESS', 'true').lower() == 'true'
    
    @property
    def browser_type(self) -> str:
        """Get browser type from environment"""
        return os.getenv('BROWSER_TYPE', 'chromium')
    
    @property
    def cv_path(self) -> str:
        """Get CV path from environment"""
        return os.getenv('CV_PATH', './data/cv.pdf')
    
    @property
    def cv_versions_dir(self) -> str:
        """Get CV versions directory from environment"""
        return os.getenv('CV_VERSIONS_DIR', './data/cv_versions')


# Global config instance
config = Config()
