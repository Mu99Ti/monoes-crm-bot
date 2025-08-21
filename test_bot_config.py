#!/usr/bin/env python3
"""
Unit tests for BotConfig class and configuration loading functionality.
"""

import unittest
import os
from unittest.mock import patch
from bot import BotConfig, load_config


class TestBotConfig(unittest.TestCase):
    """Test cases for BotConfig dataclass."""

    def test_valid_config_creation(self):
        """Test creating BotConfig with valid parameters."""
        config = BotConfig(
            bot_token="123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11",
            website_url="https://example.com"
        )
        
        self.assertEqual(config.bot_token, "123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11")
        self.assertEqual(config.website_url, "https://example.com")
        self.assertEqual(config.request_timeout, 10)  # default value
        self.assertEqual(config.max_concurrent_checks, 5)  # default value

    def test_config_with_custom_values(self):
        """Test creating BotConfig with custom timeout and concurrent check values."""
        config = BotConfig(
            bot_token="123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11",
            website_url="https://example.com",
            request_timeout=15,
            max_concurrent_checks=10
        )
        
        self.assertEqual(config.request_timeout, 15)
        self.assertEqual(config.max_concurrent_checks, 10)

    def test_empty_bot_token_raises_error(self):
        """Test that empty bot token raises ValueError."""
        with self.assertRaises(ValueError) as context:
            BotConfig(bot_token="", website_url="https://example.com")
        
        self.assertIn("Bot token is required", str(context.exception))

    def test_empty_website_url_raises_error(self):
        """Test that empty website URL raises ValueError."""
        with self.assertRaises(ValueError) as context:
            BotConfig(bot_token="123456:ABC-DEF", website_url="")
        
        self.assertIn("Website URL is required", str(context.exception))

    def test_invalid_timeout_raises_error(self):
        """Test that invalid timeout values raise ValueError."""
        with self.assertRaises(ValueError) as context:
            BotConfig(
                bot_token="123456:ABC-DEF",
                website_url="https://example.com",
                request_timeout=0
            )
        
        self.assertIn("Request timeout must be positive", str(context.exception))

    def test_invalid_concurrent_checks_raises_error(self):
        """Test that invalid concurrent checks value raises ValueError."""
        with self.assertRaises(ValueError) as context:
            BotConfig(
                bot_token="123456:ABC-DEF",
                website_url="https://example.com",
                max_concurrent_checks=-1
            )
        
        self.assertIn("Max concurrent checks must be positive", str(context.exception))


