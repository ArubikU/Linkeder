"""
Basic tests for Linkeder
"""

import pytest
from linkeder.core.config import Config
from linkeder.core.logger import setup_logger


def test_config_initialization():
    """Test configuration initialization"""
    config = Config()
    assert config is not None
    assert config.get('app.name') == 'Linkeder'


def test_logger_setup():
    """Test logger setup"""
    logger = setup_logger('test_logger')
    assert logger is not None
    assert logger.name == 'test_logger'


def test_cv_optimizer_import():
    """Test CV optimizer can be imported"""
    from linkeder.cv_optimizer import CVOptimizer
    assert CVOptimizer is not None


def test_ingestion_service_import():
    """Test ingestion service can be imported"""
    from linkeder.ingestion import IngestionService
    assert IngestionService is not None


def test_opportunity_finder_import():
    """Test opportunity finder can be imported"""
    from linkeder.opportunities import OpportunityFinder
    assert OpportunityFinder is not None


def test_contact_mapper_import():
    """Test contact mapper can be imported"""
    from linkeder.contacts import ContactMapper
    assert ContactMapper is not None
