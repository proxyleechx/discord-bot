import discord
from discord.ext import tasks
import os
from dotenv import load_dotenv

load_dotenv()

intents = discord.Intents.default()
intents.members = True
intents.voice_states = True

bot = discord.Client(intents=intents)

GUILD_ID         = int(os.getenv("GUILD_ID"))
VOICE_STAT_CH_ID = int(os.getenv("VOICE_STAT_CHANNEL_ID"))   # voice channel renamed with member count
CUST_STAT_CH_ID  = int(os.getenv("CUST_STAT_CHANNEL_ID"))    # voice channel renamed with customers count
CUSTOMERS_ROLE   = os.getenv("CUSTOMERS_ROLE_NAME", "customers")


async def update_stats():
    guild = bot.get_guild(GUILD_ID)
    if guild is None:
        return

    # count members currently in any voice channel
    voice_count = sum(
        1 for m in guild.members
        if m.voice and m.voice.channel is not None
    )

    # count members with the customers role
    role = discord.utils.get(guild.roles, name=CUSTOMERS_ROLE)
    cust_count = len(role.members) if role else 0

    voice_ch = guild.get_channel(VOICE_STAT_CH_ID)
    cust_ch  = guild.get_channel(CUST_STAT_CH_ID)

    if voice_ch:
        new_name = f"Members in Voice: {voice_count}"
        if voice_ch.name != new_name:
            await voice_ch.edit(name=new_name)

    if cust_ch:
        new_name = f"Customers: {cust_count}"
        if cust_ch.name != new_name:
            await cust_ch.edit(name=new_name)


@tasks.loop(minutes=5)
async def stats_loop():
    await update_stats()


@bot.event
async def on_ready():
    print(f"Logged in as {bot.user}")
    stats_loop.start()


@bot.event
async def on_voice_state_update(member, before, after):
    # update immediately on voice join/leave
    if before.channel != after.channel:
        await update_stats()


bot.run(os.getenv("BOT_TOKEN"))
