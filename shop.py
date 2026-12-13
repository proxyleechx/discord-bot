import discord
import os
from dotenv import load_dotenv

load_dotenv()

SHOP_CHANNEL_ID    = int(os.getenv("SHOP_CHANNEL_ID", "0"))
ADMIN_ROLE_ID      = int(os.getenv("ADMIN_ROLE_ID", "0"))
FILE_PRICE         = float(os.getenv("FILE_PRICE", "10"))
CURRENCY           = os.getenv("CURRENCY", "$")
BANNER_URL         = os.getenv("SHOP_BANNER_URL", "")

# discount % per quantity
DISCOUNTS = {1: 0, 2: 10, 3: 15, 4: 20, 5: 25}


def _total(qty: int) -> float:
    return FILE_PRICE * qty * (1 - DISCOUNTS[qty] / 100)


def _qty_label(qty: int) -> str:
    return {1: "soubor", 2: "soubory", 3: "soubory", 4: "soubory", 5: "souborů"}[qty]


def build_shop_embed() -> discord.Embed:
    lines = []
    for qty in range(1, 6):
        disc = DISCOUNTS[qty]
        price = _total(qty)
        line = f"**{qty} {_qty_label(qty)}** — {CURRENCY}{price:.2f}"
        if disc:
            line += f" ~~({CURRENCY}{FILE_PRICE * qty:.2f})~~ **-{disc}%**"
        lines.append(line)

    embed = discord.Embed(
        title="🛒 Shop",
        description="\n".join(lines) + "\n\nVyber množství v menu níže.",
        color=0x5865F2,
    )
    if BANNER_URL:
        embed.set_image(url=BANNER_URL)
    return embed


def build_order_embed(member: discord.Member, qty: int) -> discord.Embed:
    disc = DISCOUNTS[qty]
    price = _total(qty)
    embed = discord.Embed(title="📦 Nová objednávka", color=0x57F287)
    embed.add_field(name="Zákazník", value=member.mention, inline=True)
    embed.add_field(name="Počet souborů", value=f"{qty} {_qty_label(qty)}", inline=True)
    embed.add_field(name="Sleva", value=f"{disc}%", inline=True)
    embed.add_field(name="Celkem", value=f"{CURRENCY}{price:.2f}", inline=True)
    embed.set_thumbnail(url=member.display_avatar.url)
    return embed


class PurchaseSelect(discord.ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(
                label=f"{qty} {_qty_label(qty)}",
                description=f"{CURRENCY}{_total(qty):.2f}" + (f" — {DISCOUNTS[qty]}% sleva" if DISCOUNTS[qty] else ""),
                value=str(qty),
            )
            for qty in range(1, 6)
        ]
        super().__init__(
            placeholder="Vyber počet souborů...",
            options=options,
            custom_id="shop:select",
        )

    async def callback(self, interaction: discord.Interaction):
        qty = int(self.values[0])
        await interaction.response.defer(ephemeral=True)

        thread = await interaction.channel.create_thread(
            name=f"objednávka — {interaction.user.name}",
            type=discord.ChannelType.private_thread,
            invitable=False,
        )
        await thread.add_user(interaction.user)

        if ADMIN_ROLE_ID:
            role = interaction.guild.get_role(ADMIN_ROLE_ID)
            if role:
                for m in role.members:
                    if not m.bot:
                        await thread.add_user(m)

        await thread.send(embed=build_order_embed(interaction.user, qty))
        await interaction.followup.send(f"✅ Thread vytvořen: {thread.mention}", ephemeral=True)


class ShopView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(PurchaseSelect())


async def post_shop(bot: discord.Client):
    if not SHOP_CHANNEL_ID:
        return
    channel = bot.get_channel(SHOP_CHANNEL_ID)
    if not channel:
        return
    # update existing message instead of spamming
    async for msg in channel.history(limit=50):
        if msg.author == bot.user and msg.embeds:
            await msg.edit(embed=build_shop_embed(), view=ShopView())
            return
    await channel.send(embed=build_shop_embed(), view=ShopView())
