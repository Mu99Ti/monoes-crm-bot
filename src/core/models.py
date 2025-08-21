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