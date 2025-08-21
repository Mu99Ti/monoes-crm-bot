#!/usr/bin/env python3
"""
Test suite for Telegram bot handlers.
Tests the status_handler and message_handler functionality.
"""

import pytest
from unittest.mock import Mock, AsyncMock, patch
from telegram import Update, Message, User, Chat
from telegram.ext import ContextTypes

from bot import TelegramBot, BotConfig


class TestTelegramBotHandlers:
    """Test cases for Telegram bot command handlers."""
    
    @pytest.fixture
    def bot_config(self):
        """Create a test bot configuration."""
        return BotConfig(
            bot_token="test_token",
            website_url="https://example.com",
            request_timeout=10
        )
    
    @pytest.fixture
    def telegram_bot(self, bot_config):
        """Create a TelegramBot instance for testing."""
        return TelegramBot(bot_config)
    
    @pytest.fixture
    def mock_update(self):
        """Create a mock Telegram update object."""
        update = Mock(spec=Update)
        update.message = Mock(spec=Message)
        update.message.reply_text = AsyncMock()
        update.effective_user = Mock(spec=User)
        update.effective_user.id = 12345
        return update
    
    @pytest.fixture
    def mock_context(self):
        """Create a mock context object."""
        return Mock(spec=ContextTypes.DEFAULT_TYPE)
    
    @pytest.mark.asyncio
    async def test_start_handler(self, telegram_bot, mock_update, mock_context):
        """Test the /start command handler."""
        await telegram_bot.start_handler(mock_update, mock_context)
        
        # Verify reply_text was called
        mock_update.message.reply_text.assert_called_once()
        
        # Check that the welcome message contains expected content
        call_args = mock_update.message.reply_text.call_args[0][0]
        assert "Welcome to Website Monitor Bot" in call_args
        assert "/status" in call_args
        assert "/help" in call_args
        assert telegram_bot.config.website_url in call_args
    
    @pytest.mark.asyncio
    async def test_help_handler(self, telegram_bot, mock_update, mock_context):
        """Test the /help command handler."""
        await telegram_bot.help_handler(mock_update, mock_context)
        
        # Verify reply_text was called
        mock_update.message.reply_text.assert_called_once()
        
        # Check that the help message contains expected content
        call_args = mock_update.message.reply_text.call_args[0][0]
        assert "Website Monitor Bot Help" in call_args
        assert "/status" in call_args
        assert "/check" in call_args
        assert "/help" in call_args
        assert "/start" in call_args
        assert telegram_bot.config.website_url in call_args
    
    @pytest.mark.asyncio
    async def test_status_handler_success(self, telegram_bot, mock_update, mock_context):
        """Test the /status command handler with successful website check."""
        # Mock the checking message
        checking_message = Mock()
        checking_message.edit_text = AsyncMock()
        mock_update.message.reply_text.return_value = checking_message
        
        # Mock successful website check
        with patch.object(telegram_bot.website_checker, 'check_availability') as mock_check:
            from bot import CheckResult
            from datetime import datetime
            
            mock_check.return_value = CheckResult(
                url="https://example.com",
                status_code=200,
                response_time=0.5,
                is_available=True,
                error_message=None,
                timestamp=datetime.now()
            )
            
            await telegram_bot.status_handler(mock_update, mock_context)
        
        # Verify "checking..." message was sent
        mock_update.message.reply_text.assert_called_once_with("🔄 Checking website availability...")
        
        # Verify the checking message was edited with success result
        checking_message.edit_text.assert_called_once()
        result_message = checking_message.edit_text.call_args[0][0]
        assert "✅ Website is available!" in result_message
        assert "200 OK" in result_message
    
    @pytest.mark.asyncio
    async def test_status_handler_http_error(self, telegram_bot, mock_update, mock_context):
        """Test the /status command handler with HTTP error response."""
        # Mock the checking message
        checking_message = Mock()
        checking_message.edit_text = AsyncMock()
        mock_update.message.reply_text.return_value = checking_message
        
        # Mock HTTP error website check
        with patch.object(telegram_bot.website_checker, 'check_availability') as mock_check:
            from bot import CheckResult
            from datetime import datetime
            
            mock_check.return_value = CheckResult(
                url="https://example.com",
                status_code=404,
                response_time=0.3,
                is_available=False,
                error_message=None,
                timestamp=datetime.now()
            )
            
            await telegram_bot.status_handler(mock_update, mock_context)
        
        # Verify "checking..." message was sent
        mock_update.message.reply_text.assert_called_once_with("🔄 Checking website availability...")
        
        # Verify the checking message was edited with error result
        checking_message.edit_text.assert_called_once()
        result_message = checking_message.edit_text.call_args[0][0]
        assert "❌ Website has issues!" in result_message
        assert "404" in result_message
    
    @pytest.mark.asyncio
    async def test_status_handler_network_error(self, telegram_bot, mock_update, mock_context):
        """Test the /status command handler with network error."""
        # Mock the checking message
        checking_message = Mock()
        checking_message.edit_text = AsyncMock()
        mock_update.message.reply_text.return_value = checking_message
        
        # Mock network error website check
        with patch.object(telegram_bot.website_checker, 'check_availability') as mock_check:
            from bot import CheckResult
            from datetime import datetime
            
            mock_check.return_value = CheckResult(
                url="https://example.com",
                status_code=None,
                response_time=5.0,
                is_available=False,
                error_message="Request timed out",
                timestamp=datetime.now()
            )
            
            await telegram_bot.status_handler(mock_update, mock_context)
        
        # Verify "checking..." message was sent
        mock_update.message.reply_text.assert_called_once_with("🔄 Checking website availability...")
        
        # Verify the checking message was edited with failure result
        checking_message.edit_text.assert_called_once()
        result_message = checking_message.edit_text.call_args[0][0]
        assert "🔴 Website check failed!" in result_message
        assert "Request timed out" in result_message
    
    @pytest.mark.asyncio
    async def test_status_handler_exception(self, telegram_bot, mock_update, mock_context):
        """Test the /status command handler when an exception occurs."""
        # Mock the checking message
        checking_message = Mock()
        checking_message.edit_text = AsyncMock()
        mock_update.message.reply_text.return_value = checking_message
        
        # Mock exception during website check
        with patch.object(telegram_bot.website_checker, 'check_availability') as mock_check:
            mock_check.side_effect = Exception("Unexpected error")
            
            await telegram_bot.status_handler(mock_update, mock_context)
        
        # Verify "checking..." message was sent
        mock_update.message.reply_text.assert_called_once_with("🔄 Checking website availability...")
        
        # Verify the checking message was edited with error message
        checking_message.edit_text.assert_called_once()
        result_message = checking_message.edit_text.call_args[0][0]
        assert "⚠️ Sorry, I encountered an error" in result_message
        assert "try again" in result_message
    
    @pytest.mark.asyncio
    async def test_message_handler(self, telegram_bot, mock_update, mock_context):
        """Test the message handler for unknown commands."""
        # Set up the message text
        mock_update.message.text = "unknown command"
        
        await telegram_bot.message_handler(mock_update, mock_context)
        
        # Verify reply_text was called
        mock_update.message.reply_text.assert_called_once()
        
        # Check that the suggestion message contains expected content
        call_args = mock_update.message.reply_text.call_args[0][0]
        assert "I didn't understand that command" in call_args
        assert "/status" in call_args
        assert "/check" in call_args
        assert "/help" in call_args
        assert "/start" in call_args
    
    def test_bot_initialization(self, bot_config):
        """Test that the bot initializes correctly with handlers."""
        bot = TelegramBot(bot_config)
        
        # Verify bot components are initialized
        assert bot.config == bot_config
        assert bot.website_checker is not None
        assert bot.response_formatter is not None
        assert bot.application is not None
        
        # Verify handlers are registered (we can't easily test this without accessing private attributes)
        # But we can verify the bot was created successfully
        assert isinstance(bot, TelegramBot)


if __name__ == '__main__':
    pytest.main([__file__])