import os, re, json, time, threading, requests, telebot
from telebot import types
from flask import Flask

BOT_TOKEN = os.environ.get("BOT_TOKEN", "9016177472:AAHcAyVV3N3W4tuzN10ckeHK7xO4vA64p64")
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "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")

BAZA_FAYL, KUNLIK_XP, KUNLIK_SEKUND, LEVEL_XP = "geymer_baza.json", 300, 86400, 500
bot = telebot.TeleBot(BOT_TOKEN)
app = Flask(__name__)

berilgan_savollar, faol_testlar, foydalanuvchi_holati = {}, {}, {}
FF_UID_KUTAYOTGANLAR = set()
baza_lock = threading.Lock()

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

MODELLAR = ["llama-3.3-70b-versatile", "llama-3.1-8b-instant", "gemma2-9b-it"]


@app.route("/")
def home():
    return "OK", 200


def bazani_yuklash():
    if not os.path.exists(BAZA_FAYL):
        return {}
    try:
        with open(BAZA_FAYL, "r", encoding="utf-8") as f:
            d = json.load(f)
            return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def bazani_saqlash(data):
    try:
        with open(BAZA_FAYL, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


reyting = bazani_yuklash()


def geymerni_royxatga_ol(user):
    uid = str(user.id)
    ism = (user.first_name or user.username or f"Geymer_{uid}").strip()
    with baza_lock:
        if uid not in reyting:
            reyting[uid] = {"ism": ism, "xp": 0, "oyinlar": 0, "oxirgi_kunlik": 0}
            bazani_saqlash(reyting)
        elif ism and reyting[uid].get("ism") != ism:
            reyting[uid]["ism"] = ism
            bazani_saqlash(reyting)
        return dict(reyting[uid])


def xp_qoshish(uid, miqdor, oyin_qosh=False):
    key = str(uid)
    with baza_lock:
        if key not in reyting:
            reyting[key] = {"ism": f"Geymer_{key}", "xp": 0, "oyinlar": 0, "oxirgi_kunlik": 0}
        reyting[key]["xp"] = max(0, int(reyting[key].get("xp", 0)) + miqdor)
        if oyin_qosh:
            reyting[key]["oyinlar"] = int(reyting[key].get("oyinlar", 0)) + 1
        bazani_saqlash(reyting)


def reyting_orni_ol(uid):
    key = str(uid)
    with baza_lock:
        s = sorted(reyting.items(), key=lambda x: int(x[1].get("xp", 0)), reverse=True)
        for i, (k, _) in enumerate(s, 1):
            if k == key:
                return i, len(s)
        return len(s) + 1, len(s) + 1


def level_hisobla(xp):
    xp = max(0, int(xp))
    return (xp // LEVEL_XP) + 1, LEVEL_XP - (xp % LEVEL_XP)


def unvon_aniqla(xp):
    for chegara, unvon in [
        (50000, "🌌 Koinot Geymeri"),
        (20000, "⚡ Cyber God"),
        (10000, "💎 Global Elite"),
        (5000, "👑 Afsonaviy Geymer"),
        (2000, "🔥 Pro Geymer"),
        (800, "⚔️ Tajribali O'yinchi"),
    ]:
        if xp >= chegara:
            return unvon
    return "🐣 Quvnoq Boshlovchi"


def asosiy_klaviatura():
    m = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    m.add(*[types.KeyboardButton(o) for o in OYINLAR])
    m.add(types.KeyboardButton("🏆 Reyting"), types.KeyboardButton("🎁 Kunlik +300 XP"))
    m.add(types.KeyboardButton("📊 Mening XP va o'rnim"), types.KeyboardButton("🆔 FF UID tekshirish"))
    return m


def daraja_klaviaturasi():
    m = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=1)
    for d in DARAJALAR:
        m.add(types.KeyboardButton(d))
    m.add(types.KeyboardButton("⬅️ Orqaga"))
    return m


def ff_uid_aniqla(uid_raqam):
    uid_raqam = uid_raqam.strip()
    if not uid_raqam.isdigit() or len(uid_raqam) < 5:
        return None
    for url in [f"https://glob-info2.vercel.app/info?uid={uid_raqam}", f"https://ff-info-api.vercel.app/info?uid={uid_raqam}"]:
        try:
            r = requests.get(url, timeout=10)
            if r.status_code != 200:
                continue
            d = r.json()
            if not isinstance(d, dict):
                continue
            b = d.get("basicInfo") if isinstance(d.get("basicInfo"), dict) else {}
            p = d.get("data") if isinstance(d.get("data"), dict) else {}
            nom = b.get("nickname") or d.get("nickname") or p.get("nickname") or d.get("name")
            if nom:
                return {
                    "uid": uid_raqam,
                    "ism": str(nom).strip(),
                    "level": b.get("level") or d.get("level") or p.get("level"),
                    "region": b.get("region") or d.get("region") or p.get("region"),
                }
        except Exception:
            continue
    return None


def model_tanla(headers):
    url = "https://api.groq.com/openai/v1/chat/completions"
    for mid in MODELLAR:
        try:
            r = requests.post(url, headers=headers, json={"model": mid, "messages": [{"role": "user", "content": "ok"}], "max_tokens": 5}, timeout=10)
            if r.status_code == 200:
                return mid
        except Exception:
            continue
    return "llama-3.3-70b-versatile"


def savol_ajrat(matn, oldingi):
    boshi, oxiri = matn.find("{"), matn.rfind("}")
    if boshi == -1 or oxiri <= boshi:
        return None
    raw = matn[boshi:oxiri + 1]
    for nomzod in (raw, re.sub(r",\s*([\]}])", r"\1", raw)):
        try:
            item = json.loads(nomzod)
            savol = str(item.get("savol", "")).strip()
            var = item.get("variantlar", [])
            if not savol or savol in oldingi or not isinstance(var, list):
                continue
            variantlar = [str(v).strip()[:80] for v in var if str(v).strip()][:4]
            if len(variantlar) != 4:
                continue
            tid = int(item.get("togri_index", 0))
            return {"savol": savol[:250], "variantlar": variantlar, "togri_index": tid if 0 <= tid < 4 else 0}
        except Exception:
            continue
    return None


@bot.message_handler(commands=["start"])
def start(message):
    FF_UID_KUTAYOTGANLAR.discard(message.chat.id)
    g = geymerni_royxatga_ol(message.from_user)
    orn, jami = reyting_orni_ol(message.chat.id)
    xp = int(g.get("xp", 0))
    lvl, qolgan = level_hisobla(xp)
    bot.send_message(
        message.chat.id,
        f"Salom, **{g['ism']}**! 😄\n⚡ XP: **{xp}** | 📈 Level: **{lvl}** (+{qolgan} XP)\n🏅 Reyting: **#{orn}** / {jami}\n\nO'yinni tanla 👇",
        parse_mode="Markdown",
        reply_markup=asosiy_klaviatura()
    )


@bot.message_handler(func=lambda m: m.text == "🎁 Kunlik +300 XP")
def kunlik_xp(message):
    FF_UID_KUTAYOTGANLAR.discard(message.chat.id)
    geymerni_royxatga_ol(message.from_user)
    key, hozir = str(message.chat.id), int(time.time())
    with baza_lock:
        otgan = hozir - int(reyting[key].get("oxirgi_kunlik", 0))
        if otgan < KUNLIK_SEKUND:
            q = KUNLIK_SEKUND - otgan
            bot.send_message(message.chat.id, f"⏳ Yana **{q // 3600} soat {(q % 3600) // 60} daqiqa** qoldi!", parse_mode="Markdown")
            return
        reyting[key]["xp"] = int(reyting[key].get("xp", 0)) + KUNLIK_XP
        reyting[key]["oxirgi_kunlik"] = hozir
        yangi_xp = reyting[key]["xp"]
        bazani_saqlash(reyting)
    bot.send_message(message.chat.id, f"🎁 **+{KUNLIK_XP} XP** qo'shildi! Jami: **{yangi_xp} XP**", parse_mode="Markdown", reply_markup=asosiy_klaviatura())


@bot.message_handler(func=lambda m: m.text == "⬅️ Orqaga")
def orqaga(message):
    FF_UID_KUTAYOTGANLAR.discard(message.chat.id)
    foydalanuvchi_holati.pop(message.chat.id, None)
    bot.send_message(message.chat.id, "Bosh menyu 👇", reply_markup=asosiy_klaviatura())


@bot.message_handler(func=lambda m: m.text == "📊 Mening XP va o'rnim")
def profil(message):
    FF_UID_KUTAYOTGANLAR.discard(message.chat.id)
    g = geymerni_royxatga_ol(message.from_user)
    orn, jami = reyting_orni_ol(message.chat.id)
    xp = int(g.get("xp", 0))
    lvl, qolgan = level_hisobla(xp)
    bot.send_message(
        message.chat.id,
        f"👤 **{g['ism']}**\n⚡ XP: **{xp}**\n📈 Level: **{lvl}** (yana +{qolgan} XP)\n🏅 O'rin: **#{orn}** / {jami}\n🎖 {unvon_aniqla(xp)}",
        parse_mode="Markdown",
        reply_markup=asosiy_klaviatura()
    )


@bot.message_handler(func=lambda m: m.text == "🏆 Reyting")
def top(message):
    FF_UID_KUTAYOTGANLAR.discard(message.chat.id)
    geymerni_royxatga_ol(message.from_user)
    with baza_lock:
        s = sorted(reyting.items(), key=lambda x: int(x[1].get("xp", 0)), reverse=True)[:15]
    if not s:
        bot.send_message(message.chat.id, "Reyting bo'sh.")
        return
    matn = "🏆 **TOP GEYMERLAR:**\n\n" + "".join(f"{i}. {u.get('ism', 'Geymer')} — **{u.get('xp', 0)} XP**\n" for i, (_, u) in enumerate(s, 1))
    bot.send_message(message.chat.id, matn, parse_mode="Markdown", reply_markup=asosiy_klaviatura())


@bot.message_handler(func=lambda m: m.text == "🆔 FF UID tekshirish")
def ff_sorash(message):
    FF_UID_KUTAYOTGANLAR.add(message.chat.id)
    bot.send_message(message.chat.id, "🆔 Free Fire UID raqamini yuboring:")


@bot.message_handler(func=lambda m: m.text in OYINLAR)
def oyin_tanla(message):
    FF_UID_KUTAYOTGANLAR.discard(message.chat.id)
    geymerni_royxatga_ol(message.from_user)
    foydalanuvchi_holati[message.chat.id] = message.text
    bot.send_message(message.chat.id, f"**{message.text}** tanlandi! Darajani tanlang 👇", parse_mode="Markdown", reply_markup=daraja_klaviaturasi())


@bot.message_handler(func=lambda m: m.text in DARAJALAR)
def test_boshlash(message):
    FF_UID_KUTAYOTGANLAR.discard(message.chat.id)
    geymerni_royxatga_ol(message.from_user)
    uid = message.chat.id
    daraja = message.text
    oyin = foydalanuvchi_holati.get(uid, "🔥 Free Fire")
    if oyin not in OYINLAR:
        oyin = "🔥 Free Fire"
    bot.send_message(uid, f"⏳ **{oyin}** ({daraja}) bo'yicha 10 ta savol tayyorlanmoqda...", parse_mode="Markdown", reply_markup=asosiy_klaviatura())

    def ishla():
        kalit = f"{oyin}_{daraja}"
        berilgan_savollar.setdefault(uid, {}).setdefault(kalit, [])
        oldingi = set(berilgan_savollar[uid][kalit][-40:])
        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"}
        try:
            mid = model_tanla(headers)
            savollar = []
            for i in range(1, 11):
                taqiq = " | ".join(list(oldingi)[-12:])
                prompt = (
                    f"Mavzu: {OYINLAR[oyin]}. Qiyinlik: {DARAJALAR[daraja]}.\n"
                    f"O'zbek tilida {i}-savol uchun FAQAT 1 ta JSON savol tuz:\n"
                    '{"savol": "Savol?", "variantlar": ["A", "B", "C", "D"], "togri_index": 0}\n'
                    f"Oldingi savollar: {taqiq}"
                )
                for _ in range(2):
                    r = requests.post(url, headers=headers, json={"model": mid, "messages": [{"role": "user", "content": prompt}], "temperature": 0.7}, timeout=20)
                    if r.status_code == 200:
                        txt = r.json().get("choices", [{}])[0].get("message", {}).get("content", "")
                        s = savol_ajrat(txt, oldingi)
                        if s:
                            savollar.append(s)
                            oldingi.add(s["savol"])
                            break
            if not savollar:
                bot.send_message(uid, "Savol tuzishda xatolik bo'ldi, qayta urinib ko'ring 😅")
                return
            faol_testlar[uid] = {"oyin": oyin, "daraja": daraja, "jami": len(savollar), "yechilgan": 0, "togri": 0, "poll_javoblar": {}}
            for idx, item in enumerate(savollar, 1):
                berilgan_savollar[uid][kalit].append(item["savol"])
                msg = bot.send_poll(uid, f"{idx}/{len(savollar)}. {item['savol']}"[:295], item["variantlar"], type="quiz", correct_option_id=item["togri_index"], is_anonymous=False)
                faol_testlar[uid]["poll_javoblar"][msg.poll.id] = item["togri_index"]
        except Exception as e:
            bot.send_message(uid, f"Xatolik: {e}")

    threading.Thread(target=ishla, daemon=True).start()


@bot.message_handler(func=lambda m: True, content_types=["text"])
def boshqa_matn(message):
    uid = message.chat.id
    if uid in FF_UID_KUTAYOTGANLAR:
        FF_UID_KUTAYOTGANLAR.discard(uid)
        info = ff_uid_aniqla(message.text or "")
        if not info:
            bot.send_message(uid, "UID topilmadi 😅 Qayta urinib ko'ring.", reply_markup=asosiy_klaviatura())
            return
        bot.send_message(uid, f"👤 Nik: **{info['ism']}**\n🔢 UID: `{info['uid']}`\n📈 Level: {info['level']}\n🌍 Region: {info['region']}", parse_mode="Markdown", reply_markup=asosiy_klaviatura())
        return
    bot.send_message(uid, "Menyudan tugma tanlang 👇", reply_markup=asosiy_klaviatura())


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
            xp_ball = 60 if "Qiyin" in t["daraja"] else (40 if "O'rtacha" in t["daraja"] else 20)
            qoshilgan = t["togri"] * xp_ball
            xp_qoshish(uid, qoshilgan, oyin_qosh=True)
            orn, jami_r = reyting_orni_ol(uid)
            with baza_lock:
                jami_xp = int(reyting.get(str(uid), {}).get("xp", 0))
            faol_testlar.pop(uid, None)
            bot.send_message(uid, f"🏁 **Test tugadi!**\n✅ To'g'ri: **{t['togri']}/{t['jami']}**\n⚡ +**{qoshilgan} XP** (Jami: **{jami_xp} XP**)\n🏅 O'rin: **#{orn}**/{jami_r}", parse_mode="Markdown", reply_markup=asosiy_klaviatura())


def botni_yurgiz():
    bot.remove_webhook()
    bot.infinity_polling(skip_pending=True, timeout=30, long_polling_timeout=25)


if __name__ == "__main__":
    threading.Thread(target=botni_yurgiz, daemon=True).start()
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
