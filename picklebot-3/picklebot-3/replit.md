# Picklebot - Discord Bot with Flexible API Integration

## Project Overview
Picklebot is a Discord bot with comprehensive server management capabilities and a flexible API integration system that allows users to connect to any API without hardcoding specific services.

**Bot Username:** picklebot#4031  
**Bot Age/Personality:** 10 years old, casual tone, uses lowercase  
**Family:** Created by pickels_fox (dad), frost_pine246 (mom)

## Current Features

### 1. Flexible API System
- **Add any API** without code changes
- Support for GET, POST, PUT, DELETE methods
- Multiple authentication types: Bearer token, API key header, custom headers
- Secure API key management via environment variables
- Parameter substitution for dynamic URLs
- Admin-only API configuration management

### 2. Discord Server Management
- Role management (create, add, remove)
- User moderation (kick, ban, timeout)
- Channel management (lock, unlock, slowmode)
- Permission management
- Invite creation
- Webhook management
- Audit log viewing
- Member listing and search

### 3. Message Management
- Message deletion (with configurable count)
- Message editing
- Emoji reactions
- Thread creation
- Media sending from URLs

### 4. Web Server (Optional)
- Flask server for status monitoring (disabled by default)
- Enable with `ENABLE_WEB_SERVER=true` environment variable
- Runs on port 5000 when enabled
- Status page at `/`, health check at `/health`
- Not required for Pella hosting (Pella provides native uptime)

## Project Architecture

### Core Files
- **main.py** - Entry point for the bot (optimized for Pella hosting)
- **bot.py** - Main bot implementation with all features
- **templates/index.html** - Web server status page (optional)
- **api_configs.json** - Stores API configurations (created at runtime, not sensitive data)
- **API_GUIDE.md** - User guide for API integration
- **PELLA_SETUP.md** - Deployment guide for Pella hosting
- **pyproject.toml** - Python dependencies

### Key Dependencies
- discord.py - Discord bot framework
- aiohttp - Async HTTP client for API calls
- Flask - Web server for status monitoring
- json - API configuration storage

## API Integration System

### How It Works
1. Admins save API configurations with name, URL, method, and auth details
2. API keys are stored in Replit Secrets (environment variables)
3. Non-sensitive config (URL, method, headers) saved to api_configs.json
4. Users call APIs by name, bot makes the request and returns results
5. Support for parameter substitution in URLs using {param} placeholders

### Security Features
- Admin-only API configuration
- API keys in environment variables only
- HTTPS-only URLs for media
- 30-second timeout on API calls
- Response truncation to prevent spam
- Permission checks on all commands

## User Preferences

### Bot Behavior
- Responds when mentioned or in DMs
- Reacts to images with 😍 emoji
- Uses casual, friendly tone
- Shows API responses directly in Discord
- Provides helpful error messages

### Code Style
- Async/await for all Discord and HTTP operations
- Clear error handling with try/except blocks
- Descriptive function names and comments
- Separation of concerns (API, Discord commands, utilities)

## Recent Changes

### Nov 20, 2025 - Pella Hosting Compatibility
#### Modified
- Made Flask web server optional via `ENABLE_WEB_SERVER` environment variable
- Web server now disabled by default (Pella doesn't need uptime pinging)
- Created `main.py` as clean entry point for Pella hosting
- Updated workflow to use `python main.py` command
- Added `load_api_configs()` call to main entry point

#### Added
- `PELLA_SETUP.md` - Comprehensive deployment guide for Pella hosting
- Environment variable control for web server enabling
- Informative startup messages showing server status

### Nov 17, 2025 - Flexible API System

### Added
- Complete API integration system with flexible configuration
- Support for multiple HTTP methods (GET, POST, PUT, DELETE)
- Multiple authentication types (Bearer, API key, custom header)
- Parameter substitution for dynamic API calls
- API management commands (save, delete, list, call)
- Comprehensive API documentation (API_GUIDE.md)

### Removed
- Hardcoded Gemini API integration
- Hardcoded Puter.js integration
- AI response generation (switched to simple preset responses)
- GEMINI_API_KEY requirement

### Fixed
- Cleaned up orphaned code from previous API integrations
- Removed IndentationError issues
- Fixed imports (added BytesIO, aiohttp, json)

## Configuration

### Required Environment Variables
- `DISCORD_BOT_TOKEN` - Discord bot authentication token

### Optional Environment Variables
- `ENABLE_WEB_SERVER` - Set to `true` to enable Flask dashboard (default: `false`)
- `DASHBOARD_PASSWORD` - Password for web dashboard (required if web server enabled)
- Any API keys your configured APIs need (e.g., `GROQ_API_KEY`, `PIXABAY_API_KEY`)

### Workflow
- **discord-bot** - Runs main.py, starts Discord bot (Flask server optional)

## Usage Examples

### API Commands
```
@picklebot api help
@picklebot api list
@picklebot api save jokes https://official-joke-api.appspot.com/random_joke
@picklebot api call jokes
@picklebot api delete jokes
```

### Server Management
```
@picklebot create role Moderator
@picklebot kick username
@picklebot lock channel
@picklebot create invite
```

## Development Notes

### Design Decisions
1. **Flexible API system over hardcoded integrations** - Allows users to integrate any API without code changes
2. **Security first** - API keys in environment, admin-only config, HTTPS required
3. **Simple responses** - Removed AI to focus on API flexibility and server management
4. **Comprehensive permissions** - All Discord operations check user permissions

### Future Considerations
- Add API response formatting options
- Support for request body templates in POST/PUT
- API usage statistics/logging
- Rate limiting per API
- Scheduled API calls
- API response caching

## Status
✅ Bot is online and functional  
✅ Compatible with Pella Discord bot hosting  
✅ Flask web server optional (disabled by default)  
✅ API system fully operational  
✅ All Discord management features working  
✅ No LSP errors

## Hosting Options
- **Replit**: Use `ENABLE_WEB_SERVER=true` for uptime monitoring
- **Pella**: Web server not needed, deploy directly from GitHub
- See `PELLA_SETUP.md` for detailed Pella deployment instructions
