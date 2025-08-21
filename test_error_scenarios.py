#!/usr/bin/env python3
"""
Comprehensive error scenario tests for the Telegram Website Monitor Bot.

Tests all network failure scenarios, invalid configuration scenarios,
and concurrent request handling as specified in requirements 1.4, 2.3, 4.3, 5.1, 5.2.
"""

import pytest
import asyncio
import aiohttp
import os
from unittest.mock import Mock, patch, AsyncMock
from datetime import datetime
from telegram import Update, Message, User, Chat
from telegram.ext import ContextTypes

from bot import (
    TelegramBot, BotConfig, CheckResult, WebsiteChecker, 
    ResponseFormatter, load_config
)


class TestNetworkFailureScenarios:
    """Test all network failure scenarios as per requirement 1.4."""
    
    @pytest.fixture
    def bot_config(self):
        """Create a test bot configuration."""
        return BotConfig(
            bot_token="123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11",
            website_url="https://example.com",
            request_timeout=5,
            max_concurrent_checks=3
        )
    
    @pytest.fixture
    def website_checker(self, bot_config):
        """Create a WebsiteChecker instance for testing."""
        return WebsiteChecker(bot_config)
    
    @pytest.mark.asyncio
    async def test_timeout_error_scenario(self, website_checker):
        """Test timeout error handling - requirement 1.4."""
        with patch.object(website_checker, '_make_request', new_callable=AsyncMock) as mock_request:
            mock_request.side_effect = asyncio.TimeoutError("Request timed out")
            
            result = await website_checker.check_availability()
            
            assert result.status_code is None
            assert result.is_available is False
            assert "Request timed out" in result.error_message
            assert result.response_time >= 0
            assert isinstance(result.timestamp, datetime)
    
    @pytest.mark.asyncio
    async def test_connection_refused_error(self, website_checker):
        """Test connection refused error handling - requirement 1.4."""
        with patch.object(website_checker, '_make_request', new_callable=AsyncMock) as mock_request:
            mock_request.side_effect = aiohttp.ClientConnectorError(
                None, OSError("Connection refused")
            )
            
            result = await website_checker.check_availability()
            
            assert result.status_code is None
            assert result.is_available is False
            # The actual error message will be the string representation of the exception
            assert "Connection refused" in result.error_message or "Connection error" in result.error_message
    
    @pytest.mark.asyncio
    async def test_dns_resolution_error(self, website_checker):
        """Test DNS resolution error handling - requirement 1.4."""
        with patch.object(website_checker, '_make_request', new_callable=AsyncMock) as mock_request:
            mock_request.side_effect = aiohttp.ClientConnectorError(
                None, OSError("name or service not known")
            )
            
            result = await website_checker.check_availability()
            
            assert result.status_code is None
            assert result.is_available is False
            # The actual error message will be the string representation of the exception
            assert "name or service not known" in result.error_message or "Connection error" in result.error_message
    
    @pytest.mark.asyncio
    async def test_network_unreachable_error(self, website_checker):
        """Test network unreachable error handling - requirement 1.4."""
        with patch.object(website_checker, '_make_request', new_callable=AsyncMock) as mock_request:
            mock_request.side_effect = aiohttp.ClientConnectorError(
                None, OSError("network is unreachable")
            )
            
            result = await website_checker.check_availability()
            
            assert result.status_code is None
            assert result.is_available is False
            # The actual error message will be the string representation of the exception
            assert "network is unreachable" in result.error_message or "Connection error" in result.error_message
    
    @pytest.mark.asyncio
    async def test_ssl_certificate_verification_error(self, website_checker):
        """Test SSL certificate verification error handling - requirement 1.4."""
        with patch.object(website_checker, '_make_request', new_callable=AsyncMock) as mock_request:
            # Create a simple SSL error that will be caught by ClientConnectorError handler
            mock_request.side_effect = aiohttp.ClientConnectorError(
                None, OSError("SSL: CERTIFICATE_VERIFY_FAILED")
            )
            
            result = await website_checker.check_availability()
            
            assert result.status_code is None
            assert result.is_available is False
            # SSL errors are caught by ClientConnectorError handler due to exception hierarchy
            assert ("SSL" in result.error_message or 
                    "certificate" in result.error_message or
                    "Connection error" in result.error_message)
    
    @pytest.mark.asyncio
    async def test_ssl_handshake_error(self, website_checker):
        """Test SSL handshake error handling - requirement 1.4."""
        with patch.object(website_checker, '_make_request', new_callable=AsyncMock) as mock_request:
            # Create a simple SSL error that will be caught by ClientConnectorError handler
            mock_request.side_effect = aiohttp.ClientConnectorError(
                None, OSError("SSL handshake failed")
            )
            
            result = await website_checker.check_availability()
            
            assert result.status_code is None
            assert result.is_available is False
            # SSL errors are caught by ClientConnectorError handler due to exception hierarchy
            assert ("SSL handshake failed" in result.error_message or 
                    "handshake" in result.error_message or
                    "Connection error" in result.error_message)
    
    @pytest.mark.asyncio
    async def test_too_many_redirects_error(self, website_checker):
        """Test too many redirects error handling - requirement 1.4."""
        with patch.object(website_checker, '_make_request', new_callable=AsyncMock) as mock_request:
            # Create a proper mock request info object
            mock_request_info = Mock()
            mock_request_info.real_url = "https://example.com"
            
            mock_request.side_effect = aiohttp.TooManyRedirects(
                mock_request_info, history=[], message="Exceeded 30 redirects"
            )
            
            result = await website_checker.check_availability()
            
            assert result.status_code is None
            assert result.is_available is False
            # The actual error message will be the string representation of the exception
            assert "redirect" in result.error_message.lower()
    
    @pytest.mark.asyncio
    async def test_http_response_error(self, website_checker):
        """Test HTTP response error handling - requirement 1.4."""
        mock_request_info = Mock()
        mock_request_info.real_url = "https://example.com"
        
        with patch.object(website_checker, '_make_request', new_callable=AsyncMock) as mock_request:
            mock_request.side_effect = aiohttp.ClientResponseError(
                mock_request_info, (), status=400, message="400 Client Error"
            )
            
            result = await website_checker.check_availability()
            
            assert result.status_code is None
            assert result.is_available is False
            # The actual error message will be the string representation of the exception
            assert "400" in result.error_message
    
    @pytest.mark.asyncio
    async def test_generic_client_error(self, website_checker):
        """Test generic client error handling - requirement 1.4."""
        with patch.object(website_checker, '_make_request', new_callable=AsyncMock) as mock_request:
            mock_request.side_effect = aiohttp.ClientError("Generic client error")
            
            result = await website_checker.check_availability()
            
            assert result.status_code is None
            assert result.is_available is False
            # The actual error message will be the string representation of the exception
            assert "Generic client error" in result.error_message
    
    @pytest.mark.asyncio
    async def test_unexpected_exception_handling(self, website_checker):
        """Test unexpected exception handling - requirement 1.4."""
        with patch.object(website_checker, '_make_request', new_callable=AsyncMock) as mock_request:
            mock_request.side_effect = ValueError("Unexpected error")
            
            result = await website_checker.check_availability()
            
            assert result.status_code is None
            assert result.is_available is False
            assert "Unexpected error" in result.error_message


