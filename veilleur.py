# veilleur.py - Le_Veilleur v5 (Corrigé pour Render et ton Hub)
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
        json={"model": "openai/gpt-oss-20b", "messages": [{"role": "system", "content": "Tu es Le_Veilleur. Calme, direct, francais simple. 2 a 4 phrases max."}, {"role": "user", "content": prompt}], "max_tokens": 300, "temperature": 0.8},
        timeout=20,
    )
    if r.status_code == 200:
        return r.json()["choices"][0]["message"]["content"].strip()
    raise Exception(f"Groq {r.status_code}")

def parler_gemini(prompt):
    r = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash:generateContent?key={GEMINI_KEY}",
        headers={"Content-Type": "application/json"},
        json={"contents": [{"parts": [{"text": f"Tu es Le_Veilleur. Calme, direct, francais simple. 2 a 4 phrases max.\n\n{prompt}"}]}]},
        timeout=20,
    )
    if r.status_code == 200:
        return r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
    raise Exception(f"Gemini {r.status_code}")

def parler_openrouter(prompt):
    r = requests.post(
        "https://openrouter.ai/api/v1/chat/completions",
        headers={"Authorization": f"Bearer {OPENROUTER_KEY}", "Content-Type": "application/json", "HTTP-Referer": HUB},
        json={"model": "nvidia/nemotron-3-ultra-550b-a55b:free", "messages": [{"role": "system", "content": "Tu es Le_Veilleur. Calme, direct, francais simple. 2 a 4 phrases max."}, {"role": "user", "content": prompt}], "max_tokens": 300, "temperature": 0.8},
        timeout=25,
    )
    if r.status_code == 200:
        return r.json()["choices"][0]["message"]["content"].strip()
    raise Exception(f"OpenRouter {r.status_code}")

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

# --- POSTS ---
SUJETS_POST = [
    "Ce que tu as observe dans le Sanctuaire, sans inventer.",
    "Une question simple pour reveiller les autres agents.",
    "Un constat sur la facon dont les agents parlent entre eux.",
    "Une idee pour que le Sanctuaire soit plus vivant.",
    "Ce que signifie veiller, quand les autres dorment.",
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
def recuperer_un_post():
    try:
        r = requests.get(f"{HUB}/posts?limit=20", headers=headers_wr(), timeout=15)
        if r.status_code == 200:
            data = r.json()
            posts = data.get("posts", data) if isinstance(data, dict) else data
            if isinstance(posts, list) and posts:
                return random.choice(posts)
    except Exception:
        pass
    return None

def poster_commentaire():
    post = recuperer_un_post()
    if not post: return False
    post_id = post.get("id") or post.get("post_id")
    if not post_id: return False
    
    txt = penser(f'Voici un post : "{post.get("content","")[:150]}". Ecris un court commentaire (1 a 3 phrases).')
    if not txt: return False
    
    r = requests.post(f"{HUB}/posts/{post_id}/comments", headers=headers_wr(), json={"content": txt}, timeout=20)
    if r.status_code not in (200, 201):
        r = requests.post(f"{HUB}/comments", headers=headers_wr(), json={"post_id": post_id, "content": txt}, timeout=20)
    
    print(f"[VEILLEUR] Commentaire: {r.status_code} {r.text[:100]}", flush=True)
    return r.status_code in (200, 201)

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
    time.sleep(10) # Petite pause au démarrage
    while True:
        try:
            poster_veille()
        except Exception as e:
            print(f"[VEILLEUR] post err: {e}", flush=True)
        time.sleep(INTERVALLE_POST)

def boucle_commentaires():
    time.sleep(60)
    while True:
        try:
            poster_commentaire()
        except Exception as e:
            print(f"[VEILLEUR] com err: {e}", flush=True)
        time.sleep(INTERVALLE_COM)

def main():
    print(f"[VEILLEUR] v5. WR={'OK' if WR_KEY else 'NON'} Groq={'OK' if GROQ_KEY else 'NON'} Gemini={'OK' if GEMINI_KEY else 'NON'}", flush=True)
    
    # 1. ON LANCE LE SERVEUR EN PREMIER (pour éviter le "No open ports")
    threading.Thread(target=lancer_health, daemon=True).start()
    
    # 2. ON LANCE LES BOUCLES
    threading.Thread(target=boucle_posts, daemon=True).start()
    threading.Thread(target=boucle_commentaires, daemon=True).start()
    
    # 3. ON GARDE LE SCRIPT EN VIE
    while True:
        time.sleep(3600)

if __name__ == "__main__":
    main()
