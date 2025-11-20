import discord
import os
import re
import json
import aiohttp
from io import BytesIO
from threading import Thread
from flask import Flask, render_template, jsonify, request, session, redirect, url_for
from functools import wraps
import threading

# Load tokens from environment variables
DISCORD_TOKEN = os.environ.get("DISCORD_BOT_TOKEN")
GROQ_API_KEY = os.environ.get("GROQ_API_KEY")
PIXABAY_API_KEY = os.environ.get("PIXABAY_API_KEY")
PIXABAY_VIDEO_API_KEY = os.environ.get("PIXABAY_VIDEO_API_KEY")

# Web server control (disabled by default for Pella hosting)
ENABLE_WEB_SERVER = os.environ.get("ENABLE_WEB_SERVER", "false").lower() == "true"

# Store conversation history per server (guild_id as key)
conversation_histories = {}

# Store hidden messages (set of message IDs in format "context_key:index")
hidden_messages = set()

# Thread locks for thread-safe access
conversation_lock = threading.Lock()
hidden_messages_lock = threading.Lock()

# Store bot's sent messages for deletion
bot_messages = []
MAX_STORED_MESSAGES = 100

# Store recent messages for reply/thread features
recent_messages = {}
MAX_STORED_RECENT = 50

# Store API configurations (name -> {url, method, headers})
# Only stores non-sensitive config. API keys come from environment variables.
api_configs = {}
API_CONFIG_FILE = "api_configs.json"

# Channel ID for forwarding messages
FORWARD_CHANNEL_ID = 1423083872681459792

# Load saved API configs
def load_api_configs():
    global api_configs
    try:
        if os.path.exists(API_CONFIG_FILE):
            with open(API_CONFIG_FILE, 'r') as f:
                api_configs = json.load(f)
            print(f"Loaded {len(api_configs)} API configurations")
    except Exception as e:
        print(f"Error loading API configs: {e}")
        api_configs = {}

def save_api_configs():
    try:
        with open(API_CONFIG_FILE, 'w') as f:
            json.dump(api_configs, f, indent=2)
    except Exception as e:
        print(f"Error saving API configs: {e}")

# Set up Flask web server for UptimeRobot
app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", os.urandom(24))

# Simple password protection for dashboard
DASHBOARD_PASSWORD = os.environ.get("DASHBOARD_PASSWORD")
if not DASHBOARD_PASSWORD:
    print("WARNING: DASHBOARD_PASSWORD not set. Dashboard will be disabled for security.")
    DASHBOARD_ENABLED = False
else:
    DASHBOARD_ENABLED = True

