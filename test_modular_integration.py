"""
Integration tests for the modular bot architecture.
"""

import pytest
import asyncio
import sys
import os
from unittest.mock import Mock, AsyncMock, patch, MagicMock

# Add src to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from src.core.config import BotConfig
from src.core.telegram_bot import TelegramBot
from src.core.plugin_manager import PluginManager
from src.modules.health_monitor import HealthMonitorModule
from telegram import Update, User, Message
from telegram.ext import ContextTypes


@pytest.fixture
def bot_config():
    """Create test bot configuration."""
    return BotConfig(
        bot_token="test_token",
        website_url="https://example.com",
        request_timeout=10,
        max_concurrent_checks=5
    )


@pytest.fixture
def mock_update():
    """Create mock Telegram update."""
    update = Mock(spec=Update)
    update.effective_user = Mock(spec=User)
    update.effective_user.id = 12345
    update.effective_user.username = "testuser"
    update.message = Mock(spec=Message)
    update.message.text = "/status"
    update.message.reply_text = AsyncMock()
    return update


@pytest.fixture
def mock_context():
    """Create mock Telegram context."""
    return Mock(spec=ContextTypes.DEFAULT_TYPE)


class TestModularIntegration:
    """Integration tests for the complete modular system."""
    
    @pytest.mark.asyncio
    async def test_full_bot_initialization(self, bot_config):
        """Test complete bot initialization with plugin system."""
        # Mock the Application to avoid actual Telegram connection
        with patch('src.core.telegram_bot.Application') as mock_app_class:
            mock_app = Mock()
            mock_app.builder.return_value.token.return_value.build.return_value = mock_app
            mock_app_class.builder.return_value.token.return_value.build.return_value = mock_app
            
            bot = TelegramBot(bot_config)
            
            # Test that plugin manager was created
            assert isinstance(bot.plugin_manager, PluginManager)
            assert bot.plugin_manager.config == bot_config
            
            # Test that handlers were added
            assert mock_app.add_handler.call_count >= 4  # start, help, command_router, message_handler
    
    @pytest.mark.asyncio
    async def test_plugin_loading_integration(self, bot_config):
        """Test plugin loading integration."""
        plugin_manager = PluginManager(bot_config)
        
        # Mock the HealthMonitorModule import to avoid circular imports
        with patch('src.core.plugin_manager.HealthMonitorModule') as mock_health_module:
            mock_instance = Mock(spec=HealthMonitorModule)
            mock_instance.initialize = AsyncMock(return_value=True)
            mock_instance.name = "HealthMonitor"
            mock_instance.get_commands.return_value = {
                "status": Mock(name="status", aliases=["check"]),
                "check": Mock(name="status", aliases=["check"])
            }
            mock_health_module.return_value = mock_instance
            
            await plugin_manager.load_plugins()
            
            # Verify module was created and initialized
            mock_health_module.assert_called_once_with(bot_config)
            mock_instance.initialize.assert_called_once()
            
            # Verify module was registered
            assert "HealthMonitor" in plugin_manager._modules
            assert plugin_manager._modules["HealthMonitor"] == mock_instance
    
    @pytest.mark.asyncio
    async def test_command_routing_integration(self, bot_config, mock_update, mock_context):
        """Test end-to-end command routing."""
        plugin_manager = PluginManager(bot_config)
        
        # Create a real health monitor module for testing
        health_module = HealthMonitorModule(bot_config)
        await plugin_manager.register_module(health_module)
        
        # Mock the website checker to avoid actual HTTP requests
        with patch.object(health_module.website_checker, 'check_availability') as mock_check:
            from src.core.models import CheckResult
            from datetime import datetime
            
            mock_check.return_value = CheckResult(
                url="https://example.com",
                status_code=200,
                response_time=0.5,
                is_available=True,
                error_message=None,
                timestamp=datetime.now()
            )
            
            # Mock the reply_text to return a message for editing
            checking_message = Mock()
            checking_message.edit_text = AsyncMock()
            mock_update.message.reply_text.return_value = checking_message
            
            # Route the command
            result = await plugin_manager.route_command("status", mock_update, mock_context)
            
            assert result is True
            mock_update.message.reply_text.assert_called_once()
            checking_message.edit_text.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_bot_start_handler_with_plugins(self, bot_config, mock_update, mock_context):
        """Test bot start handler shows loaded plugins."""
        with patch('src.core.telegram_bot.Application') as mock_app_class:
            mock_app = Mock()
            mock_app_class.builder.return_value.token.return_value.build.return_value = mock_app
            
            bot = TelegramBot(bot_config)
            
            # Mock loaded modules
            mock_module_info = Mock()
            mock_module_info.name = "HealthMonitor"
            mock_module_info.description = "Monitors website health"
            bot.plugin_manager.get_loaded_modules = Mock(return_value=[mock_module_info])
            
            await bot.start_handler(mock_update, mock_context)
            
            # Verify welcome message includes module info
            mock_update.message.reply_text.assert_called_once()
            welcome_message = mock_update.message.reply_text.call_args[0][0]
            assert "HealthMonitor" in welcome_message
            assert "Monitors website health" in welcome_message
    
    @pytest.mark.asyncio
    async def test_bot_help_handler_with_plugins(self, bot_config, mock_update, mock_context):
        """Test bot help handler shows plugin commands."""
        with patch('src.core.telegram_bot.Application') as mock_app_class:
            mock_app = Mock()
            mock_app_class.builder.return_value.token.return_value.build.return_value = mock_app
            
            bot = TelegramBot(bot_config)
            
            # Mock available commands
            from src.core.models import Command
            mock_command = Command(
                name="status",
                description="Check website availability",
                handler=AsyncMock(),
                aliases=["check"]
            )
            bot.plugin_manager.get_available_commands = Mock(return_value=[mock_command])
            
            await bot.help_handler(mock_update, mock_context)
            
            # Verify help message includes command info
            mock_update.message.reply_text.assert_called_once()
            help_message = mock_update.message.reply_text.call_args[0][0]
            assert "/status" in help_message
            assert "/check" in help_message
            assert "Check website availability" in help_message
    
    @pytest.mark.asyncio
    async def test_error_handling_integration(self, bot_config, mock_update, mock_context):
        """Test error handling integration across the system."""
        plugin_manager = PluginManager(bot_config)
        
        # Create a module that will fail
        class FailingModule:
            def __init__(self, config):
                self.config = config
                self.name = "FailingModule"
            
            async def initialize(self):
                return True
            
            def get_commands(self):
                return {"fail": Mock(handler=self.failing_handler)}
            
            async def failing_handler(self, update, context):
                raise ValueError("Test error")
        
        failing_module = FailingModule(bot_config)
        await plugin_manager.register_module(failing_module)
        
        # Route to failing command
        result = await plugin_manager.route_command("fail", mock_update, mock_context)
        
        # Should handle error gracefully
        assert result is False
        mock_update.message.reply_text.assert_called_once()
        error_message = mock_update.message.reply_text.call_args[0][0]
        assert "error" in error_message.lower()
    
    @pytest.mark.asyncio
    async def test_cleanup_integration(self, bot_config):
        """Test cleanup integration across all components."""
        with patch('src.core.telegram_bot.Application') as mock_app_class:
            mock_app = Mock()
            mock_app_class.builder.return_value.token.return_value.build.return_value = mock_app
            
            bot = TelegramBot(bot_config)
            
            # Mock plugin manager cleanup
            bot.plugin_manager.cleanup_all = AsyncMock()
            
            await bot.cleanup()
            
            # Verify cleanup was called
            bot.plugin_manager.cleanup_all.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_logging_integration(self, bot_config):
        """Test logging integration across components."""
        # Test that all components have proper loggers
        plugin_manager = PluginManager(bot_config)
        health_module = HealthMonitorModule(bot_config)
        
        assert plugin_manager.logger is not None
        assert health_module.logger is not None
        assert health_module.security_logger is not None
        assert health_module.audit_logger is not None
        
        # Test logger names are properly set
        assert "PluginManager" in plugin_manager.logger.name
        assert "HealthMonitorModule" in health_module.logger.name
    
    @pytest.mark.asyncio
    async def test_configuration_propagation(self, bot_config):
        """Test that configuration is properly propagated to all components."""
        plugin_manager = PluginManager(bot_config)
        health_module = HealthMonitorModule(bot_config)
        
        # All components should have the same config
        assert plugin_manager.config == bot_config
        assert health_module.config == bot_config
        assert health_module.website_checker.config == bot_config
        
        # Config values should be accessible
        assert health_module.config.website_url == "https://example.com"
        assert health_module.config.request_timeout == 10
    
    @pytest.mark.asyncio
    async def test_module_isolation(self, bot_config):
        """Test that modules are properly isolated from each other."""
        plugin_manager = PluginManager(bot_config)
        
        # Create two instances of the same module type
        module1 = HealthMonitorModule(bot_config)
        module2 = HealthMonitorModule(bot_config)
        
        await plugin_manager.register_module(module1)
        
        # Modules should be different instances
        assert module1 is not module2
        assert module1._commands is not module2._commands
        assert module1.website_checker is not module2.website_checker
        
        # But they should have the same config
        assert module1.config is module2.config
    
    def test_import_structure(self):
        """Test that all imports work correctly in the modular structure."""
        # Test core imports
        from src.core.config import BotConfig, load_config
        from src.core.models import CheckResult, Command, ModuleInfo
        from src.core.base_module import BaseModule
        from src.core.plugin_manager import PluginManager
        from src.core.telegram_bot import TelegramBot
        
        # Test module imports
        from src.modules.health_monitor import HealthMonitorModule
        
        # Test utility imports
        from src.utils.logging import setup_logging, setup_security_logger
        from src.utils.website_checker import WebsiteChecker
        from src.utils.response_formatter import ResponseFormatter
        from src.utils.error_handler import RateLimiter, CircuitBreaker
        from src.utils.monitoring import MetricsCollector, HealthMonitor
        
        # All imports should succeed without errors
        assert True
    
    @pytest.mark.asyncio
    async def test_backward_compatibility(self, bot_config):
        """Test that the new modular system maintains backward compatibility."""
        # The health monitoring functionality should work the same way
        health_module = HealthMonitorModule(bot_config)
        await health_module.initialize()
        
        commands = health_module.get_commands()
        
        # Should have the same commands as the original bot
        assert "status" in commands
        assert "check" in commands
        
        # Commands should have the same functionality
        status_cmd = commands["status"]
        assert status_cmd.name == "status"
        assert callable(status_cmd.handler)


