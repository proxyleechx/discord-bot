import asyncio
import aiohttp
import discord
import os
from dotenv import load_dotenv

load_dotenv()

OXAPAY_KEY = os.getenv("OXAPAY_MERCHANT_KEY")
API        = "https://api.oxapay.com/merchants"

# trackId -> {thread, member}
pending: dict = {}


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
                await info["thread"].send(f"✅ Payment confirmed! {member.mention} You'll receive your files shortly.")
                del pending[track_id]
            elif status in ("Expired", "Cancelled"):
                await info["thread"].send("❌ Payment expired or was cancelled.")
                del pending[track_id]
