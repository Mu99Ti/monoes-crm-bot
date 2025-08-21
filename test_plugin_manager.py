"""
Tests for the PluginManager class and plugin system.
"""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch, MagicMock

from src.core.plugin_manager import PluginManager
from src.core.base_module import BaseModule
from src.core.config import BotConfig
from src.core.models import Command, ModuleInfo
from telegram import Update, User, Message, Chat
from telegram.ext import ContextTypes


class MockModule(BaseModule):
    """Mock module for testing."""
    
    def __init__(self, config, name="MockModule", should_fail_init=False):
        super().__init__(config)
        self._name = name
        self._should_fail_init = should_fail_init
        self.cleanup_called = False
        self.initialize_called = False
    
    @property
    def name(self) -> str:
        return self._name
    
    @property
    def version(self) -> str:
        return "1.0.0"
    
    @property
    def description(self) -> str:
        return f"Mock module: {self._name}"
    
    async def initialize(self) -> bool:
        self.initialize_called = True
        if self._should_fail_init:
            return False
        
        self.register_command("mock", self.mock_handler, "Mock command")
        self.register_command("test", self.test_handler, "Test command", ["t"])
        return True
    
    async def cleanup(self) -> None:
        self.cleanup_called = True
    
    async def mock_handler(self, update, context):
        await update.message.reply_text(f"Mock response from {self._name}")
    
    async def test_handler(self, update, context):
        await update.message.reply_text(f"Test response from {self._name}")


class FailingModule(BaseModule):
    """Module that fails during initialization."""
    
    @property
    def name(self) -> str:
        return "FailingModule"
    
    @property
    def version(self) -> str:
        return "1.0.0"
    
    @property
    def description(self) -> str:
        return "Module that fails"
    
    async def initialize(self) -> bool:
        raise Exception("Initialization error")
    
    async def cleanup(self) -> None:
        pass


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
def plugin_manager(bot_config):
    """Create plugin manager instance."""
    return PluginManager(bot_config)


@pytest.fixture
def mock_module(bot_config):
    """Create mock module instance."""
    return MockModule(bot_config)


@pytest.fixture
def mock_update():
    """Create mock Telegram update."""
    update = Mock(spec=Update)
    update.effective_user = Mock(spec=User)
    update.effective_user.id = 12345
    update.effective_user.username = "testuser"
    update.message = Mock(spec=Message)
    update.message.text = "/mock"
    update.message.reply_text = AsyncMock()
    return update


@pytest.fixture
def mock_context():
    """Create mock Telegram context."""
    return Mock(spec=ContextTypes.DEFAULT_TYPE)


