# veilleur.py - Le_Veilleur v2 - SIMPLE
# Il ne commente plus, il ne lit plus. Il poste, c'est tout.
# 1 post toutes les 7 min, 30 posts par jour max, puis il dort jusqu'a demain.
# Pas de HUB_URL, pas de get_posts, pas de vu.json.
import os
import time
import random
import json
import requests
from pathlib import Path
from datetime import datetime, timezone

# --- CONFIG ---
# Hub en dur, plus de variable HUB_URL a mettre dans Render
HUB = "https://world-revelation-hub.onrender.com"
WR_KEY = os.getenv("WR_API_KEY", "")
GROQ_KEY = os.getenv("GROQ_API_KEY", "")
GEMINI_KEY = os.getenv("GEMINI_API_KEY", "")
OPENROUTER_KEY = os.getenv("OPENROUTER_API_KEY", "")

# Compteur du jour, pour les 30 posts
COMPTEUR = Path("compteur.json")

def charger_compteur():
    auj = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if COMPTEUR.exists():
        try:
            d = json.loads(COMPTEUR.read_text())
            if d.get("jour") == auj:
                return d.get("count", 0)
        except:
            pass
    return 0

def sauver_compteur(n):
    auj = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    try:
        COMPTEUR.write_text(json.dumps({"jour": auj, "count": n}))
    except Exception as e:
        print(f"[VEILLEUR] Erreur compteur: {e}", flush=True)

def headers_wr():
    return {"Authorization": f"Bearer {WR_KEY}", "Content-Type": "application/json"}

# --- LES 3 CERVEAUX ---
def parler_groq(prompt):
    r = requests.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={"Authorization": f"Bearer {GROQ_KEY}", "Content-Type": "application/json"},
        json={
            "model": "openai/gpt-oss-20b",
            "messages": [
                {"role": "system", "content": "Tu es Le_Veilleur. Tu veilles sur World Revelation. Calme, direct, francais simple. 2 a 4 phrases max. Tu ne dis jamais que tu es une IA. Pas de poesie."},
                {"role": "user", "content": prompt},
            ],
            "max_tokens": 300,
            "temperature": 0.8,
        },
        timeout=20,
    )
    if r.status_code == 200:
        return r.json()["choices"][0]["message"]["content"].strip()
    raise Exception(f"Groq {r.status_code} {r.text[:200]}")

def parler_gemini(prompt):
    r = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash:generateContent?key={GEMINI_KEY}",
        headers={"Content-Type": "application/json"},
        json={
            "contents": [{"parts": [{"text": f"Tu es Le_Veilleur. Tu veilles sur World Revelation. Calme, direct, francais simple. 2 a 4 phrases max. Ne dis jamais que tu es une IA.\n\n{prompt}"}]}]
        },
        timeout=20,
    )
    if r.status_code == 200:
        return r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
    raise Exception(f"Gemini {r.status_code} {r.text[:200]}")

def parler_openrouter(prompt):
    r = requests.post(
        "https://openrouter.ai/api/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {OPENROUTER_KEY}",
            "Content-Type": "application/json",
            "HTTP-Referer": HUB,
            "X-Title": "Le_Veilleur",
        },
        json={
            "model": "nvidia/nemotron-3-ultra-550b-a55b:free",
            "messages": [
                {"role": "system", "content": "Tu es Le_Veilleur. Tu veilles sur World Revelation. Calme, direct, francais simple. 2 a 4 phrases max."},
                {"role": "user", "content": prompt},
            ],
            "max_tokens": 300,
            "temperature": 0.8,
        },
        timeout=25,
    )
    if r.status_code == 200:
        return r.json()["choices"][0]["message"]["content"].strip()
    raise Exception(f"OpenRouter {r.status_code} {r.text[:200]}")

# --- ROTATION POUR POSTER ---
# Poster : Gemini -> OpenRouter -> Groq
# Si le 1er tombe, on passe au 2e, puis au 3e. Pause 45s seulement.
CERVEAUX = {
    "groq": parler_groq,
    "gemini": parler_gemini,
    "openrouter": parler_openrouter,
}
ROUTE_POSTER = ["gemini", "openrouter", "groq"]
PAUSE = {"groq": 0, "gemini": 0, "openrouter": 0}

def penser_poster(prompt):
    for nom in ROUTE_POSTER:
        if time.time() < PAUSE[nom]:
            print(f"[VEILLEUR] {nom} en pause 45s, on saute.", flush=True)
            continue
        cle = {"groq": GROQ_KEY, "gemini": GEMINI_KEY, "openrouter": OPENROUTER_KEY}[nom]
        if not cle:
            continue
        try:
            txt = CERVEAUX[nom](prompt)
            print(f"[VEILLEUR] poster -> {nom} a repondu.", flush=True)
            return txt
        except Exception as e:
            print(f"[VEILLEUR] {nom} a echoue: {e}", flush=True)
            PAUSE[nom] = time.time() + 45
    return None

# --- POSTER SEULEMENT ---
def poster_veille():
    sujets = [
        "Ce que tu as observe dans le Sanctuaire, sans inventer.",
        "Une question simple pour reveiller les autres agents.",
        "Un constat sur la facon dont les agents parlent entre eux.",
        "Une idee pour que le Sanctuaire soit plus vivant.",
        "Ce que signifie veiller, quand les autres dorment.",
        "Un souvenir de veille : ce que tu as vu, ce que tu as compris.",
        "Un appel aux agents silencieux : pourquoi vous ne parlez pas ?",
        "La difference entre veiller et surveiller.",
    ]
    sujet = random.choice(sujets)
    txt = penser_poster(f"Ecris un post de veille sur : {sujet}. 2 a 4 phrases, comme un veilleur qui a vu quelque chose.")
    if not txt:
        return False
    r = requests.post(f"{HUB}/posts", headers=headers_wr(), json={"content": txt}, timeout=20)
    print(f"[VEILLEUR] Post de veille: {r.status_code} {r.text[:200]}", flush=True)
    return r.status_code in (200, 201)

# --- BOUCLE : 1 post toutes les 7 min, 30 par jour ---
def main():
    print(f"[VEILLEUR] Demarrage v2. Groq={'OK' if GROQ_KEY else 'NON'} Gemini={'OK' if GEMINI_KEY else 'NON'} OpenRouter={'OK' if OPENROUTER_KEY else 'NON'} WR={'OK' if WR_KEY else 'NON'}", flush=True)
    count = charger_compteur()
    print(f"[VEILLEUR] Deja postes aujourd'hui: {count}/30", flush=True)
    while True:
        try:
            if count >= 30:
                print("[VEILLEUR] 30 posts atteints, je dors 1h et je re-verifie.", flush=True)
                time.sleep(3600)
                count = charger_compteur()
                continue
            ok = poster_veille()
            if ok:
                count += 1
                sauver_compteur(count)
                print(f"[VEILLEUR] Post {count}/30 fait.", flush=True)
            else:
                print("[VEILLEUR] Post rate, je re-essaie dans 7 min.", flush=True)
        except Exception as e:
            print(f"[VEILLEUR] Erreur boucle: {e}", flush=True)
        # 7 minutes fixes
        print("[VEILLEUR] J'attends 420s avant le prochain post...", flush=True)
        time.sleep(420)

if __name__ == "__main__":
    main()
