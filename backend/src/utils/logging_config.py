"""Logging configuration for the Wraith backend."""

import logging
import os
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Optional


def setup_logging(
    log_level: Optional[str] = None,
    log_file: Optional[str] = None,
    log_dir: Optional[str] = None,
) -> logging.Logger:
    """
    Configure application logging with both console and file handlers.

    Args:
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
                   Defaults to LOG_LEVEL env var or INFO
        log_file: Log file name (defaults to 'wraith.log')
        log_dir: Log directory (defaults to 'logs' in backend root)

    Returns:
        Configured root logger instance

    Example:
        >>> logger = setup_logging()
        >>> logger.info("Application started")
    """
    # Determine log level from env or parameter
    if log_level is None:
        log_level = os.getenv("LOG_LEVEL", "INFO")

    level = getattr(logging, log_level.upper(), logging.INFO)

    # Create logger
    logger = logging.getLogger()
    logger.setLevel(level)

    # Clear existing handlers
    logger.handlers.clear()

    # Create formatter with detailed information
    formatter = logging.Formatter(
        fmt="%(asctime)s - %(name)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Console handler (stdout)
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # File handler (rotating)
    if log_file or os.getenv("LOG_FILE"):
        if log_dir is None:
            log_dir = os.getenv("LOG_DIR", "logs")

        # Create log directory if it doesn't exist
        log_path = Path(log_dir)
        log_path.mkdir(parents=True, exist_ok=True)

        # Set up rotating file handler (max 10MB per file, keep 5 backups)
        if log_file is None:
            log_file = os.getenv("LOG_FILE", "wraith.log")

        file_path = log_path / log_file
        file_handler = RotatingFileHandler(
            file_path,
            maxBytes=10 * 1024 * 1024,  # 10MB
            backupCount=5,
            encoding="utf-8",
        )
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

        logger.info(f"Logging to file: {file_path}")

    return logger


def get_logger(name: str) -> logging.Logger:
    """
    Get a logger instance for a specific module.

    Args:
        name: Logger name (typically __name__ from calling module)

    Returns:
        Logger instance

    Example:
        >>> logger = get_logger(__name__)
        >>> logger.debug("Debug message")
    """
    return logging.getLogger(name)


# Security-focused logger for sensitive operations
def get_security_logger() -> logging.Logger:
    """
    Get a dedicated security logger for audit trail.

    This logger always writes to a separate security.log file
    regardless of general logging configuration.

    Returns:
        Security logger instance

    Example:
        >>> sec_logger = get_security_logger()
        >>> sec_logger.warning("Potential prompt injection detected", extra={"ip": "1.2.3.4"})
    """
    logger = logging.getLogger("security")

    # Only configure if not already configured
    if not logger.handlers:
        logger.setLevel(logging.INFO)
        logger.propagate = False  # Don't propagate to root logger

        # Create logs directory
        log_dir = Path(os.getenv("LOG_DIR", "logs"))
        log_dir.mkdir(parents=True, exist_ok=True)

        # Security log file (rotating)
        security_file = log_dir / "security.log"
        handler = RotatingFileHandler(
            security_file,
            maxBytes=10 * 1024 * 1024,  # 10MB
            backupCount=10,  # Keep more backups for security logs
            encoding="utf-8",
        )

        formatter = logging.Formatter(
            fmt="%(asctime)s - SECURITY - %(levelname)s - %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)

    return logger
