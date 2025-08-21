"""
Enhanced logging configuration for the Monoes CRM Telegram Bot.
"""

import logging
import logging.handlers
import sys
import os
import json
from datetime import datetime
from typing import Dict, Any


class StructuredFormatter(logging.Formatter):
    """Custom formatter for structured logging with JSON output."""
    
    def format(self, record):
        """Format log record as structured JSON."""
        log_entry = {
            'timestamp': datetime.utcnow().isoformat() + 'Z',
            'level': record.levelname,
            'logger': record.name,
            'message': record.getMessage(),
            'module': record.module,
            'function': record.funcName,
            'line': record.lineno,
        }
        
        # Add extra fields if present
        if hasattr(record, 'user_id'):
            log_entry['user_id'] = record.user_id
        if hasattr(record, 'username'):
            log_entry['username'] = record.username
        if hasattr(record, 'command'):
            log_entry['command'] = record.command
        if hasattr(record, 'module_name'):
            log_entry['module_name'] = record.module_name
        if hasattr(record, 'error_type'):
            log_entry['error_type'] = record.error_type
        if hasattr(record, 'response_time'):
            log_entry['response_time'] = record.response_time
        if hasattr(record, 'status_code'):
            log_entry['status_code'] = record.status_code
        if hasattr(record, 'url'):
            log_entry['url'] = record.url
            
        # Add exception info if present
        if record.exc_info:
            log_entry['exception'] = self.formatException(record.exc_info)
            
        return json.dumps(log_entry)


class RateLimitFilter(logging.Filter):
    """Filter to prevent log spam by rate limiting similar messages."""
    
    def __init__(self, max_rate=10, window=60):
        super().__init__()
        self.max_rate = max_rate
        self.window = window
        self.message_counts = {}
        self.last_cleanup = datetime.now()
    
    def filter(self, record):
        """Filter log records based on rate limiting."""
        now = datetime.now()
        
        # Clean up old entries every minute
        if (now - self.last_cleanup).seconds > 60:
            cutoff = now.timestamp() - self.window
            self.message_counts = {
                msg: times for msg, times in self.message_counts.items()
                if any(t > cutoff for t in times)
            }
            self.last_cleanup = now
        
        # Check rate limit for this message
        message_key = f"{record.levelname}:{record.module}:{record.getMessage()[:100]}"
        current_time = now.timestamp()
        
        if message_key not in self.message_counts:
            self.message_counts[message_key] = []
        
        # Remove old timestamps
        self.message_counts[message_key] = [
            t for t in self.message_counts[message_key]
            if current_time - t < self.window
        ]
        
        # Check if we're over the rate limit
        if len(self.message_counts[message_key]) >= self.max_rate:
            return False
        
        # Add current timestamp
        self.message_counts[message_key].append(current_time)
        return True


def setup_logging(log_level: str = "INFO", enable_file_logging: bool = True):
    """
    Set up comprehensive structured logging for all components.
    
    Args:
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        enable_file_logging: Whether to enable file logging
    
    Returns:
        logging.Logger: Configured main logger
    """
    # Convert string level to logging constant
    numeric_level = getattr(logging, log_level.upper(), logging.INFO)
    
    # Create logs directory if it doesn't exist
    if enable_file_logging:
        os.makedirs('logs', exist_ok=True)
    
    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(numeric_level)
    
    # Remove default handlers to avoid duplicate logs
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
    
    # Create formatters
    console_formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - [%(filename)s:%(lineno)d] - %(message)s'
    )
    structured_formatter = StructuredFormatter()
    
    # Console handler for general application logs
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(numeric_level)
    console_handler.setFormatter(console_formatter)
    console_handler.addFilter(RateLimitFilter())
    root_logger.addHandler(console_handler)
    
    # File handler for structured logs (if enabled)
    if enable_file_logging:
        file_handler = logging.handlers.RotatingFileHandler(
            'logs/monoes_bot.log',
            maxBytes=10*1024*1024,  # 10MB
            backupCount=5
        )
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(structured_formatter)
        root_logger.addHandler(file_handler)
        
        # Error file handler for errors and above
        error_handler = logging.handlers.RotatingFileHandler(
            'logs/monoes_bot_errors.log',
            maxBytes=5*1024*1024,  # 5MB
            backupCount=3
        )
        error_handler.setLevel(logging.ERROR)
        error_handler.setFormatter(structured_formatter)
        root_logger.addHandler(error_handler)
    
    # Set specific logger levels to reduce noise
    logging.getLogger('telegram').setLevel(logging.WARNING)
    logging.getLogger('aiohttp').setLevel(logging.WARNING)
    logging.getLogger('urllib3').setLevel(logging.WARNING)
    logging.getLogger('asyncio').setLevel(logging.WARNING)
    
    return logging.getLogger(__name__)