class TestModularPerformance:
    """Performance tests for the modular architecture."""
    
    @pytest.mark.asyncio
    async def test_plugin_loading_performance(self, bot_config):
        """Test that plugin loading is reasonably fast."""
        import time
        
        plugin_manager = PluginManager(bot_config)
        
        start_time = time.time()
        
        # Mock the health monitor to avoid actual initialization
        with patch('src.core.plugin_manager.HealthMonitorModule') as mock_health_module:
            mock_instance = Mock()
            mock_instance.initialize = AsyncMock(return_value=True)
            mock_instance.name = "HealthMonitor"
            mock_instance.get_commands.return_value = {}
            mock_health_module.return_value = mock_instance
            
            await plugin_manager.load_plugins()
        
        load_time = time.time() - start_time
        
        # Should load quickly (less than 1 second)
        assert load_time < 1.0
    
    @pytest.mark.asyncio
    async def test_command_routing_performance(self, bot_config, mock_update, mock_context):
        """Test that command routing is fast."""
        import time
        
        plugin_manager = PluginManager(bot_config)
        health_module = HealthMonitorModule(bot_config)
        await plugin_manager.register_module(health_module)
        
        # Mock fast website check
        with patch.object(health_module.website_checker, 'check_availability') as mock_check:
            from src.core.models import CheckResult
            from datetime import datetime
            
            mock_check.return_value = CheckResult(
                url="https://example.com",
                status_code=200,
                response_time=0.1,
                is_available=True,
                error_message=None,
                timestamp=datetime.now()
            )
            
            checking_message = Mock()
            checking_message.edit_text = AsyncMock()
            mock_update.message.reply_text.return_value = checking_message
            
            start_time = time.time()
            await plugin_manager.route_command("status", mock_update, mock_context)
            route_time = time.time() - start_time
            
            # Routing should be fast (less than 0.1 seconds overhead)
            assert route_time < 0.5  # Allow some margin for mocking overhead