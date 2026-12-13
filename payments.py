import asyncio
import aiohttp
import discord
import glob
import os
from dotenv import load_dotenv

load_dotenv()

OXAPAY_KEY = os.getenv("OXAPAY_MERCHANT_KEY")
API        = "https://api.oxapay.com/v1"
HEADERS    = {"merchant_api_key": OXAPAY_KEY, "Content-Type": "application/json"}

STOCK_DIR = "stock"

# trackId -> {thread, member, qty}
pending: dict = {}


async def create_invoice(amount, pay_currency, network=None, description=""):
    body = {"amount": amount, "currency": "USD", "pay_currency": pay_currency, "lifetime": 30, "description": description}
    if network:
        body["network"] = network
    async with aiohttp.ClientSession() as s:
        async with s.post(f"{API}/payment/white-label", headers=HEADERS, json=body) as r:
            res = await r.json()
            if not res.get("data", {}).get("address"):
                print(f"[oxapay] create_invoice failed ({r.status}): {res}")
            return res.get("data", {})


async def _check(track_id):
    async with aiohttp.ClientSession() as s:
        async with s.get(f"{API}/payment/{track_id}", headers=HEADERS) as r:
            return str((await r.json()).get("data", {}).get("status", "")).lower()


async def deliver(thread, member, qty):
    os.makedirs(STOCK_DIR, exist_ok=True)
    files = sorted(f for f in glob.glob(os.path.join(STOCK_DIR, "*")) if os.path.isfile(f))[:qty]
    for path in files:
        await thread.send(file=discord.File(path))
    if len(files) < qty:
        await thread.send(f"⚠️ Only {len(files)}/{qty} files in stock — {member.mention} contact an admin for the rest.")


async def payment_checker():
    while True:
        await asyncio.sleep(30)
        for track_id in list(pending):
            status = await _check(track_id)
            info = pending[track_id]
            if status == "paid":
                member = info["member"]
                role = discord.utils.get(member.guild.roles, name="customers")
                if role:
                    await member.add_roles(role)
                await info["thread"].send(f"✅ Payment confirmed! {member.mention}")
                await deliver(info["thread"], member, info["qty"])
                del pending[track_id]
            elif status in ("expired", "refunded"):
                await info["thread"].send("❌ Payment expired or was cancelled.")
                del pending[track_id]
