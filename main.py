import discord
from discord.ext import tasks
import os
from dotenv import load_dotenv
from shop import ShopView, post_shop

load_dotenv()

intents = discord.Intents.default()
intents.members = True
intents.voice_states = True

bot = discord.Client(intents=intents)

GUILD_ID         = int(os.getenv("GUILD_ID"))
VOICE_STAT_CH_ID = int(os.getenv("VOICE_STAT_CHANNEL_ID"))
CUST_STAT_CH_ID  = int(os.getenv("CUST_STAT_CHANNEL_ID"))
CUSTOMERS_ROLE   = os.getenv("CUSTOMERS_ROLE_NAME", "customers")
AUTO_ROLE_ID     = int(os.getenv("AUTO_ROLE_ID", "1581665848727445544"))
VOICE_TEMPLATE   = os.getenv("VOICE_CHANNEL_TEMPLATE", "Members in Voice: {count}")
CUST_TEMPLATE    = os.getenv("CUST_CHANNEL_TEMPLATE", "Customers: {count}")


async def update_stats():
    guild = bot.get_guild(GUILD_ID)
    if guild is None:
        return
    voice_count = sum(1 for m in guild.members if m.voice and m.voice.channel)
    role = discord.utils.get(guild.roles, name=CUSTOMERS_ROLE)
    cust_count = len(role.members) if role else 0
    voice_ch = guild.get_channel(VOICE_STAT_CH_ID)
    cust_ch  = guild.get_channel(CUST_STAT_CH_ID)
    if voice_ch:
        new_name = VOICE_TEMPLATE.format(count=voice_count)
        if voice_ch.name != new_name:
            await voice_ch.edit(name=new_name)
    if cust_ch:
        new_name = CUST_TEMPLATE.format(count=cust_count)
        if cust_ch.name != new_name:
            await cust_ch.edit(name=new_name)


@tasks.loop(minutes=5)
async def stats_loop():
    await update_stats()


@bot.event
async def on_ready():
    bot.add_view(ShopView())  # re-register persistent view on restart
    await update_stats()
    stats_loop.start()
    await post_shop(bot)
    print(f"Logged in as {bot.user}")


@bot.event
async def on_member_join(member):
    role = member.guild.get_role(AUTO_ROLE_ID)
    if role:
        await member.add_roles(role)


@bot.event
async def on_voice_state_update(member, before, after):
    if before.channel != after.channel:
        await update_stats()


bot.run(os.getenv("BOT_TOKEN"))
