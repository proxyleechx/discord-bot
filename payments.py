import asyncio
import aiohttp
import discord
import glob
import shutil
import os
from dotenv import load_dotenv

load_dotenv()

OXAPAY_KEY = os.getenv("OXAPAY_MERCHANT_KEY")
API        = "https://api.oxapay.com/merchants"

STOCK_DIR     = "stock"
DELIVERED_DIR = "delivered"

# trackId -> {thread, member, qty}
pending: dict = {}


async def deliver(thread, member, qty):
    os.makedirs(STOCK_DIR, exist_ok=True)
    os.makedirs(DELIVERED_DIR, exist_ok=True)
    files = sorted(f for f in glob.glob(os.path.join(STOCK_DIR, "*")) if os.path.isfile(f))[:qty]
    for path in files:
        await thread.send(file=discord.File(path))
        shutil.move(path, os.path.join(DELIVERED_DIR, os.path.basename(path)))
    if len(files) < qty:
        await thread.send(f"⚠️ Only {len(files)}/{qty} files in stock — {member.mention} contact an admin for the rest.")


async def create_invoice(amount: float, description: str) -> dict:
    async with aiohttp.ClientSession() as s:
        async with s.post(f"{API}/request", json={
            "merchant": OXAPAY_KEY,
            "amount": amount,
            "currency": "USD",
            "lifeTime": 30,
            "description": description,
        }) as r:
            return await r.json()


async def _check(track_id: str) -> str:
    async with aiohttp.ClientSession() as s:
        async with s.post(f"{API}/inquiry", json={
            "merchant": OXAPAY_KEY,
            "trackId": track_id,
        }) as r:
            return (await r.json()).get("status", "")


async def payment_checker():
    while True:
        await asyncio.sleep(30)
        for track_id in list(pending):
            status = await _check(track_id)
            info = pending[track_id]
            if status == "Paid":
                member = info["member"]
                role = discord.utils.get(member.guild.roles, name="customers")
                if role:
                    await member.add_roles(role)
                await info["thread"].send(f"✅ Payment confirmed! {member.mention}")
                await deliver(info["thread"], member, info["qty"])
                del pending[track_id]
            elif status in ("Expired", "Cancelled"):
                await info["thread"].send("❌ Payment expired or was cancelled.")
                del pending[track_id]
