"""
Main Telegram bot class for the Monoes CRM Bot.
"""

import logging
import signal
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

from .config import BotConfig
from .plugin_manager import PluginManager

# Get security logger
security_logger = logging.getLogger('security')


class TelegramBot:
    """Main Telegram bot class that handles user interactions."""
    
    def __init__(self, config: BotConfig):
        """
        Initialize the Telegram bot with configuration.
        
        Args:
            config: BotConfig instance with bot token and website settings
        """
        self.config = config
        self.plugin_manager = PluginManager(config)
        self.logger = logging.getLogger(f"{__name__}.TelegramBot")
        
        # Create the Application
        self.application = Application.builder().token(config.bot_token).build()
        
        # Add core command handlers
        self.application.add_handler(CommandHandler("start", self.start_handler))
        self.application.add_handler(CommandHandler("help", self.help_handler))
        
        # Add dynamic command handler for plugin commands
        self.application.add_handler(MessageHandler(filters.COMMAND, self.command_router))
        
        # Add message handler for unknown commands
        self.application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self.message_handler))
    
    async def start_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """
        Handle /start command with welcome message.
        
        Args:
            update: Telegram update object
            context: Bot context
        """
        user_id = update.effective_user.id
        username = update.effective_user.username or "unknown"
        
        # Get available modules for dynamic feature list
        modules = self.plugin_manager.get_loaded_modules()
        module_features = "\n".join([f"📦 {module.name}: {module.description}" for module in modules])
        
        welcome_message = (
            "🏢 Welcome to Monoes CRM Service Bot! 💼\n\n"
            "Hello! I'm your dedicated Monoes CRM assistant, here to help you "
            "manage and monitor your business operations efficiently.\n\n"
            "🛠️ Available Services:\n"
            "🔍 /status - Check website & system health\n"
            "🔍 /check - Alternative system status check\n"
            "❓ /help - Complete service documentation\n\n"
            "📊 Loaded Modules:\n"
            f"{module_features}\n\n"
            "📊 System Monitoring:\n"
            f"🌐 Website: {self.config.website_url}\n"
            f"⚡ Real-time uptime monitoring\n"
            f"📈 Performance analytics\n\n"
            "Ready to optimize your business? Start with /status! 🚀"
        )
        
        await update.message.reply_text(welcome_message)
        self.logger.info(f"Start command received from user {user_id} (@{username})")
        
        # Log new user interaction for security monitoring
        security_logger.info(f"New user interaction: user_id={user_id}, username={username}, command=start")
    
    async def help_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """
        Handle /help command with usage instructions.
        
        Args:
            update: Telegram update object
            context: Bot context
        """
        user_id = update.effective_user.id
        username = update.effective_user.username or "unknown"
        
        # Get all available commands from loaded modules
        commands = self.plugin_manager.get_available_commands()
        
        # Build dynamic command list
        command_list = []
        for cmd in commands:
            aliases_text = f" or /{'/'.join(cmd.aliases)}" if cmd.aliases else ""
            command_list.append(f"🔹 /{cmd.name}{aliases_text}\n   • {cmd.description}")
        
        commands_text = "\n\n".join(command_list) if command_list else "No plugin commands available"
        
        help_message = (
            "📚 Monoes CRM Service Documentation\n\n"
            "🛠️ Core Commands:\n\n"
            "❓ /help\n"
            "   • Complete service documentation\n"
            "   • Feature overview and usage guide\n\n"
            "🏠 /start\n"
            "   • Welcome message and service overview\n"
            "   • Quick start guide\n\n"
            "🔧 Module Commands:\n\n"
            f"{commands_text}\n\n"
            "📊 Current Monitoring Setup:\n"
            f"🌐 Website: {self.config.website_url}\n"
            f"⚡ Monitoring: Active 24/7\n"
            f"📈 Analytics: Real-time performance data\n\n"
            "💼 Monoes CRM - Optimizing your business operations!"
        )
        
        await update.message.reply_text(help_message)
        self.logger.info(f"Help command received from user {user_id} (@{username})")
    
    async def command_router(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """
        Route commands to appropriate plugin modules.
        
        Args:
            update: Telegram update object
            context: Bot context
        """
        if not update.message or not update.message.text:
            return
        
        # Extract command name (remove leading /)
        command_text = update.message.text.strip()
        if not command_text.startswith('/'):
            return
        
        command = command_text[1:].split()[0].lower()
        
        # Try to route to plugin
        if not await self.plugin_manager.route_command(command, update, context):
            # Command not found, send suggestion
            await self.unknown_command_handler(update, context, command)
    
    async def unknown_command_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE, command: str) -> None:
        """
        Handle unknown commands with suggestions.
        
        Args:
            update: Telegram update object
            context: Bot context
            command: The unknown command that was attempted
        """
        user_id = update.effective_user.id
        username = update.effective_user.username or "unknown"
        
        # Get available commands for suggestions
        commands = self.plugin_manager.get_available_commands()
        command_names = [f"/{cmd.name}" for cmd in commands]
        
        suggestion_message = (
            f"🤔 Unknown command: /{command}\n\n"
            "Here are the available commands:\n\n"
            "🏠 /start - Welcome message\n"
            "❓ /help - Show detailed help\n"
        )
        
        if command_names:
            suggestion_message += f"🔧 {', '.join(command_names)}\n\n"
        
        suggestion_message += "Try /help for more information!"
        
        await update.message.reply_text(suggestion_message)
        self.logger.info(f"Unknown command /{command} from user {user_id} (@{username})")
    
    async def message_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """
        Handle non-command messages with suggestions.
        
        Args:
            update: Telegram update object
            context: Bot context
        """
        user_id = update.effective_user.id
        username = update.effective_user.username or "unknown"
        message_text = update.message.text or ""
        
        # Get available commands for suggestions
        commands = self.plugin_manager.get_available_commands()
        command_names = [f"/{cmd.name}" for cmd in commands]
        
        suggestion_message = (
            "🤔 I didn't understand that message.\n\n"
            "Here are the available commands:\n\n"
            "🏠 /start - Welcome message\n"
            "❓ /help - Show detailed help\n"
        )
        
        if command_names:
            suggestion_message += f"🔧 {', '.join(command_names)}\n\n"
        
        suggestion_message += "Try /help for more information!"
        
        await update.message.reply_text(suggestion_message)
        self.logger.info(f"Non-command message received from user {user_id} (@{username}): {message_text[:50]}...")
        
        # Log potential suspicious activity if message contains unusual patterns
        if len(message_text) > 1000 or any(pattern in message_text.lower() for pattern in ['script', 'eval', 'exec', 'import']):
            security_logger.warning(f"Suspicious message received: user_id={user_id}, username={username}, length={len(message_text)}")
    
    async def initialize_plugins(self) -> None:
        """Initialize all plugins."""
        try:
            await self.plugin_manager.load_plugins()
            self.logger.info("All plugins initialized successfully")
        except Exception as e:
            self.logger.error(f"Failed to initialize plugins: {str(e)}")
            raise
    
    async def cleanup(self) -> None:
        """Clean up resources when shutting down."""
        await self.plugin_manager.cleanup_all()
    
    def run(self) -> None:
        """Start the bot and begin polling for messages with graceful shutdown handling."""
        self.logger.info("Starting Telegram bot...")
        
        # Set up graceful shutdown handling
        def signal_handler(signum, frame):
            """Handle shutdown signals gracefully."""
            signal_name = signal.Signals(signum).name
            self.logger.info(f"Received {signal_name} signal, initiating graceful shutdown...")
            
            # Stop the application gracefully
            if hasattr(self.application, 'stop_running'):
                self.application.stop_running()
        
        # Register signal handlers for graceful shutdown
        signal.signal(signal.SIGINT, signal_handler)   # Ctrl+C
        signal.signal(signal.SIGTERM, signal_handler)  # Termination signal
        
        # Add initialization and cleanup handlers
        async def post_init(application):
            self.logger.info("Initializing plugins...")
            await self.initialize_plugins()
            self.logger.info("Bot initialization completed")
        
        async def post_stop(application):
            self.logger.info("Performing cleanup operations...")
            await self.cleanup()
            self.logger.info("Cleanup completed")
        
        self.application.post_init = post_init
        self.application.post_stop = post_stop
        
        try:
            self.application.run_polling()
        except KeyboardInterrupt:
            self.logger.info("Bot stopped by user interrupt")
        except Exception as e:
            self.logger.error(f"Bot stopped due to error: {e}")
            raise