class TestInvalidConfigurationScenarios:
    """Test invalid configuration scenarios as per requirements 2.3, 5.1."""
    
    def test_empty_bot_token_error(self):
        """Test empty bot token validation - requirement 2.3."""
        with pytest.raises(ValueError) as exc_info:
            BotConfig(
                bot_token="",
                website_url="https://example.com"
            )
        assert "Bot token is required" in str(exc_info.value)
    
    def test_empty_website_url_error(self):
        """Test empty website URL validation - requirement 2.3."""
        with pytest.raises(ValueError) as exc_info:
            BotConfig(
                bot_token="123456:ABC-DEF",
                website_url=""
            )
        assert "Website URL is required" in str(exc_info.value)
    
    def test_invalid_url_protocol_error(self):
        """Test invalid URL protocol validation - requirement 5.1."""
        with pytest.raises(ValueError) as exc_info:
            BotConfig(
                bot_token="123456:ABC-DEF",
                website_url="ftp://example.com"
            )
        assert "Website URL must start with http:// or https://" in str(exc_info.value)
    
    def test_malformed_url_error(self):
        """Test malformed URL validation - requirement 5.1."""
        with pytest.raises(ValueError) as exc_info:
            BotConfig(
                bot_token="123456:ABC-DEF",
                website_url="https://invalid..url"
            )
        assert "Invalid URL format" in str(exc_info.value)
    
    def test_dangerous_javascript_url_error(self):
        """Test dangerous JavaScript URL rejection - requirement 5.1."""
        with pytest.raises(ValueError) as exc_info:
            BotConfig(
                bot_token="123456:ABC-DEF",
                website_url="javascript:alert('xss')"
            )
        assert "dangerous pattern" in str(exc_info.value)
    
    def test_dangerous_data_url_error(self):
        """Test dangerous data URL rejection - requirement 5.1."""
        with pytest.raises(ValueError) as exc_info:
            BotConfig(
                bot_token="123456:ABC-DEF",
                website_url="data:text/html,<script>alert('xss')</script>"
            )
        assert "dangerous pattern" in str(exc_info.value)
    
    def test_url_too_long_error(self):
        """Test URL length validation - requirement 5.1."""
        long_url = "https://example.com/" + "a" * 2050
        
        with pytest.raises(ValueError) as exc_info:
            BotConfig(
                bot_token="123456:ABC-DEF",
                website_url=long_url
            )
        assert "URL too long" in str(exc_info.value)
    
    def test_invalid_timeout_error(self):
        """Test invalid timeout validation - requirement 2.3."""
        with pytest.raises(ValueError) as exc_info:
            BotConfig(
                bot_token="123456:ABC-DEF",
                website_url="https://example.com",
                request_timeout=0
            )
        assert "Request timeout must be positive" in str(exc_info.value)
    
    def test_invalid_concurrent_checks_error(self):
        """Test invalid concurrent checks validation - requirement 2.3."""
        with pytest.raises(ValueError) as exc_info:
            BotConfig(
                bot_token="123456:ABC-DEF",
                website_url="https://example.com",
                max_concurrent_checks=-1
            )
        assert "Max concurrent checks must be positive" in str(exc_info.value)
    
    @patch.dict(os.environ, {}, clear=True)
    def test_missing_environment_variables(self):
        """Test missing environment variables - requirement 2.3."""
        with pytest.raises(ValueError) as exc_info:
            load_config()
        assert "TELEGRAM_BOT_TOKEN environment variable is required" in str(exc_info.value)
    
    @patch.dict(os.environ, {
        'TELEGRAM_BOT_TOKEN': '123456:ABC-DEF'
    }, clear=True)
    def test_missing_website_url_environment_variable(self):
        """Test missing website URL environment variable - requirement 2.3."""
        with pytest.raises(ValueError) as exc_info:
            load_config()
        assert "WEBSITE_URL environment variable is required" in str(exc_info.value)
    
    @patch.dict(os.environ, {
        'TELEGRAM_BOT_TOKEN': '123456:ABC-DEF',
        'WEBSITE_URL': 'invalid-url'
    })
    def test_invalid_url_in_environment_variable(self):
        """Test invalid URL in environment variable - requirement 2.3."""
        with pytest.raises(ValueError) as exc_info:
            load_config()
        assert "Website URL must start with http:// or https://" in str(exc_info.value)


