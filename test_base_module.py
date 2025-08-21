"""
Tests for the BaseModule abstract class and plugin interface.
"""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch

from src.core.base_module import BaseModule
from src.core.config import BotConfig
from src.core.models import Command, ModuleInfo


class TestModule(BaseModule):
    """Test implementation of BaseModule for testing."""
    
    @property
    def name(self) -> str:
        return "TestModule"
    
    @property
    def version(self) -> str:
        return "1.0.0"
    
    @property
    def description(self) -> str:
        return "Test module for unit testing"
    
    async def initialize(self) -> bool:
        """Initialize test module."""
        self.register_command("test", self.test_handler, "Test command")
        self.register_command("alias_test", self.alias_handler, "Alias test", ["alt", "alternative"])
        return True
    
    async def cleanup(self) -> None:
        """Clean up test module."""
        pass
    
    async def test_handler(self, update, context):
        """Test command handler."""
        return "test_response"
    
    async def alias_handler(self, update, context):
        """Alias test command handler."""
        return "alias_response"


class FailingTestModule(BaseModule):
    """Test module that fails initialization."""
    
    @property
    def name(self) -> str:
        return "FailingTestModule"
    
    @property
    def version(self) -> str:
        return "1.0.0"
    
    @property
    def description(self) -> str:
        return "Module that fails to initialize"
    
    async def initialize(self) -> bool:
        """Fail to initialize."""
        raise Exception("Initialization failed")
    
    async def cleanup(self) -> None:
        """Clean up."""
        pass


@pytest.fixture
def bot_config():
    """Create a test bot configuration."""
    return BotConfig(
        bot_token="test_token",
        website_url="https://example.com",
        request_timeout=10,
        max_concurrent_checks=5
    )


@pytest.fixture
def test_module(bot_config):
    """Create a test module instance."""
    return TestModule(bot_config)


@pytest.fixture
def failing_module(bot_config):
    """Create a failing test module instance."""
    return FailingTestModule(bot_config)


class TestBaseModule:
    """Test cases for BaseModule functionality."""
    
    def test_module_initialization(self, test_module):
        """Test module initialization with config."""
        assert test_module.config is not None
        assert test_module.logger is not None
        assert test_module.security_logger is not None
        assert test_module.audit_logger is not None
        assert test_module._rate_limiter is not None
        assert test_module._commands == {}
    
    def test_module_properties(self, test_module):
        """Test module property methods."""
        assert test_module.name == "TestModule"
        assert test_module.version == "1.0.0"
        assert test_module.description == "Test module for unit testing"
    
    @pytest.mark.asyncio
    async def test_module_initialize_success(self, test_module):
        """Test successful module initialization."""
        result = await test_module.initialize()
        assert result is True
        
        # Check that commands were registered
        commands = test_module.get_commands()
        assert "test" in commands
        assert "alias_test" in commands
        assert "alt" in commands  # alias
        assert "alternative" in commands  # alias
    
    @pytest.mark.asyncio
    async def test_module_initialize_failure(self, failing_module):
        """Test module initialization failure."""
        with pytest.raises(Exception, match="Initialization failed"):
            await failing_module.initialize()
    
    def test_command_registration(self, test_module):
        """Test command registration functionality."""
        # Register a command
        handler = AsyncMock()
        test_module.register_command("new_cmd", handler, "New command", ["nc"])
        
        commands = test_module.get_commands()
        assert "new_cmd" in commands
        assert "nc" in commands  # alias
        
        # Check command object
        cmd = commands["new_cmd"]
        assert isinstance(cmd, Command)
        assert cmd.name == "new_cmd"
        assert cmd.description == "New command"
        assert cmd.handler == handler
        assert "nc" in cmd.aliases
    
    def test_command_registration_without_aliases(self, test_module):
        """Test command registration without aliases."""
        handler = AsyncMock()
        test_module.register_command("simple_cmd", handler, "Simple command")
        
        commands = test_module.get_commands()
        assert "simple_cmd" in commands
        
        cmd = commands["simple_cmd"]
        assert cmd.aliases == []
    
    def test_get_module_info(self, test_module):
        """Test module info generation."""
        # Initialize to register commands
        asyncio.run(test_module.initialize())
        
        info = test_module.get_module_info()
        assert isinstance(info, ModuleInfo)
        assert info.name == "TestModule"
        assert info.version == "1.0.0"
        assert info.description == "Test module for unit testing"
        assert info.enabled is True
        assert len(info.commands) >= 2  # Should have unique commands (no duplicates from aliases)
    
    def test_get_commands_returns_copy(self, test_module):
        """Test that get_commands returns a copy, not the original dict."""
        asyncio.run(test_module.initialize())
        
        commands1 = test_module.get_commands()
        commands2 = test_module.get_commands()
        
        # Should be equal but not the same object
        assert commands1 == commands2
        assert commands1 is not commands2
        
        # Modifying the returned dict shouldn't affect the module
        commands1["new_key"] = "new_value"
        commands3 = test_module.get_commands()
        assert "new_key" not in commands3
    
    @pytest.mark.asyncio
    async def test_cleanup_method(self, test_module):
        """Test module cleanup method."""
        # Should not raise any exceptions
        await test_module.cleanup()
    
    def test_rate_limiter_integration(self, test_module):
        """Test that rate limiter is properly integrated."""
        assert hasattr(test_module, '_rate_limiter')
        assert test_module._rate_limiter.max_requests == 20
        assert test_module._rate_limiter.window_seconds == 60
    
    @patch('src.core.base_module.logging.getLogger')
    def test_logger_setup(self, mock_get_logger, bot_config):
        """Test that loggers are properly set up."""
        mock_logger = Mock()
        mock_get_logger.return_value = mock_logger
        
        module = TestModule(bot_config)
        
        # Should have called getLogger for different logger types
        assert mock_get_logger.call_count >= 3  # main, security, audit loggers
    
    def test_abstract_methods_enforcement(self, bot_config):
        """Test that abstract methods are enforced."""
        # Should not be able to instantiate BaseModule directly
        with pytest.raises(TypeError):
            BaseModule(bot_config)
    
    def test_command_handler_storage(self, test_module):
        """Test that command handlers are stored correctly."""
        asyncio.run(test_module.initialize())
        
        commands = test_module.get_commands()
        
        # Test main command
        test_cmd = commands["test"]
        assert test_cmd.handler == test_module.test_handler
        
        # Test alias command points to same handler
        alias_cmd = commands["alt"]
        assert alias_cmd.handler == test_module.alias_handler
        
        # Test that aliases point to the same Command object
        assert commands["alias_test"] is commands["alt"]
        assert commands["alias_test"] is commands["alternative"]


