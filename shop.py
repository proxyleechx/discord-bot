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
DISCOUNTS  = {1: 0, 2: 10, 3: 15, 4: 20, 5: 25}


def _total(qty):
    return round(FILE_PRICE * qty * (1 - DISCOUNTS[qty] / 100), 2)

def _files(qty):
    return "File" if qty == 1 else "Files"


def build_shop_embed(guild=None):
    rows = []
    for qty in range(1, 6):
        disc = DISCOUNTS[qty]
        row = f"{ARROW} `{qty} {_files(qty):<5}`  "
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


def build_payment_embed(qty, pay_link):
    embed = discord.Embed(description=f"### 💳  Payment\n{ARROW}  **Amount:** ${_total(qty):.2f}\n{ARROW}  [**Pay with crypto →**]({pay_link})", color=0xFEE75C)
    embed.set_footer(text="Expires in 30 minutes")
    return embed


class PurchaseSelect(discord.ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(
                label=f"{qty} {_files(qty)}  —  ${_total(qty):.2f}",
                description=f"{qty * 64} HQ Working Cameras" + (f"  •  {DISCOUNTS[qty]}% OFF" if DISCOUNTS[qty] else ""),
                emoji="📁",
                value=str(qty),
            )
            for qty in range(1, 6)
        ]
        super().__init__(placeholder="🛒  Choose your amount", options=options, custom_id="shop:select")

    async def callback(self, interaction):
        qty = int(self.values[0])
        await interaction.response.defer(ephemeral=True)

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

        invoice = await create_invoice(_total(qty), f"{qty} {_files(qty)}")
        track_id = invoice.get("trackId")
        pay_link  = invoice.get("payLink")

        if track_id and pay_link:
            pending[track_id] = {"thread": thread, "member": interaction.user, "qty": qty}
            await thread.send(embed=build_payment_embed(qty, pay_link))
        else:
            await thread.send("⚠️ Failed to generate invoice, please contact an admin.")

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