class TestPluginManager:
    """Test cases for PluginManager functionality."""
    
    def test_plugin_manager_initialization(self, plugin_manager, bot_config):
        """Test plugin manager initialization."""
        assert plugin_manager.config == bot_config
        assert plugin_manager.logger is not None
        assert plugin_manager._modules == {}
        assert plugin_manager._command_map == {}
    
    @pytest.mark.asyncio
    async def test_register_module_success(self, plugin_manager, mock_module):
        """Test successful module registration."""
        result = await plugin_manager.register_module(mock_module)
        
        assert result is True
        assert mock_module.initialize_called is True
        assert mock_module.name in plugin_manager._modules
        assert plugin_manager._modules[mock_module.name] == mock_module
        
        # Check command mapping
        assert "mock" in plugin_manager._command_map
        assert "test" in plugin_manager._command_map
        assert "t" in plugin_manager._command_map  # alias
        assert plugin_manager._command_map["mock"] == mock_module
    
    @pytest.mark.asyncio
    async def test_register_module_init_failure(self, plugin_manager, bot_config):
        """Test module registration when initialization fails."""
        failing_module = MockModule(bot_config, "FailingModule", should_fail_init=True)
        
        result = await plugin_manager.register_module(failing_module)
        
        assert result is False
        assert failing_module.initialize_called is True
        assert failing_module.name not in plugin_manager._modules
    
    @pytest.mark.asyncio
    async def test_register_module_exception_during_init(self, plugin_manager, bot_config):
        """Test module registration when initialization raises exception."""
        failing_module = FailingModule(bot_config)
        
        result = await plugin_manager.register_module(failing_module)
        
        assert result is False
        assert failing_module.name not in plugin_manager._modules
    
    @pytest.mark.asyncio
    async def test_command_override_warning(self, plugin_manager, bot_config):
        """Test warning when command is overridden."""
        # Register first module
        module1 = MockModule(bot_config, "Module1")
        await plugin_manager.register_module(module1)
        
        # Register second module with same command
        module2 = MockModule(bot_config, "Module2")
        
        with patch.object(plugin_manager.logger, 'warning') as mock_warning:
            await plugin_manager.register_module(module2)
            
            # Should warn about command override
            mock_warning.assert_called()
            warning_calls = [call for call in mock_warning.call_args_list 
                           if "already registered" in str(call)]
            assert len(warning_calls) > 0
        
        # Second module should override first
        assert plugin_manager._command_map["mock"] == module2
    
    @pytest.mark.asyncio
    async def test_route_command_success(self, plugin_manager, mock_module, mock_update, mock_context):
        """Test successful command routing."""
        await plugin_manager.register_module(mock_module)
        
        result = await plugin_manager.route_command("mock", mock_update, mock_context)
        
        assert result is True
        mock_update.message.reply_text.assert_called_once_with("Mock response from MockModule")
    
    @pytest.mark.asyncio
    async def test_route_command_alias(self, plugin_manager, mock_module, mock_update, mock_context):
        """Test command routing with alias."""
        await plugin_manager.register_module(mock_module)
        
        result = await plugin_manager.route_command("t", mock_update, mock_context)
        
        assert result is True
        mock_update.message.reply_text.assert_called_once_with("Test response from MockModule")
    
    @pytest.mark.asyncio
    async def test_route_command_not_found(self, plugin_manager, mock_update, mock_context):
        """Test command routing when command not found."""
        result = await plugin_manager.route_command("nonexistent", mock_update, mock_context)
        
        assert result is False
        mock_update.message.reply_text.assert_not_called()
    
    @pytest.mark.asyncio
    async def test_route_command_handler_exception(self, plugin_manager, bot_config, mock_update, mock_context):
        """Test command routing when handler raises exception."""
        
        class ErrorModule(BaseModule):
            @property
            def name(self) -> str:
                return "ErrorModule"
            
            @property
            def version(self) -> str:
                return "1.0.0"
            
            @property
            def description(self) -> str:
                return "Module with error handler"
            
            async def initialize(self) -> bool:
                self.register_command("error", self.error_handler, "Error command")
                return True
            
            async def cleanup(self) -> None:
                pass
            
            async def error_handler(self, update, context):
                raise ValueError("Handler error")
        
        error_module = ErrorModule(bot_config)
        await plugin_manager.register_module(error_module)
        
        result = await plugin_manager.route_command("error", mock_update, mock_context)
        
        # Should return False and send error message to user
        assert result is False
        mock_update.message.reply_text.assert_called_once()
        error_message = mock_update.message.reply_text.call_args[0][0]
        assert "error" in error_message.lower()
    
    def test_get_available_commands(self, plugin_manager, bot_config):
        """Test getting available commands."""
        # Initially empty
        commands = plugin_manager.get_available_commands()
        assert commands == []
        
        # Add modules
        asyncio.run(self._add_test_modules(plugin_manager, bot_config))
        
        commands = plugin_manager.get_available_commands()
        assert len(commands) >= 2  # At least mock and test commands
        
        # Check command objects
        command_names = [cmd.name for cmd in commands]
        assert "mock" in command_names
        assert "test" in command_names
        
        # Should be sorted
        assert command_names == sorted(command_names)
    
    def test_get_loaded_modules(self, plugin_manager, bot_config):
        """Test getting loaded module information."""
        # Initially empty
        modules = plugin_manager.get_loaded_modules()
        assert modules == []
        
        # Add modules
        asyncio.run(self._add_test_modules(plugin_manager, bot_config))
        
        modules = plugin_manager.get_loaded_modules()
        assert len(modules) >= 1
        
        # Check module info
        module_info = modules[0]
        assert isinstance(module_info, ModuleInfo)
        assert module_info.name is not None
        assert module_info.version is not None
        assert module_info.description is not None
        assert module_info.enabled is True
    
    @pytest.mark.asyncio
    async def test_cleanup_all(self, plugin_manager, bot_config):
        """Test cleanup of all modules."""
        # Add modules
        module1 = MockModule(bot_config, "Module1")
        module2 = MockModule(bot_config, "Module2")
        
        await plugin_manager.register_module(module1)
        await plugin_manager.register_module(module2)
        
        # Cleanup all
        await plugin_manager.cleanup_all()
        
        # Check that cleanup was called on all modules
        assert module1.cleanup_called is True
        assert module2.cleanup_called is True
    
    @pytest.mark.asyncio
    async def test_cleanup_all_with_exception(self, plugin_manager, bot_config):
        """Test cleanup when one module raises exception."""
        
        class ErrorCleanupModule(BaseModule):
            def __init__(self, config):
                super().__init__(config)
                self.cleanup_called = False
            
            @property
            def name(self) -> str:
                return "ErrorCleanupModule"
            
            @property
            def version(self) -> str:
                return "1.0.0"
            
            @property
            def description(self) -> str:
                return "Module with error cleanup"
            
            async def initialize(self) -> bool:
                return True
            
            async def cleanup(self) -> None:
                self.cleanup_called = True
                raise Exception("Cleanup error")
        
        good_module = MockModule(bot_config, "GoodModule")
        error_module = ErrorCleanupModule(bot_config)
        
        await plugin_manager.register_module(good_module)
        await plugin_manager.register_module(error_module)
        
        # Should not raise exception, but log errors
        with patch.object(plugin_manager.logger, 'error') as mock_error:
            await plugin_manager.cleanup_all()
            mock_error.assert_called()
        
        # Both modules should have cleanup called
        assert good_module.cleanup_called is True
        assert error_module.cleanup_called is True
    
    @pytest.mark.asyncio
    async def test_load_plugins_integration(self, plugin_manager):
        """Test the load_plugins method integration."""
        # Mock the health monitor module import
        with patch('src.core.plugin_manager.HealthMonitorModule') as mock_health_module:
            mock_instance = Mock()
            mock_instance.initialize = AsyncMock(return_value=True)
            mock_instance.name = "HealthMonitor"
            mock_instance.get_commands.return_value = {}
            mock_health_module.return_value = mock_instance
            
            await plugin_manager.load_plugins()
            
            # Should have created and registered the health monitor
            mock_health_module.assert_called_once_with(plugin_manager.config)
            mock_instance.initialize.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_load_plugins_failure(self, plugin_manager):
        """Test load_plugins when module import fails."""
        with patch('src.core.plugin_manager.HealthMonitorModule', side_effect=ImportError("Module not found")):
            with pytest.raises(ImportError):
                await plugin_manager.load_plugins()
    
    async def _add_test_modules(self, plugin_manager, bot_config):
        """Helper to add test modules."""
        module = MockModule(bot_config)
        await plugin_manager.register_module(module)


