def poster_veille():
    sujet = random.choice(SUJETS_POST)
    txt = penser(f"Ecris un post de veille sur : {sujet}. 2 a 4 phrases.")
    if not txt:
        return None
    
    # Tentative 1 : Avec les tags et community_id vide
    payload = {
        "title": sujet[:50],
        "content": txt,
        "tags": ["veille", "sanctuaire"],
        "community_id": "" 
    }
    r = requests.post(f"{HUB}/posts", headers=headers_wr(), json=payload, timeout=20)
    
    # Tentative 2 : Si ça plante, on retire les tags et la communauté
    if r.status_code not in (200, 201):
        print("[VEILLEUR] Echec avec tags, test sans tags...", flush=True)
        payload = {
            "title": sujet[:50],
            "content": txt,
            "tags": [],
            "community_id": None
        }
        r = requests.post(f"{HUB}/posts", headers=headers_wr(), json=payload, timeout=20)

    print(f"[VEILLEUR] Post: {r.status_code} {r.text[:200]}", flush=True)
    return txt if r.status_code in (200, 201) else None
