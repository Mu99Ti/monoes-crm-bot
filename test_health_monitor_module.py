"""
Tests for the HealthMonitorModule plugin.
"""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch, MagicMock

from src.modules.health_monitor import HealthMonitorModule
from src.core.config import BotConfig
from src.core.models import CheckResult
from telegram import Update, User, Message, Chat
from telegram.ext import ContextTypes
from datetime import datetime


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
def health_monitor_module(bot_config):
    """Create health monitor module instance."""
    return HealthMonitorModule(bot_config)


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
    update.message.edit_text = AsyncMock()
    return update


@pytest.fixture
def mock_context():
    """Create mock Telegram context."""
    return Mock(spec=ContextTypes.DEFAULT_TYPE)


class TestHealthMonitorModule:
    """Test cases for HealthMonitorModule functionality."""
    
    def test_module_properties(self, health_monitor_module):
        """Test module property methods."""
        assert health_monitor_module.name == "HealthMonitor"
        assert health_monitor_module.version == "1.0.0"
        assert "health" in health_monitor_module.description.lower()
    
    @pytest.mark.asyncio
    async def test_module_initialization(self, health_monitor_module):
        """Test module initialization."""
        result = await health_monitor_module.initialize()
        
        assert result is True
        
        # Check that commands were registered
        commands = health_monitor_module.get_commands()
        assert "status" in commands
        assert "check" in commands  # alias
        
        # Verify command properties
        status_cmd = commands["status"]
        assert status_cmd.name == "status"
        assert "availability" in status_cmd.description.lower()
        assert "check" in status_cmd.aliases
    
    @pytest.mark.asyncio
    async def test_module_cleanup(self, health_monitor_module):
        """Test module cleanup."""
        # Initialize first
        await health_monitor_module.initialize()
        
        # Mock the website checker close method
        health_monitor_module.website_checker.close = AsyncMock()
        
        # Cleanup should not raise
        await health_monitor_module.cleanup()
        
        # Verify cleanup was called
        health_monitor_module.website_checker.close.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_status_command_success(self, health_monitor_module, mock_update, mock_context):
        """Test successful status command execution."""
        await health_monitor_module.initialize()
        
        # Mock successful website check
        mock_result = CheckResult(
            url="https://example.com",
            status_code=200,
            response_time=0.5,
            is_available=True,
            error_message=None,
            timestamp=datetime.now()
        )
        
        with patch.object(health_monitor_module, '_check_website_with_retry', return_value=mock_result):
            # Mock the reply_text to return a message object for editing
            checking_message = Mock()
            checking_message.edit_text = AsyncMock()
            mock_update.message.reply_text.return_value = checking_message
            
            await health_monitor_module.handle_status_command(mock_update, mock_context)
            
            # Verify "checking..." message was sent
            mock_update.message.reply_text.assert_called_once_with("🔄 Checking website availability...")
            
            # Verify result message was edited
            checking_message.edit_text.assert_called_once()
            result_message = checking_message.edit_text.call_args[0][0]
            assert "✅" in result_message
            assert "available" in result_message.lower()
            assert "200" in result_message
            assert "0.5" in result_message
    
    @pytest.mark.asyncio
    async def test_status_command_http_error(self, health_monitor_module, mock_update, mock_context):
        """Test status command with HTTP error response."""
        await health_monitor_module.initialize()
        
        # Mock HTTP error result
        mock_result = CheckResult(
            url="https://example.com",
            status_code=404,
            response_time=0.3,
            is_available=False,
            error_message=None,
            timestamp=datetime.now()
        )
        
        with patch.object(health_monitor_module, '_check_website_with_retry', return_value=mock_result):
            checking_message = Mock()
            checking_message.edit_text = AsyncMock()
            mock_update.message.reply_text.return_value = checking_message
            
            await health_monitor_module.handle_status_command(mock_update, mock_context)
            
            # Verify error message was sent
            checking_message.edit_text.assert_called_once()
            result_message = checking_message.edit_text.call_args[0][0]
            assert "❌" in result_message
            assert "issues" in result_message.lower()
            assert "404" in result_message
    
    @pytest.mark.asyncio
    async def test_status_command_network_error(self, health_monitor_module, mock_update, mock_context):
        """Test status command with network error."""
        await health_monitor_module.initialize()
        
        # Mock network error result
        mock_result = CheckResult(
            url="https://example.com",
            status_code=None,
            response_time=5.0,
            is_available=False,
            error_message="Connection timeout",
            timestamp=datetime.now()
        )
        
        with patch.object(health_monitor_module, '_check_website_with_retry', return_value=mock_result):
            checking_message = Mock()
            checking_message.edit_text = AsyncMock()
            mock_update.message.reply_text.return_value = checking_message
            
            await health_monitor_module.handle_status_command(mock_update, mock_context)
            
            # Verify failure message was sent
            checking_message.edit_text.assert_called_once()
            result_message = checking_message.edit_text.call_args[0][0]
            assert "🔴" in result_message
            assert "failed" in result_message.lower()
            assert "timeout" in result_message.lower()
    
    @pytest.mark.asyncio
    async def test_status_command_exception_handling(self, health_monitor_module, mock_update, mock_context):
        """Test status command exception handling."""
        await health_monitor_module.initialize()
        
        # Mock exception during website check
        with patch.object(health_monitor_module, '_check_website_with_retry', side_effect=Exception("Test error")):
            checking_message = Mock()
            checking_message.edit_text = AsyncMock()
            mock_update.message.reply_text.return_value = checking_message
            
            # Should not raise exception
            await health_monitor_module.handle_status_command(mock_update, mock_context)
            
            # Verify error message was sent to user
            checking_message.edit_text.assert_called_once()
            error_message = checking_message.edit_text.call_args[0][0]
            assert "⚠️" in error_message
            assert "error" in error_message.lower()
    
    @pytest.mark.asyncio
    async def test_graceful_degradation_integration(self, health_monitor_module, mock_update, mock_context):
        """Test integration with graceful degradation system."""
        await health_monitor_module.initialize()
        
        # Mock service as unavailable
        with patch('src.modules.health_monitor.graceful_degradation') as mock_gd:
            mock_gd.is_service_available.return_value = False
            mock_gd.get_fallback_response.return_value = "Service temporarily unavailable"
            
            await health_monitor_module.handle_status_command(mock_update, mock_context)
            
            # Should send fallback message
            mock_update.message.reply_text.assert_called_once_with("Service temporarily unavailable")
            mock_gd.is_service_available.assert_called_once_with('website_checker')
    
    @pytest.mark.asyncio
    async def test_retry_mechanism(self, health_monitor_module):
        """Test retry mechanism for website checks."""
        await health_monitor_module.initialize()
        
        # Mock website checker to fail twice then succeed
        call_count = 0
        
        async def mock_check():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise Exception("Temporary failure")
            return CheckResult(
                url="https://example.com",
                status_code=200,
                response_time=0.5,
                is_available=True,
                error_message=None,
                timestamp=datetime.now()
            )
        
        health_monitor_module.website_checker.check_availability = mock_check
        
        # Should eventually succeed after retries
        result = await health_monitor_module._check_website_with_retry()
        
        assert result.is_available is True
        assert call_count == 3  # Initial + 2 retries
    
    @pytest.mark.asyncio
    async def test_audit_logging(self, health_monitor_module, mock_update, mock_context):
        """Test that user actions are properly logged for audit."""
        await health_monitor_module.initialize()
        
        # Mock successful check
        mock_result = CheckResult(
            url="https://example.com",
            status_code=200,
            response_time=0.5,
            is_available=True,
            error_message=None,
            timestamp=datetime.now()
        )
        
        with patch.object(health_monitor_module, '_check_website_with_retry', return_value=mock_result):
            with patch('src.modules.health_monitor.log_user_action') as mock_log:
                checking_message = Mock()
                checking_message.edit_text = AsyncMock()
                mock_update.message.reply_text.return_value = checking_message
                
                await health_monitor_module.handle_status_command(mock_update, mock_context)
                
                # Verify audit logging was called
                mock_log.assert_called_once()
                call_args = mock_log.call_args
                assert call_args[0][1] == "website_status_check"  # action
                assert call_args[0][2] == 12345  # user_id
                assert call_args[0][3] == "testuser"  # username
    
    @pytest.mark.asyncio
    async def test_security_logging(self, health_monitor_module, mock_update, mock_context):
        """Test security event logging."""
        await health_monitor_module.initialize()
        
        # Mock failed check
        mock_result = CheckResult(
            url="https://example.com",
            status_code=500,
            response_time=1.0,
            is_available=False,
            error_message=None,
            timestamp=datetime.now()
        )
        
        with patch.object(health_monitor_module, '_check_website_with_retry', return_value=mock_result):
            with patch.object(health_monitor_module.security_logger, 'warning') as mock_security_log:
                checking_message = Mock()
                checking_message.edit_text = AsyncMock()
                mock_update.message.reply_text.return_value = checking_message
                
                await health_monitor_module.handle_status_command(mock_update, mock_context)
                
                # Verify security logging for website issues
                mock_security_log.assert_called()
                log_message = mock_security_log.call_args[0][0]
                assert "error status" in log_message.lower()
                assert "500" in log_message
    
    def test_command_registration_details(self, health_monitor_module):
        """Test detailed command registration."""
        asyncio.run(health_monitor_module.initialize())
        
        commands = health_monitor_module.get_commands()
        
        # Test status command
        status_cmd = commands["status"]
        assert status_cmd.name == "status"
        assert status_cmd.handler == health_monitor_module.handle_status_command
        assert "check" in status_cmd.aliases
        
        # Test that alias points to same command object
        check_cmd = commands["check"]
        assert check_cmd is status_cmd
    
    @pytest.mark.asyncio
    async def test_module_integration_with_base_class(self, health_monitor_module):
        """Test integration with BaseModule functionality."""
        # Test rate limiter integration
        assert hasattr(health_monitor_module, '_rate_limiter')
        
        # Test logger setup
        assert health_monitor_module.logger is not None
        assert health_monitor_module.security_logger is not None
        assert health_monitor_module.audit_logger is not None
        
        # Test module info generation
        await health_monitor_module.initialize()
        module_info = health_monitor_module.get_module_info()
        
        assert module_info.name == "HealthMonitor"
        assert module_info.version == "1.0.0"
        assert module_info.enabled is True
        assert len(module_info.commands) > 0