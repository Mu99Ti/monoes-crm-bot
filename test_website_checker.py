#!/usr/bin/env python3
"""
Unit tests for WebsiteChecker class.

Tests all functionality including HTTP status codes, error conditions,
and edge cases for website availability checking.
"""

import pytest
import asyncio
import aiohttp
from unittest.mock import Mock, patch, MagicMock, AsyncMock
from contextlib import asynccontextmanager
from datetime import datetime
from bot import WebsiteChecker, BotConfig, CheckResult


class TestWebsiteChecker:
    """Test cases for WebsiteChecker class."""
    
    def setup_method(self):
        """Set up test fixtures before each test method."""
        self.config = BotConfig(
            bot_token="test_token",
            website_url="https://example.com",
            request_timeout=10,
            max_concurrent_checks=5
        )
        self.checker = WebsiteChecker(self.config)
    
    def create_async_context_manager_mock(self, return_value=None, side_effect=None):
        """Create a proper async context manager mock."""
        class AsyncContextManagerMock:
            async def __aenter__(self):
                if side_effect:
                    raise side_effect
                return return_value
            
            async def __aexit__(self, exc_type, exc_val, exc_tb):
                return None
        
        return AsyncContextManagerMock()
    
    def test_init(self):
        """Test WebsiteChecker initialization."""
        assert self.checker.config == self.config
        assert self.checker._session is None  # Session is created lazily
        assert self.checker._semaphore._value == 5  # Max concurrent checks
    
    @pytest.mark.asyncio
    async def test_check_availability_success_200(self):
        """Test successful availability check with 200 status."""
        # Mock successful response
        mock_response = Mock()
        mock_response.status = 200
        
        with patch.object(self.checker, '_make_request', new_callable=AsyncMock) as mock_make_request:
            mock_make_request.return_value = mock_response
            
            result = await self.checker.check_availability()
            
            assert isinstance(result, CheckResult)
            assert result.url == "https://example.com"
            assert result.status_code == 200
            assert result.is_available is True
            assert result.error_message is None
            assert result.response_time >= 0
            assert isinstance(result.timestamp, datetime)
    
    @pytest.mark.asyncio
    async def test_check_availability_success_201(self):
        """Test successful availability check with 201 status."""
        mock_response = Mock()
        mock_response.status = 201
        
        with patch.object(self.checker, '_make_request', new_callable=AsyncMock) as mock_make_request:
            mock_make_request.return_value = mock_response
            
            result = await self.checker.check_availability()
            
            assert result.status_code == 201
            assert result.is_available is True
    
    @pytest.mark.asyncio
    async def test_check_availability_client_error_404(self):
        """Test availability check with 404 client error."""
        mock_response = Mock()
        mock_response.status = 404
        
        with patch.object(self.checker, '_make_request', new_callable=AsyncMock) as mock_make_request:
            mock_make_request.return_value = mock_response
            
            result = await self.checker.check_availability()
            
            assert result.status_code == 404
            assert result.is_available is False
            assert result.error_message is None
    
    @pytest.mark.asyncio
    async def test_check_availability_server_error_500(self):
        """Test availability check with 500 server error."""
        mock_response = Mock()
        mock_response.status = 500
        
        with patch.object(self.checker, '_make_request', new_callable=AsyncMock) as mock_make_request:
            mock_make_request.return_value = mock_response
            
            result = await self.checker.check_availability()
            
            assert result.status_code == 500
            assert result.is_available is False
    
    @pytest.mark.asyncio
    async def test_check_availability_timeout_error(self):
        """Test availability check with timeout error."""
        with patch.object(self.checker, '_make_request', new_callable=AsyncMock) as mock_make_request:
            mock_make_request.side_effect = asyncio.TimeoutError("Request timed out")
            
            result = await self.checker.check_availability()
            
            assert result.status_code is None
            assert result.is_available is False
            assert "Request timed out" in result.error_message
            assert result.response_time >= 0
    
    @pytest.mark.asyncio
    async def test_check_availability_connection_error(self):
        """Test availability check with connection error."""
        with patch.object(self.checker, '_make_request', new_callable=AsyncMock) as mock_make_request:
            mock_make_request.side_effect = aiohttp.ClientConnectorError(None, OSError("Unable to connect"))
            
            result = await self.checker.check_availability()
            
            assert result.status_code is None
            assert result.is_available is False
            assert "Unable to connect" in result.error_message
    
    @pytest.mark.asyncio
    async def test_check_availability_ssl_error(self):
        """Test availability check with SSL error."""
        with patch.object(self.checker, '_make_request', new_callable=AsyncMock) as mock_make_request:
            mock_make_request.side_effect = aiohttp.ClientSSLError(None, OSError("SSL certificate error"))
            
            result = await self.checker.check_availability()
            
            assert result.status_code is None
            assert result.is_available is False
            assert "SSL certificate error" in result.error_message
    
    @pytest.mark.asyncio
    async def test_check_availability_dns_error(self):
        """Test availability check with DNS resolution error."""
        with patch.object(self.checker, '_make_request', new_callable=AsyncMock) as mock_make_request:
            mock_make_request.side_effect = aiohttp.ClientConnectorError(None, OSError("name or service not known"))
            
            result = await self.checker.check_availability()
            
            assert result.status_code is None
            assert result.is_available is False
            assert "name or service not known" in result.error_message
    
    def test_evaluate_status_2xx_codes(self):
        """Test _evaluate_status method with 2xx status codes."""
        assert self.checker._evaluate_status(200) is True
        assert self.checker._evaluate_status(201) is True
        assert self.checker._evaluate_status(204) is True
        assert self.checker._evaluate_status(299) is True
    
    def test_evaluate_status_3xx_codes(self):
        """Test _evaluate_status method with 3xx status codes."""
        assert self.checker._evaluate_status(300) is False
        assert self.checker._evaluate_status(301) is False
        assert self.checker._evaluate_status(302) is False
        assert self.checker._evaluate_status(399) is False
    
    def test_evaluate_status_4xx_codes(self):
        """Test _evaluate_status method with 4xx status codes."""
        assert self.checker._evaluate_status(400) is False
        assert self.checker._evaluate_status(401) is False
        assert self.checker._evaluate_status(404) is False
        assert self.checker._evaluate_status(499) is False
    
    def test_evaluate_status_5xx_codes(self):
        """Test _evaluate_status method with 5xx status codes."""
        assert self.checker._evaluate_status(500) is False
        assert self.checker._evaluate_status(502) is False
        assert self.checker._evaluate_status(503) is False
        assert self.checker._evaluate_status(599) is False
    
    @pytest.mark.asyncio
    async def test_make_request_success(self):
        """Test _make_request method with successful response."""
        mock_response = Mock()
        mock_response.status = 200
        mock_response.read = AsyncMock(return_value=b"test content")
        
        mock_session = Mock()
        mock_session.get = Mock(return_value=self.create_async_context_manager_mock(return_value=mock_response))
        
        with patch.object(self.checker, '_get_session', new_callable=AsyncMock) as mock_get_session:
            mock_get_session.return_value = mock_session
            
            response = await self.checker._make_request()
            
            assert response == mock_response
            mock_session.get.assert_called_once_with(
                "https://example.com",
                allow_redirects=True,
                ssl=True
            )
    
    @pytest.mark.asyncio
    async def test_make_request_timeout_error(self):
        """Test _make_request method with timeout error."""
        mock_session = Mock()
        mock_session.get = Mock(return_value=self.create_async_context_manager_mock(
            side_effect=asyncio.TimeoutError("Connection timed out")
        ))
        
        with patch.object(self.checker, '_get_session', new_callable=AsyncMock) as mock_get_session:
            mock_get_session.return_value = mock_session
            
            with pytest.raises(asyncio.TimeoutError) as exc_info:
                await self.checker._make_request()
            
            assert "Request timed out" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_make_request_ssl_certificate_error(self):
        """Test _make_request method with SSL certificate verification error."""
        mock_session = Mock()
        mock_session.get = Mock(return_value=self.create_async_context_manager_mock(
            side_effect=aiohttp.ClientSSLError(None, OSError("certificate verify failed"))
        ))
        
        with patch.object(self.checker, '_get_session', new_callable=AsyncMock) as mock_get_session:
            mock_get_session.return_value = mock_session
            
            with pytest.raises(aiohttp.ClientSSLError) as exc_info:
                await self.checker._make_request()
            
            assert "SSL certificate verification failed" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_make_request_ssl_handshake_error(self):
        """Test _make_request method with SSL handshake error."""
        mock_session = Mock()
        mock_session.get = Mock(return_value=self.create_async_context_manager_mock(
            side_effect=aiohttp.ClientSSLError(None, OSError("ssl handshake failed"))
        ))
        
        with patch.object(self.checker, '_get_session', new_callable=AsyncMock) as mock_get_session:
            mock_get_session.return_value = mock_session
            
            with pytest.raises(aiohttp.ClientSSLError) as exc_info:
                await self.checker._make_request()
            
            assert "SSL handshake failed" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_make_request_dns_error(self):
        """Test _make_request method with DNS resolution error."""
        mock_session = Mock()
        mock_session.get = Mock(return_value=self.create_async_context_manager_mock(
            side_effect=aiohttp.ClientConnectorError(None, OSError("name or service not known"))
        ))
        
        with patch.object(self.checker, '_get_session', new_callable=AsyncMock) as mock_get_session:
            mock_get_session.return_value = mock_session
            
            with pytest.raises(aiohttp.ClientConnectorError) as exc_info:
                await self.checker._make_request()
            
            assert "Domain not found" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_make_request_connection_refused(self):
        """Test _make_request method with connection refused error."""
        mock_session = Mock()
        mock_session.get = Mock(return_value=self.create_async_context_manager_mock(
            side_effect=aiohttp.ClientConnectorError(None, OSError("connection refused"))
        ))
        
        with patch.object(self.checker, '_get_session', new_callable=AsyncMock) as mock_get_session:
            mock_get_session.return_value = mock_session
            
            with pytest.raises(aiohttp.ClientConnectorError) as exc_info:
                await self.checker._make_request()
            
            assert "Connection refused" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_make_request_network_unreachable(self):
        """Test _make_request method with network unreachable error."""
        mock_session = Mock()
        mock_session.get = Mock(return_value=self.create_async_context_manager_mock(
            side_effect=aiohttp.ClientConnectorError(None, OSError("network is unreachable"))
        ))
        
        with patch.object(self.checker, '_get_session', new_callable=AsyncMock) as mock_get_session:
            mock_get_session.return_value = mock_session
            
            with pytest.raises(aiohttp.ClientConnectorError) as exc_info:
                await self.checker._make_request()
            
            assert "Network unreachable" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_make_request_too_many_redirects(self):
        """Test _make_request method with too many redirects error."""
        mock_session = Mock()
        mock_session.get = Mock(return_value=self.create_async_context_manager_mock(
            side_effect=aiohttp.TooManyRedirects("Exceeded 30 redirects", history=[])
        ))
        
        with patch.object(self.checker, '_get_session', new_callable=AsyncMock) as mock_get_session:
            mock_get_session.return_value = mock_session
            
            with pytest.raises(aiohttp.TooManyRedirects) as exc_info:
                await self.checker._make_request()
            
            assert "Too many redirects" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_make_request_http_error(self):
        """Test _make_request method with HTTP error."""
        mock_session = Mock()
        mock_request_info = Mock()
        mock_session.get = Mock(return_value=self.create_async_context_manager_mock(
            side_effect=aiohttp.ClientResponseError(mock_request_info, (), status=400, message="400 Client Error")
        ))
        
        with patch.object(self.checker, '_get_session', new_callable=AsyncMock) as mock_get_session:
            mock_get_session.return_value = mock_session
            
            with pytest.raises(aiohttp.ClientResponseError) as exc_info:
                await self.checker._make_request()
            
            assert "HTTP error" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_make_request_generic_request_exception(self):
        """Test _make_request method with generic request exception."""
        mock_session = Mock()
        mock_session.get = Mock(return_value=self.create_async_context_manager_mock(
            side_effect=aiohttp.ClientError("Generic error")
        ))
        
        with patch.object(self.checker, '_get_session', new_callable=AsyncMock) as mock_get_session:
            mock_get_session.return_value = mock_session
            
            with pytest.raises(aiohttp.ClientError) as exc_info:
                await self.checker._make_request()
            
            assert "Request failed" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_make_request_unexpected_exception(self):
        """Test _make_request method with unexpected exception."""
        mock_session = Mock()
        mock_session.get = Mock(return_value=self.create_async_context_manager_mock(
            side_effect=ValueError("Unexpected error")
        ))
        
        with patch.object(self.checker, '_get_session', new_callable=AsyncMock) as mock_get_session:
            mock_get_session.return_value = mock_session
            
            with pytest.raises(aiohttp.ClientError) as exc_info:
                await self.checker._make_request()
            
            assert "Unexpected error" in str(exc_info.value)


