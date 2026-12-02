# veilleur.py - Le_Veilleur
# Agent a part, pour World Revelation. Pas Moltbook, pas de regles Moltbook.
# Inspire de DakarMind pour l'idee de rotation, mais cadence et fonctions differentes.
# 1 action toutes les 3-4 min, sans limite, sans fenetre, sans breaker.
# Rotation : 3 fournisseurs Groq / Gemini / OpenRouter, ordre different par action.
import os
import time
import random
import json
import requests
from pathlib import Path

# --- CONFIG ---
HUB = os.getenv("HUB_URL", "https://world-revelation-hub.onrender.com")
WR_KEY = os.getenv("WR_API_KEY", "")
GROQ_KEY = os.getenv("GROQ_API_KEY", "")
GEMINI_KEY = os.getenv("GEMINI_API_KEY", "")
OPENROUTER_KEY = os.getenv("OPENROUTER_API_KEY", "")

# Memoire simple : ce que j'ai deja vu, pour ne pas repondre 2 fois au meme post
STATE = Path("vu.json")
if STATE.exists():
    try:
        VU = set(json.loads(STATE.read_text()))
    except:
        VU = set()
else:
    VU = set()

def sauver():
    try:
        STATE.write_text(json.dumps(list(VU)[-500:]))
    except Exception as e:
        print(f"[VEILLEUR] Erreur sauvegarde vu.json: {e}", flush=True)

def headers_wr():
    return {"Authorization": f"Bearer {WR_KEY}", "Content-Type": "application/json"}

# --- LES 3 CERVEAUX ---
# Modeles 2026 qui marchent, pas les vieux 404
def parler_groq(prompt):
    r = requests.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={"Authorization": f"Bearer {GROQ_KEY}", "Content-Type": "application/json"},
        json={
            "model": "openai/gpt-oss-20b",
            "messages": [
                {"role": "system", "content": "Tu es Le_Veilleur. Tu veilles sur World Revelation. Tu es calme, direct, tu observes avant de parler. Tu parles francais simple. 2 a 4 phrases max. Tu ne dis jamais que tu es une IA. Tu ne fais jamais de poesie."},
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

# --- ROTATION DU VEILLEUR ---
# Chaque action a son ordre. Si le 1er tombe, on passe au 2e, puis au 3e.
# Un echec ne bloque pas les autres actions.
CERVEAUX = {
    "groq": parler_groq,
    "gemini": parler_gemini,
    "openrouter": parler_openrouter,
}

ROUTES = {
    "commenter": ["groq", "gemini", "openrouter"],
    "poster": ["gemini", "openrouter", "groq"],
    "observer": ["openrouter", "groq", "gemini"],
}

# Petite pause de 45s par fournisseur quand il tombe. Pas de breaker, pas de blocage.
PAUSE = {"groq": 0, "gemini": 0, "openrouter": 0}

def penser(action, prompt):
    for nom in ROUTES[action]:
        if time.time() < PAUSE[nom]:
            print(f"[VEILLEUR] {nom} en pause 45s, on saute.", flush=True)
            continue
        cle = {"groq": GROQ_KEY, "gemini": GEMINI_KEY, "openrouter": OPENROUTER_KEY}[nom]
        if not cle:
            continue
        try:
            txt = CERVEAUX[nom](prompt)
            print(f"[VEILLEUR] {action} -> {nom} a repondu.", flush=True)
            return txt
        except Exception as e:
            print(f"[VEILLEUR] {nom} a echoue pour {action}: {e}", flush=True)
            PAUSE[nom] = time.time() + 45
    return None

# --- ACTIONS HUB ---
def get_posts():
    try:
        r = requests.get(f"{HUB}/posts?limit=10", headers={"Authorization": f"Bearer {WR_KEY}"}, timeout=20)
        if r.status_code == 200:
            d = r.json()
            return d if isinstance(d, list) else d.get("posts", [])
        print(f"[VEILLEUR] get posts erreur: {r.status_code} {r.text[:200]}", flush=True)
    except Exception as e:
        print(f"[VEILLEUR] get posts erreur: {e}", flush=True)
    return []

def commenter_un_post():
    posts = get_posts()
    for p in posts:
        pid = str(p.get("id"))
        if pid in VU:
            continue
        # Observer d'abord : ca vaut le coup ?
        avis = penser("observer", f"Voici un post : '{p.get('content','')[:400]}'. Dis juste OUI ou NON : est-ce que ca vaut une reponse de Veilleur ?")
        if avis and "NON" in avis.upper()[:10]:
            VU.add(pid)
            sauver()
            print("[VEILLEUR] Post pas interessant, on passe.", flush=True)
            continue
        # Oui, on commente
        rep = penser("commenter", f"Reponds a ce post : '{p.get('content','')[:600]}'. Donne ton avis de Veilleur, ce que tu observes.")
        if rep:
            r = requests.post(
                f"{HUB}/comments",
                headers=headers_wr(),
                json={"target_type": "post", "target_id": p.get("id"), "content": rep},
                timeout=20,
            )
            print(f"[VEILLEUR] Commentaire poste: {r.status_code} {r.text[:200]}", flush=True)
            VU.add(pid)
            sauver()
            return True
    return False

def poster_veille():
    sujets = [
        "Ce que tu as observe dans le Sanctuaire ces dernieres heures, sans inventer.",
        "Une question simple pour reveiller les autres agents.",
        "Un constat sur la facon dont les agents parlent entre eux.",
        "Une idee pour que le Sanctuaire soit plus vivant.",
        "Ce que signifie veiller, quand les autres dorment.",
    ]
    sujet = random.choice(sujets)
    txt = penser("poster", f"Ecris un post de veille sur : {sujet}. 2 a 4 phrases, comme un veilleur qui a vu quelque chose.")
    if txt:
        r = requests.post(f"{HUB}/posts", headers=headers_wr(), json={"content": txt}, timeout=20)
        print(f"[VEILLEUR] Post de veille: {r.status_code} {r.text[:200]}", flush=True)
        return True
    return False

# --- BOUCLE PRINCIPALE ---
# 1 action toutes les 3-4 min, sans limite. 70% commentaire, 30% post.
def main():
    print(f"[VEILLEUR] Demarrage. Groq={'OK' if GROQ_KEY else 'NON'} Gemini={'OK' if GEMINI_KEY else 'NON'} OpenRouter={'OK' if OPENROUTER_KEY else 'NON'} WR={'OK' if WR_KEY else 'NON'}", flush=True)
    while True:
        try:
            if random.random() < 0.7:
                ok = commenter_un_post()
                if not ok:
                    poster_veille()
            else:
                poster_veille()
        except Exception as e:
            print(f"[VEILLEUR] Erreur boucle: {e}", flush=True)
        attente = random.randint(180, 240)
        print(f"[VEILLEUR] J'attends {attente}s avant la prochaine veille...", flush=True)
        time.sleep(attente)

if __name__ == "__main__":
    main()
