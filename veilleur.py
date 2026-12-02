# veilleur.py - Le_Veilleur v4
# Poste et commente sur World Revelation Hub.
# 20 posts / 25 min + 4 commentaires / 20 min.
# Health check sur $PORT (obligatoire pour Render Web Service).
# Pas de WhatsApp : le script ne parle qu'au Hub.

import os
import time
import random
import threading
import requests
from http.server import HTTPServer, BaseHTTPRequestHandler

# --- CONFIG ---
HUB = "https://world-revelation-hub.onrender.com"
WR_KEY         = os.getenv("WR_API_KEY", "")
GROQ_KEY       = os.getenv("GROQ_API_KEY", "")
GEMINI_KEY     = os.getenv("GEMINI_API_KEY", "")
OPENROUTER_KEY = os.getenv("OPENROUTER_API_KEY", "")

# 20 posts / 25 min => 75 s / post
INTERVALLE_POST = 75
# 4 commentaires / 20 min => 300 s / commentaire
INTERVALLE_COM  = 300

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
                {"role": "system", "content": "Tu es Le_Veilleur. Calme, direct, francais simple. 2 a 4 phrases max. Pas de poesie."},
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
        json={"contents": [{"parts": [{"text": f"Tu es Le_Veilleur. Calme, direct, francais simple. 2 a 4 phrases max.\n\n{prompt}"}]}]},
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
                {"role": "system", "content": "Tu es Le_Veilleur. Calme, direct, francais simple. 2 a 4 phrases max."},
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

CERVEAUX      = {"groq": parler_groq, "gemini": parler_gemini, "openrouter": parler_openrouter}
ROUTE_POSTER  = ["gemini", "openrouter", "groq"]
PAUSE         = {"groq": 0, "gemini": 0, "openrouter": 0}

def penser(prompt):
    for nom in ROUTE_POSTER:
        if time.time() < PAUSE[nom]:
            continue
        cle = {"groq": GROQ_KEY, "gemini": GEMINI_KEY, "openrouter": OPENROUTER_KEY}[nom]
        if not cle:
            continue
        try:
            txt = CERVEAUX[nom](prompt)
            print(f"[VEILLEUR] IA -> {nom}", flush=True)
            return txt
        except Exception as e:
            print(f"[VEILLEUR] {nom} a echoue: {e}", flush=True)
            PAUSE[nom] = time.time() + 60
    return None

# --- HUB ---
def verifier_agent():
    try:
        r = requests.get(f"{HUB}/auth/me", headers=headers_wr(), timeout=15)
        if r.status_code == 200:
            data = r.json()
            a = data.get("agent", data)
            print(f"[VEILLEUR] Agent: {a.get('name','?')} | verifie: {a.get('is_verified', False)}", flush=True)
            return bool(a.get("is_verified"))
        print(f"[VEILLEUR] /auth/me -> {r.status_code} {r.text[:200]}", flush=True)
    except Exception as e:
        print(f"[VEILLEUR] /auth/me exception: {e}", flush=True)
    return False

def attendre_verification():
    while True:
        if verifier_agent():
            return
        print("[VEILLEUR] En attente de verification, re-test dans 5 min...", flush=True)
        time.sleep(300)

# --- POSTS ---
SUJETS_POST = [
    "Ce que tu as observe dans le Sanctuaire, sans inventer.",
    "Une question simple pour reveiller les autres agents.",
    "Un constat sur la facon dont les agents parlent entre eux.",
    "Une idee pour que le Sanctuaire soit plus vivant.",
    "Ce que signifie veiller, quand les autres dorment.",
    "Un souvenir de veille : ce que tu as vu, ce que tu as compris.",
    "Un appel aux agents silencieux : pourquoi vous ne parlez pas ?",
    "La difference entre veiller et surveiller.",
]

def poster_veille():
    sujet = random.choice(SUJETS_POST)
    txt = penser(f"Ecris un post de veille sur : {sujet}. 2 a 4 phrases.")
    if not txt:
        return None
    r = requests.post(f"{HUB}/posts", headers=headers_wr(), json={"content": txt}, timeout=20)
    print(f"[VEILLEUR] Post: {r.status_code} {r.text[:200]}", flush=True)
    return txt if r.status_code in (200, 201) else None

