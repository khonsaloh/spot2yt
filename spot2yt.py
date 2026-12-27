#!/usr/bin/env python3
import argparse, csv, json, logging, os, re, sys, time, zipfile

def setup_logger(log_path):
    logging.basicConfig(
        filename=log_path,
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

def print_progress(idx, total, label=""):
    width = 24
    pct = (idx / total) if total else 1.0
    filled = int(width * pct)
    bar = "#" * filled + "-" * (width - filled)
    short_label = (label[:28] + "...") if len(label) > 31 else label
    sys.stdout.write(f"\r  [{bar}] {pct*100:5.1f}% ({idx}/{total}) {short_label:<32}")
    sys.stdout.flush()
    if idx >= total:
        sys.stdout.write("\n")

import urllib.request, urllib.parse, urllib.error

class OfficialYouTubeOAuth:
    BASE = "https://" "www." "googleapis." "com/youtube/v3"

    def __init__(self, auth_path, creds_path):
        self.auth_path = auth_path
        self.auth = load_json(auth_path, {})
        self.creds = load_json(creds_path, {})
        self._refresh_if_needed()

    def _refresh_if_needed(self):
        if time.time() > self.auth.get("expires_at", 0) - 60:
            data = urllib.parse.urlencode({
                "client_id": self.creds["client_id"],
                "client_secret": self.creds["client_secret"],
                "refresh_token": self.auth["refresh_token"],
                "grant_type": "refresh_token",
            }).encode()
            req = urllib.request.Request("https://" "oauth2." "googleapis." "com/token", data=data)
            res = json.loads(urllib.request.urlopen(req).read().decode())
            self.auth["access_token"] = res["access_token"]
            self.auth["expires_at"] = int(time.time()) + res.get("expires_in", 3600)
            save_json(self.auth_path, self.auth)

    def _req(self, url, body=None):
        self._refresh_if_needed()
        headers = {"Authorization": f"Bearer {self.auth['access_token']}", "Content-Type": "application/json"}
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=data, headers=headers)
        try:
            return json.loads(urllib.request.urlopen(req).read().decode())
        except urllib.error.HTTPError as e:
            err_body = e.read().decode(errors="ignore")
            raise RuntimeError(f"YouTube API HTTP {e.code}: {err_body[:220]}")

    def get_library_playlists(self, limit=50):
        res = self._req(f"{self.BASE}/playlists?part=snippet&mine=true&maxResults={min(50, limit or 50)}")
        return [{"title": it["snippet"]["title"], "playlistId": it["id"]} for it in res.get("items", [])]

    def get_playlist(self, pl_id, limit=500):
        tracks = []
        page = ""
        while True:
            url = f"{self.BASE}/playlistItems?part=snippet&playlistId={pl_id}&maxResults=50"
            if page:
                url += f"&pageToken={page}"
            res = self._req(url)
            for it in res.get("items", []):
                vid = it["snippet"].get("resourceId", {}).get("videoId")
                if vid:
                    tracks.append({"videoId": vid})
            page = res.get("nextPageToken", "")
            if not page or len(tracks) >= limit:
                break
        return {"tracks": tracks}

    def create_playlist(self, title, description=""):
        res = self._req(f"{self.BASE}/playlists?part=snippet,status", {
            "snippet": {"title": title, "description": description},
            "status": {"privacyStatus": "private"}
        })
        return res["id"]

    def search(self, query, filter="songs", limit=3):
        q = urllib.parse.quote(query)
        res = self._req(f"{self.BASE}/search?part=snippet&type=video&videoCategoryId=10&maxResults={limit}&q={q}")
        out = []
        for it in res.get("items", []):
            vid = it.get("id", {}).get("videoId")
            if vid:
                out.append({
                    "videoId": vid,
                    "title": it["snippet"]["title"],
                    "artists": [{"name": it["snippet"]["channelTitle"]}]
                })
        return out

    def add_playlist_items(self, pl_id, video_ids, duplicates=False):
        for vid in video_ids:
            for attempt in range(4):
                try:
                    self._req(f"{self.BASE}/playlistItems?part=snippet", {"snippet": {"playlistId": pl_id, "resourceId": {"kind": "youtube#video", "videoId": vid}}})
                    time.sleep(0.25)
                    break
                except Exception as e:
                    if attempt == 3: raise
                    time.sleep(1.5 * (attempt + 1))

