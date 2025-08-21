"""
Configuration management for the Monoes CRM Telegram Bot.
"""

import os
import re
import logging
from dataclasses import dataclass
from typing import Optional

# Load environment variables from .env file
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    # dotenv not available, environment variables must be set manually
    pass

# Set up logger
logger = logging.getLogger(__name__)
security_logger = logging.getLogger('security')


@dataclass
class BotConfig:
    """Configuration class for the Telegram bot."""
    bot_token: str
    website_url: str
    request_timeout: int = 10
    max_concurrent_checks: int = 5

    def __post_init__(self):
        """Validate configuration after initialization."""
        if not self.bot_token:
            raise ValueError("Bot token is required")
        
        if not self.website_url:
            raise ValueError("Website URL is required")
        
        # Validate URL format
        self.validate_url()
        
        # Validate timeout settings
        if self.request_timeout <= 0:
            raise ValueError("Request timeout must be positive")
        
        if self.max_concurrent_checks <= 0:
            raise ValueError("Max concurrent checks must be positive")

    def validate_url(self) -> None:
        """
        Validate the configured website URL format with security logging.
        
        Raises:
            ValueError: If URL format is invalid
        """
        # Additional security checks first
        if len(self.website_url) > 2048:
            security_logger.warning(f"URL validation failed: URL too long ({len(self.website_url)} chars)")
            raise ValueError("URL too long (max 2048 characters)")
        
        # Prevent common malicious patterns
        dangerous_patterns = ['javascript:', 'data:', 'file:']
        url_lower = self.website_url.lower()
        for pattern in dangerous_patterns:
            if pattern in url_lower:
                security_logger.warning(f"URL validation failed: dangerous pattern detected - {pattern}")
                raise ValueError(f"URL contains dangerous pattern: {pattern}")
        
        # Check protocol (only allow http/https)
        if not (self.website_url.startswith('http://') or self.website_url.startswith('https://')):
            security_logger.warning(f"URL validation failed: invalid protocol - {self.website_url[:20]}...")
            raise ValueError("Website URL must start with http:// or https://")
        
        # Basic URL pattern validation
        url_pattern = re.compile(
            r'^https?://'  # http:// or https://
            r'(?:(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+[A-Z]{2,6}\.?|'  # domain...
            r'localhost|'  # localhost...
            r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})'  # ...or ip
            r'(?::\d+)?'  # optional port
            r'(?:/?|[/?]\S+)$', re.IGNORECASE)
        
        if not url_pattern.match(self.website_url):
            security_logger.warning(f"URL validation failed: invalid format - {self.website_url[:50]}...")
            raise ValueError("Invalid URL format")
        
        # Log successful validation
        logger.info(f"URL validation passed for: {self.website_url}")


def load_config() -> BotConfig:
    """
    Load configuration from environment variables with comprehensive validation.
    
    Returns:
        BotConfig: Configured bot settings
        
    Raises:
        ValueError: If required configuration is missing or invalid
    """
    # Get bot token from environment
    bot_token = os.getenv('BOT_TOKEN')
    if not bot_token:
        raise ValueError(
            "BOT_TOKEN environment variable is required. "
            "Please set it in your .env file or environment."
        )
    
    # Get website URL from environment
    website_url = os.getenv('WEBSITE_URL')
    if not website_url:
        raise ValueError(
            "WEBSITE_URL environment variable is required. "
            "Please set it in your .env file or environment."
        )
    
    # Get optional timeout setting
    timeout_str = os.getenv('REQUEST_TIMEOUT', '10')
    try:
        request_timeout = int(timeout_str)
        if request_timeout <= 0:
            raise ValueError("REQUEST_TIMEOUT must be a positive integer")
    except ValueError as e:
        if "positive integer" in str(e):
            raise e
        raise ValueError(f"REQUEST_TIMEOUT must be a valid integer, got: {timeout_str}")
    
    # Get optional max concurrent checks setting
    max_checks_str = os.getenv('MAX_CONCURRENT_CHECKS', '5')
    try:
        max_concurrent_checks = int(max_checks_str)
        if max_concurrent_checks <= 0:
            raise ValueError("MAX_CONCURRENT_CHECKS must be a positive integer")
    except ValueError as e:
        if "positive integer" in str(e):
            raise e
        raise ValueError(f"MAX_CONCURRENT_CHECKS must be a valid integer, got: {max_checks_str}")
    
    # Create and validate configuration
    config = BotConfig(
        bot_token=bot_token,
        website_url=website_url,
        request_timeout=request_timeout,
        max_concurrent_checks=max_concurrent_checks
    )
    
    logger.info("Configuration loaded successfully")
    logger.info(f"Website URL: {config.website_url}")
    logger.info(f"Request timeout: {config.request_timeout}s")
    logger.info(f"Max concurrent checks: {config.max_concurrent_checks}")
    
    return config