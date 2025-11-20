# Picklebot - Pella Discord Bot Hosting Setup Guide

This guide will help you deploy Picklebot on [Pella.app](https://pella.app), a free Discord bot hosting service.

## What Changed for Pella Compatibility

The bot has been modified to work seamlessly with Pella hosting:

- **Web server is now optional**: The Flask web server (used for UptimeRobot on Replit) is disabled by default
- **Clean entry point**: `main.py` serves as the main entry point for the bot
- **Environment-based configuration**: All settings are controlled via environment variables
- **No uptime ping needed**: Pella provides native 24/7 hosting without requiring external uptime services

## Prerequisites

1. **GitHub Account**: Your code must be in a GitHub repository
2. **Discord Bot Token**: From Discord Developer Portal
3. **Pella Account**: Sign up at [pella.app](https://pella.app) (free, no credit card required)

## Step 1: Prepare Your Discord Bot

1. Go to [Discord Developer Portal](https://discord.com/developers/applications)
2. Create a new application or select your existing bot
3. Navigate to **Bot** section
4. Click **Reset Token** and copy your bot token (save it securely!)
5. Enable **Privileged Gateway Intents**:
   - Presence Intent
   - Server Members Intent
   - Message Content Intent
6. Go to **OAuth2 > URL Generator**:
   - Select `bot` scope
   - Choose permissions (Administrator recommended for full functionality)
   - Copy the generated URL and invite your bot to your server

## Step 2: Push Code to GitHub

1. Create a new repository on GitHub
2. Push this code to your repository:
```bash
git init
git add .
git commit -m "Initial commit - Picklebot for Pella"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPO.git
git push -u origin main
```

3. Make sure your repository includes:
   - `main.py` (entry point)
   - `bot.py` (bot logic)
   - All dependency files

## Step 3: Deploy on Pella

1. Sign up at [pella.app](https://pella.app)
2. Click **"Create New Bot"** or **"New Discord Bot"**
3. Connect your GitHub account
4. Select your repository
5. Set the **Start Command**: `python main.py`
6. Configure environment variables (see below)
7. Click **Deploy**

## Step 4: Configure Environment Variables

In your Pella dashboard, add the following environment variables:

### Required Variables

| Variable Name | Description | Example |
|--------------|-------------|---------|
| `DISCORD_BOT_TOKEN` | Your Discord bot token | `MTIzNDU2Nzg5MDEyMzQ1Njc4OQ.GaBcDe.FgHiJkLmNoPqRsTuVwXyZ` |

### Optional Variables

| Variable Name | Description | Default |
|--------------|-------------|---------|
| `GROQ_API_KEY` | For AI chat features (if using Groq) | None |
| `PIXABAY_API_KEY` | For image search features | None |
| `PIXABAY_VIDEO_API_KEY` | For video search features | None |
| `ENABLE_WEB_SERVER` | Enable Flask dashboard (not needed on Pella) | `false` |
| `DASHBOARD_PASSWORD` | Password for web dashboard (if enabled) | None |

### How to Add Environment Variables on Pella

1. In your Pella bot dashboard, find **"Environment Variables"** or **"Config"** section
2. Click **"Add Variable"**
3. Enter the variable name (e.g., `DISCORD_BOT_TOKEN`)
4. Enter the value (your Discord bot token)
5. Click **Save**
6. Repeat for all required variables

## Step 5: Start Your Bot

1. In the Pella dashboard, click **"Start"** or **"Deploy"**
2. Monitor the logs to ensure the bot starts successfully
3. You should see:
   ```
   Web server disabled (set ENABLE_WEB_SERVER=true to enable)
   Starting Picklebot Discord bot...
   Logged in as picklebot#XXXX!
   ```
4. Your bot should now be online in your Discord server!

## Monitoring Your Bot

### View Logs
- Access logs through the Pella dashboard
- Look for connection messages and any errors
- Logs show bot activity and command usage

### Check Status
- Pella dashboard shows bot uptime and status
- Monitor CPU/RAM usage
- Check for any crash reports

### Update Your Bot
1. Push changes to your GitHub repository
2. In Pella dashboard, click **"Redeploy"** or **"Pull & Restart"**
3. Pella will fetch latest code and restart your bot

## Troubleshooting

### Bot Not Starting
- Verify `DISCORD_BOT_TOKEN` is set correctly
- Check Pella logs for error messages
- Ensure all dependencies are installed

### Bot Offline After Some Time
- Free tier may require periodic uptime extensions (watch ads)
- Consider upgrading to paid plan for guaranteed uptime
- Check Pella status page for service issues

### Missing Features
- Verify optional API keys are set (GROQ_API_KEY, etc.)
- Check bot permissions in Discord server
- Review Pella logs for permission errors

### Web Dashboard Not Working
- Dashboard is disabled by default on Pella (not needed)
- To enable: Set `ENABLE_WEB_SERVER=true` and `DASHBOARD_PASSWORD`
- Note: Pella may not expose port 5000 publicly

## Key Differences: Pella vs Replit

| Feature | Pella | Replit |
|---------|-------|--------|
| **Uptime Service** | Native 24/7 hosting | Requires external pinger (UptimeRobot) |
| **Web Server** | Not needed | Flask server for uptime checks |
| **Port Exposure** | Discord bot only | Can expose port 5000 |
| **Deployment** | Via GitHub | Direct code editing |
| **Free Tier** | Basic resources, ad-based uptime extension | Limited hours, Always On with boost |

## Additional Resources

- **Pella Documentation**: [Pella Help](https://sites.google.com/view/pella-help/)
- **Pella Discord Server**: [discord.gg/2ZV3YSgF6G](https://discord.gg/2ZV3YSgF6G)
- **Discord.py Docs**: [discordpy.readthedocs.io](https://discordpy.readthedocs.io/)

## Support

If you encounter issues:
1. Check Pella logs first
2. Join Pella Discord server for community support
3. Email Pella support: support@pella.app

---

**Your bot is now ready for Pella hosting!** The code has been optimized to run efficiently without unnecessary web servers or uptime services.
