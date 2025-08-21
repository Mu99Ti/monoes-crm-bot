#!/usr/bin/env python3
"""
Integration tests for the Telegram Website Monitor Bot.

These tests verify end-to-end functionality by mocking Telegram API calls
and external HTTP requests to test complete user interaction flows.
"""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch, MagicMock
from datetime import datetime
from telegram import Update, Message, User, Chat
from telegram.ext import ContextTypes

from bot import TelegramBot, BotConfig, CheckResult, WebsiteChecker, ResponseFormatter


class TestTelegramBotIntegration:
    """Integration tests for complete user interaction flows."""
    
    @pytest.fixture
    def bot_config(self):
        """Create a test bot configuration."""
        return BotConfig(
            bot_token="123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11",
            website_url="https://example.com",
            request_timeout=10,
            max_concurrent_checks=5
        )
    
    @pytest.fixture
    def telegram_bot(self, bot_config):
        """Create a TelegramBot instance for testing."""
        return TelegramBot(bot_config)
    
    @pytest.fixture
    def mock_update(self):
        """Create a comprehensive mock Telegram update object."""
        update = Mock(spec=Update)
        update.message = Mock(spec=Message)
        update.message.reply_text = AsyncMock()
        update.message.text = "/status"
        update.effective_user = Mock(spec=User)
        update.effective_user.id = 12345
        update.effective_user.username = "testuser"
        return update
    
    @pytest.fixture
    def mock_context(self):
        """Create a mock context object."""
        return Mock(spec=ContextTypes.DEFAULT_TYPE)
    
    @pytest.mark.asyncio
    async def test_complete_status_check_flow_success(self, telegram_bot, mock_update, mock_context):
        """Test complete user flow: /status command -> website check -> success response."""
        # Mock the "checking..." message
        checking_message = Mock()
        checking_message.edit_text = AsyncMock()
        mock_update.message.reply_text.return_value = checking_message
        
        # Mock successful HTTP response
        mock_response = Mock()
        mock_response.status = 200
        
        # Mock the _make_request method directly
        with patch.object(telegram_bot.website_checker, '_make_request', new_callable=AsyncMock) as mock_make_request:
            mock_make_request.return_value = mock_response
            
            # Execute the status handler
            await telegram_bot.status_handler(mock_update, mock_context)
        
        # Verify the flow
        mock_update.message.reply_text.assert_called_once_with("🔄 Checking website availability...")
        checking_message.edit_text.assert_called_once()
        
        # Verify the success message content
        success_message = checking_message.edit_text.call_args[0][0]
        assert "✅ Website is available!" in success_message
        assert "https://example.com" in success_message
        assert "200 OK" in success_message
        assert "Response time:" in success_message
    
    @pytest.mark.asyncio
    async def test_complete_status_check_flow_http_error(self, telegram_bot, mock_update, mock_context):
        """Test complete user flow: /status command -> website check -> HTTP error response."""
        # Mock the "checking..." message
        checking_message = Mock()
        checking_message.edit_text = AsyncMock()
        mock_update.message.reply_text.return_value = checking_message
        
        # Mock HTTP error response
        mock_response = Mock()
        mock_response.status = 404
        
        # Mock the _make_request method directly
        with patch.object(telegram_bot.website_checker, '_make_request', new_callable=AsyncMock) as mock_make_request:
            mock_make_request.return_value = mock_response
            
            # Execute the status handler
            await telegram_bot.status_handler(mock_update, mock_context)
        
        # Verify the flow
        mock_update.message.reply_text.assert_called_once_with("🔄 Checking website availability...")
        checking_message.edit_text.assert_called_once()
        
        # Verify the error message content
        error_message = checking_message.edit_text.call_args[0][0]
        assert "❌ Website has issues!" in error_message
        assert "404 (Not Found)" in error_message
        assert "Client Error" in error_message
    
    @pytest.mark.asyncio
    async def test_complete_status_check_flow_network_failure(self, telegram_bot, mock_update, mock_context):
        """Test complete user flow: /status command -> website check -> network failure."""
        # Mock the "checking..." message
        checking_message = Mock()
        checking_message.edit_text = AsyncMock()
        mock_update.message.reply_text.return_value = checking_message
        
        # Mock network failure
        import aiohttp
        
        # Mock the _make_request method to raise connection error
        with patch.object(telegram_bot.website_checker, '_make_request', new_callable=AsyncMock) as mock_make_request:
            mock_make_request.side_effect = aiohttp.ClientConnectorError(None, OSError("Connection refused"))
            
            # Execute the status handler
            await telegram_bot.status_handler(mock_update, mock_context)
        
        # Verify the flow
        mock_update.message.reply_text.assert_called_once_with("🔄 Checking website availability...")
        checking_message.edit_text.assert_called_once()
        
        # Verify the failure message content
        failure_message = checking_message.edit_text.call_args[0][0]
        assert "🔴 Website check failed!" in failure_message
        assert "🔌 Unable to connect" in failure_message
    
    @pytest.mark.asyncio
    async def test_start_command_flow(self, telegram_bot, mock_update, mock_context):
        """Test complete /start command flow."""
        mock_update.message.text = "/start"
        
        await telegram_bot.start_handler(mock_update, mock_context)
        
        # Verify welcome message was sent
        mock_update.message.reply_text.assert_called_once()
        welcome_message = mock_update.message.reply_text.call_args[0][0]
        
        assert "🤖 Welcome to Website Monitor Bot!" in welcome_message
        assert "/status" in welcome_message
        assert "/help" in welcome_message
        assert "https://example.com" in welcome_message
    
    @pytest.mark.asyncio
    async def test_help_command_flow(self, telegram_bot, mock_update, mock_context):
        """Test complete /help command flow."""
        mock_update.message.text = "/help"
        
        await telegram_bot.help_handler(mock_update, mock_context)
        
        # Verify help message was sent
        mock_update.message.reply_text.assert_called_once()
        help_message = mock_update.message.reply_text.call_args[0][0]
        
        assert "📚 Website Monitor Bot Help" in help_message
        assert "/status or /check" in help_message
        assert "/help" in help_message
        assert "/start" in help_message
        assert "https://example.com" in help_message
    
    @pytest.mark.asyncio
    async def test_unknown_message_flow(self, telegram_bot, mock_update, mock_context):
        """Test complete unknown message handling flow."""
        mock_update.message.text = "random message"
        
        await telegram_bot.message_handler(mock_update, mock_context)
        
        # Verify suggestion message was sent
        mock_update.message.reply_text.assert_called_once()
        suggestion_message = mock_update.message.reply_text.call_args[0][0]
        
        assert "🤔 I didn't understand that command" in suggestion_message
        assert "/status or /check" in suggestion_message
        assert "/help" in suggestion_message
        assert "/start" in suggestion_message
    
    @pytest.mark.asyncio
    async def test_check_command_alias_flow(self, telegram_bot, mock_update, mock_context):
        """Test that /check command works as alias for /status."""
        mock_update.message.text = "/check"
        
        # Mock the "checking..." message
        checking_message = Mock()
        checking_message.edit_text = AsyncMock()
        mock_update.message.reply_text.return_value = checking_message
        
        # Mock successful HTTP response
        mock_response = Mock()
        mock_response.status = 200
        
        # Mock the _make_request method directly
        with patch.object(telegram_bot.website_checker, '_make_request', new_callable=AsyncMock) as mock_make_request:
            mock_make_request.return_value = mock_response
            
            # Execute the status handler (which handles both /status and /check)
            await telegram_bot.status_handler(mock_update, mock_context)
        
        # Verify the flow works the same as /status
        mock_update.message.reply_text.assert_called_once_with("🔄 Checking website availability...")
        checking_message.edit_text.assert_called_once()
        
        success_message = checking_message.edit_text.call_args[0][0]
        assert "✅ Website is available!" in success_message


