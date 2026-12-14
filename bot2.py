import os, re, json, threading, requests, telebot
from telebot import types
from flask import Flask

BOT_TOKEN = os.environ.get("BOT_TOKEN", "9016177472:AAHcAyVV3N3W4tuzN10ckeHK7xO4vA64p64")
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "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")
ASOSIY_MODEL = "openai/gpt-oss-120b"

bot = telebot.TeleBot(BOT_TOKEN)
app = Flask(__name__)

berilgan_savollar, faol_testlar, foydalanuvchi_holati = {}, {}, {}

OYINLAR = {
    "🔥 Free Fire": "Garena Free Fire (personajlar, qurollar, xaritalar, petlar, Booyah qoidalari)",
    "🪖 PUBG Mobile": "PUBG Mobile (xaritalar Erangel/Miramar/Sanhok/Livik, qurollar, transportlar, rejimlar)",
    "⛏️ Minecraft": "Minecraft (moblar, bloklar, krafting, Nether, End, Ender Dragon, redstone)",
    "🟥 Roblox": "Roblox (mashhur o'yinlar Brookhaven, Blox Fruits, Adopt Me, Robux, studiya)",
}

DARAJALAR = {
    "🟢 Oson (Noob)": "boshlang'ich va hamma biladigan oson savollar",
    "🟡 O'rtacha (Pro)": "o'yinni yaxshi biladigan o'yinchilar uchun o'rtacha qiyinlikdagi savollar",
    "🔴 Qiyin (Legend)": "faqat haqiqiy ekspert geymerlar biladigan chuqur va qiyin savollar",
}


@app.route("/")
def home():
    return "OK", 200


def asosiy_klaviatura():
    m = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    m.add(*[types.KeyboardButton(o) for o in OYINLAR])
    return m


def daraja_klaviaturasi():
    m = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=1)
    for d in DARAJALAR:
        m.add(types.KeyboardButton(d))
    m.add(types.KeyboardButton("⬅️ Orqaga"))
    return m


def model_tanla(headers):
    url = "https://api.groq.com/openai/v1/chat/completions"
    for mid in [ASOSIY_MODEL, "openai/gpt-oss-20b", "llama-3.3-70b-versatile"]:
        try:
            r = requests.post(
                url,
                headers=headers,
                json={"model": mid, "messages": [{"role": "user", "content": "ok"}], "max_tokens": 5},
                timeout=12,
            )
            if r.status_code == 200:
                return mid
        except Exception:
            continue
    return ASOSIY_MODEL


def savollarni_ajrat(matn, oldingi):
    boshi, oxiri = matn.find("["), matn.rfind("]")
    if boshi == -1 or oxiri <= boshi:
        return []
    raw = matn[boshi:oxiri + 1]
    for nomzod in (raw, re.sub(r",\s*([\]}])", r"\1", raw)):
        try:
            royxat = json.loads(nomzod)
            if not isinstance(royxat, list):
                continue
            natija = []
            for item in royxat:
                if not isinstance(item, dict):
                    continue
                savol = str(item.get("savol", "")).strip()
                var = item.get("variantlar", [])
                if not savol or savol in oldingi or not isinstance(var, list):
                    continue
                variantlar = [str(v).strip()[:80] for v in var if str(v).strip()][:4]
                if len(variantlar) != 4:
                    continue
                tid = int(item.get("togri_index", 0))
                natija.append({
                    "savol": savol[:250],
                    "variantlar": variantlar,
                    "togri_index": tid if 0 <= tid < 4 else 0,
                })
                oldingi.add(savol)
            if natija:
                return natija[:10]
        except Exception:
            continue
    return []


@bot.message_handler(commands=["start"])
def start(message):
    ism = (message.from_user.first_name or "Do'stim").strip()
    bot.send_message(
        message.chat.id,
        f"Salom, **{ism}**! 😄 Xush kelibsan!\n"
        "Men o'yinlar bo'yicha viktorina o'tkazadigan quvnoq botman.\n\n"
        "Qaysi o'yindan test ishlaymiz? 👇",
        parse_mode="Markdown",
        reply_markup=asosiy_klaviatura(),
    )


@bot.message_handler(func=lambda m: m.text == "⬅️ Orqaga")
def orqaga(message):
    foydalanuvchi_holati.pop(message.chat.id, None)
    bot.send_message(message.chat.id, "Qaysi o'yinni tanlaysan? 👇", reply_markup=asosiy_klaviatura())


@bot.message_handler(func=lambda m: m.text in OYINLAR)
def oyin_tanla(message):
    foydalanuvchi_holati[message.chat.id] = message.text
    bot.send_message(
        message.chat.id,
        f"**{message.text}** — zo'r tanlov! 👍\nEndi qiyinlik darajasini tanla 👇",
        parse_mode="Markdown",
        reply_markup=daraja_klaviaturasi(),
    )


