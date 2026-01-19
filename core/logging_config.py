"""
Logging Configuration for Pearl Hunter

Structured logging with structlog for better observability.
"""

import logging
import sys
from datetime import datetime
from typing import Optional

import structlog


def configure_logging(
    log_level: str = "INFO",
    log_file: Optional[str] = None,
    json_format: bool = False
) -> None:
    """
    Configure structured logging for the application.
    
    Args:
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR)
        log_file: Optional path to log file
        json_format: If True, output JSON logs (good for production)
    """
    # Configure standard library logging
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=getattr(logging, log_level.upper()),
    )
    
    # Common processors
    processors = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.StackInfoRenderer(),
        structlog.dev.set_exc_info,
        structlog.processors.TimeStamper(fmt="iso"),
    ]
    
    if json_format:
        # JSON output for production
        processors.append(structlog.processors.JSONRenderer())
    else:
        # Pretty console output for development
        processors.append(structlog.dev.ConsoleRenderer(colors=True))
    
    structlog.configure(
        processors=processors,
        wrapper_class=structlog.make_filtering_bound_logger(
            getattr(logging, log_level.upper())
        ),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )
    
    # Add file handler if specified
    if log_file:
        file_handler = logging.FileHandler(log_file)
        file_handler.setLevel(getattr(logging, log_level.upper()))
        logging.getLogger().addHandler(file_handler)


def get_logger(name: str = None):
    """
    Get a structured logger instance.
    
    Usage:
        logger = get_logger(__name__)
        logger.info("pearl_found", origin="KRK", destination="BGY", price=164)
    """
    return structlog.get_logger(name)


# Pre-configured logger for quick imports
logger = get_logger("pearl_hunter")


# Convenience functions for Pearl Hunter specific events
def log_pearl_found(origin: str, destination: str, price: float, score: int, airline: str):
    """Log when a pearl is found"""
    logger.info(
        "pearl_found",
        origin=origin,
        destination=destination,
        price=price,
        score=score,
        airline=airline
    )


def log_scan_started(origins_count: int, destinations_count: int, mode: str = "priority"):
    """Log when a scan starts"""
    logger.info(
        "scan_started",
        origins=origins_count,
        destinations=destinations_count,
        mode=mode,
        timestamp=datetime.now().isoformat()
    )


def log_scan_completed(routes_scanned: int, pearls_found: int, duration_seconds: float):
    """Log when a scan completes"""
    logger.info(
        "scan_completed",
        routes_scanned=routes_scanned,
        pearls_found=pearls_found,
        duration_seconds=round(duration_seconds, 2)
    )


def log_api_error(api_name: str, error: str, retry_count: int = 0):
    """Log API errors"""
    logger.error(
        "api_error",
        api=api_name,
        error=error,
        retry_count=retry_count
    )


def log_wordpress_publish(post_id: int, status: str, title: str):
    """Log WordPress publishing events"""
    logger.info(
        "wordpress_publish",
        post_id=post_id,
        status=status,
        title=title
    )