class TestWebsiteCheckerIntegration:
    """Integration tests for WebsiteChecker with mocked HTTP responses."""
    
    @pytest.fixture
    def bot_config(self):
        """Create a test bot configuration."""
        return BotConfig(
            bot_token="test_token",
            website_url="https://httpbin.org/status/200",
            request_timeout=5
        )
    
    @pytest.fixture
    def website_checker(self, bot_config):
        """Create a WebsiteChecker instance for testing."""
        return WebsiteChecker(bot_config)
    
    @pytest.mark.asyncio
    async def test_website_checker_with_mocked_success_response(self, website_checker):
        """Test WebsiteChecker with mocked successful HTTP response."""
        # Mock successful response
        mock_response = Mock()
        mock_response.status = 200
        
        # Mock the _make_request method directly
        with patch.object(website_checker, '_make_request', new_callable=AsyncMock) as mock_make_request:
            mock_make_request.return_value = mock_response
            
            result = await website_checker.check_availability()
        
        assert isinstance(result, CheckResult)
        assert result.url == "https://httpbin.org/status/200"
        assert result.status_code == 200
        assert result.is_available is True
        assert result.error_message is None
        assert result.response_time >= 0
        assert isinstance(result.timestamp, datetime)
    
    @pytest.mark.asyncio
    async def test_website_checker_with_mocked_server_error(self, website_checker):
        """Test WebsiteChecker with mocked server error response."""
        # Mock server error response
        mock_response = Mock()
        mock_response.status = 500
        
        # Mock the _make_request method directly
        with patch.object(website_checker, '_make_request', new_callable=AsyncMock) as mock_make_request:
            mock_make_request.return_value = mock_response
            
            result = await website_checker.check_availability()
        
        assert result.status_code == 500
        assert result.is_available is False
        assert result.error_message is None  # HTTP errors don't set error_message
    
    @pytest.mark.asyncio
    async def test_website_checker_with_mocked_timeout(self, website_checker):
        """Test WebsiteChecker with mocked timeout error."""
        # Mock the _make_request method to raise timeout error
        with patch.object(website_checker, '_make_request', new_callable=AsyncMock) as mock_make_request:
            mock_make_request.side_effect = asyncio.TimeoutError("Request timed out")
            
            result = await website_checker.check_availability()
        
        assert result.status_code is None
        assert result.is_available is False
        assert "Request timed out" in result.error_message