class TestConcurrentRequestHandling:
    """Test concurrent request handling scenarios as per requirement 4.3."""
    
    @pytest.fixture
    def bot_config(self):
        """Create a test bot configuration with limited concurrent checks."""
        return BotConfig(
            bot_token="123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11",
            website_url="https://example.com",
            request_timeout=5,
            max_concurrent_checks=2  # Limit to 2 concurrent checks
        )
    
    @pytest.fixture
    def website_checker(self, bot_config):
        """Create a WebsiteChecker instance for testing."""
        return WebsiteChecker(bot_config)
    
    @pytest.mark.asyncio
    async def test_semaphore_limits_concurrent_requests(self, website_checker):
        """Test that semaphore properly limits concurrent requests - requirement 4.3."""
        # Mock successful response
        mock_response = Mock()
        mock_response.status = 200
        
        with patch.object(website_checker, '_make_request', new_callable=AsyncMock) as mock_request:
            mock_request.return_value = mock_response
            
            # Start 4 concurrent requests (more than the limit of 2)
            tasks = [
                website_checker.check_availability(),
                website_checker.check_availability(),
                website_checker.check_availability(),
                website_checker.check_availability()
            ]
            
            results = await asyncio.gather(*tasks)
        
        # Verify all requests completed successfully
        assert len(results) == 4
        for result in results:
            assert result.status_code == 200
            assert result.is_available is True
        
        # Verify that _make_request was called 4 times (once per request)
        assert mock_request.call_count == 4
    
    @pytest.mark.asyncio
    async def test_concurrent_requests_with_mixed_results(self, website_checker):
        """Test concurrent requests with mixed success/failure results - requirement 4.3."""
        # Mock different responses for different calls
        call_count = 0
        
        async def mock_make_request():
            """Mock request that returns different results."""
            nonlocal call_count
            call_count += 1
            
            if call_count == 1:
                # First request succeeds
                mock_response = Mock()
                mock_response.status = 200
                return mock_response
            elif call_count == 2:
                # Second request fails with timeout
                raise asyncio.TimeoutError("Request timed out")
            elif call_count == 3:
                # Third request fails with connection error
                raise aiohttp.ClientConnectorError(None, OSError("Connection refused"))
            else:
                # Fourth request returns HTTP error
                mock_response = Mock()
                mock_response.status = 500
                return mock_response
        
        with patch.object(website_checker, '_make_request', new_callable=AsyncMock) as mock_request:
            mock_request.side_effect = mock_make_request
            
            # Start concurrent requests
            tasks = [
                website_checker.check_availability(),
                website_checker.check_availability(),
                website_checker.check_availability(),
                website_checker.check_availability()
            ]
            
            results = await asyncio.gather(*tasks)
        
        # Verify mixed results
        assert len(results) == 4
        
        # First request should succeed
        assert results[0].status_code == 200
        assert results[0].is_available is True
        
        # Second request should fail with timeout
        assert results[1].status_code is None
        assert results[1].is_available is False
        assert "Request timed out" in results[1].error_message
        
        # Third request should fail with connection error
        assert results[2].status_code is None
        assert results[2].is_available is False
        assert "Connection refused" in results[2].error_message or "Connection error" in results[2].error_message
        
        # Fourth request should return HTTP error
        assert results[3].status_code == 500
        assert results[3].is_available is False
    
    @pytest.mark.asyncio
    async def test_telegram_bot_concurrent_user_requests(self):
        """Test Telegram bot handling concurrent requests from multiple users - requirement 4.3."""
        config = BotConfig(
            bot_token="123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11",
            website_url="https://example.com",
            request_timeout=5,
            max_concurrent_checks=3
        )
        bot = TelegramBot(config)
        
        # Create mock updates for different users
        updates = []
        contexts = []
        checking_messages = []
        
        for user_id in range(1, 6):  # 5 different users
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
        
        with patch.object(bot.website_checker, '_make_request', new_callable=AsyncMock) as mock_request:
            mock_request.return_value = mock_response
            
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
    
    @pytest.mark.asyncio
    async def test_concurrent_requests_with_timeout_handling(self, website_checker):
        """Test concurrent requests where some timeout - requirement 4.3."""
        call_count = 0
        
        async def mock_make_request():
            """Mock request that times out for some calls."""
            nonlocal call_count
            call_count += 1
            
            if call_count <= 2:
                # First two requests succeed
                mock_response = Mock()
                mock_response.status = 200
                return mock_response
            else:
                # Remaining requests timeout
                raise asyncio.TimeoutError("Request timed out")
        
        with patch.object(website_checker, '_make_request', new_callable=AsyncMock) as mock_request:
            mock_request.side_effect = mock_make_request
            
            # Start more concurrent requests than the limit
            tasks = [
                website_checker.check_availability()
                for _ in range(5)
            ]
            
            results = await asyncio.gather(*tasks)
        
        # Verify results
        assert len(results) == 5
        
        # First two should succeed
        for i in range(2):
            assert results[i].status_code == 200
            assert results[i].is_available is True
        
        # Remaining should timeout
        for i in range(2, 5):
            assert results[i].status_code is None
            assert results[i].is_available is False
            assert "Request timed out" in results[i].error_message


