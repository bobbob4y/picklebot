import bot

if __name__ == "__main__":
    bot.load_api_configs()
    bot.keep_alive()
    
    if not bot.DISCORD_TOKEN:
        print("Error: DISCORD_BOT_TOKEN not found in environment variables")
        print("Please set DISCORD_BOT_TOKEN environment variable")
    else:
        print("Starting Picklebot Discord bot...")
        bot.client.run(bot.DISCORD_TOKEN)
