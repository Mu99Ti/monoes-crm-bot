"""
Enhanced error handling utilities for the Monoes CRM Telegram Bot.
"""

import logging
import asyncio
import functools
import traceback
from typing import Callable, Any, Optional, Dict
from datetime import datetime, timedelta
from collections import defaultdict

from telegram import Update
from telegram.ext import ContextTypes


class RateLimiter:
    """Rate limiter to prevent abuse and implement backoff strategies."""
    
    def __init__(self, max_requests: int = 10, window_seconds: int = 60):
        """
        Initialize rate limiter.
        
        Args:
            max_requests: Maximum requests allowed in the window
            window_seconds: Time window in seconds
        """
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.requests = defaultdict(list)
        self.logger = logging.getLogger(f"{__name__}.RateLimiter")
    
    def is_allowed(self, key: str) -> bool:
        """
        Check if a request is allowed for the given key.
        
        Args:
            key: Identifier for the rate limit (e.g., user_id)
            
        Returns:
            bool: True if request is allowed, False if rate limited
        """
        now = datetime.now()
        cutoff = now - timedelta(seconds=self.window_seconds)
        
        # Clean old requests
        self.requests[key] = [
            req_time for req_time in self.requests[key]
            if req_time > cutoff
        ]
        
        # Check if under limit
        if len(self.requests[key]) >= self.max_requests:
            self.logger.warning(f"Rate limit exceeded for key: {key}")
            return False
        
        # Add current request
        self.requests[key].append(now)
        return True
    
    def get_reset_time(self, key: str) -> Optional[datetime]:
        """
        Get when the rate limit will reset for a key.
        
        Args:
            key: Identifier for the rate limit
            
        Returns:
            datetime: When the rate limit resets, or None if not limited
        """
        if key not in self.requests or not self.requests[key]:
            return None
        
        oldest_request = min(self.requests[key])
        return oldest_request + timedelta(seconds=self.window_seconds)


class CircuitBreaker:
    """Circuit breaker pattern for external service calls."""
    
    def __init__(self, failure_threshold: int = 5, recovery_timeout: int = 60):
        """
        Initialize circuit breaker.
        
        Args:
            failure_threshold: Number of failures before opening circuit
            recovery_timeout: Seconds to wait before trying again
        """
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.failure_count = 0
        self.last_failure_time = None
        self.state = 'CLOSED'  # CLOSED, OPEN, HALF_OPEN
        self.logger = logging.getLogger(f"{__name__}.CircuitBreaker")
    
    def call(self, func: Callable, *args, **kwargs) -> Any:
        """
        Call a function through the circuit breaker.
        
        Args:
            func: Function to call
            *args: Function arguments
            **kwargs: Function keyword arguments
            
        Returns:
            Function result
            
        Raises:
            Exception: If circuit is open or function fails
        """
        if self.state == 'OPEN':
            if self._should_attempt_reset():
                self.state = 'HALF_OPEN'
                self.logger.info("Circuit breaker moving to HALF_OPEN state")
            else:
                raise Exception("Circuit breaker is OPEN - service unavailable")
        
        try:
            result = func(*args, **kwargs)
            self._on_success()
            return result
        except Exception as e:
            self._on_failure()
            raise e
    
    def _should_attempt_reset(self) -> bool:
        """Check if enough time has passed to attempt reset."""
        if self.last_failure_time is None:
            return True
        
        return (datetime.now() - self.last_failure_time).seconds >= self.recovery_timeout
    
    def _on_success(self):
        """Handle successful call."""
        self.failure_count = 0
        if self.state == 'HALF_OPEN':
            self.state = 'CLOSED'
            self.logger.info("Circuit breaker reset to CLOSED state")
    
    def _on_failure(self):
        """Handle failed call."""
        self.failure_count += 1
        self.last_failure_time = datetime.now()
        
        if self.failure_count >= self.failure_threshold:
            self.state = 'OPEN'
            self.logger.warning(f"Circuit breaker opened after {self.failure_count} failures")


