"""
Health monitoring module for the Monoes CRM Telegram Bot.
"""

import logging
from telegram import Update
from telegram.ext import ContextTypes

from ..core.base_module import BaseModule
from ..core.config import BotConfig
from ..utils.website_checker import WebsiteChecker
from ..utils.response_formatter import ResponseFormatter
from ..utils.error_handler import with_error_handling, with_retry, graceful_degradation
from ..utils.logging import log_user_action, log_system_event


class HealthMonitorModule(BaseModule):
    """Health monitoring module for website availability checking."""
    
    def __init__(self, config: BotConfig):
        """Initialize the health monitor module."""
        super().__init__(config)
        self.website_checker = WebsiteChecker(config)
        self.response_formatter = ResponseFormatter()
    
    @property
    def name(self) -> str:
        return "HealthMonitor"
    
    @property
    def version(self) -> str:
        return "1.0.0"
    
    @property
    def description(self) -> str:
        return "Monitors website health and availability"
    
    async def initialize(self) -> bool:
        """Initialize the health monitor module."""
        try:
            # Register commands
            self.register_command(
                "status", 
                self.handle_status_command,
                "Check website availability and health status",
                ["check"]
            )
            
            self.logger.info("Health monitor module initialized successfully")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to initialize health monitor module: {str(e)}")
            return False
    
    async def cleanup(self) -> None:
        """Clean up health monitor resources."""
        try:
            await self.website_checker.close()
            self.logger.info("Health monitor module cleaned up successfully")
        except Exception as e:
            self.logger.error(f"Error cleaning up health monitor module: {str(e)}")
    
    @with_error_handling(
        fallback_message="⚠️ Website monitoring is temporarily unavailable. Please try again later.",
        log_errors=True,
        rate_limit=True
    )
    async def handle_status_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """
        Handle status/check commands to check website availability.
        
        Args:
            update: Telegram update object
            context: Bot context
        """
        user_id = update.effective_user.id
        username = update.effective_user.username or "unknown"
        command = update.message.text.split()[0] if update.message.text else "/status"
        
        # Log user action for audit trail
        log_user_action(
            self.audit_logger, 
            "website_status_check", 
            user_id, 
            username,
            command=command,
            target_url=self.config.website_url
        )
        
        self.logger.info(f"Status check requested by user {user_id} (@{username}) with command {command}")
        
        # Check if service is available
        if not graceful_degradation.is_service_available('website_checker'):
            fallback_msg = graceful_degradation.get_fallback_response('website_checker')
            await update.message.reply_text(fallback_msg)
            return
        
        # Send "checking..." message
        checking_message = await update.message.reply_text("🔄 Checking website availability...")
        
        try:
            # Perform the async website check with retry logic
            result = await self._check_website_with_retry()
            
            # Mark service as up if check succeeded
            graceful_degradation.mark_service_up('website_checker')
            
            # Format the response based on the result
            if result.is_available:
                response_text = self.response_formatter.format_success(
                    result.url, result.status_code, result.response_time
                )
                
                # Log successful check
                log_system_event(
                    self.logger,
                    "website_check_success",
                    url=result.url,
                    status_code=result.status_code,
                    response_time=result.response_time
                )
                
            elif result.status_code is not None:
                # HTTP error (4xx/5xx)
                response_text = self.response_formatter.format_error(
                    result.url, result.status_code, result.response_time
                )
                
                # Log potential website issues for monitoring
                self.security_logger.warning(
                    f"Website returned error status: {result.status_code} for {result.url}",
                    extra={
                        'url': result.url,
                        'status_code': result.status_code,
                        'response_time': result.response_time,
                        'user_id': user_id
                    }
                )
                
            else:
                # Network/timeout error
                response_text = self.response_formatter.format_failure(
                    result.url, result.error_message, result.response_time
                )
                
                # Log network failures for monitoring
                self.security_logger.warning(
                    f"Website check failed: {result.error_message} for {result.url}",
                    extra={
                        'url': result.url,
                        'error_message': result.error_message,
                        'response_time': result.response_time,
                        'user_id': user_id
                    }
                )
            
            # Edit the "checking..." message with the result
            await checking_message.edit_text(response_text)
            
            # Log completion with structured data
            self.logger.info(
                f"Status check completed for user {user_id}",
                extra={
                    'user_id': user_id,
                    'username': username,
                    'available': result.is_available,
                    'status_code': result.status_code,
                    'response_time': result.response_time,
                    'url': result.url
                }
            )
            
        except Exception as e:
            # Mark service as down
            graceful_degradation.mark_service_down('website_checker', str(e))
            
            # Log the error with context
            self.logger.error(
                f"Critical error during status check for user {user_id}: {str(e)}",
                extra={
                    'user_id': user_id,
                    'username': username,
                    'error_type': type(e).__name__,
                    'url': self.config.website_url
                },
                exc_info=True
            )
            
            # Re-raise to let the decorator handle user notification
            raise e
    
    @with_retry(max_retries=2, delay=1.0, backoff=2.0)
    async def _check_website_with_retry(self):
        """Check website availability with retry logic."""
        return await self.website_checker.check_availability()