class TestModuleIntegration:
    """Integration tests for module functionality."""
    
    @pytest.mark.asyncio
    async def test_full_module_lifecycle(self, test_module):
        """Test complete module lifecycle: init -> use -> cleanup."""
        # Initialize
        init_result = await test_module.initialize()
        assert init_result is True
        
        # Use (check commands are available)
        commands = test_module.get_commands()
        assert len(commands) > 0
        
        # Cleanup
        await test_module.cleanup()  # Should not raise
    
    @pytest.mark.asyncio
    async def test_command_execution_simulation(self, test_module):
        """Test simulated command execution."""
        await test_module.initialize()
        
        # Mock update and context objects
        mock_update = Mock()
        mock_context = Mock()
        
        # Get command handler
        commands = test_module.get_commands()
        test_handler = commands["test"].handler
        
        # Execute handler
        result = await test_handler(mock_update, mock_context)
        assert result == "test_response"
    
    def test_multiple_modules_isolation(self, bot_config):
        """Test that multiple module instances are isolated."""
        module1 = TestModule(bot_config)
        module2 = TestModule(bot_config)
        
        # Should be different instances
        assert module1 is not module2
        assert module1._commands is not module2._commands
        assert module1._rate_limiter is not module2._rate_limiter
    
    @pytest.mark.asyncio
    async def test_error_handling_in_initialization(self, bot_config):
        """Test error handling during module initialization."""
        
        class ErrorModule(BaseModule):
            @property
            def name(self) -> str:
                return "ErrorModule"
            
            @property
            def version(self) -> str:
                return "1.0.0"
            
            @property
            def description(self) -> str:
                return "Module that errors during init"
            
            async def initialize(self) -> bool:
                # Register a command that will succeed
                self.register_command("good", AsyncMock(), "Good command")
                
                # Then fail
                raise ValueError("Something went wrong")
            
            async def cleanup(self) -> None:
                pass
        
        error_module = ErrorModule(bot_config)
        
        with pytest.raises(ValueError, match="Something went wrong"):
            await error_module.initialize()
        
        # Commands registered before the error should still be there
        commands = error_module.get_commands()
        assert "good" in commands