#!/usr/bin/env python3
"""
DEPRECATED: This file has been refactored into a modular structure.

Please use main.py instead:
    python main.py

The new modular structure is located in:
- src/core/     - Core bot components
- src/modules/  - Feature modules  
- src/utils/    - Utility functions
- main.py       - New entry point

This file is kept for backward compatibility but will be removed in future versions.
"""

import sys
import os

print("⚠️  DEPRECATED: bot.py has been refactored into a modular structure.")
print("📁 Please use the new entry point: python main.py")
print("🔧 New modular structure provides better maintainability and extensibility.")
print("")

# Redirect to new main.py
if __name__ == "__main__":
    print("🚀 Redirecting to new modular structure...")
    os.system("python main.py")

import os
import re
import logging
import asyncio
import aiohttp
import requests
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional, Dict, List, Any, Callable
from datetime import datetime
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

# Load environment variables from .env file
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    # dotenv not available, environment variables must be set manually
    pass

# Configure comprehensive logging
import signal
import sys

def setup_logging():
    """
    Set up comprehensive structured logging for all components.
    
    Configures logging with proper formatting, levels, and handlers
    for both application and security events.
    """
    # Create formatters
    detailed_formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - [%(filename)s:%(lineno)d] - %(message)s'
    )
    
    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)
    
    # Remove default handlers to avoid duplicate logs
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
    
    # Console handler for general application logs
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(detailed_formatter)
    root_logger.addHandler(console_handler)
    
    # Set specific logger levels
    logging.getLogger('telegram').setLevel(logging.WARNING)  # Reduce telegram lib noise
    logging.getLogger('aiohttp').setLevel(logging.WARNING)   # Reduce aiohttp noise
    logging.getLogger('urllib3').setLevel(logging.WARNING)   # Reduce urllib3 noise
    
    return logging.getLogger(__name__)

# Set up logging
logger = setup_logging()

# Security event logger for monitoring security-relevant events
security_logger = logging.getLogger('security')
security_handler = logging.StreamHandler(sys.stderr)
security_handler.setLevel(logging.WARNING)
security_formatter = logging.Formatter(
    '%(asctime)s - SECURITY - %(levelname)s - %(message)s'
)
security_handler.setFormatter(security_formatter)
security_logger.addHandler(security_handler)
security_logger.setLevel(logging.WARNING)


@dataclass
class CheckResult:
    """Result of a website availability check."""
    url: str
    status_code: Optional[int]
    response_time: float
    is_available: bool
    error_message: Optional[str]
    timestamp: datetime

    def __post_init__(self):
        """Validate CheckResult data after initialization."""
        if not self.url:
            raise ValueError("URL is required")
        
        if self.response_time < 0:
            raise ValueError("Response time cannot be negative")
        
        # Validate status code if provided
        if self.status_code is not None and (self.status_code < 100 or self.status_code > 599):
            raise ValueError("Status code must be between 100-599")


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


@dataclass
class Command:
    """Represents a bot command with its metadata."""
    name: str
    description: str
    handler: Callable
    aliases: List[str] = None
    
    def __post_init__(self):
        if self.aliases is None:
            self.aliases = []


@dataclass
class ModuleInfo:
    """Information about a loaded module."""
    name: str
    version: str
    description: str
    commands: List[Command]
    enabled: bool = True


class BaseModule(ABC):
    """Abstract base class for all bot feature modules."""
    
    def __init__(self, config: BotConfig):
        """
        Initialize the module with bot configuration.
        
        Args:
            config: Bot configuration instance
        """
        self.config = config
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")
        self._commands = {}
    
    @property
    @abstractmethod
    def name(self) -> str:
        """Return the module name."""
        pass
    
    @property
    @abstractmethod
    def version(self) -> str:
        """Return the module version."""
        pass
    
    @property
    @abstractmethod
    def description(self) -> str:
        """Return the module description."""
        pass
    
    @abstractmethod
    async def initialize(self) -> bool:
        """
        Initialize the module. Called when the module is loaded.
        
        Returns:
            bool: True if initialization successful, False otherwise
        """
        pass
    
    @abstractmethod
    async def cleanup(self) -> None:
        """Clean up module resources. Called when shutting down."""
        pass
    
    def register_command(self, command: str, handler: Callable, description: str, aliases: List[str] = None) -> None:
        """
        Register a command handler for this module.
        
        Args:
            command: Command name (without /)
            handler: Async handler function
            description: Command description for help
            aliases: Alternative command names
        """
        if aliases is None:
            aliases = []
        
        cmd = Command(
            name=command,
            description=description,
            handler=handler,
            aliases=aliases
        )
        
        self._commands[command] = cmd
        for alias in aliases:
            self._commands[alias] = cmd
        
        self.logger.info(f"Registered command: /{command} (aliases: {aliases})")
    
    def get_commands(self) -> Dict[str, Command]:
        """Get all commands registered by this module."""
        return self._commands.copy()
    
    def get_module_info(self) -> ModuleInfo:
        """Get module information including commands."""
        return ModuleInfo(
            name=self.name,
            version=self.version,
            description=self.description,
            commands=list(set(self._commands.values())),  # Remove duplicates from aliases
            enabled=True
        )