def with_error_handling(
    fallback_message: str = "Sorry, something went wrong. Please try again.",
    log_errors: bool = True,
    rate_limit: bool = True
):
    """
    Decorator for handling errors in bot command handlers.
    
    Args:
        fallback_message: Message to send to user on error
        log_errors: Whether to log errors
        rate_limit: Whether to apply rate limiting
    """
    def decorator(func: Callable):
        @functools.wraps(func)
        async def wrapper(self, update: Update, context: ContextTypes.DEFAULT_TYPE, *args, **kwargs):
            logger = logging.getLogger(func.__module__)
            security_logger = logging.getLogger('security')
            
            # Extract user info
            user_id = update.effective_user.id if update.effective_user else 0
            username = update.effective_user.username if update.effective_user else "unknown"
            
            # Rate limiting
            if rate_limit and hasattr(self, '_rate_limiter'):
                if not self._rate_limiter.is_allowed(str(user_id)):
                    reset_time = self._rate_limiter.get_reset_time(str(user_id))
                    reset_str = reset_time.strftime("%H:%M:%S") if reset_time else "soon"
                    
                    await update.message.reply_text(
                        f"⏰ You're sending commands too quickly. Please try again at {reset_str}."
                    )
                    
                    security_logger.warning(
                        f"Rate limit exceeded: user_id={user_id}, username={username}, command={func.__name__}"
                    )
                    return
            
            try:
                return await func(self, update, context, *args, **kwargs)
                
            except asyncio.TimeoutError:
                error_msg = "⏰ Request timed out. The service might be slow right now."
                if log_errors:
                    logger.warning(f"Timeout in {func.__name__} for user {user_id}")
                await update.message.reply_text(error_msg)
                
            except Exception as e:
                error_id = f"ERR_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{user_id}"
                
                if log_errors:
                    logger.error(
                        f"Error in {func.__name__} for user {user_id}: {str(e)}",
                        extra={
                            'error_id': error_id,
                            'user_id': user_id,
                            'username': username,
                            'function': func.__name__,
                            'error_type': type(e).__name__
                        },
                        exc_info=True
                    )
                
                # Send user-friendly error message
                error_message = f"{fallback_message}\n\nError ID: {error_id}"
                try:
                    await update.message.reply_text(error_message)
                except Exception:
                    # If we can't send the error message, log it
                    logger.error(f"Failed to send error message to user {user_id}")
        
        return wrapper
    return decorator


def with_retry(max_retries: int = 3, delay: float = 1.0, backoff: float = 2.0):
    """
    Decorator for retrying failed operations with exponential backoff.
    
    Args:
        max_retries: Maximum number of retry attempts
        delay: Initial delay between retries in seconds
        backoff: Backoff multiplier for delay
    """
    def decorator(func: Callable):
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            logger = logging.getLogger(func.__module__)
            
            for attempt in range(max_retries + 1):
                try:
                    return await func(*args, **kwargs)
                except Exception as e:
                    if attempt == max_retries:
                        logger.error(f"Function {func.__name__} failed after {max_retries} retries: {str(e)}")
                        raise e
                    
                    wait_time = delay * (backoff ** attempt)
                    logger.warning(f"Attempt {attempt + 1} failed for {func.__name__}, retrying in {wait_time}s: {str(e)}")
                    await asyncio.sleep(wait_time)
        
        return wrapper
    return decorator


class GracefulDegradation:
    """Handles graceful degradation when services are unavailable."""
    
    def __init__(self):
        self.service_status = {}
        self.logger = logging.getLogger(f"{__name__}.GracefulDegradation")
    
    def mark_service_down(self, service_name: str, error: str):
        """Mark a service as down."""
        self.service_status[service_name] = {
            'status': 'down',
            'error': error,
            'timestamp': datetime.now()
        }
        self.logger.warning(f"Service {service_name} marked as down: {error}")
    
    def mark_service_up(self, service_name: str):
        """Mark a service as up."""
        if service_name in self.service_status:
            self.logger.info(f"Service {service_name} recovered")
        
        self.service_status[service_name] = {
            'status': 'up',
            'timestamp': datetime.now()
        }
    
    def is_service_available(self, service_name: str) -> bool:
        """Check if a service is available."""
        if service_name not in self.service_status:
            return True  # Assume available if not tracked
        
        return self.service_status[service_name]['status'] == 'up'
    
    def get_fallback_response(self, service_name: str) -> str:
        """Get a fallback response when service is unavailable."""
        fallback_messages = {
            'website_checker': "🔧 Website monitoring is temporarily unavailable. Please try again later.",
            'customer_lookup': "👥 Customer lookup is temporarily unavailable. Please try again later.",
            'lead_management': "📈 Lead management is temporarily unavailable. Please try again later.",
            'default': "⚠️ This service is temporarily unavailable. Please try again later."
        }
        
        return fallback_messages.get(service_name, fallback_messages['default'])


# Global instances
rate_limiter = RateLimiter()
circuit_breaker = CircuitBreaker()
graceful_degradation = GracefulDegradation()