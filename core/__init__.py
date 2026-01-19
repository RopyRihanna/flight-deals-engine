"""
Core module for Pearl Hunter

Contains shared utilities, logging, and data models.
"""

from core.logging_config import (
    configure_logging,
    get_logger,
    logger,
    log_pearl_found,
    log_scan_started,
    log_scan_completed,
    log_api_error,
    log_wordpress_publish,
)

from core.models import (
    FlightDeal,
    Pearl,
    PearlScore,
    Destination,
    ScanResult,
    Airport,
    FlightType,
    TripType,
    PearlStatus,
)

__all__ = [
    # Logging
    'configure_logging',
    'get_logger',
    'logger',
    'log_pearl_found',
    'log_scan_started',
    'log_scan_completed',
    'log_api_error',
    'log_wordpress_publish',
    # Models
    'FlightDeal',
    'Pearl',
    'PearlScore',
    'Destination',
    'ScanResult',
    'Airport',
    'FlightType',
    'TripType',
    'PearlStatus',
]
