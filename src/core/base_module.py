"""
Base module interface for the Monoes CRM Telegram Bot.
"""

import logging
from abc import ABC, abstractmethod
from typing import Dict, List, Callable

from .config import BotConfig
from .models import Command, ModuleInfo
from ..utils.error_handler import with_error_handling, RateLimiter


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
        self.security_logger = logging.getLogger('security')
        self.audit_logger = logging.getLogger('audit')
        self._commands = {}
        self._rate_limiter = RateLimiter(max_requests=20, window_seconds=60)  # Per-module rate limiting
    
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
        # Remove duplicates from aliases by using command names as keys
        unique_commands = {}
        for command in self._commands.values():
            unique_commands[command.name] = command
        
        return ModuleInfo(
            name=self.name,
            version=self.version,
            description=self.description,
            commands=list(unique_commands.values()),
            enabled=True
        )