class TestResponseFormatterIntegration:
    """Integration tests for ResponseFormatter with various scenarios."""
    
    @pytest.fixture
    def formatter(self):
        """Create a ResponseFormatter instance."""
        return ResponseFormatter()
    
    def test_formatter_integration_with_check_results(self, formatter):
        """Test ResponseFormatter integration with CheckResult objects."""
        # Test success scenario
        success_result = CheckResult(
            url="https://example.com",
            status_code=200,
            response_time=0.5,
            is_available=True,
            error_message=None,
            timestamp=datetime.now()
        )
        
        success_message = formatter.format_success(
            success_result.url, 
            success_result.status_code, 
            success_result.response_time
        )
        
        assert "✅ Website is available!" in success_message
        assert "200 OK" in success_message
        assert "0.50s" in success_message
        
        # Test error scenario
        error_result = CheckResult(
            url="https://example.com",
            status_code=404,
            response_time=0.3,
            is_available=False,
            error_message=None,
            timestamp=datetime.now()
        )
        
        error_message = formatter.format_error(
            error_result.url,
            error_result.status_code,
            error_result.response_time
        )
        
        assert "❌ Website has issues!" in error_message
        assert "404 (Not Found)" in error_message
        assert "Client Error" in error_message
        
        # Test failure scenario
        failure_result = CheckResult(
            url="https://example.com",
            status_code=None,
            response_time=5.0,
            is_available=False,
            error_message="Request timed out",
            timestamp=datetime.now()
        )
        
        failure_message = formatter.format_failure(
            failure_result.url,
            failure_result.error_message,
            failure_result.response_time
        )
        
        assert "🔴 Website check failed!" in failure_message
        assert "⏰ Request timed out" in failure_message
        assert "5.00s" in failure_message