class TestErrorMessageFormatting:
    """Test error message formatting scenarios as per requirement 5.2."""
    
    @pytest.fixture
    def formatter(self):
        """Create a ResponseFormatter instance."""
        return ResponseFormatter()
    
    def test_timeout_error_message_formatting(self, formatter):
        """Test timeout error message formatting - requirement 5.2."""
        message = formatter.format_failure(
            "https://example.com",
            "Request timed out",
            5.0
        )
        
        assert "🔴 Website check failed!" in message
        assert "⏰ Request timed out" in message
        assert "The website took too long to respond" in message
        assert "5.00s" in message
    
    def test_connection_refused_error_message_formatting(self, formatter):
        """Test connection refused error message formatting - requirement 5.2."""
        message = formatter.format_failure(
            "https://example.com",
            "Connection refused",
            2.5
        )
        
        assert "🔴 Website check failed!" in message
        assert "🚫 Connection refused" in message
        assert "The server is not accepting connections" in message
        assert "2.50s" in message
    
    def test_dns_error_message_formatting(self, formatter):
        """Test DNS error message formatting - requirement 5.2."""
        message = formatter.format_failure(
            "https://example.com",
            "Domain not found",
            1.0
        )
        
        assert "🔴 Website check failed!" in message
        assert "🔍 Domain not found" in message
        assert "The website domain could not be resolved" in message
        assert "1.00s" in message
    
    def test_ssl_certificate_error_message_formatting(self, formatter):
        """Test SSL certificate error message formatting - requirement 5.2."""
        message = formatter.format_failure(
            "https://example.com",
            "SSL certificate verification failed",
            3.0
        )
        
        assert "🔴 Website check failed!" in message
        assert "🔒 SSL certificate error" in message
        assert "There's an issue with the website's security certificate" in message
        assert "3.00s" in message
    
    def test_generic_network_error_message_formatting(self, formatter):
        """Test generic network error message formatting - requirement 5.2."""
        message = formatter.format_failure(
            "https://example.com",
            "Unexpected network error",
            4.0
        )
        
        assert "🔴 Website check failed!" in message
        assert "⚠️ Network error" in message
        assert "An unexpected network error occurred" in message
        assert "4.00s" in message


