import time, re, json, asyncio, requests
from bs4 import BeautifulSoup
from telegram import Bot

BOT_TOKEN = "8044229812:AAFbc0Ki4ZoCP_xfRRyBlozEPb77K7BiA_4"
CHAT_ID = "5087294020"

bot = Bot(token=BOT_TOKEN)
pending_alerts = []
seen = set()

def extract_pairs_from_page(html: str):
    soup = BeautifulSoup(html, "lxml")
    script = soup.find("script", string=lambda t: t and "pairs" in t)
    if not script:
        return []
    text = script.string

    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1:
        return []

    blob = text[start:end+1]
    blob = re.sub(r",(\s*[}\]])", r"\1", blob)

    try:
        data = json.loads(blob)
    except Exception:
        m = re.search(r'"pairs"\s*:\s*(\[[\s\S]*?])', text)
        if not m:
            return []
        try:
            pairs = json.loads(m.group(1))
            return pairs if isinstance(pairs, list) else []
        except Exception:
            return []

    def find_pairs(obj):
        if isinstance(obj, dict):
            for k, v in obj.items():
                if k == "pairs" and isinstance(v, list):
                    return v
                res = find_pairs(v)
                if res is not None:
                    return res
        elif isinstance(obj, list):
            for it in obj:
                res = find_pairs(it)
                if res is not None:
                    return res
        return None

    pairs = find_pairs(data)
    return pairs or []

async def fetch_new_tokens():
    url = "https://dexscreener.com/solana/new-pairs"
    headers = {"User-Agent": "Mozilla/5.0"}
    try:
        html = requests.get(url, headers=headers, timeout=15).text
        pairs = extract_pairs_from_page(html)

        now = time.time()
        for p in pairs:
            base = p.get("baseToken", {}) if isinstance(p, dict) else {}
            contract = base.get("address")
            logo = base.get("logoURI")

            if not contract:
                continue
            if contract in seen:
                continue
            seen.add(contract)

            # TEST delay = 30 sec. Change to 7200 for 2 hours
            notify_time = now + 30
            pending_alerts.append((notify_time, contract, logo))
    except Exception as e:
        print("Error fetching:", e)

async def send_alerts():
    now = time.time()
    for alert in list(pending_alerts):
        t, contract, logo = alert
        if now >= t:
            msg = f"🚨 New Solana Token Listed\nContract: `{contract}`"
            try:
                if logo:
                    await bot.send_photo(CHAT_ID, photo=logo, caption=msg, parse_mode="Markdown")
                else:
                    await bot.send_message(CHAT_ID, text=m
