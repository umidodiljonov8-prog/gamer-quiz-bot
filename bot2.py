import os
import re
import json
import time
import threading
import requests
import telebot
from telebot import types
from flask import Flask

BOT_TOKEN = os.environ.get("BOT_TOKEN", "9016177472:AAHcAyVV3N3W4tuzN10ckeHK7xO4vA64p64")
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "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")

BAZA_FAYL = "geymer_baza.json"
KUNLIK_XP = 300
KUNLIK_SEKUND = 24 * 60 * 60
LEVEL_XP = 500  # Har 500 XP da +1 Level (cheksiz)

bot = telebot.TeleBot(BOT_TOKEN)

berilgan_savollar = {}
faol_testlar = {}
foydalanuvchi_holati = {}
FF_UID_KUTAYOTGANLAR = set()
baza_lock = threading.Lock()

OYINLAR = {
    "🔥 Free Fire": "Garena Free Fire (personajlar, qurollar, xaritalar, petlar, Booyah qoidalari)",
    "🪖 PUBG Mobile": "PUBG Mobile (xaritalar Erangel/Miramar/Sanhok/Livik, qurollar, transportlar, rejimlar)",
    "⛏️ Minecraft": "Minecraft (moblar, bloklar, krafting, Nether, End, Ender Dragon, redstone)",
    "🟥 Roblox": "Roblox (mashhur o'yinlar Brookhaven, Blox Fruits, Adopt Me, Robux, studiya)",
    "🎲 Aralash (4 o'yin)": "Free Fire, PUBG Mobile, Minecraft va Roblox o'yinlaridan aralash qiziqarli faktlar"
}

DARAJALAR = {
    "🟢 Oson (Noob)": "boshlang'ich va hamma biladigan oson savollar",
    "🟡 O'rtacha (Pro)": "o'yinni yaxshi biladigan o'yinchilar uchun o'rtacha qiyinlikdagi savollar",
    "🔴 Qiyin (Legend)": "faqat haqiqiy ekspert geymerlar biladigan chuqur va qiyin savollar"
}

MENYU_TUGMALARI = set(OYINLAR.keys()) | set(DARAJALAR.keys()) | {
    "🏆 Reyting",
    "🎁 Kunlik +300 XP",
    "📊 Mening XP va o'rnim",
    "⬅️ Orqaga",
    "🆔 FF UID tekshirish",
}