def setup_security_logger(enable_file_logging: bool = True):
    """
    Set up security event logger for monitoring security-relevant events.
    
    Args:
        enable_file_logging: Whether to enable file logging
    
    Returns:
        logging.Logger: Configured security logger
    """
    security_logger = logging.getLogger('security')
    security_logger.setLevel(logging.INFO)
    
    # Remove existing handlers
    for handler in security_logger.handlers[:]:
        security_logger.removeHandler(handler)
    
    # Console handler for security events
    security_console_handler = logging.StreamHandler(sys.stderr)
    security_console_handler.setLevel(logging.WARNING)
    security_formatter = logging.Formatter(
        '%(asctime)s - SECURITY - %(levelname)s - %(message)s'
    )
    security_console_handler.setFormatter(security_formatter)
    security_logger.addHandler(security_console_handler)
    
    # File handler for security audit trail (if enabled)
    if enable_file_logging:
        os.makedirs('logs', exist_ok=True)
        security_file_handler = logging.handlers.RotatingFileHandler(
            'logs/security_audit.log',
            maxBytes=5*1024*1024,  # 5MB
            backupCount=10  # Keep more security logs
        )
        security_file_handler.setLevel(logging.INFO)
        security_file_handler.setFormatter(StructuredFormatter())
        security_logger.addHandler(security_file_handler)
    
    # Prevent propagation to root logger to avoid duplicate console output
    security_logger.propagate = False
    
    return security_logger


def setup_audit_logger(enable_file_logging: bool = True):
    """
    Set up audit logger for tracking all user actions and system events.
    
    Args:
        enable_file_logging: Whether to enable file logging
    
    Returns:
        logging.Logger: Configured audit logger
    """
    audit_logger = logging.getLogger('audit')
    audit_logger.setLevel(logging.INFO)
    
    # Remove existing handlers
    for handler in audit_logger.handlers[:]:
        audit_logger.removeHandler(handler)
    
    # File handler for audit trail (if enabled)
    if enable_file_logging:
        os.makedirs('logs', exist_ok=True)
        audit_file_handler = logging.handlers.RotatingFileHandler(
            'logs/audit_trail.log',
            maxBytes=10*1024*1024,  # 10MB
            backupCount=20  # Keep extensive audit history
        )
        audit_file_handler.setLevel(logging.INFO)
        audit_file_handler.setFormatter(StructuredFormatter())
        audit_logger.addHandler(audit_file_handler)
    
    # Prevent propagation to root logger
    audit_logger.propagate = False
    
    return audit_logger


def log_user_action(logger: logging.Logger, action: str, user_id: int, username: str = None, **kwargs):
    """
    Log a user action with structured data.
    
    Args:
        logger: Logger instance to use
        action: Action being performed
        user_id: Telegram user ID
        username: Telegram username (optional)
        **kwargs: Additional context data
    """
    extra_data = {
        'user_id': user_id,
        'username': username or 'unknown',
        'action': action,
        **kwargs
    }
    
    # Create a LogRecord with extra attributes
    record = logger.makeRecord(
        logger.name, logging.INFO, __file__, 0,
        f"User action: {action}", (), None
    )
    
    # Add extra attributes
    for key, value in extra_data.items():
        setattr(record, key, value)
    
    logger.handle(record)


def log_system_event(logger: logging.Logger, event: str, level: int = logging.INFO, **kwargs):
    """
    Log a system event with structured data.
    
    Args:
        logger: Logger instance to use
        event: Event description
        level: Log level
        **kwargs: Additional context data
    """
    record = logger.makeRecord(
        logger.name, level, __file__, 0,
        f"System event: {event}", (), None
    )
    
    # Add extra attributes
    for key, value in kwargs.items():
        setattr(record, key, value)
    
    logger.handle(record)