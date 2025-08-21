# Monoes CRM Telegram Bot

A comprehensive Telegram bot assistant for CRM operations, starting with service health monitoring and designed for future expansion into customer management, lead tracking, and AI-powered interactions.

## Features

### Current Features
- 🔍 **Website Health Monitoring**: Real-time availability checking with detailed status reports
- 🏗️ **Modular Plugin Architecture**: Extensible system for adding new CRM features
- 🔒 **Security Logging**: Comprehensive audit trails and security event monitoring
- ⚡ **Async Performance**: Concurrent request handling for multiple users
- 🛡️ **Error Handling**: Graceful degradation and user-friendly error messages

### Planned Features (Roadmap)
- 👥 **Customer Management**: Quick customer lookup and interaction history
- 📈 **Lead Management**: Lead tracking, assignment, and status updates
- 📊 **Team Performance**: Manager dashboards and performance metrics
- 🔔 **Smart Notifications**: Automated alerts for leads, actions, and deadlines
- 🤖 **AI Assistant**: Natural language queries and intelligent suggestions

## Project Structure

```
├── main.py                 # Main entry point
├── src/
│   ├── core/              # Core bot components
│   │   ├── config.py      # Configuration management
│   │   ├── models.py      # Data models
│   │   ├── base_module.py # Base module interface
│   │   ├── plugin_manager.py # Plugin system
│   │   └── telegram_bot.py   # Main bot class
│   ├── modules/           # Feature modules
│   │   └── health_monitor.py # Website monitoring module
│   └── utils/             # Utility functions
│       ├── logging.py     # Logging configuration
│       ├── website_checker.py # HTTP checking utilities
│       └── response_formatter.py # Message formatting
├── tests/                 # Test suite
└── requirements.txt       # Python dependencies
```

## Installation

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd monoes-crm-bot
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure environment variables**
   
   Create a `.env` file in the project root:
   ```env
   BOT_TOKEN=your_telegram_bot_token_here
   WEBSITE_URL=https://your-website-to-monitor.com
   REQUEST_TIMEOUT=10
   MAX_CONCURRENT_CHECKS=5
   ```

4. **Run the bot**
   ```bash
   python main.py
   ```

## Configuration

### Required Environment Variables

- `BOT_TOKEN`: Your Telegram bot token from [@BotFather](https://t.me/botfather)
- `WEBSITE_URL`: The website URL to monitor for health checks

### Optional Environment Variables

- `REQUEST_TIMEOUT`: HTTP request timeout in seconds (default: 10)
- `MAX_CONCURRENT_CHECKS`: Maximum concurrent health checks (default: 5)

## Usage

### Available Commands

- `/start` - Welcome message and feature overview
- `/help` - Complete documentation and command list
- `/status` or `/check` - Check website availability and performance

### Example Interactions

```
User: /status
Bot: 🔄 Checking website availability...
Bot: ✅ Website is available!
     🌐 URL: https://example.com
     📊 Status: 200 OK
     ⏱️ Response time: 0.45s
```

## Development

### Adding New Modules

1. **Create a new module** in `src/modules/`
2. **Inherit from BaseModule** and implement required methods
3. **Register commands** in the `initialize()` method
4. **Add to plugin manager** in `src/core/plugin_manager.py`

Example module structure:
```python
from src.core.base_module import BaseModule

class MyModule(BaseModule):
    @property
    def name(self) -> str:
        return "MyModule"
    
    @property
    def version(self) -> str:
        return "1.0.0"
    
    @property
    def description(self) -> str:
        return "Description of my module"
    
    async def initialize(self) -> bool:
        self.register_command("mycommand", self.handle_command, "Command description")
        return True
    
    async def cleanup(self) -> None:
        # Clean up resources
        pass
    
    async def handle_command(self, update, context):
        # Handle the command
        pass
```

### Running Tests

```bash
# Run all tests
python -m pytest

# Run specific test file
python -m pytest tests/test_health_monitor.py

# Run with coverage
python -m pytest --cov=src
```

## Architecture

### Plugin System

The bot uses a modular plugin architecture that allows for easy extension:

- **BaseModule**: Abstract base class for all feature modules
- **PluginManager**: Handles module loading, command routing, and lifecycle management
- **Command Registration**: Dynamic command registration with aliases and help text
- **Isolated Execution**: Each module runs independently with proper error handling

### Security Features

- **Input Validation**: All user inputs are validated and sanitized
- **Security Logging**: Comprehensive audit trails for security events
- **Rate Limiting**: Built-in protection against abuse
- **Error Sanitization**: Internal errors are logged but not exposed to users

### Performance

- **Async Architecture**: Non-blocking operations for concurrent user handling
- **Connection Pooling**: Efficient HTTP connection management
- **Resource Management**: Proper cleanup and resource lifecycle management
- **Graceful Shutdown**: Clean shutdown handling with resource cleanup

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Support

For support and questions:
- Create an issue in the repository
- Contact the development team
- Check the documentation in `/docs`