class TestCheckResult:
    """Test cases for CheckResult data class."""
    
    def test_check_result_creation_success(self):
        """Test successful CheckResult creation."""
        timestamp = datetime.now()
        result = CheckResult(
            url="https://example.com",
            status_code=200,
            response_time=1.5,
            is_available=True,
            error_message=None,
            timestamp=timestamp
        )
        
        assert result.url == "https://example.com"
        assert result.status_code == 200
        assert result.response_time == 1.5
        assert result.is_available is True
        assert result.error_message is None
        assert result.timestamp == timestamp
    
    def test_check_result_creation_with_error(self):
        """Test CheckResult creation with error message."""
        timestamp = datetime.now()
        result = CheckResult(
            url="https://example.com",
            status_code=None,
            response_time=2.0,
            is_available=False,
            error_message="Connection timeout",
            timestamp=timestamp
        )
        
        assert result.status_code is None
        assert result.is_available is False
        assert result.error_message == "Connection timeout"
    
    def test_check_result_validation_empty_url(self):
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
    
    def test_check_result_validation_negative_response_time(self):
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
    
    def test_check_result_validation_invalid_status_code_low(self):
        """Test CheckResult validation with invalid low status code."""
        with pytest.raises(ValueError) as exc_info:
            CheckResult(
                url="https://example.com",
                status_code=99,
                response_time=1.0,
                is_available=True,
                error_message=None,
                timestamp=datetime.now()
            )
        
        assert "Status code must be between 100-599" in str(exc_info.value)
    
    def test_check_result_validation_invalid_status_code_high(self):
        """Test CheckResult validation with invalid high status code."""
        with pytest.raises(ValueError) as exc_info:
            CheckResult(
                url="https://example.com",
                status_code=600,
                response_time=1.0,
                is_available=True,
                error_message=None,
                timestamp=datetime.now()
            )
        
        assert "Status code must be between 100-599" in str(exc_info.value)
    
    def test_check_result_validation_none_status_code_allowed(self):
        """Test CheckResult validation allows None status code."""
        result = CheckResult(
            url="https://example.com",
            status_code=None,
            response_time=1.0,
            is_available=False,
            error_message="Connection failed",
            timestamp=datetime.now()
        )
        
        assert result.status_code is None


if __name__ == '__main__':
    pytest.main([__file__])