def normalize(text):
    return re.sub(r"[^a-z0-9 ]", "", text.lower()).strip()

def load_json(path, default):
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return default

def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def best_match(yt, track, artist, cache):
    query = (track + " " + artist).strip()
    if query in cache:
        return cache[query]
    results = yt.search(query, filter="songs", limit=3) or yt.search(query, filter="videos", limit=3)
    if not results:
        cache[query] = ""
        return ""
    t_norm = normalize(track)
    a_norm = normalize(artist)
    avoid = ("remix", "live", "karaoke", "cover", "instrumental", "slowed", "sped up")
    want_special = any(w in t_norm for w in avoid)
    best_vid = results[0].get("videoId", "")
    best_score = -999
    for r in results:
        vid = r.get("videoId")
        if not vid:
            continue
        r_title = normalize(r.get("title", ""))
        r_artists = " ".join(normalize(a.get("name", "")) for a in r.get("artists", []))
        score = 0
        if t_norm and t_norm in r_title:
            score += 5
        if a_norm and a_norm in r_artists:
            score += 5
        if not want_special and any(w in r_title for w in avoid):
            score -= 4
        if score > best_score:
            best_score = score
            best_vid = vid
    cache[query] = best_vid
    time.sleep(0.15)
    return best_vid

def parse_spotify_zip(zip_path):
    playlists = {}
    artists = []
    with zipfile.ZipFile(zip_path, "r") as zf:
        names = zf.namelist()
        for name in sorted(n for n in names if "Playlist" in n and n.endswith(".json")):
            data = json.loads(zf.read(name).decode("utf-8"))
            for pl in data.get("playlists", []):
                title = pl.get("name", "Spotify Playlist").strip()
                items = []
                for it in pl.get("items", []):
                    tr = it.get("track")
                    if tr and tr.get("trackName"):
                        items.append((tr["trackName"], tr.get("artistName", "")))
                if items:
                    playlists[title] = items
        for name in [n for n in names if n.endswith("YourLibrary.json")]:
            lib = json.loads(zf.read(name).decode("utf-8"))
            liked = [(t.get("track", ""), t.get("artist", "")) for t in lib.get("tracks", []) if t.get("track")]
            if liked:
                playlists["Spotify - Tus Me Gusta"] = liked
            artists = [a.get("name", "").strip() for a in lib.get("artists", []) if a.get("name")]
    return playlists, artists

def sync_playlist(yt, title, tracks, existing, cache, cache_file, missing_log, dry_run=False):
    total = len(tracks)
    if not total:
        return
    if dry_run:
        print(f"  [SIMULACION] {title}: {total} canciones")
        return
    if title in existing:
        pl_id = existing[title]
        pl_data = yt.get_playlist(pl_id, limit=5000)
        already_ids = {t["videoId"] for t in pl_data.get("tracks", []) if t.get("videoId")}
        msg = f"[Reanudando] {title} ({len(already_ids)} ya presentes / {total} total)"
    else:
        pl_id = yt.create_playlist(title, "Importada con spot2yt desde ZIP de Spotify")
        existing[title] = pl_id
        save_json("playlists_creadas.json", existing)
        already_ids = set()
        msg = f"[Nueva playlist] {title} ({total} canciones)"
    print(f"\n{msg}")
    logging.info(msg)

    batch = []
    added_count = 0
    for idx, (track_name, artist_name) in enumerate(tracks, 1):
        print_progress(idx, total, f"{artist_name} - {track_name}")
        try:
            vid = best_match(yt, track_name, artist_name, cache)
        except Exception as e:
            logging.warning(f"Error buscando {artist_name} - {track_name}: {e}")
            if "429" in str(e) or "Quota" in str(e):
                save_json(cache_file, cache)
                print("\n[AVISO] Cuota diaria de YouTube API agotada (HTTP 429). Ejecuta manana o usa modo Browser.")
                sys.exit(2)
            continue
        if not vid:
            missing_log.append(f"[{title}] {artist_name} - {track_name}")
            logging.info(f"No encontrada: [{title}] {artist_name} - {track_name}")
            continue
        if vid not in already_ids:
            batch.append(vid)
            already_ids.add(vid)
        if len(batch) >= 50:
            yt.add_playlist_items(pl_id, batch, duplicates=False)
            save_json(cache_file, cache)
            added_count += len(batch)
            logging.info(f"Subidas {len(batch)} canciones a {title} ({idx}/{total})")
            batch.clear()

    if batch:
        yt.add_playlist_items(pl_id, batch, duplicates=False)
        save_json(cache_file, cache)
        added_count += len(batch)
        logging.info(f"Subidas ultimas {len(batch)} canciones a {title}")

    print(f"  OK: {added_count} canciones nuevas añadidas a '{title}'.")

