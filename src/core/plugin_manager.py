"""
Plugin manager for the Monoes CRM Telegram Bot.
"""

import logging
from typing import Dict, List

from telegram import Update
from telegram.ext import ContextTypes

from .config import BotConfig
from .base_module import BaseModule
from .models import Command, ModuleInfo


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
        
        # Import and register modules
        try:
            from ..modules.health_monitor import HealthMonitorModule
            
            # Register the health monitor module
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