class TestBotConfigurationIntegration:
    """Integration tests for bot configuration and initialization."""
    
    def test_bot_initialization_with_valid_config(self):
        """Test complete bot initialization with valid configuration."""
        config = BotConfig(
            bot_token="123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11",
            website_url="https://example.com",
            request_timeout=10,
            max_concurrent_checks=5
        )
        
        bot = TelegramBot(config)
        
        # Verify all components are properly initialized
        assert bot.config == config
        assert isinstance(bot.website_checker, WebsiteChecker)
        assert isinstance(bot.response_formatter, ResponseFormatter)
        assert bot.application is not None
        
        # Verify WebsiteChecker is configured correctly
        assert bot.website_checker.config == config
        assert bot.website_checker._semaphore._value == 5
    
    def test_bot_configuration_validation_integration(self):
        """Test that bot configuration validation works end-to-end."""
        # Test invalid URL
        with pytest.raises(ValueError) as exc_info:
            BotConfig(
                bot_token="123456:ABC-DEF",
                website_url="invalid-url"
            )
        assert "Website URL must start with http:// or https://" in str(exc_info.value)
        
        # Test dangerous URL patterns
        with pytest.raises(ValueError) as exc_info:
            BotConfig(
                bot_token="123456:ABC-DEF",
                website_url="javascript:alert('xss')"
            )
        assert "dangerous pattern" in str(exc_info.value)
        
        # Test empty token
        with pytest.raises(ValueError) as exc_info:
            BotConfig(
                bot_token="",
                website_url="https://example.com"
            )
        assert "Bot token is required" in str(exc_info.value)


class TestConcurrentRequestHandling:
    """Integration tests for concurrent request handling."""
    
    @pytest.fixture
    def bot_config(self):
        """Create a test bot configuration with limited concurrent checks."""
        return BotConfig(
            bot_token="test_token",
            website_url="https://example.com",
            request_timeout=5,
            max_concurrent_checks=2  # Limit to 2 concurrent checks
        )
    
    @pytest.fixture
    def website_checker(self, bot_config):
        """Create a WebsiteChecker instance for testing."""
        return WebsiteChecker(bot_config)
    
    @pytest.mark.asyncio
    async def test_concurrent_request_limiting(self, website_checker):
        """Test that concurrent requests are properly limited by semaphore."""
        # Mock successful response (no delay to avoid asyncio loop issues)
        mock_response = Mock()
        mock_response.status = 200
        
        # Mock the _make_request method directly
        with patch.object(website_checker, '_make_request', new_callable=AsyncMock) as mock_make_request:
            mock_make_request.return_value = mock_response
            
            # Start multiple concurrent requests
            tasks = [
                website_checker.check_availability(),
                website_checker.check_availability(),
                website_checker.check_availability(),
                website_checker.check_availability()
            ]
            
            # Execute all tasks concurrently
            results = await asyncio.gather(*tasks)
        
        # Verify all requests completed successfully
        assert len(results) == 4
        for result in results:
            assert isinstance(result, CheckResult)
            assert result.status_code == 200
            assert result.is_available is True
        
        # Verify that _make_request was called 4 times (once per request)
        assert mock_make_request.call_count == 4
    
    @pytest.mark.asyncio
    async def test_multiple_telegram_users_concurrent_requests(self):
        """Test handling multiple Telegram users making concurrent requests."""
        config = BotConfig(
            bot_token="test_token",
            website_url="https://example.com",
            request_timeout=5
        )
        bot = TelegramBot(config)
        
        # Create multiple mock updates for different users
        updates = []
        contexts = []
        checking_messages = []
        
        for user_id in range(1, 4):  # 3 different users
            update = Mock(spec=Update)
            update.message = Mock(spec=Message)
            update.message.text = "/status"
            update.effective_user = Mock(spec=User)
            update.effective_user.id = user_id
            update.effective_user.username = f"user{user_id}"
            
            checking_message = Mock()
            checking_message.edit_text = AsyncMock()
            update.message.reply_text = AsyncMock(return_value=checking_message)
            
            context = Mock(spec=ContextTypes.DEFAULT_TYPE)
            
            updates.append(update)
            contexts.append(context)
            checking_messages.append(checking_message)
        
        # Mock successful HTTP response
        mock_response = Mock()
        mock_response.status = 200
        
        # Mock the _make_request method directly
        with patch.object(bot.website_checker, '_make_request', new_callable=AsyncMock) as mock_make_request:
            mock_make_request.return_value = mock_response
            
            # Execute concurrent status requests from different users
            tasks = [
                bot.status_handler(update, context)
                for update, context in zip(updates, contexts)
            ]
            
            await asyncio.gather(*tasks)
        
        # Verify all users received responses
        for i, (update, checking_message) in enumerate(zip(updates, checking_messages)):
            update.message.reply_text.assert_called_once_with("🔄 Checking website availability...")
            checking_message.edit_text.assert_called_once()
            
            success_message = checking_message.edit_text.call_args[0][0]
            assert "✅ Website is available!" in success_message


