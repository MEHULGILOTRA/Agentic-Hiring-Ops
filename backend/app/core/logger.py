"""
Centralized logging configuration.
"""
import logging
import sys
from typing import Optional
from app.constants import LOG_FORMAT


_loggers: dict[str, logging.Logger] = {}


def setup_logger(name: str, level: Optional[str] = None) -> logging.Logger:
    """
    Create or retrieve a configured logger instance.
    
    Args:
        name: Logger name (typically __name__ of the calling module)
        level: Optional logging level override (DEBUG, INFO, WARNING, ERROR, CRITICAL)
    
    Returns:
        Configured logger instance
    """
    # Return existing logger if already configured
    if name in _loggers:
        return _loggers[name]
    
    logger = logging.getLogger(name)
    
    # Prevent duplicate handlers
    if logger.handlers:
        return logger
    
    # Set level from config or parameter
    if level:
        logger.setLevel(getattr(logging, level.upper()))
    else:
        from app.config import cfg
        logger.setLevel(getattr(logging, cfg.log_level))
    
    # Create console handler
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter(LOG_FORMAT))
    
    logger.addHandler(handler)
    logger.propagate = False
    
    # Cache the logger
    _loggers[name] = logger
    
    return logger


def get_logger(name: str) -> logging.Logger:
    """
    Get an existing logger or create a new one.
    
    Args:
        name: Logger name
    
    Returns:
        Logger instance
    """
    return _loggers.get(name) or setup_logger(name)
