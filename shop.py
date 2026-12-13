import discord
import os
from dotenv import load_dotenv
from payments import create_invoice, pending

load_dotenv()

SHOP_CHANNEL_ID = int(os.getenv("SHOP_CHANNEL_ID", "0"))
ADMIN_ROLE_ID   = int(os.getenv("ADMIN_ROLE_ID", "0"))
BANNER_URL      = os.getenv("SHOP_BANNER_URL", "")

ARROW      = "<a:arrow:1581679961100525699>"
FILE_PRICE = 2.49
# qty -> discount %
DISCOUNTS  = {1: 0, 3: 10, 5: 15, 10: 25}
QTYS       = list(DISCOUNTS)

# (label, pay_currency, network, emoji)
CRYPTOS = [
    ("Bitcoin", "BTC", None, "<:bitcoin:1581687442375708843>"),
    ("Litecoin", "LTC", None, "<:litecoin:1581687448046538792>"),
    ("Ethereum", "ETH", None, "<:eth:1581687434880753875>"),
    ("USDT (TRC20)", "USDT", "TRC20", "<:usdt:1581687437443469312>"),
    ("Solana", "SOL", None, "<:solana:1581687451263565965>"),
]


def _total(qty):
    return round(FILE_PRICE * qty * (1 - DISCOUNTS[qty] / 100), 2)

def _files(qty):
    return "File" if qty == 1 else "Files"


def build_shop_embed(guild=None):
    rows = []
    for qty in QTYS:
        disc = DISCOUNTS[qty]
        row = f"{ARROW} `{qty:>2} {_files(qty):<5}`  "
        if disc:
            row += f"~~${FILE_PRICE * qty:.2f}~~  ${_total(qty):.2f}  **({disc}% OFF)**"
        else:
            row += f"${_total(qty):.2f}"
        rows.append(row)

    embed = discord.Embed(
        description=(
            "# Premium Files\n"
            "> **1 File** = **64** HQ Working 📷's\n"
            "\n"
            f"{ARROW} **File Delivery:** Automatic\n"
            f"{ARROW} **Payment:** Crypto\n"
            "### Pricing\n"
            + "\n".join(rows)
        ),
        color=0x8B5CF6,
    )
    if guild and guild.icon:
        embed.set_thumbnail(url=guild.icon.url)
    if BANNER_URL:
        embed.set_image(url=BANNER_URL)
    embed.set_footer(text="Select an amount below  •  Crypto payments")
    return embed


def build_order_embed(member, qty):
    embed = discord.Embed(title="New Order", color=0x57F287)
    embed.add_field(name="Customer", value=member.mention, inline=True)
    embed.add_field(name="Files", value=f"{qty} {_files(qty)}", inline=True)
    if DISCOUNTS[qty]:
        embed.add_field(name="Discount", value=f"{DISCOUNTS[qty]}% OFF", inline=True)
    embed.add_field(name="Total", value=f"**${_total(qty):.2f}**", inline=True)
    embed.set_thumbnail(url=member.display_avatar.url)
    return embed


def build_payment_embed(qty, data):
    embed = discord.Embed(
        title=f"💳 Payment — {data['pay_currency']}",
        description=(
            f"{ARROW} **Send exactly**\n"
            f"**{data['pay_amount']} {data['pay_currency']}**  ≈  **${_total(qty):.2f}**\n\n"
            f"{ARROW} **To this address**\n"
            f"```{data['address']}```"
        ),
        color=0x8B5CF6,
    )
    if data.get("network"):
        embed.add_field(name="Network", value=data["network"], inline=True)
    embed.set_thumbnail(url=f"https://api.qrserver.com/v1/create-qr-code/?size=300x300&data={data['address']}")
    embed.set_footer(text="Auto-confirms within ~1 min of sending  •  Expires in 30 min")
    return embed


class CryptoSelect(discord.ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(label=label, value=f"{code}|{net or ''}", emoji=emoji)
            for label, code, net, emoji in CRYPTOS
        ]
        super().__init__(placeholder="🪙  Choose payment currency", options=options)

    async def callback(self, interaction):
        code, net = self.values[0].split("|")
        await interaction.response.defer()
        data = await create_invoice(_total(self.view.qty), code, net or None, f"{self.view.qty} {_files(self.view.qty)}")
        if not data or not data.get("address"):
            await interaction.followup.send("⚠️ Failed to generate payment, please contact an admin.")
            return
        pending[data["track_id"]] = {"thread": interaction.channel, "member": self.view.buyer, "qty": self.view.qty}
        await interaction.message.edit(embed=build_payment_embed(self.view.qty, data), view=None)


class CryptoView(discord.ui.View):
    def __init__(self, qty, buyer):
        super().__init__(timeout=1800)
        self.qty = qty
        self.buyer = buyer
        self.add_item(CryptoSelect())


class PurchaseSelect(discord.ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(
                label=f"{qty} {_files(qty)}  —  ${_total(qty):.2f}",
                description=f"{qty * 64} HQ Working Cameras" + (f"  •  {DISCOUNTS[qty]}% OFF" if DISCOUNTS[qty] else ""),
                emoji="📁",
                value=str(qty),
            )
            for qty in QTYS
        ]
        super().__init__(placeholder="🛒  Choose your amount", options=options, custom_id="shop:select")

    async def callback(self, interaction):
        qty = int(self.values[0])
        await interaction.response.defer(ephemeral=True)

        # one open order per user — match by name, survives restart (limit: same display name collides)
        for t in interaction.channel.threads:
            if t.name == f"order — {interaction.user.name}" and not t.archived:
                await interaction.followup.send(f"You already have an open order: {t.mention}", ephemeral=True)
                return

        thread = await interaction.channel.create_thread(
            name=f"order — {interaction.user.name}",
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
        await thread.send(content="Select your payment currency below:", view=CryptoView(qty, interaction.user))
        await interaction.followup.send(f"Your order thread: {thread.mention}", ephemeral=True)


class ShopView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(PurchaseSelect())


async def post_shop(channel):
    async for msg in channel.history(limit=50):
        if msg.author == channel.guild.me and msg.embeds:
            await msg.edit(embed=build_shop_embed(channel.guild), view=ShopView())
            return
    await channel.send(embed=build_shop_embed(channel.guild), view=ShopView())
