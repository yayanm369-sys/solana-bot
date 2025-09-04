import os, time, re, json, asyncio, requests
from bs4 import BeautifulSoup
from telegram import Bot

# --- CONFIG ---
BOT_TOKEN = os.getenv("BOT_TOKEN") or "8044229812:AAFbc0Ki4ZoCP_xfRRyBlozEPb77K7BiA_4"
CHAT_ID = os.getenv("CHAT_ID") or "5087294020"

DELAY_SECONDS = 7200  # 2 hours real delay
SOURCE_URL = "https://dexscreener.com/solana/new-pairs"
HEADERS = {"User-Agent": "Mozilla/5.0"}
# -------------

bot = Bot(token=BOT_TOKEN)
pending_alerts = []  # (notify_time, contract, logo)
seen = set()         # avoid duplicates per run

def extract_pairs_from_page(html: str):
    soup = BeautifulSoup(html, "lxml")
    for script in soup.find_all("script"):
        text = script.get_text() or ""
        if '"pairs"' not in text:
            continue
        m = re.search(r'"pairs"\s*:\s*(\[[\s\S]*?\])', text)
        if m:
            raw = re.sub(r",(\s*[}\]])", r"\1", m.group(1))
            try:
                pairs = json.loads(raw)
                if isinstance(pairs, list):
                    return pairs
            except Exception:
                pass
        m2 = re.search(r'({[\s\S]*"pairs"\s*:\s*\[[\s\S]*?\][\s\S]*?})', text)
        if m2:
            blob = re.sub(r",(\s*[}\]])", r"\1", m2.group(1))
            try:
                obj = json.loads(blob)
                def find_pairs(o):
                    if isinstance(o, dict):
                        for k, v in o.items():
                            if k == "pairs" and isinstance(v, list):
                                return v
                            r = find_pairs(v)
                            if r is not None: return r
                    elif isinstance(o, list):
                        for it in o:
                            r = find_pairs(it)
                            if r is not None: return r
                    return None
                res = find_pairs(obj)
                if isinstance(res, list):
                    return res
            except Exception:
                pass
    return []

async def fetch_new_tokens():
    try:
        html = requests.get(SOURCE_URL, headers=HEADERS, timeout=15).text
        pairs = extract_pairs_from_page(html)
        now = time.time()
        for p in pairs:
            if not isinstance(p, dict): continue
            base = p.get("baseToken", {}) or {}
            contract = base.get("address")
            logo = base.get("logoURI")
            if not contract or contract in seen: continue
            seen.add(contract)
            print(f"Found token: {contract}")
            pending_alerts.append((now + DELAY_SECONDS, contract, logo))
    except Exception as e:
        print("Error fetching:", e)

async def send_alerts():
    now = time.time()
    for item in list(pending_alerts):
        t, contract, logo = item
        if now >= t:
            msg = f"New Solana Token Listed\nContract: `{contract}`"
            try:
                if logo:
                    await bot.send_photo(CHAT_ID, photo=logo, caption=msg, parse_mode="Markdown")
                else:
                    await bot.send_message(CHAT_ID, text=msg, parse_mode="Markdown")
                print(f"Alert sent for {contract}")
            except Exception as e:
                print("Send error:", e)
            pending_alerts.remove(item)

async def main():
    try:
        await bot.send_message(CHAT_ID, text="Bot online (real mode, 2-hour delay).")
        print("Startup message sent to Telegram.")
    except Exception as e:
        print("Send error:", e)

    while True:
        print("Checking for new Solana tokens...")
        await fetch_new_tokens()
        await send_alerts()
        await asyncio.sleep(60)

if __name__ == "__main__":
    asyncio.run(main())
