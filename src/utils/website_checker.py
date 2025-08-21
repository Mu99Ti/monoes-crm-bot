"""
Website availability checker for the Monoes CRM Telegram Bot.
"""

import asyncio
import aiohttp
import logging
from datetime import datetime
from typing import Optional

from ..core.config import BotConfig
from ..core.models import CheckResult


class WebsiteChecker:
    """Handles website availability checking functionality."""
    
    def __init__(self, config: BotConfig):
        """
        Initialize WebsiteChecker with configuration.
        
        Args:
            config: BotConfig instance with website URL and timeout settings
        """
        self.config = config
        self.logger = logging.getLogger(f"{__name__}.WebsiteChecker")
        self._session = None
        self._semaphore = asyncio.Semaphore(config.max_concurrent_checks)
    
    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create aiohttp session with proper configuration."""
        if self._session is None or self._session.closed:
            timeout = aiohttp.ClientTimeout(total=self.config.request_timeout)
            connector = aiohttp.TCPConnector(limit=self.config.max_concurrent_checks)
            headers = {'User-Agent': 'MonoesCRMTelegramBot/1.0'}
            self._session = aiohttp.ClientSession(
                timeout=timeout,
                connector=connector,
                headers=headers
            )
        return self._session
    
    async def close(self):
        """Close the aiohttp session."""
        if self._session and not self._session.closed:
            await self._session.close()
    
    async def check_availability(self) -> CheckResult:
        """
        Check availability of the configured website with concurrent request limiting.
        
        Returns:
            CheckResult: Result of the availability check
        """
        async with self._semaphore:  # Limit concurrent requests
            start_time = datetime.now()
            
            try:
                response = await self._make_request()
                response_time = (datetime.now() - start_time).total_seconds()
                
                is_available = self._evaluate_status(response.status)
                
                return CheckResult(
                    url=self.config.website_url,
                    status_code=response.status,
                    response_time=response_time,
                    is_available=is_available,
                    error_message=None,
                    timestamp=start_time
                )
                
            except asyncio.TimeoutError as e:
                response_time = (datetime.now() - start_time).total_seconds()
                error_message = "Request timed out"
                self.logger.warning(f"Website check failed for {self.config.website_url}: {error_message}")
                
                return CheckResult(
                    url=self.config.website_url,
                    status_code=None,
                    response_time=response_time,
                    is_available=False,
                    error_message=error_message,
                    timestamp=start_time
                )
                
            except aiohttp.ClientConnectorError as e:
                response_time = (datetime.now() - start_time).total_seconds()
                try:
                    error_message = str(e)
                except Exception:
                    error_message = "Connection error"
                self.logger.warning(f"Website check failed for {self.config.website_url}: {error_message}")
                
                return CheckResult(
                    url=self.config.website_url,
                    status_code=None,
                    response_time=response_time,
                    is_available=False,
                    error_message=error_message,
                    timestamp=start_time
                )
                
            except aiohttp.ClientSSLError as e:
                response_time = (datetime.now() - start_time).total_seconds()
                try:
                    error_message = str(e)
                except Exception:
                    error_message = "SSL certificate error"
                self.logger.warning(f"Website check failed for {self.config.website_url}: {error_message}")
                
                return CheckResult(
                    url=self.config.website_url,
                    status_code=None,
                    response_time=response_time,
                    is_available=False,
                    error_message=error_message,
                    timestamp=start_time
                )
                
            except aiohttp.ClientError as e:
                response_time = (datetime.now() - start_time).total_seconds()
                error_message = str(e)
                self.logger.warning(f"Website check failed for {self.config.website_url}: {error_message}")
                
                return CheckResult(
                    url=self.config.website_url,
                    status_code=None,
                    response_time=response_time,
                    is_available=False,
                    error_message=error_message,
                    timestamp=start_time
                )
                
            except Exception as e:
                response_time = (datetime.now() - start_time).total_seconds()
                error_message = f"Unexpected error: {str(e)}"
                self.logger.warning(f"Website check failed for {self.config.website_url}: {error_message}")
                
                return CheckResult(
                    url=self.config.website_url,
                    status_code=None,
                    response_time=response_time,
                    is_available=False,
                    error_message=error_message,
                    timestamp=start_time
                )
    
    async def _make_request(self) -> aiohttp.ClientResponse:
        """
        Make async HTTP request to the configured website URL.
        
        Returns:
            aiohttp.ClientResponse: HTTP response object
            
        Raises:
            aiohttp.ClientError: For various HTTP/network errors
        """
        try:
            self.logger.info(f"Making async request to {self.config.website_url}")
            session = await self._get_session()
            
            async with session.get(
                self.config.website_url,
                allow_redirects=True,
                ssl=True  # Verify SSL certificates
            ) as response:
                # Read the response to ensure it's complete
                await response.read()
                self.logger.info(f"Request completed with status {response.status}")
                return response
                
        except asyncio.TimeoutError as e:
            self.logger.error(f"Request timeout for {self.config.website_url}: {str(e)}")
            raise asyncio.TimeoutError("Request timed out")
            
        except aiohttp.ClientSSLError as e:
            try:
                error_str = str(e).lower()
                self.logger.error(f"SSL error for {self.config.website_url}: {error_str}")
            except Exception:
                error_str = "ssl error"
                self.logger.error(f"SSL error for {self.config.website_url}: SSL error")
            
            # Check for specific SSL error types
            if "certificate verify failed" in error_str:
                raise aiohttp.ClientSSLError("SSL certificate verification failed")
            elif "ssl handshake" in error_str:
                raise aiohttp.ClientSSLError("SSL handshake failed")
            else:
                raise aiohttp.ClientSSLError("SSL certificate error")
                
        except aiohttp.ClientConnectorError as e:
            try:
                error_str = str(e).lower()
                self.logger.error(f"Connection error for {self.config.website_url}: {error_str}")
            except Exception:
                error_str = "connection error"
                self.logger.error(f"Connection error for {self.config.website_url}: Connection error")
            
            # Check for DNS resolution errors
            if "name or service not known" in error_str or "nodename nor servname provided" in error_str:
                raise aiohttp.ClientConnectorError(None, OSError("Domain not found"))
            elif "connection refused" in error_str:
                raise aiohttp.ClientConnectorError(None, OSError("Connection refused"))
            elif "network is unreachable" in error_str:
                raise aiohttp.ClientConnectorError(None, OSError("Network unreachable"))
            elif "no route to host" in error_str:
                raise aiohttp.ClientConnectorError(None, OSError("No route to host"))
            else:
                raise aiohttp.ClientConnectorError(None, OSError("Unable to connect"))
                
        except aiohttp.TooManyRedirects as e:
            try:
                error_str = str(e)
                self.logger.error(f"Too many redirects for {self.config.website_url}: {error_str}")
            except Exception:
                self.logger.error(f"Too many redirects for {self.config.website_url}: Too many redirects")
            raise aiohttp.TooManyRedirects("Too many redirects")
            
        except aiohttp.ClientResponseError as e:
            self.logger.error(f"HTTP error for {self.config.website_url}: {str(e)}")
            raise aiohttp.ClientResponseError(e.request_info, e.history, status=e.status, message=f"HTTP error: {str(e)}")
            
        except aiohttp.ClientError as e:
            self.logger.error(f"Client error for {self.config.website_url}: {str(e)}")
            raise aiohttp.ClientError(f"Request failed: {str(e)}")
            
        except Exception as e:
            self.logger.error(f"Unexpected error for {self.config.website_url}: {str(e)}")
            raise aiohttp.ClientError(f"Unexpected error: {str(e)}")
    
    def _evaluate_status(self, status_code: int) -> bool:
        """
        Evaluate HTTP status code to determine if website is available.
        
        Args:
            status_code: HTTP status code from response
            
        Returns:
            bool: True if website is considered available, False otherwise
        """
        # 2xx status codes indicate success
        if 200 <= status_code < 300:
            return True
        
        # All other status codes (3xx, 4xx, 5xx) indicate issues
        # Note: 3xx redirects are handled by requests library with allow_redirects=True
        # so we should only see final status codes here
        return False