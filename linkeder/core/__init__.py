"""Core module initialization"""

from linkeder.core.config import config, Config
from linkeder.core.logger import logger, setup_logger
from linkeder.core.data_store import data_store, DataStore, Application, Opportunity, Contact, CVVersion

__all__ = [
    "config",
    "Config",
    "logger",
    "setup_logger",
    "data_store",
    "DataStore",
    "Application",
    "Opportunity",
    "Contact",
    "CVVersion"
]
