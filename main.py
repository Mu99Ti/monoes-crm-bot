#!/usr/bin/env python3
"""
Monoes CRM Telegram Bot - Main Entry Point

A comprehensive Telegram bot assistant for CRM operations, starting with
service health monitoring and designed for future expansion into customer
management, lead tracking, and AI-powered interactions.
"""

import sys
import os
import threading
import logging
from flask import Flask

# Add src directory to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from src.utils.logging import setup_logging, setup_security_logger
from src.core.config import load_config
from src.core.telegram_bot import TelegramBot

# Create a Flask app for Render health checks
app = Flask(__name__)

@app.route('/')
def health_check():
    """Render health check endpoint."""
    return "Bot is running", 200

def run_flask_app():
    """Run the Flask app in a separate thread."""
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)

def main():
    """
    Main entry point for the Monoes CRM Telegram Bot.
    
    Loads configuration, sets up logging, and starts the bot with
    proper error handling and graceful shutdown.
    """
    # Get log level from environment (default to INFO)
    log_level = os.getenv('LOG_LEVEL', 'INFO')
    enable_file_logging = os.getenv('ENABLE_FILE_LOGGING', 'true').lower() == 'true'
    
    # Set up comprehensive logging
    logger = setup_logging(log_level, enable_file_logging)
    security_logger = setup_security_logger(enable_file_logging)
    
    # Import audit logger setup
    from src.utils.logging import setup_audit_logger
    audit_logger = setup_audit_logger(enable_file_logging)
    
    logger.info("Starting Monoes CRM Telegram Bot...")
    logger.info(f"Log level: {log_level}")
    logger.info(f"File logging: {'enabled' if enable_file_logging else 'disabled'}")
    
    try:
        # Start Flask app in a background thread for health checks
        flask_thread = threading.Thread(target=run_flask_app)
        flask_thread.daemon = True
        flask_thread.start()
        logger.info("Health check server started in a background thread.")

        # Load configuration from environment
        config = load_config()
        logger.info("Configuration loaded successfully")
        
        # Log startup event
        from src.utils.logging import log_system_event
        log_system_event(
            audit_logger,
            "bot_startup",
            website_url=config.website_url,
            request_timeout=config.request_timeout,
            max_concurrent_checks=config.max_concurrent_checks
        )
        
        # Create and run the bot
        bot = TelegramBot(config)
        logger.info("Bot instance created, starting...")
        
        # Start the bot (this will block until shutdown)
        bot.run()
        
    except ValueError as e:
        logger.error(f"Configuration error: {e}")
        logger.error("Please check your .env file or environment variables")
        security_logger.error(f"Bot startup failed due to configuration error: {e}")
        sys.exit(1)
        
    except KeyboardInterrupt:
        logger.info("Bot shutdown requested by user")
        log_system_event(audit_logger, "bot_shutdown_user_request")
        sys.exit(0)
        
    except Exception as e:
        logger.error(f"Unexpected error: {e}", exc_info=True)
        security_logger.error(f"Bot crashed with error: {e}", exc_info=True)
        log_system_event(
            audit_logger, 
            "bot_crash", 
            logging.ERROR,
            error_type=type(e).__name__,
            error_message=str(e)
        )
        sys.exit(1)


if __name__ == "__main__":
    main()
