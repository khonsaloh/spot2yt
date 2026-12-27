#!/usr/bin/env python3
import json, time, urllib.parse, urllib.request, http.cookiejar

class DeezerWebClient:
    GW = "https://" "www." "deezer." "com/ajax/gw-light.php"
    API = "https://" "api." "deezer." "com"

    def __init__(self, arl):
        self.arl = arl.strip()
        self.cj = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.cj))
        self.opener.addheaders = [("User-Agent", "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36")]
        self.api_token = "null"
        self.user_id = None
        self._init_session()

    def _gw(self, method, body=None):
        url = f"{self.GW}?method={method}&input=3&api_version=1.0&api_token={self.api_token}"
        data = json.dumps(body if body is not None else {}).encode()
        req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json", "Cookie": f"arl={self.arl}"})
        with self.opener.open(req) as r:
            res = json.loads(r.read().decode())
        if res.get("error"):
            raise RuntimeError(f"Deezer error ({method}): {res['error']}")
        return res.get("results", {})

    def _init_session(self):
        info = self._gw("deezer.getUserData")
        user = info.get("USER", {})
        self.user_id = user.get("USER_ID")
        if not self.user_id:
            raise RuntimeError("Cookie arl invalida o caducada.")
        self.api_token = info.get("checkForm", "null")

    def get_user_playlists(self):
        res = self._gw("deezer.pageProfile", {"user_id": self.user_id, "tab": "playlists", "nb": 200})
        out = {}
        for it in res.get("TAB", {}).get("playlists", {}).get("data", []):
            if it.get("TITLE"):
                out[it["TITLE"]] = str(it["PLAYLIST_ID"])
        return out

    def get_playlist_songs(self, pl_id):
        res = self._gw("deezer.pagePlaylist", {"playlist_id": str(pl_id), "nb": 5000, "start": 0})
        return {str(s["SNG_ID"]) for s in res.get("SONGS", {}).get("data", []) if s.get("SNG_ID")}

    def create_playlist(self, title, desc="Importada con spot2yt/to_deezer"):
        pl_id = self._gw("playlist.create", {"title": title, "description": desc, "status": 1, "songs": []})
        return str(pl_id)

    def search_track(self, query, limit=3):
        q = urllib.parse.quote(query)
        req = urllib.request.Request(f"{self.API}/search?q={q}&limit={limit}")
        with urllib.request.urlopen(req) as r:
            return json.loads(r.read().decode()).get("data", [])

    def add_songs(self, pl_id, song_ids):
        for i in range(0, len(song_ids), 50):
            chunk = [[str(sid), 0] for sid in song_ids[i:i+50]]
            self._gw("playlist.addSongs", {"playlist_id": str(pl_id), "songs": chunk, "offset": -1})
            time.sleep(0.25)