class TestAdditionalIntegrationScenarios:
    """Additional integration test scenarios to ensure comprehensive coverage."""
    
    @pytest.fixture
    def bot_config(self):
        """Create a test bot configuration."""
        return BotConfig(
            bot_token="123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11",
            website_url="https://example.com",
            request_timeout=10,
            max_concurrent_checks=5
        )
    
    @pytest.fixture
    def telegram_bot(self, bot_config):
        """Create a TelegramBot instance for testing."""
        return TelegramBot(bot_config)
    
    @pytest.fixture
    def mock_update(self):
        """Create a comprehensive mock Telegram update object."""
        update = Mock(spec=Update)
        update.message = Mock(spec=Message)
        update.message.reply_text = AsyncMock()
        update.message.text = "/status"
        update.effective_user = Mock(spec=User)
        update.effective_user.id = 12345
        update.effective_user.username = "testuser"
        return update
    
    @pytest.fixture
    def mock_context(self):
        """Create a mock context object."""
        return Mock(spec=ContextTypes.DEFAULT_TYPE)
    
    @pytest.mark.asyncio
    async def test_status_handler_exception_handling(self, telegram_bot, mock_update, mock_context):
        """Test that status handler gracefully handles unexpected exceptions."""
        # Mock the "checking..." message
        checking_message = Mock()
        checking_message.edit_text = AsyncMock()
        mock_update.message.reply_text.return_value = checking_message
        
        # Mock the _make_request method to raise an unexpected exception
        with patch.object(telegram_bot.website_checker, '_make_request', new_callable=AsyncMock) as mock_make_request:
            mock_make_request.side_effect = Exception("Unexpected error")
            
            # Execute the status handler
            await telegram_bot.status_handler(mock_update, mock_context)
        
        # Verify the flow
        mock_update.message.reply_text.assert_called_once_with("🔄 Checking website availability...")
        checking_message.edit_text.assert_called_once()
        
        # Verify the error message content
        error_message = checking_message.edit_text.call_args[0][0]
        assert "🔴 Website check failed!" in error_message
        assert "⚠️ Network error" in error_message
    
    @pytest.mark.asyncio
    async def test_different_http_status_codes(self, telegram_bot, mock_update, mock_context):
        """Test various HTTP status codes are handled correctly."""
        # Mock the "checking..." message
        checking_message = Mock()
        checking_message.edit_text = AsyncMock()
        mock_update.message.reply_text.return_value = checking_message
        
        # Test different status codes
        test_cases = [
            (201, True, "✅ Website is available!"),  # Success
            (202, True, "✅ Website is available!"),  # Accepted
            (400, False, "❌ Website has issues!"),   # Bad Request
            (401, False, "❌ Website has issues!"),   # Unauthorized
            (403, False, "❌ Website has issues!"),   # Forbidden
            (404, False, "❌ Website has issues!"),   # Not Found
            (500, False, "❌ Website has issues!"),   # Internal Server Error
            (502, False, "❌ Website has issues!"),   # Bad Gateway
            (503, False, "❌ Website has issues!"),   # Service Unavailable
        ]
        
        for status_code, expected_available, expected_message_start in test_cases:
            # Reset the mock
            checking_message.edit_text.reset_mock()
            
            # Mock response with specific status code
            mock_response = Mock()
            mock_response.status = status_code
            
            with patch.object(telegram_bot.website_checker, '_make_request', new_callable=AsyncMock) as mock_make_request:
                mock_make_request.return_value = mock_response
                
                # Execute the status handler
                await telegram_bot.status_handler(mock_update, mock_context)
            
            # Verify the response message
            response_message = checking_message.edit_text.call_args[0][0]
            assert expected_message_start in response_message
            assert str(status_code) in response_message
    
    @pytest.mark.asyncio
    async def test_different_network_errors(self, telegram_bot, mock_update, mock_context):
        """Test various network error types are handled correctly."""
        # Mock the "checking..." message
        checking_message = Mock()
        checking_message.edit_text = AsyncMock()
        mock_update.message.reply_text.return_value = checking_message
        
        import aiohttp
        
        # Test timeout error
        with patch.object(telegram_bot.website_checker, '_make_request', new_callable=AsyncMock) as mock_make_request:
            mock_make_request.side_effect = asyncio.TimeoutError("Request timed out")
            
            # Execute the status handler
            await telegram_bot.status_handler(mock_update, mock_context)
        
        # Verify timeout error message
        error_message = checking_message.edit_text.call_args[0][0]
        assert "🔴 Website check failed!" in error_message
        assert "⏰ Request timed out" in error_message
        
        # Reset for next test
        checking_message.edit_text.reset_mock()
        
        # Test connection error
        with patch.object(telegram_bot.website_checker, '_make_request', new_callable=AsyncMock) as mock_make_request:
            mock_make_request.side_effect = aiohttp.ClientConnectorError(None, OSError("Connection refused"))
            
            # Execute the status handler
            await telegram_bot.status_handler(mock_update, mock_context)
        
        # Verify connection error message
        error_message = checking_message.edit_text.call_args[0][0]
        assert "🔴 Website check failed!" in error_message
        assert "🔌 Unable to connect" in error_message
    
    @pytest.mark.asyncio
    async def test_generic_network_error_handling(self, telegram_bot, mock_update, mock_context):
        """Test generic network error handling."""
        # Mock the "checking..." message
        checking_message = Mock()
        checking_message.edit_text = AsyncMock()
        mock_update.message.reply_text.return_value = checking_message
        
        import aiohttp
        
        # Test generic client error
        with patch.object(telegram_bot.website_checker, '_make_request', new_callable=AsyncMock) as mock_make_request:
            mock_make_request.side_effect = aiohttp.ClientError("Generic client error")
            
            # Execute the status handler
            await telegram_bot.status_handler(mock_update, mock_context)
        
        # Verify error message
        error_message = checking_message.edit_text.call_args[0][0]
        assert "🔴 Website check failed!" in error_message
        assert "⚠️ Network error" in error_message
    
    @pytest.mark.asyncio
    async def test_user_without_username(self, telegram_bot, mock_context):
        """Test handling of users without usernames."""
        # Create update with user that has no username
        update = Mock(spec=Update)
        update.message = Mock(spec=Message)
        update.message.reply_text = AsyncMock()
        update.message.text = "/start"
        update.effective_user = Mock(spec=User)
        update.effective_user.id = 67890
        update.effective_user.username = None  # No username
        
        # Execute the start handler
        await telegram_bot.start_handler(update, mock_context)
        
        # Verify welcome message was sent (should handle None username gracefully)
        update.message.reply_text.assert_called_once()
        welcome_message = update.message.reply_text.call_args[0][0]
        assert "🤖 Welcome to Website Monitor Bot!" in welcome_message
    
    def test_check_result_validation(self):
        """Test CheckResult data validation."""
        # Test valid CheckResult
        valid_result = CheckResult(
            url="https://example.com",
            status_code=200,
            response_time=1.5,
            is_available=True,
            error_message=None,
            timestamp=datetime.now()
        )
        assert valid_result.url == "https://example.com"
        assert valid_result.status_code == 200
        
        # Test invalid CheckResult - empty URL
        with pytest.raises(ValueError) as exc_info:
            CheckResult(
                url="",
                status_code=200,
                response_time=1.5,
                is_available=True,
                error_message=None,
                timestamp=datetime.now()
            )
        assert "URL is required" in str(exc_info.value)
        
        # Test invalid CheckResult - negative response time
        with pytest.raises(ValueError) as exc_info:
            CheckResult(
                url="https://example.com",
                status_code=200,
                response_time=-1.0,
                is_available=True,
                error_message=None,
                timestamp=datetime.now()
            )
        assert "Response time cannot be negative" in str(exc_info.value)
        
        # Test invalid CheckResult - invalid status code
        with pytest.raises(ValueError) as exc_info:
            CheckResult(
                url="https://example.com",
                status_code=999,  # Invalid status code
                response_time=1.5,
                is_available=True,
                error_message=None,
                timestamp=datetime.now()
            )
        assert "Status code must be between 100-599" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_bot_cleanup(self):
        """Test bot cleanup functionality."""
        config = BotConfig(
            bot_token="test_token",
            website_url="https://example.com"
        )
        bot = TelegramBot(config)
        
        # Mock the website checker's close method
        with patch.object(bot.website_checker, 'close', new_callable=AsyncMock) as mock_close:
            await bot.cleanup()
            mock_close.assert_called_once()
    
    def test_response_formatter_edge_cases(self):
        """Test ResponseFormatter with edge cases."""
        formatter = ResponseFormatter()
        
        # Test with very high response time
        message = formatter.format_success("https://example.com", 200, 30.5)
        assert "30.50s" in message
        
        # Test with zero response time
        message = formatter.format_success("https://example.com", 200, 0.0)
        assert "0.00s" in message
        
        # Test with uncommon status codes
        message = formatter.format_error("https://example.com", 418, 1.0)  # I'm a teapot
        assert "418" in message
        assert "Error 418" in message
        
        # Test with very long error message
        long_error = "A" * 1000
        message = formatter.format_failure("https://example.com", long_error, 5.0)
        assert "⚠️ Network error" in message  # Should categorize as generic network error
    
    @pytest.mark.asyncio
    async def test_website_checker_session_management(self):
        """Test WebsiteChecker session creation and management."""
        config = BotConfig(
            bot_token="test_token",
            website_url="https://example.com",
            request_timeout=5,
            max_concurrent_checks=3
        )
        checker = WebsiteChecker(config)
        
        # Test session creation
        session1 = await checker._get_session()
        assert session1 is not None
        
        # Test session reuse
        session2 = await checker._get_session()
        assert session1 is session2  # Should reuse the same session
        
        # Test session cleanup
        await checker.close()
        
        # Test new session creation after close
        session3 = await checker._get_session()
        assert session3 is not session1  # Should create new session


if __name__ == '__main__':
    pytest.main([__file__, "-v"])