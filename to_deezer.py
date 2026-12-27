#!/usr/bin/env python3
import argparse, concurrent.futures, threading, csv, io, json, logging, os, re, sys, time, zipfile
from deezer_web import DeezerWebClient

def setup_logger(p):
    logging.basicConfig(filename=p, level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S")

def print_progress(idx, total, label=""):
    w = 24; pct = (idx / total) if total else 1.0; f = int(w * pct)
    bar = "#" * f + "-" * (w - f)
    short = (label[:28] + "...") if len(label) > 31 else label
    sys.stdout.write(f"\r  [{bar}] {pct*100:5.1f}% ({idx}/{total}) {short:<32}")
    sys.stdout.flush()
    if idx >= total: sys.stdout.write("\n")

def normalize(s): return re.sub(r"[^a-z0-9 ]", "", s.lower()).strip()

def load_json(p, d):
    if os.path.exists(p):
        with open(p, "r", encoding="utf-8") as f: return json.load(f)
    return d

def save_json(p, d):
    with open(p, "w", encoding="utf-8") as f: json.dump(d, f, ensure_ascii=False, indent=2)

def load_any_source(path):
    playlists = {}
    if path.endswith(".csv"):
        with open(path, "r", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                pl = r.get("playlist", "Importada").strip()
                tr = r.get("track", "").strip()
                ar = r.get("artist", "").strip()
                if tr: playlists.setdefault(pl, []).append((tr, ar))
        return playlists
    with zipfile.ZipFile(path, "r") as zf:
        names = zf.namelist()
        # Formato Spotify ZIP
        for n in sorted(x for x in names if "Playlist" in x and x.endswith(".json")):
            data = json.loads(zf.read(n).decode("utf-8"))
            for pl in data.get("playlists", []):
                t = pl.get("name", "Spotify Playlist").strip()
                items = [(it["track"]["trackName"], it["track"].get("artistName", "")) for it in pl.get("items", []) if it.get("track") and it["track"].get("trackName")]
                if items: playlists[t] = items
        for n in [x for x in names if x.endswith("YourLibrary.json")]:
            lib = json.loads(zf.read(n).decode("utf-8"))
            liked = [(t.get("track", ""), t.get("artist", "")) for t in lib.get("tracks", []) if t.get("track")]
            if liked: playlists["Spotify - Tus Me Gusta"] = liked
        # Formato Google Takeout ZIP
        if not playlists:
            for n in sorted(x for x in names if x.endswith(".csv") and "playlists" in x.lower()):
                base = os.path.splitext(os.path.basename(n))[0]
                if base.lower() == "playlists": continue
                lines = zf.read(n).decode("utf-8", errors="ignore").splitlines()
                hi = next((i for i, l in enumerate(lines) if "Video ID" in l or "ID del" in l), 0)
                items = []
                for r in csv.DictReader(io.StringIO("\n".join(lines[hi:]))):
                    tr = (r.get("Title") or r.get("Título") or "").strip()
                    ar = re.sub(r" - Topic$", "", (r.get("Channel Title") or r.get("Artist") or "").strip())
                    if tr and tr not in ("Private video", "Deleted video", "Vídeo privado", "Vídeo eliminado"): items.append((tr, ar))
                if items: playlists[base] = items
    return playlists

def best_match(dz, track, artist, cache):
    q = f"{track} {artist}".strip()
    if q in cache: return cache[q]
    items = dz.search_track(q, limit=3) or (dz.search_track(track, limit=3) if artist else [])
    if not items:
        cache[q] = ""; return ""
    tn, an = normalize(track), normalize(artist)
    avoid = ("remix", "live", "karaoke", "cover", "instrumental", "slowed")
    want_sp = any(w in tn for w in avoid)
    best_id, best_sc = str(items[0].get("id", "")), -999
    for it in items:
        sid = str(it.get("id", ""))
        if not sid: continue
        rt = normalize(it.get("title", ""))
        ra = normalize(it.get("artist", {}).get("name", ""))
        sc = (5 if tn and tn in rt else 0) + (5 if an and an in ra else 0)
        if not want_sp and any(w in rt for w in avoid): sc -= 4
        if sc > best_sc: best_sc, best_id = sc, sid
    cache[q] = best_id
    time.sleep(0.15)
    return best_id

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

def main():
    p = argparse.ArgumentParser(description="Migra playlists desde Spotify ZIP, Takeout ZIP o CSV a Deezer.")
    p.add_argument("source_file", help="Ruta al .zip (Spotify/Takeout) o .csv")
    p.add_argument("-a", "--arl", default="arl.txt", help="Archivo con el valor de la cookie arl de Deezer")
    p.add_argument("-c", "--cache", default="cache_deezer.json")
    p.add_argument("-m", "--missing", default="no_encontradas_deezer.txt")
    p.add_argument("-g", "--log", default="to_deezer.log")
    p.add_argument("-o", "--only", help="Filtrar playlists por nombre")
    p.add_argument("-s", "--select", action="store_true", help="Selector interactivo numerado")
    p.add_argument("-l", "--dry-run", "--list", action="store_true", help="Listar sin modificar Deezer")
    args = p.parse_args()
    if not os.path.exists(args.source_file):
        print(f"Error: No existe {args.source_file}"); sys.exit(1)
    setup_logger(args.log)
    playlists = load_any_source(args.source_file)
    if args.only: playlists = {k: v for k, v in playlists.items() if args.only.lower() in k.lower()}
    if args.select:
        playlists = interactive_select(playlists)
        if not playlists: return
    print(f"Detectadas {len(playlists)} playlists ({sum(len(v) for v in playlists.values())} canciones).")
    if args.dry_run:
        for t, tr in playlists.items(): print(f"  [SIMULACION] {t}: {len(tr)} canciones")
        return
    arl = open(args.arl).read().strip() if os.path.exists(args.arl) else ""
    if not arl:
        arl = input("Pega el valor de tu cookie arl de deezer.com: ").strip()
        open(args.arl, "w").write(arl)
    dz = DeezerWebClient(arl)
    cache = load_json(args.cache, {})
    existing = dz.get_user_playlists()
    missing = []
    for title, tracks in playlists.items():
        total = len(tracks)
        if title in existing:
            pl_id = existing[title]; already = dz.get_playlist_songs(pl_id)
            msg = f"[Reanudando] {title} ({len(already)} ya presentes / {total} total)"
        else:
            pl_id = dz.create_playlist(title); existing[title] = pl_id; already = set()
            msg = f"[Nueva playlist] {title} ({total} canciones)"
        print(f"\n{msg}"); logging.info(msg)
        results_map = {}
        cache_lock = threading.Lock()
        def resolve_one(item):
            i, (tr, ar) = item
            return i, tr, ar, best_match(dz, tr, ar, cache)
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
            if not uri: missing.append(f"[{title}] {artist_name} - {track_name}"); continue
            if uri not in already: batch.append(uri); already.add(uri)
            if len(batch) >= 50:
                dz.add_songs(pl_id, batch); added += len(batch); batch.clear()
        if batch:
            dz.add_songs(pl_id, batch); added += len(batch)
        print(f"  OK: {added} canciones nuevas añadidas a '{title}'.")
    if missing: open(args.missing, "w", encoding="utf-8").write("\n".join(missing) + "\n")
    print(f"\nMigracion a Deezer completada! Revisa {args.log}")

if __name__ == "__main__": main()