class PluginManager:
    """Manages loading and coordination of feature modules."""
    
    def __init__(self, config: BotConfig):
        """
        Initialize the plugin manager.
        
        Args:
            config: Bot configuration instance
        """
        self.config = config
        self.logger = logging.getLogger(f"{__name__}.PluginManager")
        self._modules: Dict[str, BaseModule] = {}
        self._command_map: Dict[str, BaseModule] = {}
    
    async def load_plugins(self) -> None:
        """Dynamically load available feature modules."""
        self.logger.info("Loading available plugins...")
        
        # For now, we'll manually register the HealthMonitorModule
        # In the future, this could scan a plugins directory
        try:
            # Import and register the health monitor module
            health_module = HealthMonitorModule(self.config)
            await self.register_module(health_module)
            
            self.logger.info(f"Successfully loaded {len(self._modules)} modules")
            
        except Exception as e:
            self.logger.error(f"Error loading plugins: {str(e)}")
            raise
    
    async def register_module(self, module: BaseModule) -> bool:
        """
        Register a module with the plugin manager.
        
        Args:
            module: Module instance to register
            
        Returns:
            bool: True if registration successful, False otherwise
        """
        try:
            # Initialize the module
            if not await module.initialize():
                self.logger.error(f"Failed to initialize module: {module.name}")
                return False
            
            # Register the module
            self._modules[module.name] = module
            
            # Register all module commands
            for command_name, command in module.get_commands().items():
                if command_name in self._command_map:
                    self.logger.warning(f"Command /{command_name} already registered, overriding")
                
                self._command_map[command_name] = module
            
            self.logger.info(f"Successfully registered module: {module.name} v{module.version}")
            return True
            
        except Exception as e:
            self.logger.error(f"Error registering module {module.name}: {str(e)}")
            return False
    
    async def route_command(self, command: str, update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
        """
        Route a command to the appropriate module.
        
        Args:
            command: Command name (without /)
            update: Telegram update object
            context: Bot context
            
        Returns:
            bool: True if command was handled, False if not found
        """
        if command not in self._command_map:
            return False
        
        try:
            module = self._command_map[command]
            command_obj = module.get_commands()[command]
            
            # Log command execution
            user_id = update.effective_user.id
            username = update.effective_user.username or "unknown"
            self.logger.info(f"Routing command /{command} to module {module.name} for user {user_id}")
            
            # Execute the command handler
            await command_obj.handler(update, context)
            return True
            
        except Exception as e:
            self.logger.error(f"Error executing command /{command}: {str(e)}")
            # Send error message to user
            try:
                await update.message.reply_text(
                    "⚠️ Sorry, I encountered an error processing your command. Please try again."
                )
            except Exception:
                pass  # Ignore if we can't send error message
            return False
    
    def get_available_commands(self) -> List[Command]:
        """Get all available commands from loaded modules."""
        commands = []
        seen_commands = set()
        
        for module in self._modules.values():
            for command in module.get_commands().values():
                if command.name not in seen_commands:
                    commands.append(command)
                    seen_commands.add(command.name)
        
        return sorted(commands, key=lambda x: x.name)
    
    def get_loaded_modules(self) -> List[ModuleInfo]:
        """Get information about all loaded modules."""
        return [module.get_module_info() for module in self._modules.values()]
    
    async def cleanup_all(self) -> None:
        """Clean up all loaded modules."""
        self.logger.info("Cleaning up all modules...")
        
        for module_name, module in self._modules.items():
            try:
                await module.cleanup()
                self.logger.info(f"Cleaned up module: {module_name}")
            except Exception as e:
                self.logger.error(f"Error cleaning up module {module_name}: {str(e)}")


class WebsiteChecker:
    """Handles website availability checking functionality."""
    
    def __init__(self, config: BotConfig):
        """
        Initialize WebsiteChecker with configuration.
        
        Args:
            config: BotConfig instance with website URL and timeout settings
        """
        self.config = config
        self._session = None
        self._semaphore = asyncio.Semaphore(config.max_concurrent_checks)
    
    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create aiohttp session with proper configuration."""
        if self._session is None or self._session.closed:
            timeout = aiohttp.ClientTimeout(total=self.config.request_timeout)
            connector = aiohttp.TCPConnector(limit=self.config.max_concurrent_checks)
            headers = {'User-Agent': 'TelegramWebsiteMonitorBot/1.0'}
            self._session = aiohttp.ClientSession(
                timeout=timeout,
                connector=connector,
                headers=headers
            )
        return self._session
    
    async def close(self):
        """Close the aiohttp session."""
        if self._session and not self._session.closed:
            await self._session.close()
    
    async def check_availability(self) -> CheckResult:
        """
        Check availability of the configured website with concurrent request limiting.
        
        Returns:
            CheckResult: Result of the availability check
        """
        async with self._semaphore:  # Limit concurrent requests
            start_time = datetime.now()
            
            try:
                response = await self._make_request()
                response_time = (datetime.now() - start_time).total_seconds()
                
                is_available = self._evaluate_status(response.status)
                
                return CheckResult(
                    url=self.config.website_url,
                    status_code=response.status,
                    response_time=response_time,
                    is_available=is_available,
                    error_message=None,
                    timestamp=start_time
                )
                
            except asyncio.TimeoutError as e:
                response_time = (datetime.now() - start_time).total_seconds()
                error_message = "Request timed out"
                logger.warning(f"Website check failed for {self.config.website_url}: {error_message}")
                
                return CheckResult(
                    url=self.config.website_url,
                    status_code=None,
                    response_time=response_time,
                    is_available=False,
                    error_message=error_message,
                    timestamp=start_time
                )
                
            except aiohttp.ClientConnectorError as e:
                response_time = (datetime.now() - start_time).total_seconds()
                try:
                    error_message = str(e)
                except Exception:
                    error_message = "Connection error"
                logger.warning(f"Website check failed for {self.config.website_url}: {error_message}")
                
                return CheckResult(
                    url=self.config.website_url,
                    status_code=None,
                    response_time=response_time,
                    is_available=False,
                    error_message=error_message,
                    timestamp=start_time
                )
                
            except aiohttp.ClientSSLError as e:
                response_time = (datetime.now() - start_time).total_seconds()
                try:
                    error_message = str(e)
                except Exception:
                    error_message = "SSL certificate error"
                logger.warning(f"Website check failed for {self.config.website_url}: {error_message}")
                
                return CheckResult(
                    url=self.config.website_url,
                    status_code=None,
                    response_time=response_time,
                    is_available=False,
                    error_message=error_message,
                    timestamp=start_time
                )
                
            except aiohttp.ClientError as e:
                response_time = (datetime.now() - start_time).total_seconds()
                error_message = str(e)
                logger.warning(f"Website check failed for {self.config.website_url}: {error_message}")
                
                return CheckResult(
                    url=self.config.website_url,
                    status_code=None,
                    response_time=response_time,
                    is_available=False,
                    error_message=error_message,
                    timestamp=start_time
                )
                
            except Exception as e:
                response_time = (datetime.now() - start_time).total_seconds()
                error_message = f"Unexpected error: {str(e)}"
                logger.warning(f"Website check failed for {self.config.website_url}: {error_message}")
                
                return CheckResult(
                    url=self.config.website_url,
                    status_code=None,
                    response_time=response_time,
                    is_available=False,
                    error_message=error_message,
                    timestamp=start_time
                )
    
    async def _make_request(self) -> aiohttp.ClientResponse:
        """
        Make async HTTP request to the configured website URL.
        
        Returns:
            aiohttp.ClientResponse: HTTP response object
            
        Raises:
            aiohttp.ClientError: For various HTTP/network errors
        """
        try:
            logger.info(f"Making async request to {self.config.website_url}")
            session = await self._get_session()
            
            async with session.get(
                self.config.website_url,
                allow_redirects=True,
                ssl=True  # Verify SSL certificates
            ) as response:
                # Read the response to ensure it's complete
                await response.read()
                logger.info(f"Request completed with status {response.status}")
                return response
                
        except asyncio.TimeoutError as e:
            logger.error(f"Request timeout for {self.config.website_url}: {str(e)}")
            raise asyncio.TimeoutError("Request timed out")
            
        except aiohttp.ClientSSLError as e:
            try:
                error_str = str(e).lower()
                logger.error(f"SSL error for {self.config.website_url}: {error_str}")
            except Exception:
                error_str = "ssl error"
                logger.error(f"SSL error for {self.config.website_url}: SSL error")
            
            # Check for specific SSL error types
            if "certificate verify failed" in error_str:
                raise aiohttp.ClientSSLError("SSL certificate verification failed")
            elif "ssl handshake" in error_str:
                raise aiohttp.ClientSSLError("SSL handshake failed")
            else:
                raise aiohttp.ClientSSLError("SSL certificate error")
                
        except aiohttp.ClientConnectorError as e:
            try:
                error_str = str(e).lower()
                logger.error(f"Connection error for {self.config.website_url}: {error_str}")
            except Exception:
                error_str = "connection error"
                logger.error(f"Connection error for {self.config.website_url}: Connection error")
            
            # Check for DNS resolution errors
            if "name or service not known" in error_str or "nodename nor servname provided" in error_str:
                raise aiohttp.ClientConnectorError(None, OSError("Domain not found"))
            elif "connection refused" in error_str:
                raise aiohttp.ClientConnectorError(None, OSError("Connection refused"))
            elif "network is unreachable" in error_str:
                raise aiohttp.ClientConnectorError(None, OSError("Network unreachable"))
            elif "no route to host" in error_str:
                raise aiohttp.ClientConnectorError(None, OSError("No route to host"))
            else:
                raise aiohttp.ClientConnectorError(None, OSError("Unable to connect"))
                
        except aiohttp.TooManyRedirects as e:
            try:
                error_str = str(e)
                logger.error(f"Too many redirects for {self.config.website_url}: {error_str}")
            except Exception:
                logger.error(f"Too many redirects for {self.config.website_url}: Too many redirects")
            raise aiohttp.TooManyRedirects("Too many redirects")
            
        except aiohttp.ClientResponseError as e:
            logger.error(f"HTTP error for {self.config.website_url}: {str(e)}")
            raise aiohttp.ClientResponseError(e.request_info, e.history, status=e.status, message=f"HTTP error: {str(e)}")
            
        except aiohttp.ClientError as e:
            logger.error(f"Client error for {self.config.website_url}: {str(e)}")
            raise aiohttp.ClientError(f"Request failed: {str(e)}")
            
        except Exception as e:
            logger.error(f"Unexpected error for {self.config.website_url}: {str(e)}")
            raise aiohttp.ClientError(f"Unexpected error: {str(e)}")
    
    def _evaluate_status(self, status_code: int) -> bool:
        """
        Evaluate HTTP status code to determine if website is available.
        
        Args:
            status_code: HTTP status code from response
            
        Returns:
            bool: True if website is considered available, False otherwise
        """
        # 2xx status codes indicate success
        if 200 <= status_code < 300:
            return True
        
        # All other status codes (3xx, 4xx, 5xx) indicate issues
        # Note: 3xx redirects are handled by requests library with allow_redirects=True
        # so we should only see final status codes here
        return False


class ResponseFormatter:
    """Formats check results into user-friendly messages."""
    
    def format_success(self, url: str, status_code: int, response_time: float) -> str:
        """
        Format a successful website check result.
        
        Args:
            url: The website URL that was checked
            status_code: HTTP status code (should be 2xx for success)
            response_time: Response time in seconds
            
        Returns:
            str: Formatted success message
        """
        return (
            f"✅ Website is available!\n\n"
            f"🌐 URL: {url}\n"
            f"📊 Status: {status_code} OK\n"
            f"⏱️ Response time: {response_time:.2f}s"
        )
    
    def format_error(self, url: str, status_code: int, response_time: float) -> str:
        """
        Format an error response (4xx/5xx status codes).
        
        Args:
            url: The website URL that was checked
            status_code: HTTP status code (4xx or 5xx)
            response_time: Response time in seconds
            
        Returns:
            str: Formatted error message
        """
        # Determine error category and description
        if 400 <= status_code < 500:
            error_category = "Client Error"
            if status_code == 400:
                error_desc = "Bad Request"
            elif status_code == 401:
                error_desc = "Unauthorized"
            elif status_code == 403:
                error_desc = "Forbidden"
            elif status_code == 404:
                error_desc = "Not Found"
            elif status_code == 408:
                error_desc = "Request Timeout"
            elif status_code == 429:
                error_desc = "Too Many Requests"
            else:
                error_desc = f"Error {status_code}"
        elif 500 <= status_code < 600:
            error_category = "Server Error"
            if status_code == 500:
                error_desc = "Internal Server Error"
            elif status_code == 502:
                error_desc = "Bad Gateway"
            elif status_code == 503:
                error_desc = "Service Unavailable"
            elif status_code == 504:
                error_desc = "Gateway Timeout"
            else:
                error_desc = f"Error {status_code}"
        else:
            error_category = "Error"
            error_desc = f"Status {status_code}"
        
        return (
            f"❌ Website has issues!\n\n"
            f"🌐 URL: {url}\n"
            f"📊 Status: {status_code} ({error_desc})\n"
            f"🏷️ Category: {error_category}\n"
            f"⏱️ Response time: {response_time:.2f}s"
        )
    
    def format_failure(self, url: str, error_message: str, response_time: float) -> str:
        """
        Format a network/timeout failure message.
        
        Args:
            url: The website URL that was checked
            error_message: Error message from the exception
            response_time: Response time in seconds (time until failure)
            
        Returns:
            str: Formatted failure message
        """
        # Categorize common error types for user-friendly messages
        error_lower = error_message.lower()
        
        if "timeout" in error_lower or "timed out" in error_lower:
            user_friendly_error = "⏰ Request timed out"
            description = "The website took too long to respond"
        elif "connection refused" in error_lower:
            user_friendly_error = "🚫 Connection refused"
            description = "The server is not accepting connections"
        elif "domain not found" in error_lower or "name or service not known" in error_lower:
            user_friendly_error = "🔍 Domain not found"
            description = "The website domain could not be resolved"
        elif "ssl certificate" in error_lower or "certificate verify failed" in error_lower:
            user_friendly_error = "🔒 SSL certificate error"
            description = "There's an issue with the website's security certificate"
        elif "ssl handshake" in error_lower:
            user_friendly_error = "🔒 SSL handshake failed"
            description = "Failed to establish secure connection"
        elif "network unreachable" in error_lower:
            user_friendly_error = "🌐 Network unreachable"
            description = "Cannot reach the website's network"
        elif "unable to connect" in error_lower or "connection error" in error_lower or "clientconnectorerror" in error_lower:
            user_friendly_error = "🔌 Unable to connect"
            description = "Cannot establish a connection to the website"
        elif "too many redirects" in error_lower:
            user_friendly_error = "🔄 Too many redirects"
            description = "The website has a redirect loop"
        else:
            user_friendly_error = "⚠️ Network error"
            description = "An unexpected network error occurred"
        
        return (
            f"🔴 Website check failed!\n\n"
            f"🌐 URL: {url}\n"
            f"❗ Error: {user_friendly_error}\n"
            f"📝 Details: {description}\n"
            f"⏱️ Time to failure: {response_time:.2f}s"
        )


class HealthMonitorModule(BaseModule):
    """Health monitoring module for website availability checking."""
    
    def __init__(self, config: BotConfig):
        """Initialize the health monitor module."""
        super().__init__(config)
        self.website_checker = WebsiteChecker(config)
        self.response_formatter = ResponseFormatter()
    
    @property
    def name(self) -> str:
        return "HealthMonitor"
    
    @property
    def version(self) -> str:
        return "1.0.0"
    
    @property
    def description(self) -> str:
        return "Monitors website health and availability"
    
    async def initialize(self) -> bool:
        """Initialize the health monitor module."""
        try:
            # Register commands
            self.register_command(
                "status", 
                self.handle_status_command,
                "Check website availability and health status",
                ["check"]
            )
            
            self.logger.info("Health monitor module initialized successfully")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to initialize health monitor module: {str(e)}")
            return False
    
    async def cleanup(self) -> None:
        """Clean up health monitor resources."""
        try:
            await self.website_checker.close()
            self.logger.info("Health monitor module cleaned up successfully")
        except Exception as e:
            self.logger.error(f"Error cleaning up health monitor module: {str(e)}")
    
    async def handle_status_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """
        Handle status/check commands to check website availability.
        
        Args:
            update: Telegram update object
            context: Bot context
        """
        user_id = update.effective_user.id
        username = update.effective_user.username or "unknown"
        command = update.message.text.split()[0] if update.message.text else "/status"
        
        self.logger.info(f"Status check requested by user {user_id} (@{username}) with command {command}")
        
        # Log security event for monitoring purposes
        security_logger.info(f"Website check requested: user_id={user_id}, username={username}, target_url={self.config.website_url}")
        
        # Send "checking..." message
        checking_message = await update.message.reply_text("🔄 Checking website availability...")
        
        try:
            # Perform the async website check
            result = await self.website_checker.check_availability()
            
            # Format the response based on the result
            if result.is_available:
                response_text = self.response_formatter.format_success(
                    result.url, result.status_code, result.response_time
                )
            elif result.status_code is not None:
                # HTTP error (4xx/5xx)
                response_text = self.response_formatter.format_error(
                    result.url, result.status_code, result.response_time
                )
                # Log potential website issues for monitoring
                security_logger.warning(f"Website returned error status: {result.status_code} for {result.url}")
            else:
                # Network/timeout error
                response_text = self.response_formatter.format_failure(
                    result.url, result.error_message, result.response_time
                )
                # Log network failures for monitoring
                security_logger.warning(f"Website check failed: {result.error_message} for {result.url}")
            
            # Edit the "checking..." message with the result
            await checking_message.edit_text(response_text)
            
            self.logger.info(f"Status check completed for user {user_id}: available={result.is_available}, status={result.status_code}, time={result.response_time:.2f}s")
            
        except Exception as e:
            error_message = (
                "⚠️ Sorry, I encountered an error while checking the website.\n"
                "Please try again in a moment."
            )
            await checking_message.edit_text(error_message)
            self.logger.error(f"Error during status check for user {user_id}: {str(e)}")
            security_logger.error(f"Status check system error: user_id={user_id}, error={str(e)}")


class TelegramBot:
    """Main Telegram bot class that handles user interactions."""
    
    def __init__(self, config: BotConfig):
        """
        Initialize the Telegram bot with configuration.
        
        Args:
            config: BotConfig instance with bot token and website settings
        """
        self.config = config
        self.plugin_manager = PluginManager(config)
        self.logger = logging.getLogger(f"{__name__}.TelegramBot")
        
        # Create the Application
        self.application = Application.builder().token(config.bot_token).build()
        
        # Add core command handlers
        self.application.add_handler(CommandHandler("start", self.start_handler))
        self.application.add_handler(CommandHandler("help", self.help_handler))
        
        # Add dynamic command handler for plugin commands
        self.application.add_handler(MessageHandler(filters.COMMAND, self.command_router))
        
        # Add message handler for unknown commands
        self.application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self.message_handler))
    
    async def start_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """
        Handle /start command with welcome message.
        
        Args:
            update: Telegram update object
            context: Bot context
        """
        user_id = update.effective_user.id
        username = update.effective_user.username or "unknown"
        
        # Get available modules for dynamic feature list
        modules = self.plugin_manager.get_loaded_modules()
        module_features = "\n".join([f"📦 {module.name}: {module.description}" for module in modules])
        
        welcome_message = (
            "🏢 Welcome to Monoes CRM Service Bot! 💼\n\n"
            "Hello! I'm your dedicated Monoes CRM assistant, here to help you "
            "manage and monitor your business operations efficiently.\n\n"
            "🛠️ Available Services:\n"
            "🔍 /status - Check website & system health\n"
            "🔍 /check - Alternative system status check\n"
            "❓ /help - Complete service documentation\n\n"
            "📊 Loaded Modules:\n"
            f"{module_features}\n\n"
            "📊 System Monitoring:\n"
            f"🌐 Website: {self.config.website_url}\n"
            f"⚡ Real-time uptime monitoring\n"
            f"📈 Performance analytics\n\n"
            "Ready to optimize your business? Start with /status! 🚀"
        )
        
        await update.message.reply_text(welcome_message)
        self.logger.info(f"Start command received from user {user_id} (@{username})")
        
        # Log new user interaction for security monitoring
        security_logger.info(f"New user interaction: user_id={user_id}, username={username}, command=start")
    
    async def help_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """
        Handle /help command with usage instructions.
        
        Args:
            update: Telegram update object
            context: Bot context
        """
        user_id = update.effective_user.id
        username = update.effective_user.username or "unknown"
        
        help_message = (
            "� Meonoes CRM Service Documentation\n\n"
            "🛠️ Available Services & Commands:\n\n"
            "🔍 /status or /check\n"
            "   • Real-time website health monitoring\n"
            "   • System performance analytics\n"
            "   • Response time tracking\n"
            "   • Uptime status reporting\n\n"
            "❓ /help\n"
            "   • Complete service documentation\n"
            "   • Feature overview and usage guide\n\n"
            "🏠 /start\n"
            "   • Welcome message and service overview\n"
            "   • Quick start guide\n\n"
            "📊 Current Monitoring Setup:\n"
            f"🌐 Website: {self.config.website_url}\n"
            f"⚡ Monitoring: Active 24/7\n"
            f"📈 Analytics: Real-time performance data\n\n"
            "💼 Monoes CRM - Optimizing your business operations!"
        )
        
        await update.message.reply_text(help_message)
        self.logger.info(f"Help command received from user {user_id} (@{username})")
    
    async def command_router(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """
        Route commands to appropriate plugin modules.
        
        Args:
            update: Telegram update object
            context: Bot context
        """
        if not update.message or not update.message.text:
            return
        
        # Extract command name (remove leading /)
        command_text = update.message.text.strip()
        if not command_text.startswith('/'):
            return
        
        command = command_text[1:].split()[0].lower()
        
        # Try to route to plugin
        if not await self.plugin_manager.route_command(command, update, context):
            # Command not found, send suggestion
            await self.unknown_command_handler(update, context, command)
    
    async def unknown_command_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE, command: str) -> None:
        """
        Handle unknown commands with suggestions.
        
        Args:
            update: Telegram update object
            context: Bot context
            command: The unknown command that was attempted
        """
        user_id = update.effective_user.id
        username = update.effective_user.username or "unknown"
        
        # Get available commands for suggestions
        commands = self.plugin_manager.get_available_commands()
        command_names = [f"/{cmd.name}" for cmd in commands]
        
        suggestion_message = (
            f"🤔 Unknown command: /{command}\n\n"
            "Here are the available commands:\n\n"
            "🏠 /start - Welcome message\n"
            "❓ /help - Show detailed help\n"
        )
        
        if command_names:
            suggestion_message += f"🔧 {', '.join(command_names)}\n\n"
        
        suggestion_message += "Try /help for more information!"
        
        await update.message.reply_text(suggestion_message)
        self.logger.info(f"Unknown command /{command} from user {user_id} (@{username})")
    
    async def message_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """
        Handle non-command messages with suggestions.
        
        Args:
            update: Telegram update object
            context: Bot context
        """
        user_id = update.effective_user.id
        username = update.effective_user.username or "unknown"
        message_text = update.message.text or ""
        
        # Get available commands for suggestions
        commands = self.plugin_manager.get_available_commands()
        command_names = [f"/{cmd.name}" for cmd in commands]
        
        suggestion_message = (
            "🤔 I didn't understand that message.\n\n"
            "Here are the available commands:\n\n"
            "🏠 /start - Welcome message\n"
            "❓ /help - Show detailed help\n"
        )
        
        if command_names:
            suggestion_message += f"🔧 {', '.join(command_names)}\n\n"
        
        suggestion_message += "Try /help for more information!"
        
        await update.message.reply_text(suggestion_message)
        self.logger.info(f"Non-command message received from user {user_id} (@{username}): {message_text[:50]}...")
        
        # Log potential suspicious activity if message contains unusual patterns
        if len(message_text) > 1000 or any(pattern in message_text.lower() for pattern in ['script', 'eval', 'exec', 'import']):
            security_logger.warning(f"Suspicious message received: user_id={user_id}, username={username}, length={len(message_text)}")
    
    async def initialize_plugins(self) -> None:
        """Initialize all plugins."""
        try:
            await self.plugin_manager.load_plugins()
            self.logger.info("All plugins initialized successfully")
        except Exception as e:
            self.logger.error(f"Failed to initialize plugins: {str(e)}")
            raise
    
    async def cleanup(self) -> None:
        """Clean up resources when shutting down."""
        await self.plugin_manager.cleanup_all()
    
    def run(self) -> None:
        """Start the bot and begin polling for messages with graceful shutdown handling."""
        self.logger.info("Starting Telegram bot...")
        
        # Set up graceful shutdown handling
        def signal_handler(signum, frame):
            """Handle shutdown signals gracefully."""
            signal_name = signal.Signals(signum).name
            self.logger.info(f"Received {signal_name} signal, initiating graceful shutdown...")
            
            # Stop the application gracefully
            if hasattr(self.application, 'stop_running'):
                self.application.stop_running()
        
        # Register signal handlers for graceful shutdown
        signal.signal(signal.SIGINT, signal_handler)   # Ctrl+C
        signal.signal(signal.SIGTERM, signal_handler)  # Termination signal
        
        # Add initialization and cleanup handlers
        async def post_init(application):
            self.logger.info("Initializing plugins...")
            await self.initialize_plugins()
            self.logger.info("Bot initialization completed")
        
        async def post_stop(application):
            self.logger.info("Performing cleanup operations...")
            await self.cleanup()
            self.logger.info("Cleanup completed")
        
        self.application.post_init = post_init
        self.application.post_stop = post_stop
        
        try:
            self.application.run_polling()
        except KeyboardInterrupt:
            self.logger.info("Bot stopped by user interrupt")
        except Exception as e:
            self.logger.error(f"Bot stopped due to error: {e}")
            raise


def load_config() -> BotConfig:
    """
    Load configuration from environment variables with comprehensive validation.
    
    Returns:
        BotConfig: Configured bot settings
        
    Raises:
        ValueError: If required configuration is missing or invalid
    """
    # Load required environment variables
    bot_token = os.getenv('TELEGRAM_BOT_TOKEN')
    website_url = os.getenv('WEBSITE_URL')
    
    # Validate required configuration
    if not bot_token:
        raise ValueError(
            "TELEGRAM_BOT_TOKEN environment variable is required. "
            "Please set it to your Telegram bot token from @BotFather"
        )
    
    if not website_url:
        raise ValueError(
            "WEBSITE_URL environment variable is required. "
            "Please set it to the website URL you want to monitor (e.g., https://example.com)"
        )
    
    # Validate bot token format (basic check)
    if not re.match(r'^\d+:[A-Za-z0-9_-]+$', bot_token):
        security_logger.warning("Bot token validation failed: invalid format")
        raise ValueError(
            "TELEGRAM_BOT_TOKEN appears to be invalid. "
            "It should be in format: 123456789:ABCdefGHIjklMNOpqrsTUVwxyz"
        )
    
    # Log successful token validation (without exposing the token)
    bot_id = bot_token.split(':')[0]
    logger.info(f"Bot token validation passed for bot ID: {bot_id}")
    
    # Load optional configuration with validation
    try:
        request_timeout = int(os.getenv('REQUEST_TIMEOUT', '10'))
        if request_timeout <= 0 or request_timeout > 300:
            raise ValueError("REQUEST_TIMEOUT must be between 1 and 300 seconds")
    except ValueError as e:
        if "invalid literal" in str(e):
            raise ValueError("REQUEST_TIMEOUT must be a valid integer")
        raise
    
    try:
        max_concurrent_checks = int(os.getenv('MAX_CONCURRENT_CHECKS', '5'))
        if max_concurrent_checks <= 0 or max_concurrent_checks > 100:
            raise ValueError("MAX_CONCURRENT_CHECKS must be between 1 and 100")
    except ValueError as e:
        if "invalid literal" in str(e):
            raise ValueError("MAX_CONCURRENT_CHECKS must be a valid integer")
        raise
    
    # Create and return configuration (this will trigger additional validation)
    return BotConfig(
        bot_token=bot_token,
        website_url=website_url,
        request_timeout=request_timeout,
        max_concurrent_checks=max_concurrent_checks
    )


def validate_startup_requirements() -> None:
    """
    Validate startup requirements and environment.
    
    Raises:
        RuntimeError: If startup requirements are not met
    """
    # Check Python version (requires 3.7+ for asyncio features)
    import sys
    if sys.version_info < (3, 7):
        raise RuntimeError("Python 3.7 or higher is required")
    
    # Check required modules are available
    required_modules = ['telegram', 'aiohttp', 'requests']
    missing_modules = []
    
    for module in required_modules:
        try:
            __import__(module)
        except ImportError:
            missing_modules.append(module)
    
    if missing_modules:
        raise RuntimeError(f"Missing required modules: {', '.join(missing_modules)}")
    
    logger.info("Startup requirements validation passed")


def main():
    """
    Main entry point for the bot application.
    
    Performs comprehensive startup validation, configuration loading,
    and bot initialization with proper error handling.
    
    Returns:
        int: Exit code (0 for success, 1 for error)
    """
    logger.info("Starting Telegram Website Monitor Bot...")
    
    try:
        # Validate startup requirements
        logger.info("Validating startup requirements...")
        validate_startup_requirements()
        
        # Load and validate configuration
        logger.info("Loading configuration...")
        config = load_config()
        logger.info(f"Configuration loaded successfully")
        logger.info(f"Bot configured to monitor: {config.website_url}")
        logger.info(f"Request timeout: {config.request_timeout}s")
        logger.info(f"Max concurrent checks: {config.max_concurrent_checks}")
        
        # Validate configuration by creating a test instance
        logger.info("Validating configuration...")
        try:
            # This will trigger URL validation and other config checks
            test_config = BotConfig(
                bot_token=config.bot_token,
                website_url=config.website_url,
                request_timeout=config.request_timeout,
                max_concurrent_checks=config.max_concurrent_checks
            )
            logger.info("Configuration validation passed")
        except ValueError as e:
            logger.error(f"Configuration validation failed: {e}")
            return 1
        
        # Initialize the bot
        logger.info("Initializing Telegram bot...")
        bot = TelegramBot(config)
        logger.info("Bot initialized successfully")
        
        # Log startup completion
        logger.info("=" * 50)
        logger.info("Bot startup completed successfully!")
        logger.info(f"Monitoring: {config.website_url}")
        logger.info("Bot is ready to receive commands...")
        logger.info("=" * 50)
        
        # Start polling for messages
        logger.info("Starting bot polling...")
        security_logger.info(f"Bot started successfully, monitoring: {config.website_url}")
        
        try:
            bot.run()
        except KeyboardInterrupt:
            logger.info("Bot shutdown requested by user (Ctrl+C)")
            security_logger.info("Bot shutdown: user interrupt")
        except Exception as e:
            logger.error(f"Bot stopped due to runtime error: {e}")
            security_logger.error(f"Bot stopped: runtime error - {str(e)}")
            raise
        finally:
            logger.info("Bot shutdown completed")
            security_logger.info("Bot shutdown completed")
        
    except ValueError as e:
        logger.error(f"Configuration error: {e}")
        logger.error("Please check your environment variables and try again")
        security_logger.error(f"Bot startup failed: configuration error - {str(e)}")
        return 1
    except RuntimeError as e:
        logger.error(f"Startup error: {e}")
        logger.error("Please check system requirements and try again")
        security_logger.error(f"Bot startup failed: runtime error - {str(e)}")
        return 1
    except KeyboardInterrupt:
        logger.info("Bot startup interrupted by user")
        security_logger.info("Bot startup interrupted")
        return 0
    except Exception as e:
        logger.error(f"Unexpected error during startup: {e}")
        logger.error("Please check the logs and try again")
        security_logger.error(f"Bot startup failed: unexpected error - {str(e)}")
        return 1
    
    return 0


if __name__ == '__main__':
    exit(main())