class TestBotConfigURLValidation(unittest.TestCase):
    """Test cases for URL validation in BotConfig."""

    def test_valid_https_url(self):
        """Test that valid HTTPS URLs are accepted."""
        config = BotConfig(
            bot_token="123456:ABC-DEF",
            website_url="https://example.com"
        )
        # Should not raise any exception
        self.assertEqual(config.website_url, "https://example.com")

    def test_valid_http_url(self):
        """Test that valid HTTP URLs are accepted."""
        config = BotConfig(
            bot_token="123456:ABC-DEF",
            website_url="http://example.com"
        )
        # Should not raise any exception
        self.assertEqual(config.website_url, "http://example.com")

    def test_url_with_port(self):
        """Test that URLs with ports are accepted."""
        config = BotConfig(
            bot_token="123456:ABC-DEF",
            website_url="https://example.com:8080"
        )
        # Should not raise any exception
        self.assertEqual(config.website_url, "https://example.com:8080")

    def test_url_with_path(self):
        """Test that URLs with paths are accepted."""
        config = BotConfig(
            bot_token="123456:ABC-DEF",
            website_url="https://example.com/api/health"
        )
        # Should not raise any exception
        self.assertEqual(config.website_url, "https://example.com/api/health")

    def test_localhost_url(self):
        """Test that localhost URLs are accepted."""
        config = BotConfig(
            bot_token="123456:ABC-DEF",
            website_url="http://localhost:3000"
        )
        # Should not raise any exception
        self.assertEqual(config.website_url, "http://localhost:3000")

    def test_ip_address_url(self):
        """Test that IP address URLs are accepted."""
        config = BotConfig(
            bot_token="123456:ABC-DEF",
            website_url="http://192.168.1.1:8080"
        )
        # Should not raise any exception
        self.assertEqual(config.website_url, "http://192.168.1.1:8080")

    def test_url_without_protocol_raises_error(self):
        """Test that URLs without protocol raise ValueError."""
        with self.assertRaises(ValueError) as context:
            BotConfig(
                bot_token="123456:ABC-DEF",
                website_url="example.com"
            )
        
        self.assertIn("Website URL must start with http:// or https://", str(context.exception))

    def test_invalid_protocol_raises_error(self):
        """Test that URLs with invalid protocols raise ValueError."""
        with self.assertRaises(ValueError) as context:
            BotConfig(
                bot_token="123456:ABC-DEF",
                website_url="ftp://example.com"
            )
        
        self.assertIn("Website URL must start with http:// or https://", str(context.exception))

    def test_malformed_url_raises_error(self):
        """Test that malformed URLs raise ValueError."""
        with self.assertRaises(ValueError) as context:
            BotConfig(
                bot_token="123456:ABC-DEF",
                website_url="https://invalid..url"
            )
        
        self.assertIn("Invalid URL format", str(context.exception))

    def test_dangerous_javascript_url_raises_error(self):
        """Test that JavaScript URLs are rejected."""
        with self.assertRaises(ValueError) as context:
            BotConfig(
                bot_token="123456:ABC-DEF",
                website_url="javascript:alert('xss')"
            )
        
        self.assertIn("dangerous pattern", str(context.exception))

    def test_dangerous_data_url_raises_error(self):
        """Test that data URLs are rejected."""
        with self.assertRaises(ValueError) as context:
            BotConfig(
                bot_token="123456:ABC-DEF",
                website_url="data:text/html,<script>alert('xss')</script>"
            )
        
        self.assertIn("dangerous pattern", str(context.exception))

    def test_url_too_long_raises_error(self):
        """Test that URLs longer than 2048 characters are rejected."""
        long_url = "https://example.com/" + "a" * 2050
        
        with self.assertRaises(ValueError) as context:
            BotConfig(
                bot_token="123456:ABC-DEF",
                website_url=long_url
            )
        
        self.assertIn("URL too long", str(context.exception))


class TestLoadConfig(unittest.TestCase):
    """Test cases for configuration loading from environment variables."""

    @patch.dict(os.environ, {
        'TELEGRAM_BOT_TOKEN': '123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11',
        'WEBSITE_URL': 'https://example.com'
    })
    def test_load_config_with_required_env_vars(self):
        """Test loading configuration with required environment variables."""
        config = load_config()
        
        self.assertEqual(config.bot_token, '123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11')
        self.assertEqual(config.website_url, 'https://example.com')
        self.assertEqual(config.request_timeout, 10)  # default
        self.assertEqual(config.max_concurrent_checks, 5)  # default

    @patch.dict(os.environ, {
        'TELEGRAM_BOT_TOKEN': '123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11',
        'WEBSITE_URL': 'https://example.com',
        'REQUEST_TIMEOUT': '15',
        'MAX_CONCURRENT_CHECKS': '8'
    })
    def test_load_config_with_all_env_vars(self):
        """Test loading configuration with all environment variables."""
        config = load_config()
        
        self.assertEqual(config.bot_token, '123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11')
        self.assertEqual(config.website_url, 'https://example.com')
        self.assertEqual(config.request_timeout, 15)
        self.assertEqual(config.max_concurrent_checks, 8)

    @patch.dict(os.environ, {}, clear=True)
    def test_load_config_missing_bot_token_raises_error(self):
        """Test that missing bot token raises ValueError."""
        with self.assertRaises(ValueError) as context:
            load_config()
        
        self.assertIn("TELEGRAM_BOT_TOKEN environment variable is required", str(context.exception))

    @patch.dict(os.environ, {
        'TELEGRAM_BOT_TOKEN': '123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11'
    }, clear=True)
    def test_load_config_missing_website_url_raises_error(self):
        """Test that missing website URL raises ValueError."""
        with self.assertRaises(ValueError) as context:
            load_config()
        
        self.assertIn("WEBSITE_URL environment variable is required", str(context.exception))

    @patch.dict(os.environ, {
        'TELEGRAM_BOT_TOKEN': '123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11',
        'WEBSITE_URL': 'invalid-url'
    })
    def test_load_config_invalid_url_raises_error(self):
        """Test that invalid URL in environment variable raises ValueError."""
        with self.assertRaises(ValueError) as context:
            load_config()
        
        self.assertIn("Website URL must start with http:// or https://", str(context.exception))


if __name__ == '__main__':
    unittest.main()