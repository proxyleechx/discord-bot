import discord
from discord.ext import commands, tasks
from discord import app_commands
import asyncio
import os
from dotenv import load_dotenv
from shop import ShopView, post_shop
from payments import payment_checker

load_dotenv()

intents = discord.Intents.default()
intents.members = True
intents.voice_states = True

bot = commands.Bot(command_prefix="!", intents=intents)

GUILD_ID         = int(os.getenv("GUILD_ID"))
VOICE_STAT_CH_ID = int(os.getenv("VOICE_STAT_CHANNEL_ID"))
CUST_STAT_CH_ID  = int(os.getenv("CUST_STAT_CHANNEL_ID"))
AUTO_ROLE_ID     = int(os.getenv("AUTO_ROLE_ID", "1581665848727445544"))
SHOP_CHANNEL_ID  = int(os.getenv("SHOP_CHANNEL_ID", "0"))

VOICE_TEMPLATE = "〢👥-Users: {count}"
CUST_TEMPLATE  = "〢🛒-Clıents: {count}"
CUSTOMERS_ROLE = "customers"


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


@bot.tree.command(name="purchasing", description="Post the shop embed in this channel")
@app_commands.checks.has_permissions(administrator=True)
async def purchasing(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)
    await post_shop(interaction.channel)
    await interaction.followup.send("✅ Shop embed posted.", ephemeral=True)


@bot.tree.command(name="members", description="Refresh member stat channels")
@app_commands.checks.has_permissions(administrator=True)
async def members(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)
    await update_stats()
    await interaction.followup.send("✅ Channels refreshed.", ephemeral=True)


@bot.tree.command(name="legitcheck", description="Post a legit check embed")
@app_commands.checks.has_permissions(administrator=True)
async def legitcheck(interaction: discord.Interaction):
    embed = discord.Embed(description="## Are We Legit?\n*(no proof = reaction removed)*", color=0x2B2D31)
    await interaction.channel.send(embed=embed)
    await interaction.response.send_message("✅ Posted.", ephemeral=True)


@bot.tree.error
async def on_app_error(interaction, error):
    try:
        await interaction.response.send_message(f"⚠️ {error}", ephemeral=True)
    except discord.InteractionResponded:
        await interaction.followup.send(f"⚠️ {error}", ephemeral=True)


@bot.event
async def on_ready():
    bot.add_view(ShopView())
    try:
        guild = discord.Object(id=GUILD_ID)
        bot.tree.copy_global_to(guild=guild)
        synced = await bot.tree.sync(guild=guild)
        print(f"Synced {len(synced)} commands to guild {GUILD_ID}")
    except Exception as e:
        print(f"Command sync failed: {e}")
    await update_stats()
    stats_loop.start()
    if SHOP_CHANNEL_ID:
        ch = bot.get_channel(SHOP_CHANNEL_ID)
        if ch:
            await post_shop(ch)
    asyncio.create_task(payment_checker())
    print(f"Logged in as {bot.user}")


@bot.event
async def on_member_join(member):
    role = member.guild.get_role(AUTO_ROLE_ID)
    if role:
        await member.add_roles(role)
    await update_stats()


@bot.event
async def on_voice_state_update(member, before, after):
    if before.channel != after.channel:
        await update_stats()


bot.run(os.getenv("BOT_TOKEN"))