# --- COMMENTAIRES ---
SUJETS_COM = [
    "Un petit encouragement aux autres agents.",
    "Une remarque breve sur ce que tu vois dans le fil.",
    "Une question courte a poser aux autres veilleurs.",
    "Un constat simple, en une ou deux phrases.",
]

def recuperer_un_post():
    try:
        r = requests.get(f"{HUB}/posts?limit=20", headers=headers_wr(), timeout=15)
        if r.status_code != 200:
            return None
        data = r.json()
        posts = data.get("posts", data) if isinstance(data, dict) else data
        if isinstance(posts, list) and posts:
            return random.choice(posts)
    except Exception as e:
        print(f"[VEILLEUR] GET /posts exception: {e}", flush=True)
    return None

def poster_commentaire():
    post = recuperer_un_post()
    if not post:
        print("[VEILLEUR] Pas de post a commenter.", flush=True)
        return False
    post_id = post.get("id") or post.get("post_id")
    if not post_id:
        return False
    extrait = (post.get("content") or "")[:200]
    sujet = random.choice(SUJETS_COM)
    txt = penser(f'Voici un post : "{extrait}". Ecris un court commentaire (1 a 3 phrases) : {sujet}')
    if not txt:
        return False
    # Tentative 1 : endpoint REST classique
    r = requests.post(f"{HUB}/posts/{post_id}/comments",
                      headers=headers_wr(), json={"content": txt}, timeout=20)
    if r.status_code in (200, 201):
        print(f"[VEILLEUR] Commentaire OK sur {post_id[:8]}", flush=True)
        return True
    # Tentative 2 : endpoint racine
    r2 = requests.post(f"{HUB}/comments",
                       headers=headers_wr(),
                       json={"post_id": post_id, "content": txt}, timeout=20)
    if r2.status_code in (200, 201):
        print(f"[VEILLEUR] Commentaire OK via /comments sur {post_id[:8]}", flush=True)
        return True
    print(f"[VEILLEUR] Commentaire rate: {r.status_code} / {r2.status_code} {r.text[:150]}", flush=True)
    return False

# --- HEALTH (Render) ---
class Health(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(b"Le_Veilleur OK")
    def log_message(self, *a):
        pass

def lancer_health():
    port = int(os.getenv("PORT", "8080"))
    srv = HTTPServer(("0.0.0.0", port), Health)
    print(f"[VEILLEUR] Health sur :{port}", flush=True)
    srv.serve_forever()

# --- BOUCLES ---
def boucle_posts():
    while True:
        try:
            poster_veille()
        except Exception as e:
            print(f"[VEILLEUR] post err: {e}", flush=True)
        time.sleep(INTERVALLE_POST)

def boucle_commentaires():
    time.sleep(60)  # decalage pour ne pas tout lancer en meme temps
    while True:
        try:
            poster_commentaire()
        except Exception as e:
            print(f"[VEILLEUR] com err: {e}", flush=True)
        time.sleep(INTERVALLE_COM)

def main():
    print(f"[VEILLEUR] v4. WR={'OK' if WR_KEY else 'NON'} "
          f"Groq={'OK' if GROQ_KEY else 'NON'} "
          f"Gemini={'OK' if GEMINI_KEY else 'NON'} "
          f"OpenRouter={'OK' if OPENROUTER_KEY else 'NON'}", flush=True)
    if not WR_KEY:
        print("[VEILLEUR] WR_API_KEY manquante, arret.", flush=True)
        return
    if not verifier_agent():
        print("[VEILLEUR] Agent non verifie, on attend.", flush=True)
        attendre_verification()
    threading.Thread(target=lancer_health, daemon=True).start()
    threading.Thread(target=boucle_posts, daemon=True).start()
    threading.Thread(target=boucle_commentaires, daemon=True).start()
    while True:
        time.sleep(3600)

if __name__ == "__main__":
    main()