@bot.message_handler(func=lambda m: m.text in DARAJALAR)
def test_boshlash(message):
    uid = message.chat.id
    daraja = message.text
    oyin = foydalanuvchi_holati.get(uid, "🔥 Free Fire")
    if oyin not in OYINLAR:
        oyin = "🔥 Free Fire"

    bot.send_message(
        uid,
        f"⏳ **{oyin}** ({daraja}) bo'yicha 10 ta savol tayyorlayapman...",
        parse_mode="Markdown",
        reply_markup=asosiy_klaviatura(),
    )

    def ishla():
        kalit = f"{oyin}_{daraja}"
        berilgan_savollar.setdefault(uid, {}).setdefault(kalit, [])
        oldingi = set(berilgan_savollar[uid][kalit][-40:])
        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"}

        try:
            mid = model_tanla(headers)
            taqiq = " | ".join(list(oldingi)[-15:])
            prompt = (
                f"Mavzu: {OYINLAR[oyin]}. Qiyinlik: {DARAJALAR[daraja]}.\n"
                "O'zbek tilida 10 ta turli xil test savoli tuz.\n"
                "Javobni FAQAT quyidagi JSON massiv ko'rinishida qaytar (boshqa matn yozma):\n"
                '[{"savol": "Savol?", "variantlar": ["A", "B", "C", "D"], "togri_index": 0}]\n'
                "Qoidalar: savol <= 180 belgi, har bir variant <= 65 belgi, 4 ta variant, togri_index 0..3.\n"
                f"Oldingi savollarni takrorlama: {taqiq}"
            )

            savollar = []
            for _ in range(2):
                r = requests.post(
                    url,
                    headers=headers,
                    json={"model": mid, "messages": [{"role": "user", "content": prompt}], "temperature": 0.7, "max_tokens": 2500},
                    timeout=30,
                )
                if r.status_code == 200:
                    txt = r.json().get("choices", [{}])[0].get("message", {}).get("content", "")
                    savollar = savollarni_ajrat(txt, oldingi)
                    if savollar:
                        break
                else:
                    bot.send_message(uid, f"API xatosi ({r.status_code}): {r.text[:200]}")
                    return

            if not savollar:
                bot.send_message(uid, "Savol tuzishda xatolik bo'ldi, yana bir bor bosib ko'r 😅")
                return

            faol_testlar[uid] = {
                "oyin": oyin,
                "daraja": daraja,
                "jami": len(savollar),
                "yechilgan": 0,
                "togri": 0,
                "poll_javoblar": {},
            }

            for idx, item in enumerate(savollar, 1):
                berilgan_savollar[uid][kalit].append(item["savol"])
                msg = bot.send_poll(
                    uid,
                    f"{idx}/{len(savollar)}. {item['savol']}"[:295],
                    item["variantlar"],
                    type="quiz",
                    correct_option_id=item["togri_index"],
                    is_anonymous=False,
                )
                faol_testlar[uid]["poll_javoblar"][msg.poll.id] = item["togri_index"]

        except Exception as e:
            bot.send_message(uid, f"Texnik xatolik: {e}")

    threading.Thread(target=ishla, daemon=True).start()


@bot.message_handler(func=lambda m: True, content_types=["text"])
def boshqa_matn(message):
    bot.send_message(message.chat.id, "Menyudan o'yin tanla 👇", reply_markup=asosiy_klaviatura())


@bot.poll_answer_handler()
def poll_javob(poll_answer):
    uid, pid = poll_answer.user.id, poll_answer.poll_id
    tanlangan = poll_answer.option_ids[0] if poll_answer.option_ids else -1
    if uid in faol_testlar and pid in faol_testlar[uid]["poll_javoblar"]:
        if tanlangan == faol_testlar[uid]["poll_javoblar"][pid]:
            faol_testlar[uid]["togri"] += 1
        faol_testlar[uid]["yechilgan"] += 1
        t = faol_testlar[uid]
        if t["yechilgan"] >= t["jami"]:
            foiz = round((t["togri"] / t["jami"]) * 100)
            faol_testlar.pop(uid, None)
            bot.send_message(
                uid,
                f"🏁 **Test yakunlandi!** ({t['oyin']} — {t['daraja']})\n\n"
                f"✅ To'g'ri javoblar: **{t['togri']} / {t['jami']}** ({foiz}%)\n"
                "Yana o'ynaymizmi? 👇",
                parse_mode="Markdown",
                reply_markup=asosiy_klaviatura(),
            )


def botni_yurgiz():
    bot.remove_webhook()
    bot.infinity_polling(skip_pending=True, timeout=30, long_polling_timeout=25)


if __name__ == "__main__":
    threading.Thread(target=botni_yurgiz, daemon=True).start()
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