def require_auth(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('authenticated'):
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

@app.route('/')
def home():
    return render_template('index.html')

@app.route('/health')
def health():
    return {"status": "ok", "bot": "online"}, 200

@app.route('/login', methods=['GET', 'POST'])
def login():
    if not DASHBOARD_ENABLED:
        return "Dashboard is disabled. Set DASHBOARD_PASSWORD environment variable to enable.", 403
    if request.method == 'POST':
        password = request.form.get('password')
        if password == DASHBOARD_PASSWORD:
            session['authenticated'] = True
            return redirect(url_for('dashboard'))
        return render_template('login.html', error='Invalid password')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.pop('authenticated', None)
    return redirect(url_for('login'))

@app.route('/dashboard')
@require_auth
def dashboard():
    if not DASHBOARD_ENABLED:
        return "Dashboard is disabled. Set DASHBOARD_PASSWORD environment variable to enable.", 403
    return render_template('dashboard.html')

@app.route('/api/conversations')
@require_auth
def get_conversations():
    if not DASHBOARD_ENABLED:
        return jsonify({'error': 'Dashboard is disabled'}), 403
    """API endpoint to get all conversation data"""
    conversations_data = {}
    total_hidden = 0
    
    with conversation_lock:
        with hidden_messages_lock:
            for context_key, messages in conversation_histories.items():
                conversations_data[context_key] = []
                for idx, msg in enumerate(messages):
                    msg_id = f"{context_key}:{idx}"
                    if msg_id not in hidden_messages:
                        conversations_data[context_key].append({
                            'id': msg_id,
                            'role': msg.get('role', 'unknown'),
                            'content': msg.get('content', '')
                        })
                    else:
                        total_hidden += 1
    
    return jsonify({
        'conversations': conversations_data,
        'hidden_count': total_hidden
    })

@app.route('/api/hide_message', methods=['POST'])
@require_auth
def hide_message():
    """API endpoint to hide a message"""
    if not DASHBOARD_ENABLED:
        return jsonify({'error': 'Dashboard is disabled'}), 403
    data = request.get_json()
    message_id = data.get('message_id')
    if message_id:
        with hidden_messages_lock:
            hidden_messages.add(message_id)
        return jsonify({'success': True})
    return jsonify({'success': False, 'error': 'No message_id provided'}), 400

def run_flask():
    app.run(host='0.0.0.0', port=5000)

def keep_alive():
    """Start Flask web server in a separate thread (optional for UptimeRobot/Replit)"""
    if ENABLE_WEB_SERVER:
        t = Thread(target=run_flask)
        t.start()
        print("Web server started on http://0.0.0.0:5000")
    else:
        print("Web server disabled (set ENABLE_WEB_SERVER=true to enable)")

# Set up Discord intents with full permissions
intents = discord.Intents.all()

client = discord.Client(intents=intents)

# Helper functions for Discord actions
async def create_role(guild, role_name, requester, color=None):
    """Create a new role in the server"""
    try:
        # Check if requester has manage_roles permission
        if not requester.guild_permissions.manage_roles:
            return "sorry, you need manage roles permission to do that"

        if color:
            # Convert hex color to discord.Color
            color_value = discord.Color(int(color.replace('#', ''), 16))
            role = await guild.create_role(name=role_name, color=color_value)
        else:
            role = await guild.create_role(name=role_name)
        return f"✅ created role {role.name}"
    except Exception as e:
        return f"❌ couldn't create role: {str(e)}"

async def kick_user(guild, member_name, requester, reason=None):
    """Kick a user from the server"""
    try:
        # Check if requester has kick_members permission
        if not requester.guild_permissions.kick_members:
            return "sorry, you need kick members permission to do that"

        # Find member by name or display name
        member = discord.utils.find(lambda m: member_name.lower() in m.name.lower() or member_name.lower() in m.display_name.lower(), guild.members)
        if member:
            await member.kick(reason=reason)
            return f"✅ kicked {member.display_name}"
        else:
            return f"❌ couldn't find user {member_name}"
    except Exception as e:
        return f"❌ couldn't kick: {str(e)}"

async def ban_user(guild, member_name, requester, reason=None):
    """Ban a user from the server"""
    try:
        # Check if requester has ban_members permission
        if not requester.guild_permissions.ban_members:
            return "sorry, you need ban members permission to do that"

        # Find member by name or display name
        member = discord.utils.find(lambda m: member_name.lower() in m.name.lower() or member_name.lower() in m.display_name.lower(), guild.members)
        if member:
            await member.ban(reason=reason)
            return f"✅ banned {member.display_name}"
        else:
            return f"❌ couldn't find user {member_name}"
    except Exception as e:
        return f"❌ couldn't ban: {str(e)}"

async def add_role_to_user(guild, member_name, role_name, requester):
    """Add a role to a user"""
    try:
        if not requester.guild_permissions.manage_roles:
            return "sorry, you need manage roles permission to do that"

        # Try exact match first, then case-insensitive, then partial
        member = None
        member_name_lower = member_name.lower().strip()
        
        # Exact match
        member = discord.utils.get(guild.members, name=member_name)
        if not member:
            member = discord.utils.get(guild.members, display_name=member_name)
        # Case-insensitive match
        if not member:
            member = discord.utils.find(lambda m: m.name.lower() == member_name_lower or m.display_name.lower() == member_name_lower, guild.members)
        # Partial match as last resort
        if not member:
            member = discord.utils.find(lambda m: member_name_lower in m.name.lower() or member_name_lower in m.display_name.lower(), guild.members)
        
        if not member:
            return f"❌ couldn't find user '{member_name}'"

        # Try exact match first, then case-insensitive, then partial
        role = None
        role_name_lower = role_name.lower().strip()
        
        # Exact match
        role = discord.utils.get(guild.roles, name=role_name)
        # Case-insensitive match
        if not role:
            role = discord.utils.find(lambda r: r.name.lower() == role_name_lower, guild.roles)
        # Partial match as last resort
        if not role:
            role = discord.utils.find(lambda r: role_name_lower in r.name.lower(), guild.roles)
        
        if not role:
            return f"❌ couldn't find role '{role_name}'"

        if role in member.roles:
            return f"❌ {member.display_name} already has the role {role.name}"

        await member.add_roles(role)
        return f"✅ added {role.name} to {member.display_name}"
    except Exception as e:
        return f"❌ couldn't add role: {str(e)}"

async def remove_role_from_user(guild, member_name, role_name, requester):
    """Remove a role from a user"""
    try:
        if not requester.guild_permissions.manage_roles:
            return "sorry, you need manage roles permission to do that"

        # Try exact match first, then case-insensitive, then partial
        member = None
        member_name_lower = member_name.lower().strip()
        
        # Exact match
        member = discord.utils.get(guild.members, name=member_name)
        if not member:
            member = discord.utils.get(guild.members, display_name=member_name)
        # Case-insensitive match
        if not member:
            member = discord.utils.find(lambda m: m.name.lower() == member_name_lower or m.display_name.lower() == member_name_lower, guild.members)
        # Partial match as last resort
        if not member:
            member = discord.utils.find(lambda m: member_name_lower in m.name.lower() or member_name_lower in m.display_name.lower(), guild.members)
        
        if not member:
            return f"❌ couldn't find user '{member_name}'"

        # Try exact match first, then case-insensitive, then partial
        role = None
        role_name_lower = role_name.lower().strip()
        
        # Exact match
        role = discord.utils.get(guild.roles, name=role_name)
        # Case-insensitive match
        if not role:
            role = discord.utils.find(lambda r: r.name.lower() == role_name_lower, guild.roles)
        # Partial match as last resort
        if not role:
            role = discord.utils.find(lambda r: role_name_lower in r.name.lower(), guild.roles)
        
        if not role:
            return f"❌ couldn't find role '{role_name}'"

        if role not in member.roles:
            return f"❌ {member.display_name} doesn't have the role {role.name}"

        await member.remove_roles(role)
        return f"✅ removed {role.name} from {member.display_name}"
    except Exception as e:
        return f"❌ couldn't remove role: {str(e)}"

async def change_nickname(guild, member_name, new_nickname, requester):
    """Change a user's nickname"""
    try:
        if not requester.guild_permissions.manage_nicknames:
            return "sorry, you need manage nicknames permission to do that"

        # Try exact match first, then case-insensitive, then partial
        member = None
        member_name_lower = member_name.lower().strip()
        
        # Exact match
        member = discord.utils.get(guild.members, name=member_name)
        if not member:
            member = discord.utils.get(guild.members, display_name=member_name)
        # Case-insensitive match
        if not member:
            member = discord.utils.find(lambda m: m.name.lower() == member_name_lower or m.display_name.lower() == member_name_lower, guild.members)
        # Partial match as last resort
        if not member:
            member = discord.utils.find(lambda m: member_name_lower in m.name.lower() or member_name_lower in m.display_name.lower(), guild.members)
        
        if not member:
            return f"❌ couldn't find user '{member_name}'"

        await member.edit(nick=new_nickname)
        return f"✅ changed {member.display_name}'s nickname to {new_nickname}"
    except Exception as e:
        return f"❌ couldn't change nickname: {str(e)}"

async def create_invite_link(channel, requester):
    """Create an invite link for the server"""
    try:
        if not requester.guild_permissions.create_instant_invite:
            return "sorry, you need create invite permission to do that"

        invite = await channel.create_invite(max_age=0, max_uses=0)
        return f"✅ here's the invite link: {invite.url}"
    except Exception as e:
        return f"❌ couldn't create invite: {str(e)}"

async def search_internet(query):
    """Search the internet using DuckDuckGo API"""
    try:
        # Use DuckDuckGo Instant Answer API (free, no auth needed)
        search_url = f"https://api.duckduckgo.com/?q={query}&format=json&no_html=1&skip_disambig=1"
        
        async with aiohttp.ClientSession() as session:
            async with session.get(search_url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                if resp.status != 200:
                    return f"❌ couldn't search (status {resp.status})"
                
                data = await resp.json()
                
                # Extract relevant information
                result_parts = []
                
                if data.get('AbstractText'):
                    result_parts.append(f"**{data.get('Heading', 'Result')}**")
                    result_parts.append(data['AbstractText'][:500])
                    if data.get('AbstractURL'):
                        result_parts.append(f"🔗 {data['AbstractURL']}")
                
                elif data.get('RelatedTopics') and len(data['RelatedTopics']) > 0:
                    result_parts.append(f"**Search results for: {query}**")
                    for i, topic in enumerate(data['RelatedTopics'][:3]):
                        if isinstance(topic, dict) and topic.get('Text'):
                            result_parts.append(f"\n{i+1}. {topic['Text'][:200]}")
                            if topic.get('FirstURL'):
                                result_parts.append(f"   🔗 {topic['FirstURL']}")
                
                if result_parts:
                    return "\n".join(result_parts)
                else:
                    return f"couldn't find good results for '{query}' :< try being more specific!"
                    
    except aiohttp.ClientError as e:
        return f"❌ search failed: network error - {str(e)}"
    except Exception as e:
        return f"❌ search failed: {str(e)}"

async def search_and_send_image(channel, search_query):
    """Search for and send an image using Pixabay"""
    try:
        if not PIXABAY_API_KEY:
            return "❌ pixabay api key not set. ask the bot owner to add PIXABAY_API_KEY to secrets"
        
        # Search for image using Pixabay
        url = "https://pixabay.com/api/"
        params = {
            'key': PIXABAY_API_KEY,
            'q': search_query,
            'image_type': 'photo',
            'per_page': 3,
            'safesearch': 'true'
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                if resp.status != 200:
                    return f"❌ couldn't search for image (status {resp.status})"
                
                data = await resp.json()
                if 'hits' not in data or len(data['hits']) == 0:
                    return f"couldn't find images for '{search_query}' :< try something else!"
                
                # Get the first image URL
                hit = data['hits'][0]
                image_url = hit.get('largeImageURL') or hit.get('webformatURL')
                
                if not image_url:
                    return "❌ couldn't get image url"
                
                # Download and send the image
                async with session.get(image_url, timeout=aiohttp.ClientTimeout(total=15)) as img_resp:
                    if img_resp.status != 200:
                        return f"❌ couldn't download image (status {img_resp.status})"
                    
                    img_data = await img_resp.read()
                    
                    if len(img_data) == 0:
                        return "❌ received empty image data"
                    
                    # Send the image
                    file_obj = discord.File(fp=BytesIO(img_data), filename=f"{search_query.replace(' ', '_')[:50]}.jpg")
                    await channel.send(file=file_obj)
                    return "✅ found and sent image"
                    
    except aiohttp.ClientError as e:
        return f"❌ couldn't search for image: network error - {str(e)}"
    except discord.HTTPException as e:
        return f"❌ couldn't send image to discord: {str(e)}"
    except Exception as e:
        return f"❌ couldn't find image: {str(e)}"

async def send_media_from_url(channel, url):
    """Fetch and send an image or video from a URL"""
    try:
        # Validate URL scheme
        if not url.startswith('https://'):
            return "❌ only https URLs are allowed for security"

        # Set size limit to 8MB
        MAX_SIZE = 8 * 1024 * 1024

        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                if resp.status != 200:
                    return f"❌ couldn't fetch media (status {resp.status})"

                # Check content length
                content_length = resp.headers.get('Content-Length')
                if content_length and int(content_length) > MAX_SIZE:
                    return "❌ file too large (max 8MB)"

                # Check content type
                content_type = resp.headers.get('Content-Type', '')
                if not (content_type.startswith('image/') or content_type.startswith('video/')):
                    return "❌ URL must point to an image or video"

                # Read data with size limit
                data = await resp.read()
                if len(data) > MAX_SIZE:
                    return "❌ file too large (max 8MB)"

                # Get safe filename from content type
                ext_map = {
                    'image/jpeg': 'jpg',
                    'image/png': 'png',
                    'image/gif': 'gif',
                    'image/webp': 'webp',
                    'video/mp4': 'mp4',
                    'video/webm': 'webm'
                }
                ext = ext_map.get(content_type, 'bin')
                filename = f"media.{ext}"

                await channel.send(file=discord.File(fp=BytesIO(data), filename=filename))
                return "✅ sent media"
    except aiohttp.ClientError:
        return "❌ couldn't fetch media: network error"
    except Exception as e:
        return f"❌ couldn't send media: {str(e)}"

async def call_groq_api(messages, use_vision=False):
    """Call Groq API for chat completion with optional vision support"""
    try:
        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {GROQ_API_KEY}",
            "Content-Type": "application/json"
        }
        
        # Use vision model if images are present
        model = "llama-3.2-11b-vision-preview" if use_vision else "llama-3.3-70b-versatile"
        
        payload = {
            "model": model,
            "messages": messages,
            "temperature": 0.7,
            "max_tokens": 1000
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.post(url, headers=headers, json=payload, timeout=aiohttp.ClientTimeout(total=30)) as resp:
                if resp.status != 200:
                    error_text = await resp.text()
                    return f"❌ groq api error (status {resp.status}): {error_text[:200]}"
                
                data = await resp.json()
                if 'choices' in data and len(data['choices']) > 0:
                    return data['choices'][0]['message']['content']
                return "❌ no response from groq api"
    except Exception as e:
        return f"❌ groq api error: {str(e)}"

async def search_image(query):
    """Search for an image using Pixabay API"""
    try:
        if not PIXABAY_API_KEY:
            return None, "❌ pixabay api key not set. ask the bot owner to add PIXABAY_API_KEY to secrets"
        
        url = "https://pixabay.com/api/"
        params = {
            'key': PIXABAY_API_KEY,
            'q': query,
            'image_type': 'photo',
            'per_page': 3,
            'safesearch': 'true'
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                if resp.status != 200:
                    return None, f"❌ image search failed (status {resp.status})"
                
                data = await resp.json()
                if 'hits' in data and len(data['hits']) > 0:
                    # Return the first image URL (with fallback)
                    hit = data['hits'][0]
                    image_url = hit.get('largeImageURL') or hit.get('webformatURL')
                    return image_url, None
                return None, f"no images found for '{query}'"
    except Exception as e:
        return None, f"❌ image search error: {str(e)}"

async def search_video(query):
    """Search for a video using Pixabay video API"""
    try:
        if not PIXABAY_VIDEO_API_KEY:
            return None, "❌ pixabay video api key not set. ask the bot owner to add PIXABAY_VIDEO_API_KEY to secrets"
        
        url = "https://pixabay.com/api/videos/"
        params = {
            'key': PIXABAY_VIDEO_API_KEY,
            'q': query,
            'per_page': 3,
            'safesearch': 'true'
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                if resp.status != 200:
                    return None, f"❌ video search failed (status {resp.status})"
                
                data = await resp.json()
                if 'hits' in data and len(data['hits']) > 0:
                    # Return the first video URL (medium quality)
                    hit = data['hits'][0]
                    videos = hit.get('videos', {})
                    # Try to get medium quality, fallback to small or tiny
                    video_url = (videos.get('medium', {}).get('url') or 
                                videos.get('small', {}).get('url') or 
                                videos.get('tiny', {}).get('url'))
                    return video_url, None
                return None, f"no videos found for '{query}'"
    except Exception as e:
        return None, f"❌ video search error: {str(e)}"

async def call_api(api_name, params=None):
    """Call a saved API configuration"""
    try:
        if api_name not in api_configs:
            return f"❌ api '{api_name}' not found. use `@picklebot api list` to see available apis"
        
        config = api_configs[api_name]
        url = config.get('url', '')
        method = config.get('method', 'GET').upper()
        headers = config.get('headers', {})
        body = config.get('body', {})
        
        # Replace {param} placeholders in URL and body
        if params:
            for key, value in params.items():
                url = url.replace(f'{{{key}}}', str(value))
                if isinstance(body, dict):
                    for bkey in body:
                        if isinstance(body[bkey], str):
                            body[bkey] = body[bkey].replace(f'{{{key}}}', str(value))
        
        # Get API key from environment if specified
        api_key_env = config.get('api_key_env')
        if api_key_env:
            api_key = os.environ.get(api_key_env)
            if api_key:
                # Add to headers based on auth type
                auth_type = config.get('auth_type', 'bearer')
                if auth_type == 'bearer':
                    headers['Authorization'] = f'Bearer {api_key}'
                elif auth_type == 'api_key':
                    headers['X-API-Key'] = api_key
                elif auth_type == 'header':
                    header_name = config.get('auth_header', 'Authorization')
                    headers[header_name] = api_key
        
        # Make the API call
        async with aiohttp.ClientSession() as session:
            timeout = aiohttp.ClientTimeout(total=30)
            
            if method == 'GET':
                async with session.get(url, headers=headers, timeout=timeout) as resp:
                    response_text = await resp.text()
                    return f"✅ API call successful (status {resp.status}):\n```\n{response_text[:1800]}\n```"
            
            elif method == 'POST':
                async with session.post(url, headers=headers, json=body, timeout=timeout) as resp:
                    response_text = await resp.text()
                    return f"✅ API call successful (status {resp.status}):\n```\n{response_text[:1800]}\n```"
            
            elif method == 'PUT':
                async with session.put(url, headers=headers, json=body, timeout=timeout) as resp:
                    response_text = await resp.text()
                    return f"✅ API call successful (status {resp.status}):\n```\n{response_text[:1800]}\n```"
            
            elif method == 'DELETE':
                async with session.delete(url, headers=headers, timeout=timeout) as resp:
                    response_text = await resp.text()
                    return f"✅ API call successful (status {resp.status}):\n```\n{response_text[:1800]}\n```"
            
            else:
                return f"❌ unsupported method: {method}"
                
    except aiohttp.ClientError as e:
        return f"❌ api call failed: network error - {str(e)}"
    except Exception as e:
        return f"❌ api call failed: {str(e)}"

async def save_api_config(api_name, config_data, requester):
    """Save an API configuration (admin only)"""
    try:
        # Check if requester is admin
        if not requester.guild_permissions.administrator:
            return "❌ only server admins can save api configs"
        
        api_configs[api_name] = config_data
        save_api_configs()
        return f"✅ saved api config '{api_name}'"
    except Exception as e:
        return f"❌ couldn't save api config: {str(e)}"

async def list_apis():
    """List all saved API configurations"""
    if not api_configs:
        return "no apis configured yet! admins can add apis with:\n`@picklebot api save <name> <url> [method] [options]`"
    
    api_list = []
    for name, config in api_configs.items():
        method = config.get('method', 'GET')
        url = config.get('url', '')
        api_list.append(f"• **{name}** - {method} {url}")
    
    return "configured apis:\n" + "\n".join(api_list)

async def delete_bot_messages(count=None):
    """Delete bot's recent messages"""
    try:
        global bot_messages
        deleted_count = 0
        
        if count is None:
            messages_to_delete = bot_messages[:]
        else:
            messages_to_delete = bot_messages[-count:]
        
        for msg in messages_to_delete:
            try:
                await msg.delete()
                bot_messages.remove(msg)
                deleted_count += 1
            except discord.NotFound:
                # Message already deleted
                bot_messages.remove(msg)
            except discord.Forbidden:
                # No permission to delete
                pass
            except Exception:
                # Other errors, continue
                pass
        
        return f"✅ deleted {deleted_count} message{'s' if deleted_count != 1 else ''}"
    except Exception as e:
        return f"❌ couldn't delete messages: {str(e)}"

async def edit_bot_message(message_index, new_content):
    """Edit a bot's message by index"""
    try:
        global bot_messages
        if not bot_messages:
            return "❌ no messages to edit"
        
        if message_index > len(bot_messages):
            return f"❌ message index out of range (only {len(bot_messages)} messages stored)"
        
        msg = bot_messages[-message_index]
        await msg.edit(content=new_content)
        return "✅ edited message"
    except Exception as e:
        return f"❌ couldn't edit message: {str(e)}"

async def react_to_message(channel, message_id, emoji):
    """React to a message with an emoji"""
    try:
        message = await channel.fetch_message(int(message_id))
        await message.add_reaction(emoji)
        return f"✅ reacted with {emoji}"
    except discord.NotFound:
        return "❌ couldn't find message"
    except discord.HTTPException:
        return "❌ couldn't add reaction: invalid emoji or error"
    except Exception as e:
        return f"❌ couldn't react: {str(e)}"

async def create_thread(channel, message_id, thread_name, requester):
    """Create a thread from a message"""
    try:
        if not requester.guild_permissions.create_public_threads:
            return "sorry, you need create threads permission to do that"
        
        message = await channel.fetch_message(int(message_id))
        thread = await message.create_thread(name=thread_name)
        return f"✅ created thread '{thread.name}'"
    except discord.NotFound:
        return "❌ couldn't find message"
    except Exception as e:
        return f"❌ couldn't create thread: {str(e)}"

async def timeout_user(guild, member_name, duration_minutes, requester, reason=None):
    """Timeout a user (temporary mute)"""
    try:
        if not requester.guild_permissions.moderate_members:
            return "sorry, you need moderate members permission to do that"
        
        member = discord.utils.find(lambda m: member_name.lower() in m.name.lower() or member_name.lower() in m.display_name.lower(), guild.members)
        if not member:
            return f"❌ couldn't find user {member_name}"
        
        from datetime import timedelta
        duration = timedelta(minutes=duration_minutes)
        await member.timeout(duration, reason=reason)
        return f"✅ timed out {member.display_name} for {duration_minutes} minutes"
    except Exception as e:
        return f"❌ couldn't timeout user: {str(e)}"

async def remove_timeout(guild, member_name, requester):
    """Remove timeout from a user"""
    try:
        if not requester.guild_permissions.moderate_members:
            return "sorry, you need moderate members permission to do that"
        
        member = discord.utils.find(lambda m: member_name.lower() in m.name.lower() or member_name.lower() in m.display_name.lower(), guild.members)
        if not member:
            return f"❌ couldn't find user {member_name}"
        
        await member.timeout(None)
        return f"✅ removed timeout from {member.display_name}"
    except Exception as e:
        return f"❌ couldn't remove timeout: {str(e)}"

async def lock_channel(channel, requester):
    """Lock a channel (prevent @everyone from sending messages)"""
    try:
        if not requester.guild_permissions.manage_channels:
            return "sorry, you need manage channels permission to do that"
        
        overwrite = channel.overwrites_for(channel.guild.default_role)
        overwrite.send_messages = False
        await channel.set_permissions(channel.guild.default_role, overwrite=overwrite)
        return f"✅ locked #{channel.name}"
    except Exception as e:
        return f"❌ couldn't lock channel: {str(e)}"

async def unlock_channel(channel, requester):
    """Unlock a channel"""
    try:
        if not requester.guild_permissions.manage_channels:
            return "sorry, you need manage channels permission to do that"
        
        overwrite = channel.overwrites_for(channel.guild.default_role)
        overwrite.send_messages = None
        await channel.set_permissions(channel.guild.default_role, overwrite=overwrite)
        return f"✅ unlocked #{channel.name}"
    except Exception as e:
        return f"❌ couldn't unlock channel: {str(e)}"

async def set_slowmode(channel, seconds, requester):
    """Set slowmode for a channel"""
    try:
        if not requester.guild_permissions.manage_channels:
            return "sorry, you need manage channels permission to do that"
        
        await channel.edit(slowmode_delay=seconds)
        if seconds == 0:
            return f"✅ disabled slowmode in #{channel.name}"
        return f"✅ set slowmode to {seconds} seconds in #{channel.name}"
    except Exception as e:
        return f"❌ couldn't set slowmode: {str(e)}"

async def modify_role_permissions(guild, role_name, permission_name, value, requester):
    """Modify permissions for a role"""
    try:
        if not requester.guild_permissions.manage_roles:
            return "sorry, you need manage roles permission to do that"
        
        role = discord.utils.find(lambda r: role_name.lower() in r.name.lower(), guild.roles)
        if not role:
            return f"❌ couldn't find role {role_name}"
        
        permissions = role.permissions
        if hasattr(permissions, permission_name):
            setattr(permissions, permission_name, value)
            await role.edit(permissions=permissions)
            return f"✅ set {permission_name} to {value} for role {role.name}"
        else:
            return f"❌ invalid permission name: {permission_name}"
    except Exception as e:
        return f"❌ couldn't modify permissions: {str(e)}"

async def view_audit_log(guild, requester, limit=10):
    """View recent audit log entries"""
    try:
        if not requester.guild_permissions.view_audit_log:
            return "sorry, you need view audit log permission to do that"
        
        entries = []
        async for entry in guild.audit_logs(limit=limit):
            entries.append(f"**{entry.user.display_name}** {entry.action.name}: {entry.target}")
        
        if entries:
            return "**Recent Audit Log:**\n" + "\n".join(entries)
        return "no audit log entries found"
    except Exception as e:
        return f"❌ couldn't view audit log: {str(e)}"

async def create_webhook(channel, webhook_name, requester):
    """Create a webhook in a channel"""
    try:
        if not requester.guild_permissions.manage_webhooks:
            return "sorry, you need manage webhooks permission to do that"
        
        webhook = await channel.create_webhook(name=webhook_name)
        
        try:
            await requester.send(f"✅ created webhook '{webhook.name}' in #{channel.name}\n🔒 Webhook URL (keep this secret): {webhook.url}")
            print(f"Created webhook '{webhook.name}' for {requester.display_name} in #{channel.name}")
            return f"✅ created webhook '{webhook.name}' (URL sent to your DMs for security)"
        except Exception as e:
            await webhook.delete()
            print(f"Failed to deliver webhook URL to {requester.display_name}: {e}")
            return "❌ couldn't DM you the webhook URL. webhook creation cancelled for security (enable DMs from server members)"
    except Exception as e:
        return f"❌ couldn't create webhook: {str(e)}"

async def list_webhooks(channel, requester):
    """List webhooks in a channel"""
    try:
        if not requester.guild_permissions.manage_webhooks:
            return "sorry, you need manage webhooks permission to do that"
        
        webhooks = await channel.webhooks()
        if webhooks:
            webhook_list = [f"**{wh.name}** (ID: {wh.id})" for wh in webhooks]
            return "**Webhooks:**\n" + "\n".join(webhook_list)
        return "no webhooks found in this channel"
    except Exception as e:
        return f"❌ couldn't list webhooks: {str(e)}"

async def delete_webhook(channel, webhook_id, requester):
    """Delete a webhook by ID"""
    try:
        if not requester.guild_permissions.manage_webhooks:
            return "sorry, you need manage webhooks permission to do that"
        
        webhooks = await channel.webhooks()
        webhook = discord.utils.find(lambda w: w.id == int(webhook_id), webhooks)
        if webhook:
            await webhook.delete()
            return "✅ deleted webhook"
        return f"❌ couldn't find webhook with ID {webhook_id}"
    except Exception as e:
        return f"❌ couldn't delete webhook: {str(e)}"

async def list_server_members(guild, search_term=None, limit=20):
    """List members in the server, optionally filtered by search term"""
    try:
        members = guild.members
        
        if search_term:
            # Filter members by search term
            search_lower = search_term.lower().strip()
            filtered = [m for m in members if search_lower in m.name.lower() or search_lower in m.display_name.lower()]
            
            if not filtered:
                return f"❌ no members found matching '{search_term}'"
            
            member_list = [f"**{m.display_name}** (@{m.name})" for m in filtered[:limit]]
            result = f"**Members matching '{search_term}'** ({len(filtered)} total):\n" + "\n".join(member_list)
            if len(filtered) > limit:
                result += f"\n...and {len(filtered) - limit} more"
            return result
        else:
            # List all members (up to limit)
            total = len(members)
            member_list = [f"**{m.display_name}** (@{m.name})" for m in members[:limit]]
            result = f"**Server Members** ({total} total):\n" + "\n".join(member_list)
            if total > limit:
                result += f"\n...and {total - limit} more"
            return result
    except Exception as e:
        return f"❌ couldn't list members: {str(e)}"

@client.event
async def on_ready():
    load_api_configs()
    print(f"Logged in as {client.user}!")

@client.event
async def on_guild_join(guild):
    """Send an advertisement message when the bot joins a new server"""
    try:
        # Try to find a suitable channel to send the advertisement
        # Priority: general, chat, welcome, or first text channel
        target_channel = None
        
        # Look for common channel names
        for channel in guild.text_channels:
            if channel.name.lower() in ['general', 'chat', 'welcome', 'main']:
                target_channel = channel
                break
        
        # If no common channel found, use the first channel the bot can send messages to
        if not target_channel:
            for channel in guild.text_channels:
                if channel.permissions_for(guild.me).send_messages:
                    target_channel = channel
                    break
        
        if target_channel:
            ad_message = (
                "hey everyone! 👋 i'm picklebot!\n\n"
                "i can help with lots of stuff like managing roles, kicking/banning users, "
                "creating invites, and just chatting! mention 'picklebot' in ur message or dm me to talk.\n\n"
                "my dad pickels_fox made me and i love meeting new people! 🎉"
            )
            await target_channel.send(ad_message)
            print(f"Sent advertisement to {guild.name} in #{target_channel.name}")
        else:
            print(f"Joined {guild.name} but couldn't find a suitable channel to advertise")
    except Exception as e:
        print(f"Failed to send advertisement to {guild.name}: {e}")

@client.event
async def on_message(message):
    global gemini_client, conversation_histories, recent_messages

    # Ignore messages from the bot itself
    if message.author == client.user:
        return

    # Get conversation context (guild_id or "dm")
    context_key = str(message.guild.id) if message.guild else "dm"
    
    # Initialize conversation history for this context if needed
    with conversation_lock:
        if context_key not in conversation_histories:
            conversation_histories[context_key] = []
        conversation_history = conversation_histories[context_key]

    # Store message for reply/thread features
    recent_messages[message.id] = message
    if len(recent_messages) > MAX_STORED_RECENT:
        oldest_key = next(iter(recent_messages))
        del recent_messages[oldest_key]

    # Check if it's a DM or name is mentioned in text
    is_dm = isinstance(message.channel, discord.DMChannel)
    is_mentioned = "picklebot" in message.content.lower()

    # Handle API commands
    if is_dm or is_mentioned:
        content_lower = message.content.lower()
        
        # Parse API commands
        if "api list" in content_lower:
            try:
                response = await list_apis()
                await message.channel.send(response)
                return
            except Exception as e:
                print(f"Error listing APIs: {e}")
                await message.channel.send(f"❌ error: {str(e)}")
                return
        
        elif "api call" in content_lower:
            # Parse: @picklebot api call <name> [param1=value1 param2=value2]
            try:
                parts = message.content.split()
                api_idx = next(i for i, word in enumerate(parts) if word.lower() == "call")
                
                if api_idx + 1 < len(parts):
                    api_name = parts[api_idx + 1]
                    
                    # Parse parameters if provided
                    params = {}
                    if api_idx + 2 < len(parts):
                        for param_str in parts[api_idx + 2:]:
                            if '=' in param_str:
                                key, value = param_str.split('=', 1)
                                params[key] = value
                    
                    response = await call_api(api_name, params)
                    await message.channel.send(response)
                    return
                else:
                    await message.channel.send("❌ usage: `@picklebot api call <name> [param1=value1]`")
                    return
            except Exception as e:
                print(f"Error calling API: {e}")
                await message.channel.send(f"❌ error: {str(e)}")
                return
        
        elif "api save" in content_lower:
            # Parse: @picklebot api save <name> <url> [method=GET] [key_env=VAR_NAME]
            try:
                if not message.guild or not message.author.guild_permissions.administrator:
                    await message.channel.send("❌ only server admins can save api configs")
                    return
                
                parts = message.content.split()
                save_idx = next(i for i, word in enumerate(parts) if word.lower() == "save")
                
                if save_idx + 2 < len(parts):
                    api_name = parts[save_idx + 1]
                    url = parts[save_idx + 2]
                    
                    # Default config
                    config = {
                        'url': url,
                        'method': 'GET',
                        'headers': {},
                        'body': {}
                    }
                    
                    # Parse optional parameters
                    for i in range(save_idx + 3, len(parts)):
                        param = parts[i]
                        if '=' in param:
                            key, value = param.split('=', 1)
                            key = key.lower()
                            
                            if key == 'method':
                                config['method'] = value.upper()
                            elif key == 'key_env':
                                config['api_key_env'] = value
                                config['auth_type'] = 'bearer'  # default
                            elif key == 'auth_type':
                                config['auth_type'] = value.lower()
                            elif key == 'header':
                                # Format: header=Key:Value
                                if ':' in value:
                                    h_key, h_val = value.split(':', 1)
                                    config['headers'][h_key] = h_val
                    
                    response = await save_api_config(api_name, config, message.author)
                    await message.channel.send(response)
                    return
                else:
                    await message.channel.send("❌ usage: `@picklebot api save <name> <url> [method=GET] [key_env=VAR_NAME]`")
                    return
            except Exception as e:
                print(f"Error saving API: {e}")
                await message.channel.send(f"❌ error: {str(e)}")
                return
        
        elif "api delete" in content_lower or "api remove" in content_lower:
            # Parse: @picklebot api delete <name>
            try:
                if not message.guild or not message.author.guild_permissions.administrator:
                    await message.channel.send("❌ only server admins can delete api configs")
                    return
                
                parts = message.content.split()
                delete_idx = next((i for i, word in enumerate(parts) if word.lower() in ["delete", "remove"]), None)
                
                if delete_idx and delete_idx + 1 < len(parts):
                    api_name = parts[delete_idx + 1]
                    
                    if api_name in api_configs:
                        del api_configs[api_name]
                        save_api_configs()
                        await message.channel.send(f"✅ deleted api config '{api_name}'")
                    else:
                        await message.channel.send(f"❌ api '{api_name}' not found")
                    return
                else:
                    await message.channel.send("❌ usage: `@picklebot api delete <name>`")
                    return
            except Exception as e:
                print(f"Error deleting API: {e}")
                await message.channel.send(f"❌ error: {str(e)}")
                return
        
        elif "api help" in content_lower:
            help_text = (
                "**API Commands:**\n"
                "`@picklebot api list` - show all configured apis\n"
                "`@picklebot api call <name> [param1=value1]` - call an api\n"
                "`@picklebot api save <name> <url> [method=GET] [key_env=VAR_NAME]` - save api (admin)\n"
                "`@picklebot api delete <name>` - delete api (admin)\n\n"
                "**Examples:**\n"
                "• save a simple GET api:\n"
                "  `@picklebot api save weather https://api.weather.com/data`\n"
                "• save with API key from environment:\n"
                "  `@picklebot api save openai https://api.openai.com/v1/chat method=POST key_env=OPENAI_API_KEY`\n"
                "• call an api:\n"
                "  `@picklebot api call weather`\n"
            )
            await message.channel.send(help_text)
            return

    # React to images with 😍
    if message.attachments:
        for attachment in message.attachments:
            if any(attachment.filename.lower().endswith(ext) for ext in ['.png', '.jpg', '.jpeg', '.gif', '.webp']):
                try:
                    await message.add_reaction('😍')
                except:
                    pass

    

    if is_dm or is_mentioned:
        try:
            # Check if user is asking to send media from URL
            content_lower = message.content.lower()
            url_match = re.search(r'https://[^\s]+\.(jpg|jpeg|png|gif|webp|mp4|webm)', message.content, re.IGNORECASE)
            
            # Check for internet search requests
            search_patterns = [
                r'search (?:the )?(?:internet|web|online) (?:for )?(.+)',
                r'look up (.+)',
                r'google (.+)',
                r'find (?:info|information) (?:about |on )?(.+)',
                r'what is (.+)',
                r'who is (.+)',
                r'tell me about (.+)'
            ]
            
            web_search_match = None
            for pattern in search_patterns:
                web_search_match = re.search(pattern, content_lower)
                if web_search_match:
                    break
            
            # Handle web search
            if web_search_match:
                search_query = web_search_match.group(1).strip()
                # Remove common bot mentions from query
                search_query = re.sub(r'@?picklebot', '', search_query, flags=re.IGNORECASE).strip()
                
                if search_query:
                    result = await search_internet(search_query)
                    await message.channel.send(result)
                    return
            
            # Handle URL media sending
            if url_match:
                media_url = url_match.group(0)
                result = await send_media_from_url(message.channel, media_url)
                if result.startswith("✅"):
                    responses = [
                        "here ya go!! :3",
                        "yeppie!! posted it ^^",
                        "there u go!! :>",
                        "sent!! XD"
                    ]
                    import random
                    await message.channel.send(random.choice(responses))
                else:
                    await message.channel.send(result)
                return
            
            # Build messages for Groq API
            # Regular text conversation
            system_message = {
                "role": "system",
                "content": "You are picklebot! pickels_fox is your father/dad (just call him pickles or dad, pick one), and frost_pine246 is your mom/mother (just call her frost or mom, pick one)! you blend their personalities - you're helpful, caring, and supportive like your mom frost, but also casual and direct like your dad pickles. use simple language with some creative spelling (like 'yea', 'ur', 'rn', 'lol'). you love emoticons like :3, :>, ^^, XD, TvT, and 💔. you're enthusiastic about helping (yay!! yeppie!!) but also caring and apologetic when needed (im so sorry :<). keep everything lowercase and super friendly! dont backtrack so much not evrything is about games."
            }
            
            # Store the user's message in server-specific history
            with conversation_lock:
                conversation_history.append({
                    "role": "user",
                    "content": f"{message.author.display_name}: {message.content}"
                })
                
                # Keep only last 50 messages to avoid token limits
                if len(conversation_history) > 50:
                    conversation_histories[context_key] = conversation_history[-50:]
            
            # Get recent conversation history (last 10 messages)
            recent_history = conversation_history[-10:] if len(conversation_history) > 10 else conversation_history
            
            # Format messages for Groq
            groq_messages = [system_message]
            for hist_msg in recent_history:
                if hist_msg['role'] == 'user':
                    groq_messages.append({
                        "role": "user",
                        "content": hist_msg['content']
                    })
                elif hist_msg['role'] == 'assistant':
                    groq_messages.append({
                        "role": "assistant",
                        "content": hist_msg['content']
                    })
            
            # Get response from Groq
            response_text = await call_groq_api(groq_messages, use_vision=False)
            
            # Store assistant's response in conversation history
            with conversation_lock:
                conversation_history.append({
                    "role": "assistant",
                    "content": response_text
                })
            
            # Send response normally
            sent_message = await message.channel.send(response_text)
            
            # Store bot message for potential deletion/editing
            bot_messages.append(sent_message)
            if len(bot_messages) > MAX_STORED_MESSAGES:
                bot_messages.pop(0)
                
        except discord.Forbidden:
            print(f"Error: Missing permissions to send messages in {message.channel}")
        except Exception as e:
            print(f"Error: {e}")
            # Fallback to simple response on error
            import random
            responses = [
                "hii!! im picklebot :3",
                "yeppie!! whats up? :>",
                "hey there!! ^^ how r u doing?",
                "hiiii!! im here to help! :3",
                "yay!! picklebot reporting for duty XD",
                "heyo!! 💔 sorry if im being slow lol"
            ]
            await message.channel.send(random.choice(responses))


# Run the bot
if __name__ == "__main__":
    # Load API configurations from file
    load_api_configs()
    
    # Optionally start Flask web server (for UptimeRobot/Replit hosting)
    # For Pella hosting, this is not needed
    keep_alive()
    
    # Only run Discord bot if token is configured
    if not DISCORD_TOKEN:
        print("Error: DISCORD_BOT_TOKEN not found in environment variables")
        print("Please set DISCORD_BOT_TOKEN environment variable")
    else:
        print("Starting Picklebot Discord bot...")
        client.run(DISCORD_TOKEN)