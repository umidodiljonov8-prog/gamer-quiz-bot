def json_ajratish(matn: str):
    if not matn:
        return None

    kod_blok = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", matn, re.DOTALL | re.IGNORECASE)
    nomzodlar = []
    if kod_blok:
        nomzodlar.append(kod_blok.group(1))

    boshi = matn.find("{")
    oxiri = matn.rfind("}")
    if boshi != -1 and oxiri != -1 and oxiri > boshi:
        nomzodlar.append(matn[boshi:oxiri + 1])

    for raw in nomzodlar:
        # Verguldan oldingi ortiqcha vergullarni tozalash (masalan: ,] yoki ,})
        toza = re.sub(r",\s*([\]}])", r"\1", raw)
        for urinish in (raw, toza):
            try:
                data = json.loads(urinish)
                if isinstance(data, dict) and isinstance(data.get("savollar"), list):
                    return data
            except json.JSONDecodeError:
                continue

    return None
