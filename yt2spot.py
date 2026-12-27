#!/usr/bin/env python3
import argparse, concurrent.futures, threading, csv, io, json, logging, os, re, sys, time, zipfile
from spotify_web import SpotifyWebClient

def setup_logger(log_path):
    logging.basicConfig(filename=log_path, level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S")

def print_progress(idx, total, label=""):
    width = 24
    pct = (idx / total) if total else 1.0
    filled = int(width * pct)
    bar = "#" * filled + "-" * (width - filled)
    short = (label[:28] + "...") if len(label) > 31 else label
    sys.stdout.write(f"\r  [{bar}] {pct*100:5.1f}% ({idx}/{total}) {short:<32}")
    sys.stdout.flush()
    if idx >= total: sys.stdout.write("\n")

def normalize(s):
    return re.sub(r"[^a-z0-9 ]", "", s.lower()).strip()

def clean_yt_title(title):
    t = re.sub(r"\((official|video|audio|lyrics|hd|4k|remastered).*?\)", "", title, flags=re.I)
    t = re.sub(r"\[(official|video|audio|lyrics|hd|4k).*?\]", "", t, flags=re.I)
    return t.strip()

def load_json(path, default):
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f: return json.load(f)
    return default

def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f: json.dump(data, f, ensure_ascii=False, indent=2)

def best_match(sp, track, artist, cache):
    clean_t = clean_yt_title(track)
    query = f"{clean_t} {artist}".strip()
    if query in cache: return cache[query]
    items = sp.search_track(query, limit=3)
    if not items and artist:
        items = sp.search_track(clean_t, limit=3)
    if not items:
        cache[query] = ""
        return ""
    t_norm, a_norm = normalize(clean_t), normalize(artist)
    avoid = ("remix", "live", "karaoke", "cover", "instrumental", "slowed", "sped up")
    want_special = any(w in t_norm for w in avoid)
    best_uri, best_score = items[0].get("uri", ""), -999
    for it in items:
        uri = it.get("uri")
        if not uri: continue
        r_title = normalize(it.get("name", ""))
        r_artists = " ".join(normalize(a.get("name", "")) for a in it.get("artists", []))
        score = 0
        if t_norm and t_norm in r_title: score += 5
        if a_norm and a_norm in r_artists: score += 5
        if not want_special and any(w in r_title for w in avoid): score -= 4
        if score > best_score:
            best_score, best_uri = score, uri
    cache[query] = best_uri
    time.sleep(0.15)
    return best_uri

def parse_takeout_zip(zip_path):
    playlists = {}
    with zipfile.ZipFile(zip_path, "r") as zf:
        for name in sorted(zf.namelist()):
            if not name.endswith(".csv") or "playlists" not in name.lower(): continue
            base = os.path.splitext(os.path.basename(name))[0]
            if base.lower() == "playlists": continue
            raw = zf.read(name).decode("utf-8", errors="ignore")
            lines = raw.splitlines()
            hdr_idx = next((i for i, l in enumerate(lines) if "Video ID" in l or "ID del" in l), 0)
            reader = csv.DictReader(io.StringIO("\n".join(lines[hdr_idx:])))
            tracks = []
            for row in reader:
                title = (row.get("Title") or row.get("Título") or row.get("Video Title") or "").strip()
                artist = (row.get("Channel Title") or row.get("Artist") or row.get("Artista") or "").strip()
                artist = re.sub(r" - Topic$", "", artist)
                if title and title not in ("Private video", "Deleted video", "Vídeo privado", "Vídeo eliminado"):
                    tracks.append((title, artist))
            if tracks: playlists[base] = tracks
    return playlists

def interactive_select(playlists):
    keys = list(playlists.keys())
    print("\n=== PLAYLISTS DETECTADAS ===")
    for i, k in enumerate(keys, 1): print(f"  {i:2d}. {k} ({len(playlists[k])} canciones)")
    raw = input("\nElige numeros a migrar (ej. 1,3,5-8 o all): ").strip().lower()
    if not raw or raw == "all": return playlists
    chosen = {}
    for part in raw.split(","):
        part = part.strip()
        if "-" in part:
            try:
                a, b = map(int, part.split("-", 1))
                for idx in range(max(1, a), min(len(keys), b) + 1): chosen[keys[idx-1]] = playlists[keys[idx-1]]
            except ValueError: pass
        elif part.isdigit() and 1 <= int(part) <= len(keys):
            chosen[keys[int(part)-1]] = playlists[keys[int(part)-1]]
    return chosen

def sync_playlist(sp, title, tracks, existing, cache, cache_file, missing_log, dry_run=False):
    total = len(tracks)
    if not total: return
    if dry_run:
        print(f"  [SIMULACION] {title}: {total} canciones")
        return
    if title in existing:
        pl_id = existing[title]
        already_uris = sp.get_playlist_uris(pl_id)
        msg = f"[Reanudando] {title} ({len(already_uris)} ya presentes / {total} total)"
    else:
        pl_id = sp.create_playlist(title)
        existing[title] = pl_id
        already_uris = set()
        msg = f"[Nueva playlist] {title} ({total} canciones)"
    print(f"\n{msg}")
    logging.info(msg)
    results_map = {}
    cache_lock = threading.Lock()
    def resolve_one(item):
        i, (tr, ar) = item
        return i, tr, ar, best_match(sp, tr, ar, cache)
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        futs = [pool.submit(resolve_one, (i, pair)) for i, pair in enumerate(tracks, 1)]
        done = 0
        for fut in concurrent.futures.as_completed(futs):
            done += 1
            try:
                i, tr, ar, res_id = fut.result()
                results_map[i] = (tr, ar, res_id)
                print_progress(done, total, f"{ar} - {tr}")
                if done % 20 == 0:
                    with cache_lock: save_json(args.cache, dict(cache))
            except Exception as e:
                logging.warning(f"Error buscando: {e}")
    with cache_lock: save_json(args.cache, dict(cache))
    batch, added = [], 0
    for idx in range(1, total + 1):
        if idx not in results_map: continue
        track_name, artist_name, uri = results_map[idx]
        if not uri: missing_log.append(f"[{title}] {artist_name} - {track_name}"); continue
        if uri not in already_uris: batch.append(uri); already_uris.add(uri)
        if len(batch) >= 50:
            sp.add_tracks(pl_id, batch); added += len(batch); batch.clear()
    if batch:
        sp.add_tracks(pl_id, batch); added += len(batch)
    print(f"  OK: {added} canciones nuevas añadidas a '{title}'.")

def main():
    p = argparse.ArgumentParser(description="Migra playlists desde Google Takeout ZIP a Spotify.")
    p.add_argument("takeout_zip", help="Ruta al archivo .zip de Google Takeout")
    p.add_argument("-a", "--cookie", default="sp_dc.txt", help="Archivo con el valor de la cookie sp_dc")
    p.add_argument("-c", "--cache", default="cache_spotify.json")
    p.add_argument("-m", "--missing", default="no_encontradas.txt")
    p.add_argument("-g", "--log", default="yt2spot.log")
    p.add_argument("-o", "--only", help="Filtrar playlists por nombre")
    p.add_argument("-s", "--select", action="store_true", help="Selector interactivo numerado")
    p.add_argument("-l", "--dry-run", "--list", action="store_true", help="Listar playlists sin subir nada")
    args = p.parse_args()
    if not os.path.exists(args.takeout_zip):
        print(f"Error: No existe {args.takeout_zip}"); sys.exit(1)
    setup_logger(args.log)
    playlists = parse_takeout_zip(args.takeout_zip)
    if args.only: playlists = {k: v for k, v in playlists.items() if args.only.lower() in k.lower()}
    if args.select:
        playlists = interactive_select(playlists)
        if not playlists: return
    print(f"Detectadas {len(playlists)} playlists ({sum(len(v) for v in playlists.values())} canciones).")
    if args.dry_run:
        for t, tr in playlists.items(): sync_playlist(None, t, tr, {}, {}, args.cache, [], dry_run=True)
        return
    sp_dc = open(args.cookie).read().strip() if os.path.exists(args.cookie) else ""
    if not sp_dc:
        sp_dc = input("Pega el valor de tu cookie sp_dc de spotify.com: ").strip()
        open(args.cookie, "w").write(sp_dc)
    sp = SpotifyWebClient(sp_dc)
    cache = load_json(args.cache, {})
    existing = sp.get_user_playlists()
    missing_log = []
    for t, tr in playlists.items(): sync_playlist(sp, t, tr, existing, cache, args.cache, missing_log)
    if missing_log:
        open(args.missing, "w", encoding="utf-8").write("\n".join(missing_log) + "\n")
    print(f"\nMigracion completada! Revisa {args.log}")

if __name__ == "__main__": main()
