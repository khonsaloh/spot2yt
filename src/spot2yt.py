#!/usr/bin/env python3
import argparse, concurrent.futures, threading, csv, json, logging, os, re, sys, time, unicodedata, zipfile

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

def normalize(text):
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[^\w\s]", "", text.lower(), flags=re.UNICODE).strip()

def load_json(path, default):
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return default

def save_json(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)

def clean_query_title(title):
    t = re.sub(r"\s*[-\(\[]\s*(remaster(ed)?|feat\.?|ft\.?|radio edit|single version|album version|deluxe|bonus track).*$", "", title, flags=re.I)
    return t.strip() or title

def best_match(yt, track, artist, cache, cache_lock=None):
    raw_query = (track + " " + artist).strip()
    clean_t = clean_query_title(track)
    query = (clean_t + " " + artist).strip()
    if cache_lock:
        with cache_lock:
            if raw_query in cache:
                return cache[raw_query]
            if query in cache:
                return cache[query]
    else:
        if raw_query in cache:
            return cache[raw_query]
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
    if cache_lock:
        with cache_lock:
            cache[query] = best_vid
    else:
        cache[query] = best_vid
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
                    tr = it.get("track") or it.get("localTrack")
                    if tr and tr.get("trackName"):
                        items.append((tr["trackName"], tr.get("artistName", "")))
                if items:
                    base_title, n = title, 2
                    while title in playlists:
                        title = f"{base_title} ({n})"
                        n += 1
                    playlists[title] = items
        for name in [n for n in names if n.endswith("YourLibrary.json")]:
            lib = json.loads(zf.read(name).decode("utf-8"))
            liked = [(t.get("track", ""), t.get("artist", "")) for t in lib.get("tracks", []) if t.get("track")]
            if liked:
                playlists["Spotify - Tus Me Gusta"] = liked
            artists = [a.get("name", "").strip() for a in lib.get("artists", []) if a.get("name")]
    return playlists, artists

def sync_playlist(yt, title, tracks, existing, pl_map_file, cache, cache_file, missing_log, dry_run=False):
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
        save_json(pl_map_file, existing)
        already_ids = set()
        msg = f"[Nueva playlist] {title} ({total} canciones)"
    print(f"\n{msg}")
    logging.info(msg)

    workers = 8
    results_map = {}
    cache_lock = threading.Lock()

    def resolve_one(item):
        idx, (tr, ar) = item
        return idx, tr, ar, best_match(yt, tr, ar, cache, cache_lock)

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(resolve_one, (i, pair)) for i, pair in enumerate(tracks, 1)]
        done_count = 0
        for fut in concurrent.futures.as_completed(futures):
            done_count += 1
            try:
                idx, tr, ar, vid = fut.result()
                results_map[idx] = (tr, ar, vid)
                print_progress(done_count, total, f"{ar} - {tr}")
                if done_count % 20 == 0:
                    with cache_lock:
                        save_json(cache_file, dict(cache))
            except Exception as e:
                logging.warning(f"Error buscando: {e}")
                if "429" in str(e) or "Quota" in str(e):
                    save_json(cache_file, cache)
                    print("\n[AVISO] Cuota diaria de YouTube API agotada (HTTP 429). Ejecuta manana o usa modo Browser.")
                    sys.exit(2)

    save_json(cache_file, cache)
    def upload_chunk(chunk):
        for attempt in range(3):
            try:
                yt.add_playlist_items(pl_id, chunk, duplicates=False)
                return len(chunk)
            except Exception as e:
                logging.warning(f"Reintento {attempt+1} subiendo lote a {title}: {e}")
                time.sleep(1.5)
        ok_indiv = 0
        for single_vid in chunk:
            try:
                yt.add_playlist_items(pl_id, [single_vid], duplicates=False)
                ok_indiv += 1
            except Exception as e:
                logging.warning(f"Omitido video {single_vid} en {title}: {e}")
        return ok_indiv

    batch = []
    added_count = 0
    for idx in range(1, total + 1):
        if idx not in results_map:
            continue
        track_name, artist_name, vid = results_map[idx]
        if not vid:
            missing_log.append(f"[{title}] {artist_name} - {track_name}")
            logging.info(f"No encontrada: [{title}] {artist_name} - {track_name}")
            continue
        if vid not in already_ids:
            batch.append(vid)
            already_ids.add(vid)
        if len(batch) >= 50:
            added_count += upload_chunk(batch)
            logging.info(f"Subidas {len(batch)} canciones a {title} ({idx}/{total})")
            batch.clear()

    if batch:
        added_count += upload_chunk(batch)
        save_json(cache_file, cache)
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
    parser.add_argument("-e", "--export-csv", metavar="ARCHIVO.csv", help="Exporta el ZIP a un unico CSV editable")
    parser.add_argument("-d", "--export-dir", metavar="CARPETA", help="Exporta un archivo CSV individual por cada playlist")
    parser.add_argument("-i", "--import-csv", metavar="ARCHIVO.csv", help="Migra directamente desde un CSV editado")
    parser.add_argument("-a", "--auth", default="browser.json")
    parser.add_argument("-c", "--cache", default="cache_busquedas.json")
    parser.add_argument("-m", "--missing", default="no_encontradas.txt")
    parser.add_argument("-g", "--log", default="spot2yt.log")
    parser.add_argument("-o", "--only", help="Filtrar playlists por nombre")
    parser.add_argument("-s", "--select", action="store_true", help="Elegir interactivamente que playlists migrar")
    parser.add_argument("-l", "--dry-run", "--list", action="store_true", help="Listar playlists sin modificar YTMusic")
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
            sync_playlist(None, title, tracks, {}, "", {}, args.cache, [], dry_run=True)
        return

    if not os.path.exists(args.auth):
        print(f"Error: No existe {args.auth}. Ejecuta primero: ytmusicapi browser")
        sys.exit(1)

    from ytmusicapi import YTMusic
    yt = YTMusic(args.auth)

    cache = load_json(args.cache, {})
    cache.update(manual_cache)
    pl_map_file = os.path.join(os.path.dirname(os.path.abspath(args.cache)), "playlists_creadas.json")
    existing = load_json(pl_map_file, {})
    try:
        for pl_item in yt.get_library_playlists(limit=500):
            existing[pl_item["title"]] = pl_item["playlistId"]
    except Exception as e:
        logging.warning(f"No se pudo listar biblioteca remota (usando registro local): {e}")
    missing_log = []

    for title, tracks in playlists.items():
        sync_playlist(yt, title, tracks, existing, pl_map_file, cache, args.cache, missing_log)

    if missing_log:
        with open(args.missing, "w", encoding="utf-8") as f:
            f.write("\n".join(missing_log) + "\n")
        print(f"\nAviso: {len(missing_log)} no encontradas guardadas en {args.missing}")

    logging.info("Migracion completada.")
    print(f"\nMigracion completada! Revisa el registro detallado en {args.log}")

if __name__ == "__main__":
    main()