def bazani_yuklash() -> dict:
    if not os.path.exists(BAZA_FAYL):
        return {}
    try:
        with open(BAZA_FAYL, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def bazani_saqlash(data: dict):
    try:
        with open(BAZA_FAYL, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


reyting = bazani_yuklash()


def geymerni_royxatga_ol(user) -> dict:
    uid = str(user.id)
    ism = (user.first_name or user.username or f"Geymer_{uid}").strip()
    with baza_lock:
        if uid not in reyting:
            reyting[uid] = {
                "ism": ism,
                "xp": 0,
                "oyinlar": 0,
                "oxirgi_kunlik": 0
            }
            bazani_saqlash(reyting)
        else:
            if ism and reyting[uid].get("ism") != ism:
                reyting[uid]["ism"] = ism
                bazani_saqlash(reyting)
        return reyting[uid]


def xp_qoshish(uid: int, miqdor: int, oyin_qosh: bool = False):
    key = str(uid)
    with baza_lock:
        if key not in reyting:
            reyting[key] = {
                "ism": f"Geymer_{key}",
                "xp": 0,
                "oyinlar": 0,
                "oxirgi_kunlik": 0
            }
        reyting[key]["xp"] = max(0, int(reyting[key].get("xp", 0)) + miqdor)
        if oyin_qosh:
            reyting[key]["oyinlar"] = int(reyting[key].get("oyinlar", 0)) + 1
        bazani_saqlash(reyting)


def reyting_orni_ol(uid: int) -> tuple[int, int]:
    key = str(uid)
    with baza_lock:
        saralangan = sorted(
            reyting.items(),
            key=lambda item: int(item[1].get("xp", 0)),
            reverse=True
        )
        jami = len(saralangan)
        for idx, (k, _) in enumerate(saralangan, start=1):
            if k == key:
                return idx, jami
        return jami + 1, jami + 1


def level_hisobla(xp: int) -> tuple[int, int]:
    xp = max(0, int(xp))
    level = (xp // LEVEL_XP) + 1
    qolgan_xp = LEVEL_XP - (xp % LEVEL_XP)
    return level, qolgan_xp


def unvon_aniqla(xp: int) -> str:
    if xp >= 50000:
        return "🌌 Koinot Geymeri (Klaviaturadan ham tez!)"
    elif xp >= 20000:
        return "⚡ Cyber God (Botlar ham salom beradi)"
    elif xp >= 10000:
        return "💎 Global Elite (Kuchli o'yinchi)"
    elif xp >= 5000:
        return "👑 Afsonaviy Geymer (Grandmaster)"
    elif xp >= 2000:
        return "🔥 Pro Geymer (Ishonchli squad)"
    elif xp >= 800:
        return "⚔️ Tajribali O'yinchi (Yaxshi temp)"
    else:
        return "🐣 Quvnoq Boshlovchi (Hali hammasi oldinda!)"


def asosiy_klaviatura():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    tugmalar = [types.KeyboardButton(oyin) for oyin in OYINLAR.keys()]
    markup.add(*tugmalar)
    markup.add(
        types.KeyboardButton("🏆 Reyting"),
        types.KeyboardButton("🎁 Kunlik +300 XP")
    )
    markup.add(
        types.KeyboardButton("📊 Mening XP va o'rnim"),
        types.KeyboardButton("🆔 FF UID tekshirish")
    )
    return markup


def daraja_klaviaturasi():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=1)
    for d in DARAJALAR.keys():
        markup.add(types.KeyboardButton(d))
    markup.add(types.KeyboardButton("⬅️ Orqaga"))
    return markup


def mavjud_model_top(headers: dict) -> str:
    try:
        r = requests.get("https://api.groq.com/openai/v1/models", headers=headers, timeout=15)
        if r.status_code == 200:
            models = r.json().get("data", [])
            for m in models:
                mid = m.get("id", "")
                if mid and "whisper" not in mid.lower() and "guard" not in mid.lower():
                    return mid
    except Exception:
        pass
    return "openai/gpt-oss-20b"


def vaqt_formatla(sekund: int) -> str:
    sekund = max(0, int(sekund))
    soat = sekund // 3600
    daqiqa = (sekund % 3600) // 60
    return f"{soat} soat {daqiqa} daqiqa"


def ff_uid_aniqla(uid_raqam: str):
    uid_raqam = uid_raqam.strip()
    if not uid_raqam.isdigit() or len(uid_raqam) < 5:
        return None

    endpoints = [
        f"https://glob-info2.vercel.app/info?uid={uid_raqam}",
        f"https://ff-info-api.vercel.app/info?uid={uid_raqam}",
    ]

    for url in endpoints:
        try:
            r = requests.get(url, timeout=12)
            if r.status_code != 200:
                continue
            data = r.json()
            if not isinstance(data, dict):
                continue

            basic = data.get("basicInfo") if isinstance(data.get("basicInfo"), dict) else {}
            profile = data.get("data") if isinstance(data.get("data"), dict) else {}

            nom = (
                basic.get("nickname")
                or data.get("nickname")
                or profile.get("nickname")
                or data.get("name")
                or profile.get("name")
            )

            if nom:
                level = basic.get("level") or data.get("level") or profile.get("level")
                region = basic.get("region") or data.get("region") or profile.get("region")
                return {
                    "uid": uid_raqam,
                    "ism": str(nom).strip(),
                    "level": level,
                    "region": region,
                }
        except Exception:
            continue

    return None


@bot.message_handler(commands=["start"])
def start(message):
    FF_UID_KUTAYOTGANLAR.discard(message.chat.id)
    geymer = geymerni_royxatga_ol(message.from_user)
    orn, jami = reyting_orni_ol(message.chat.id)
    xp = int(geymer.get("xp", 0))
    lvl, qolgan = level_hisobla(xp)

    bot.send_message(
        message.chat.id,
        f"Salom, **{geymer['ism']}**! 😄 Xush kelibsan, do'stim!\n"
        "Men o'yinlar haqida hazil-mutoiba bilan viktorina o'tkazadigan quvnoq botman. Xato qilsang ham xafa bo'lmayman, aksincha qo'llab-quvvatlayman 😉\n\n"
        f"Seni allaqachon reytingga yozib qo'ydim:\n"
        f"⚡ XP: **{xp} XP** (cheksiz o'sadi!)\n"
        f"📈 Level: **{lvl}** (keyingi levelgacha yana +{qolgan} XP kerak)\n"
        f"🏅 Reyting: **#{orn}** / {jami}\n"
        f"🎁 Unutma, har kuni **+300 XP** sovg'a bor!\n\n"
        "Bugun qaysi o'yindan boshlaymiz? 👇",
        parse_mode="Markdown",
        reply_markup=asosiy_klaviatura()
    )


@bot.message_handler(func=lambda m: m.text == "🎁 Kunlik +300 XP")
def kunlik_xp_olish(message):
    FF_UID_KUTAYOTGANLAR.discard(message.chat.id)
    geymerni_royxatga_ol(message.from_user)
    key = str(message.chat.id)
    hozir = int(time.time())

    with baza_lock:
        oxirgi = int(reyting[key].get("oxirgi_kunlik", 0))
        otgan = hozir - oxirgi

        if otgan < KUNLIK_SEKUND:
            qolgan = KUNLIK_SEKUND - otgan
            bot.send_message(
                message.chat.id,
                f"Haha, shoshma-chi! 😅 Kunlik **+{KUNLIK_XP} XP** sovg'angni boya oluvding-ku.\n"
                f"Yana bir ulushga **{vaqt_formatla(qolgan)}** qoldi, ungacha bitta test yechib turaylikmi? 🎮",
                parse_mode="Markdown",
                reply_markup=asosiy_klaviatura()
            )
            return

        eski_xp = int(reyting[key].get("xp", 0))
        eski_lvl, _ = level_hisobla(eski_xp)
        yangi_xp = eski_xp + KUNLIK_XP
        reyting[key]["xp"] = yangi_xp
        reyting[key]["oxirgi_kunlik"] = hozir
        bazani_saqlash(reyting)

    yangi_lvl, qolgan_xp = level_hisobla(yangi_xp)
    orn, jami = reyting_orni_ol(message.chat.id)
    lvl_xabar = f"\n🥳 **Voy-bo'! Leveling {yangi_lvl} ga ko'tarildi!**" if yangi_lvl > eski_lvl else ""

    bot.send_message(
        message.chat.id,
        f"🎁 **Mana senga +{KUNLIK_XP} XP!** Halol mehnat, chiroyli sovg'a! 😄{lvl_xabar}\n\n"
        f"⚡ Jami XP: **{yangi_xp} XP**\n"
        f"📈 Level: **{yangi_lvl}** (keyingi levelgacha +{qolgan_xp} XP)\n"
        f"🏅 Reytingda: **#{orn}** / {jami}\n"
        f"🎖 Unvoning: **{unvon_aniqla(yangi_xp)}**",
        parse_mode="Markdown",
        reply_markup=asosiy_klaviatura()
    )


@bot.message_handler(func=lambda m: m.text == "⬅️ Orqaga")
def orqaga(message):
    FF_UID_KUTAYOTGANLAR.discard(message.chat.id)
    geymerni_royxatga_ol(message.from_user)
    foydalanuvchi_holati.pop(message.chat.id, None)
    bot.send_message(
        message.chat.id,
        "Orqaga qaytdik, muammo yo'q! 😊 Qaysi o'yinni ko'ramiz? 👇",
        reply_markup=asosiy_klaviatura()
    )


@bot.message_handler(func=lambda m: m.text == "📊 Mening XP va o'rnim")
def mening_natijam(message):
    FF_UID_KUTAYOTGANLAR.discard(message.chat.id)
    geymer = geymerni_royxatga_ol(message.from_user)
    uid = message.chat.id
    orn, jami = reyting_orni_ol(uid)
    xp = int(geymer.get("xp", 0))
    lvl, qolgan_xp = level_hisobla(xp)

    bot.send_message(
        uid,
        f"😎 **Geymer profili:** {geymer['ism']}\n"
        f"⚡ **XP:** {xp} XP (cheksiz yig'ilaveradi)\n"
        f"📈 **Level:** {lvl} (yana +{qolgan_xp} XP yig'sang, ko'tarilasan!)\n"
        f"🏅 **Reytingdagi o'rning:** #{orn} / {jami}\n"
        f"🎖 **Unvon:** {unvon_aniqla(xp)}\n"
        f"🎮 **Yopilgan testlar:** {geymer.get('oyinlar', 0)} ta",
        parse_mode="Markdown",
        reply_markup=asosiy_klaviatura()
    )


@bot.message_handler(func=lambda m: m.text == "🏆 Reyting")
def top_geymerlar(message):
    FF_UID_KUTAYOTGANLAR.discard(message.chat.id)
    geymerni_royxatga_ol(message.from_user)
    uid = str(message.chat.id)

    with baza_lock:
        if not reyting:
            bot.send_message(
                message.chat.id,
                "Reyting hali bo'm-bo'sh, birinchi bo'lib taxtni egalla! 👑",
                reply_markup=asosiy_klaviatura()
            )
            return

        saralangan = sorted(
            reyting.items(),
            key=lambda item: int(item[1].get("xp", 0)),
            reverse=True
        )
        top_15 = saralangan[:15]

    matn = "🏆 **TOP GEYMERLAR RO'YXATI:**\n\n"
    medallar = ["🥇", "🥈", "🥉"]
    for i, (k, u) in enumerate(top_15, start=1):
        belgi = medallar[i - 1] if i <= 3 else f"**{i}.**"
        u_xp = int(u.get("xp", 0))
        u_lvl, _ = level_hisobla(u_xp)
        siz_belgi = " ◀️ Mana sen!" if k == uid else ""
        matn += f"{belgi} {u.get('ism', 'Geymer')} — **{u_xp} XP** (Lvl {u_lvl}){siz_belgi}\n"

    orn, jami = reyting_orni_ol(message.chat.id)
    matn += f"\n📍 Sening o'rning: **#{orn}** / {jami} (bir oz XP qo'shsak, yanayam yuqoriga chiqamiz!)"

    bot.send_message(message.chat.id, matn, parse_mode="Markdown", reply_markup=asosiy_klaviatura())


@bot.message_handler(func=lambda m: m.text == "🆔 FF UID tekshirish")
def ff_uid_sorash(message):
    geymerni_royxatga_ol(message.from_user)
    FF_UID_KUTAYOTGANLAR.add(message.chat.id)
    bot.send_message(
        message.chat.id,
        "🆔 **Free Fire UID tekshirish vaqti!**\n"
        "Qani, qaysi akkauntni razvedka qilamiz? 😄 UID raqamini (faqat raqam) yozib yubor 👇",
        parse_mode="Markdown",
        reply_markup=asosiy_klaviatura()
    )


@bot.message_handler(func=lambda m: m.text in OYINLAR)
def oyin_tanlandi(message):
    FF_UID_KUTAYOTGANLAR.discard(message.chat.id)
    geymerni_royxatga_ol(message.from_user)
    uid = message.chat.id
    foydalanuvchi_holati[uid] = message.text
    bot.send_message(
        uid,
        f"**{message.text}** — zo'r tanlov! 👍\nEndi qaysi kayfiyatda o'ynaymiz? Darajani tanla 👇",
        parse_mode="Markdown",
        reply_markup=daraja_klaviaturasi()
    )


@bot.message_handler(func=lambda m: m.text in DARAJALAR)
def test_boshlash(message):
    FF_UID_KUTAYOTGANLAR.discard(message.chat.id)
    geymerni_royxatga_ol(message.from_user)
    uid = message.chat.id
    daraja = message.text
    oyin = foydalanuvchi_holati.get(uid, "🎲 Aralash (4 o'yin)")

    bot.send_message(
        uid,
        f"⏳ **{oyin}** ({daraja}) bo'yicha 10 ta savol pishiryapman... Bir oz choy ichib turibsanmi? 😄",
        parse_mode="Markdown",
        reply_markup=asosiy_klaviatura()
    )

    kalit = f"{oyin}_{daraja}"
    berilgan_savollar.setdefault(uid, {}).setdefault(kalit, [])
    oldingi = set(berilgan_savollar[uid][kalit][-30:])

    url = "https://api.groq.com/openai/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {GROQ_API_KEY}",
        "Content-Type": "application/json",
    }
    model_nomi = "openai/gpt-oss-20b"

    try:
        test_r = requests.post(
            url,
            headers=headers,
            json={"model": model_nomi, "messages": [{"role": "user", "content": "ok"}], "temperature": 0.2},
            timeout=15
        )
        if test_r.status_code == 404:
            model_nomi = mavjud_model_top(headers)
    except Exception:
        pass

    def bitta_savol_ol(tartib_raqami: int):
        taqiq_roxyat = list(oldingi)[-15:]
        taqiq = ("Oldingi savollar: " + " | ".join(taqiq_roxyat)) if taqiq_roxyat else ""

        prompt = (
            f"Mavzu: {OYINLAR[oyin]}. Qiyinlik: {DARAJALAR[daraja]}.\n"
            f"O'zbek tilida {tartib_raqami}-savol uchun FAQAT 1 ta test savoli tuz.\n"
            "Javobni FAQAT quyidagi ko'rinishda qaytar (boshqa matn yozma):\n"
            '{"savol": "Savol matni?", "variantlar": ["A", "B", "C", "D"], "togri_index": 0}\n'
            "Qoidalar: savol <= 180 belgi, har bir variant <= 70 belgi, 4 ta variant, togri_index 0..3.\n"
            f"{taqiq}"
        )

        for _ in range(2):
            data = {
                "model": model_nomi,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.7
            }
            resp = requests.post(url, headers=headers, json=data, timeout=30)
            res = resp.json()

            if resp.status_code != 200 or "choices" not in res:
                continue

            matn = res["choices"][0]["message"].get("content", "")
            boshi = matn.find("{")
            oxiri = matn.rfind("}")
            if boshi == -1 or oxiri == -1 or oxiri <= boshi:
                continue

            raw = matn[boshi:oxiri + 1]
            toza = re.sub(r",\s*([\]}])", r"\1", raw)

            for nomzod in (raw, toza):
                try:
                    item = json.loads(nomzod)
                    if not isinstance(item, dict):
                        continue
                    savol_raw = str(item.get("savol", "")).strip()
                    var_raw = item.get("variantlar", [])
                    if not savol_raw or not isinstance(var_raw, list) or savol_raw in oldingi:
                        continue
                    variantlar = [str(v).strip()[:90] for v in var_raw if str(v).strip()][:4]
                    if len(variantlar) < 2:
                        continue
                    try:
                        togri_id = int(item.get("togri_index", 0))
                    except (ValueError, TypeError):
                        togri_id = 0
                    if not (0 <= togri_id < len(variantlar)):
                        togri_id = 0

                    return {
                        "savol": savol_raw,
                        "variantlar": variantlar,
                        "togri_index": togri_id
                    }
                except json.JSONDecodeError:
                    continue
        return None

    try:
        savollar = []
        for i in range(1, 11):
            s = bitta_savol_ol(i)
            if s:
                savollar.append(s)
                oldingi.add(s["savol"])

        if not savollar:
            bot.send_message(
                uid,
                "Voy, hozir savollar biroz uyatchanlik qilib qoldi 😅 Yana bir marta bosib yubor!"
            )
            return

        faol_testlar[uid] = {
            "oyin": oyin,
            "daraja": daraja,
            "jami": len(savollar),
            "yechilgan": 0,
            "togri": 0,
            "poll_javoblar": {}
        }

        for idx, item in enumerate(savollar, start=1):
            savol_matni = f"{idx}/{len(savollar)}. {item['savol']}"[:295]
            togri_id = item["togri_index"]
            berilgan_savollar[uid][kalit].append(item["savol"])

            msg = bot.send_poll(
                chat_id=uid,
                question=savol_matni,
                options=item["variantlar"],
                type="quiz",
                correct_option_id=togri_id,
                is_anonymous=False
            )
            faol_testlar[uid]["poll_javoblar"][msg.poll.id] = togri_id

    except Exception as e:
        bot.send_message(
            uid,
            f"Kichik texnik sho'xlik bo'ldi: {e}\nXafa bo'lmay, yana bir urinib ko'ramiz! 😊"
        )


@bot.poll_answer_handler()
def handle_poll_answer(poll_answer):
    uid = poll_answer.user.id
    poll_id = poll_answer.poll_id
    tanlangan = poll_answer.option_ids[0] if poll_answer.option_ids else -1

    with baza_lock:
        key = str(uid)
        if key not in reyting:
            ism = (poll_answer.user.first_name or poll_answer.user.username or f"Geymer_{key}").strip()
            reyting[key] = {"ism": ism, "xp": 0, "oyinlar": 0, "oxirgi_kunlik": 0}
            bazani_saqlash(reyting)

    if uid in faol_testlar and poll_id in faol_testlar[uid]["poll_javoblar"]:
        togri_id = faol_testlar[uid]["poll_javoblar"][poll_id]
        faol_testlar[uid]["yechilgan"] += 1
        if tanlangan == togri_id:
            faol_testlar[uid]["togri"] += 1

        jami = faol_testlar[uid]["jami"]
        yechilgan = faol_testlar[uid]["yechilgan"]
        togri = faol_testlar[uid]["togri"]
        oyin = faol_testlar[uid]["oyin"]
        daraja = faol_testlar[uid]["daraja"]

        if yechilgan >= jami:
            foiz = round((togri / jami) * 100)
            bir_togri_xp = 60 if "Qiyin" in daraja else (40 if "O'rtacha" in daraja else 20)
            qoshilgan_xp = togri * bir_togri_xp

            eski_xp = int(reyting.get(str(uid), {}).get("xp", 0))
            eski_lvl, _ = level_hisobla(eski_xp)

            xp_qoshish(uid, qoshilgan_xp, oyin_qosh=True)
            orn, jami_reyting = reyting_orni_ol(uid)
            jami_xp = int(reyting.get(str(uid)
