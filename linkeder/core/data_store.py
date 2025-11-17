"""
Database and data storage module for Linkeder
"""

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
from sqlalchemy import (
    Column, Integer, String, Text, Float, DateTime, Boolean,
    create_engine, MetaData, Table
)
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy.pool import StaticPool

from linkeder.core.config import config
from linkeder.core.logger import logger


Base = declarative_base()


class Application(Base):
    """Job application model"""
    __tablename__ = 'applications'
    
    id = Column(Integer, primary_key=True)
    job_id = Column(String(255), unique=True, index=True)
    title = Column(String(500))
    company = Column(String(255))
    location = Column(String(255))
    seniority = Column(String(100))
    description = Column(Text)
    requirements = Column(Text)
    skills = Column(Text)  # JSON string
    status = Column(String(50))  # applied, viewed, rejected, interview, etc.
    applied_date = Column(DateTime)
    last_updated = Column(DateTime, default=datetime.utcnow)
    url = Column(String(1000))
    match_score = Column(Float, default=0.0)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            'id': self.id,
            'job_id': self.job_id,
            'title': self.title,
            'company': self.company,
            'location': self.location,
            'seniority': self.seniority,
            'description': self.description,
            'requirements': self.requirements,
            'skills': self.skills,
            'status': self.status,
            'applied_date': self.applied_date,
            'last_updated': self.last_updated,
            'url': self.url,
            'match_score': self.match_score
        }


class Opportunity(Base):
    """Job opportunity model"""
    __tablename__ = 'opportunities'
    
    id = Column(Integer, primary_key=True)
    job_id = Column(String(255), unique=True, index=True)
    title = Column(String(500))
    company = Column(String(255))
    location = Column(String(255))
    description = Column(Text)
    skills = Column(Text)  # JSON string
    url = Column(String(1000))
    similarity_score = Column(Float, default=0.0)
    discovered_date = Column(DateTime, default=datetime.utcnow)
    is_applied = Column(Boolean, default=False)


class Contact(Base):
    """Professional contact model"""
    __tablename__ = 'contacts'
    
    id = Column(Integer, primary_key=True)
    linkedin_id = Column(String(255), unique=True, index=True)
    name = Column(String(255))
    role = Column(String(255))
    company = Column(String(255))
    connection_level = Column(String(50))  # 1st, 2nd, 3rd
    profile_url = Column(String(1000))
    added_date = Column(DateTime, default=datetime.utcnow)


class CVVersion(Base):
    """CV version model"""
    __tablename__ = 'cv_versions'
    
    id = Column(Integer, primary_key=True)
    version_name = Column(String(255), unique=True)
    file_path = Column(String(1000))
    profile_type = Column(String(100))  # technical, data_science, etc.
    created_date = Column(DateTime, default=datetime.utcnow)
    avg_match_score = Column(Float, default=0.0)


class DataStore:
    """Database manager for Linkeder"""
    
    def __init__(self, database_url: Optional[str] = None):
        """
        Initialize database connection
        
        Args:
            database_url: Database connection string
        """
        self.database_url = database_url or config.database_url
        
        # Create engine
        if self.database_url.startswith('sqlite'):
            self.engine = create_engine(
                self.database_url,
                connect_args={"check_same_thread": False},
                poolclass=StaticPool,
                echo=config.get('database.echo', False)
            )
        else:
            self.engine = create_engine(
                self.database_url,
                pool_size=config.get('database.pool_size', 5),
                max_overflow=config.get('database.max_overflow', 10),
                echo=config.get('database.echo', False)
            )
        
        # Create tables
        Base.metadata.create_all(self.engine)
        
        # Create session factory
        self.SessionLocal = sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=self.engine
        )
        
        logger.info(f"Database initialized: {self.database_url}")
    
    def get_session(self):
        """Get database session"""
        return self.SessionLocal()
    
    def export_to_csv(self, table_name: str, output_path: str) -> None:
        """
        Export table to CSV
        
        Args:
            table_name: Name of table to export
            output_path: Path to output CSV file
        """
        df = pd.read_sql_table(table_name, self.engine)
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(output_path, index=False)
        logger.info(f"Exported {table_name} to {output_path}")
    
    def import_from_csv(self, table_name: str, csv_path: str) -> None:
        """
        Import data from CSV to table
        
        Args:
            table_name: Name of target table
            csv_path: Path to CSV file
        """
        df = pd.read_csv(csv_path)
        df.to_sql(table_name, self.engine, if_exists='append', index=False)
        logger.info(f"Imported {csv_path} to {table_name}")


# Global data store instance
data_store = DataStore()