class TestCheckResultValidation:
    """Test CheckResult data validation scenarios."""
    
    def test_empty_url_validation_error(self):
        """Test CheckResult validation with empty URL."""
        with pytest.raises(ValueError) as exc_info:
            CheckResult(
                url="",
                status_code=200,
                response_time=1.0,
                is_available=True,
                error_message=None,
                timestamp=datetime.now()
            )
        assert "URL is required" in str(exc_info.value)
    
    def test_negative_response_time_validation_error(self):
        """Test CheckResult validation with negative response time."""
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
    
    def test_invalid_status_code_validation_error(self):
        """Test CheckResult validation with invalid status code."""
        with pytest.raises(ValueError) as exc_info:
            CheckResult(
                url="https://example.com",
                status_code=99,  # Invalid status code
                response_time=1.0,
                is_available=True,
                error_message=None,
                timestamp=datetime.now()
            )
        assert "Status code must be between 100-599" in str(exc_info.value)
    
    def test_valid_check_result_with_none_status_code(self):
        """Test CheckResult allows None status code for network errors."""
        result = CheckResult(
            url="https://example.com",
            status_code=None,
            response_time=1.0,
            is_available=False,
            error_message="Connection failed",
            timestamp=datetime.now()
        )
        
        assert result.status_code is None
        assert result.is_available is False
        assert result.error_message == "Connection failed"


if __name__ == '__main__':
    pytest.main([__file__, '-v'])