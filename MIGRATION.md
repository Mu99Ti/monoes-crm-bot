# Migration Guide: Modular Structure

The Monoes CRM Telegram Bot has been refactored from a single-file structure to a modular architecture for better maintainability and extensibility.

## What Changed

### Old Structure (Single File)
```
bot.py  # Everything in one file (~1000+ lines)
```

### New Structure (Modular)
```
main.py                    # New entry point
src/
├── core/                  # Core components
│   ├── config.py         # Configuration (was in bot.py)
│   ├── models.py         # Data models (was in bot.py)
│   ├── base_module.py    # Plugin interface (new)
│   ├── plugin_manager.py # Plugin system (new)
│   └── telegram_bot.py   # Main bot class (refactored from bot.py)
├── modules/               # Feature modules
│   └── health_monitor.py # Website monitoring (was in bot.py)
└── utils/                 # Utilities
    ├── logging.py        # Logging setup (was in bot.py)
    ├── website_checker.py # HTTP checking (was in bot.py)
    └── response_formatter.py # Message formatting (was in bot.py)
```

## Migration Steps

### For Users

1. **Use the new entry point:**
   ```bash
   # Old way
   python bot.py
   
   # New way
   python main.py
   ```

2. **Configuration remains the same:**
   - Same `.env` file format
   - Same environment variables
   - Same bot token and website URL

### For Developers

1. **Import paths have changed:**
   ```python
   # Old imports (from bot.py)
   from bot import BotConfig, WebsiteChecker
   
   # New imports (modular)
   from src.core.config import BotConfig
   from src.utils.website_checker import WebsiteChecker
   ```

2. **Adding new features is now easier:**
   - Create new modules in `src/modules/`
   - Inherit from `BaseModule`
   - Register with `PluginManager`

## Benefits of New Structure

### ✅ Maintainability
- **Separation of Concerns**: Each component has a single responsibility
- **Smaller Files**: Easier to navigate and understand
- **Clear Dependencies**: Import relationships are explicit

### ✅ Extensibility
- **Plugin Architecture**: Easy to add new CRM features
- **Modular Design**: Components can be developed independently
- **Future-Ready**: Prepared for customer management, lead tracking, etc.

### ✅ Testing
- **Unit Testing**: Each component can be tested in isolation
- **Mock Dependencies**: Easier to mock specific components
- **Test Organization**: Tests mirror the source structure

### ✅ Collaboration
- **Team Development**: Multiple developers can work on different modules
- **Code Reviews**: Smaller, focused changes
- **Version Control**: Better git history and conflict resolution

## Backward Compatibility

- **bot.py still works**: Redirects to new `main.py`
- **Same functionality**: All existing features preserved
- **Same configuration**: No changes to `.env` or setup
- **Gradual migration**: Old file will be removed in future versions

## New Features Enabled

The modular structure enables easy addition of:

1. **Customer Module**: Customer lookup and management
2. **Lead Module**: Lead tracking and assignment
3. **Team Module**: Performance dashboards
4. **AI Module**: Natural language processing
5. **Notification Module**: Smart alerts and reminders

## Example: Adding a New Module

```python
# src/modules/customer.py
from src.core.base_module import BaseModule

class CustomerModule(BaseModule):
    @property
    def name(self) -> str:
        return "Customer"
    
    async def initialize(self) -> bool:
        self.register_command("customer", self.handle_customer, "Look up customer info")
        return True
    
    async def handle_customer(self, update, context):
        await update.message.reply_text("Customer lookup feature coming soon!")
```

Then register it in `src/core/plugin_manager.py`:
```python
from ..modules.customer import CustomerModule

# In load_plugins method:
customer_module = CustomerModule(self.config)
await self.register_module(customer_module)
```

## Questions?

If you have any questions about the migration or new structure:
1. Check the README.md for detailed documentation
2. Look at existing modules for examples
3. Create an issue for specific questions