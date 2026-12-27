#!/usr/bin/env python3
import json, os, time, urllib.error, urllib.parse, urllib.request

class SpotifyWebClient:
    API = "https://" "api." "spotify." "com/v1"
    TOKEN_URL = "https://" "open." "spotify." "com/get_access_token?reason=transport&productType=web_player"

    def __init__(self, sp_dc):
        self.sp_dc = sp_dc.strip()
        self.token = ""
        self.expires_at = 0
        self.user_id = self._get_me()["id"]

    def _refresh_token(self):
        if time.time() < self.expires_at - 60 and self.token:
            return
        req = urllib.request.Request(self.TOKEN_URL, headers={
            "Cookie": f"sp_dc={self.sp_dc}",
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36",
            "Accept": "application/json"
        })
        res = json.loads(urllib.request.urlopen(req).read().decode())
        if res.get("isAnonymous") or not res.get("accessToken"):
            raise RuntimeError("Cookie sp_dc invalida o caducada.")
        self.token = res["accessToken"]
        self.expires_at = res.get("accessTokenExpirationTimestampMs", 0) / 1000.0

    def _req(self, url, body=None, method=None):
        self._refresh_token()
        headers = {"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"}
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        for attempt in range(4):
            try:
                with urllib.request.urlopen(req) as resp:
                    raw = resp.read().decode()
                    return json.loads(raw) if raw else {}
            except urllib.error.HTTPError as e:
                if e.code == 429:
                    wait = int(e.headers.get("Retry-After", 3)) + 1
                    time.sleep(wait)
                    continue
                if attempt == 3:
                    raise RuntimeError(f"Spotify HTTP {e.code}: {e.read().decode(errors='ignore')[:200]}")
                time.sleep(1.5 * (attempt + 1))

    def _get_me(self):
        return self._req(f"{self.API}/me")

    def get_user_playlists(self):
        out, url = {}, f"{self.API}/me/playlists?limit=50"
        while url:
            res = self._req(url)
            for it in res.get("items", []):
                if it and it.get("name"):
                    out[it["name"]] = it["id"]
            url = res.get("next")
        return out

    def get_playlist_uris(self, pl_id):
        uris, url = set(), f"{self.API}/playlists/{pl_id}/tracks?limit=100&fields=items(track(uri)),next"
        while url:
            res = self._req(url)
            for it in res.get("items", []):
                tr = it.get("track") or {}
                if tr.get("uri"):
                    uris.add(tr["uri"])
            url = res.get("next")
        return uris

    def create_playlist(self, title, desc="Importada con yt2spot"):
        res = self._req(f"{self.API}/users/{self.user_id}/playlists", {"name": title, "description": desc, "public": False})
        return res["id"]

    def search_track(self, query, limit=3):
        q = urllib.parse.quote(query)
        res = self._req(f"{self.API}/search?type=track&limit={limit}&q={q}")
        return res.get("tracks", {}).get("items", [])

    def add_tracks(self, pl_id, uris):
        for i in range(0, len(uris), 100):
            self._req(f"{self.API}/playlists/{pl_id}/tracks", {"uris": uris[i:i+100]})
            time.sleep(0.2)
