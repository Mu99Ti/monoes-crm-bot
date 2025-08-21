"""
Data models for the Monoes CRM Telegram Bot.
"""

from dataclasses import dataclass
from typing import Optional, List, Callable, Any, Dict
from datetime import datetime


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


@dataclass(frozen=True)
class Command:
    """Represents a bot command with its metadata."""
    name: str
    description: str
    handler: Callable
    aliases: tuple = None
    
    def __post_init__(self):
        if self.aliases is None:
            object.__setattr__(self, 'aliases', ())
        elif isinstance(self.aliases, list):
            object.__setattr__(self, 'aliases', tuple(self.aliases))
    
    def __hash__(self):
        """Make Command hashable based on name."""
        return hash(self.name)
    
    def __eq__(self, other):
        """Commands are equal if they have the same name."""
        if not isinstance(other, Command):
            return False
        return self.name == other.name


@dataclass
class ModuleInfo:
    """Information about a loaded module."""
    name: str
    version: str
    description: str
    commands: List[Command]
    enabled: bool = True