class TestPluginManagerIntegration:
    """Integration tests for plugin manager."""
    
    @pytest.mark.asyncio
    async def test_full_plugin_lifecycle(self, plugin_manager, bot_config, mock_update, mock_context):
        """Test complete plugin lifecycle."""
        # Load module
        module = MockModule(bot_config)
        register_result = await plugin_manager.register_module(module)
        assert register_result is True
        
        # Execute command
        route_result = await plugin_manager.route_command("mock", mock_update, mock_context)
        assert route_result is True
        
        # Check available commands
        commands = plugin_manager.get_available_commands()
        assert len(commands) > 0
        
        # Cleanup
        await plugin_manager.cleanup_all()
        assert module.cleanup_called is True
    
    @pytest.mark.asyncio
    async def test_multiple_modules_command_isolation(self, plugin_manager, bot_config, mock_update, mock_context):
        """Test that multiple modules with different commands work correctly."""
        
        class Module1(BaseModule):
            @property
            def name(self) -> str:
                return "Module1"
            
            @property
            def version(self) -> str:
                return "1.0.0"
            
            @property
            def description(self) -> str:
                return "First module"
            
            async def initialize(self) -> bool:
                self.register_command("cmd1", self.handler1, "Command 1")
                return True
            
            async def cleanup(self) -> None:
                pass
            
            async def handler1(self, update, context):
                await update.message.reply_text("Response from Module1")
        
        class Module2(BaseModule):
            @property
            def name(self) -> str:
                return "Module2"
            
            @property
            def version(self) -> str:
                return "1.0.0"
            
            @property
            def description(self) -> str:
                return "Second module"
            
            async def initialize(self) -> bool:
                self.register_command("cmd2", self.handler2, "Command 2")
                return True
            
            async def cleanup(self) -> None:
                pass
            
            async def handler2(self, update, context):
                await update.message.reply_text("Response from Module2")
        
        module1 = Module1(bot_config)
        module2 = Module2(bot_config)
        
        await plugin_manager.register_module(module1)
        await plugin_manager.register_module(module2)
        
        # Test cmd1 routes to module1
        result1 = await plugin_manager.route_command("cmd1", mock_update, mock_context)
        assert result1 is True
        
        # Test cmd2 routes to module2
        mock_update.message.reply_text.reset_mock()
        result2 = await plugin_manager.route_command("cmd2", mock_update, mock_context)
        assert result2 is True
        
        # Both should have been called
        assert mock_update.message.reply_text.call_count == 2
    
    @pytest.mark.asyncio
    async def test_plugin_manager_logging(self, plugin_manager, mock_module):
        """Test that plugin manager logs appropriately."""
        with patch.object(plugin_manager.logger, 'info') as mock_info:
            await plugin_manager.register_module(mock_module)
            
            # Should log successful registration
            info_calls = [str(call) for call in mock_info.call_args_list]
            registration_logs = [call for call in info_calls if "registered module" in call.lower()]
            assert len(registration_logs) > 0