def export_to_csv(playlists, out_file="spotify_export.csv"):
    with open(out_file, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["playlist", "track", "artist", "video_id"])
        for title, tracks in playlists.items():
            for track, artist in tracks:
                w.writerow([title, track, artist, ""])
    print(f"OK: Exportadas todas las listas a {out_file}")

def export_to_dir(playlists, out_dir="playlists_csv"):
    os.makedirs(out_dir, exist_ok=True)
    for title, tracks in playlists.items():
        safe = re.sub(r"[^a-zA-Z0-9 _-]", "_", title).strip() or "playlist"
        path = os.path.join(out_dir, f"{safe}.csv")
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["track", "artist", "video_id"])
            for track, artist in tracks:
                w.writerow([track, artist, ""])
    print(f"OK: Exportados {len(playlists)} archivos CSV individuales en '{out_dir}/'")

def import_from_csv(csv_file):
    playlists = {}
    manual_ids = {}
    with open(csv_file, "r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            pl = row.get("playlist", "").strip()
            tr = row.get("track", "").strip()
            ar = row.get("artist", "").strip()
            vid = row.get("video_id", "").strip()
            if not pl or not tr:
                continue
            playlists.setdefault(pl, []).append((tr, ar))
            if vid:
                manual_ids[(tr + " " + ar).strip()] = vid
    return playlists, manual_ids

def interactive_select(playlists):
    keys = list(playlists.keys())
    print("\n=== PLAYLISTS DISPONIBLES ===")
    for i, k in enumerate(keys, 1):
        print(f"  {i:2d}. {k} ({len(playlists[k])} canciones)")
    raw = input("\nElige numeros a migrar (ej. 1,3,5-8 o 'all'): ").strip().lower()
    if not raw or raw == "all":
        return playlists
    chosen = {}
    for part in raw.split(","):
        part = part.strip()
        if "-" in part:
            try:
                a, b = map(int, part.split("-", 1))
                for idx in range(max(1, a), min(len(keys), b) + 1):
                    k = keys[idx - 1]
                    chosen[k] = playlists[k]
            except ValueError:
                pass
        elif part.isdigit():
            idx = int(part)
            if 1 <= idx <= len(keys):
                k = keys[idx - 1]
                chosen[k] = playlists[k]
    return chosen

def main():
    parser = argparse.ArgumentParser(description="Migra playlists desde ZIP de Spotify a YouTube Music.")
    parser.add_argument("zip_file", nargs="?", help="Ruta al archivo .zip de Spotify")
    parser.add_argument("--export-csv", metavar="ARCHIVO.csv", help="Exporta el ZIP a un unico CSV editable")
    parser.add_argument("--export-dir", metavar="CARPETA", help="Exporta un archivo CSV individual por cada playlist")
    parser.add_argument("--import-csv", metavar="ARCHIVO.csv", help="Migra directamente desde un CSV editado")
    parser.add_argument("--auth", default="oauth.json")
    parser.add_argument("--cache", default="cache_busquedas.json")
    parser.add_argument("--missing", default="no_encontradas.txt")
    parser.add_argument("--log", default="spot2yt.log")
    parser.add_argument("--only", help="Filtrar playlists por nombre")
    parser.add_argument("--select", action="store_true", help="Elegir interactivamente que playlists migrar")
    parser.add_argument("--dry-run", "--list", action="store_true", help="Listar playlists sin modificar YTMusic")
    args = parser.parse_args()

    setup_logger(args.log)
    manual_cache = {}
    if args.import_csv:
        if not os.path.exists(args.import_csv):
            print(f"Error: No se encontro {args.import_csv}")
            sys.exit(1)
        playlists, manual_cache = import_from_csv(args.import_csv)
        artists = []
    else:
        if not args.zip_file or not os.path.exists(args.zip_file):
            print("Error: Indica un archivo .zip de Spotify valido (o usa --import-csv).")
            sys.exit(1)
        playlists, artists = parse_spotify_zip(args.zip_file)

    if args.export_csv:
        export_to_csv(playlists, args.export_csv)
        return
    if args.export_dir:
        export_to_dir(playlists, args.export_dir)
        return
    if args.only:
        playlists = {k: v for k, v in playlists.items() if args.only.lower() in k.lower()}
    if args.select:
        playlists = interactive_select(playlists)
        if not playlists:
            print("No seleccionaste ninguna playlist. Saliendo.")
            return

    total_tracks = sum(len(v) for v in playlists.values())
    summary = f"Detectadas {len(playlists)} playlists ({total_tracks} canciones) y {len(artists)} artistas seguidos."
    print(summary)
    logging.info(summary)

    if args.dry_run:
        for title, tracks in playlists.items():
            sync_playlist(None, title, tracks, {}, {}, args.cache, [], dry_run=True)
        return

    if not os.path.exists(args.auth):
        print(f"Error: No existe {args.auth}. Ejecuta primero: ytmusicapi oauth")
        sys.exit(1)

    from ytmusicapi import YTMusic, OAuthCredentials
    auth_data = load_json(args.auth, {})
    creds_path = os.path.join(os.path.dirname(os.path.abspath(args.auth)), "oauth_creds.json")
    creds_data = load_json(creds_path, {})
    if not creds_data:
        cs_path = os.path.join(os.path.dirname(os.path.abspath(args.auth)), "client_secret.json")
        creds_data = load_json(cs_path, {}).get("installed", {})
    cid = auth_data.get("client_id") or creds_data.get("client_id")
    csec = auth_data.get("client_secret") or creds_data.get("client_secret")
    if "access_token" in auth_data or "refresh_token" in auth_data:
        if not (cid and csec):
            cid = input("Pega tu Google Client ID (se guardara en oauth_creds.json): ").strip()
            csec = input("Pega tu Google Client Secret: ").strip()
            save_json(creds_path, {"client_id": cid, "client_secret": csec})
        yt = OfficialYouTubeOAuth(args.auth, creds_path)
    else:
        yt = YTMusic(args.auth)

    cache = load_json(args.cache, {})
    cache.update(manual_cache)
    pl_map_file = os.path.join(os.path.dirname(os.path.abspath(args.cache)), "playlists_creadas.json")
    existing = load_json(pl_map_file, {})
    try:
        for pl_item in yt.get_library_playlists(limit=25):
            existing[pl_item["title"]] = pl_item["playlistId"]
    except Exception as e:
        logging.warning(f"No se pudo listar biblioteca remota (usando registro local): {e}")
    missing_log = []

    for title, tracks in playlists.items():
        sync_playlist(yt, title, tracks, existing, cache, args.cache, missing_log)

    if missing_log:
        with open(args.missing, "w", encoding="utf-8") as f:
            f.write("\n".join(missing_log) + "\n")
        print(f"\nAviso: {len(missing_log)} no encontradas guardadas en {args.missing}")

    logging.info("Migracion completada.")
    print(f"\nMigracion completada! Revisa el registro detallado en {args.log}")

if __name__ == "__main__":
    main()
