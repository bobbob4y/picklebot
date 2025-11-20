# Picklebot API Integration Guide

Your bot can now use **ANY API** you want! Here's how to set it up and use it.

## Quick Start

### 1. List Available APIs
```
@picklebot api list
```

### 2. Get Help
```
@picklebot api help
```

## Adding APIs

### Simple GET Request (No Authentication)
```
@picklebot api save jokes https://official-joke-api.appspot.com/random_joke
```

### API with Authentication
For APIs that need an API key, first add your key to the Replit Secrets:
1. Go to Secrets (lock icon in left sidebar)
2. Add your API key (e.g., `OPENAI_API_KEY`, `WEATHER_API_KEY`, etc.)
3. Then save the API config:

```
@picklebot api save weather https://api.openweathermap.org/data/2.5/weather key_env=WEATHER_API_KEY
```

### POST Request with Authentication
```
@picklebot api save chatgpt https://api.openai.com/v1/chat/completions method=POST key_env=OPENAI_API_KEY
```

## Calling APIs

### Basic Call
```
@picklebot api call jokes
```

### Call with Parameters (for APIs with {placeholders})
If your URL has placeholders like `https://api.example.com/{city}`, you can pass parameters:
```
@picklebot api call weather city=London
```

## Authentication Types

The bot supports different authentication methods:

### Bearer Token (Default)
```
key_env=YOUR_API_KEY
```
Sends: `Authorization: Bearer YOUR_API_KEY`

### API Key Header
```
key_env=YOUR_API_KEY auth_type=api_key
```
Sends: `X-API-Key: YOUR_API_KEY`

### Custom Header
```
key_env=YOUR_API_KEY auth_type=header auth_header=Custom-Auth
```
Sends: `Custom-Auth: YOUR_API_KEY`

## Managing APIs

### Delete an API
```
@picklebot api delete weather
```

### View All APIs
```
@picklebot api list
```

## Examples

### Example 1: Random Joke API (Free, No Auth)
```
@picklebot api save jokes https://official-joke-api.appspot.com/random_joke
@picklebot api call jokes
```

### Example 2: Cat Facts API (Free, No Auth)
```
@picklebot api save catfacts https://catfact.ninja/fact
@picklebot api call catfacts
```

### Example 3: OpenAI ChatGPT (Requires API Key)
1. Add `OPENAI_API_KEY` to Replit Secrets
2. Save the API:
```
@picklebot api save chatgpt https://api.openai.com/v1/chat/completions method=POST key_env=OPENAI_API_KEY
```
3. Call it:
```
@picklebot api call chatgpt
```

### Example 4: Weather API (Requires API Key)
1. Add `WEATHER_API_KEY` to Replit Secrets
2. Save with parameters:
```
@picklebot api save weather https://api.openweathermap.org/data/2.5/weather?q={city}&appid={key}
```
3. Call it:
```
@picklebot api call weather city=London
```

## Supported HTTP Methods
- GET (default)
- POST
- PUT
- DELETE

## Security Features
- Only server admins can save/delete APIs
- API keys are stored in Replit Secrets (environment variables), never in the config file
- Only HTTPS URLs are supported
- 30 second timeout on all API calls
- Response limited to 1800 characters in Discord (prevents spam)

## Tips
- Test your APIs with simple tools first to make sure they work
- Use descriptive names for your APIs
- Keep your API keys in Replit Secrets, never share them
- The bot will show the API response in Discord (first 1800 characters)
- Parameters in URLs use `{param}` format and are replaced when you call the API

## Need Help?
Just ask picklebot:
```
@picklebot api help
```
