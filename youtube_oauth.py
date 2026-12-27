#!/usr/bin/env python3
import json, os, time, urllib.error, urllib.parse, urllib.request

class OfficialYouTubeOAuth:
    BASE = "https://" "www." "googleapis." "com/youtube/v3"

    def __init__(self, auth_path, creds_path):
        self.auth_path = auth_path
        self.auth = self._load(auth_path)
        self.creds = self._load(creds_path)
        self._refresh_if_needed()

    @staticmethod
    def _load(path):
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        return {}

    @staticmethod
    def _save(path, data):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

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
            self._save(self.auth_path, self.auth)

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
        tracks, page = [], ""
        while True:
            url = f"{self.BASE}/playlistItems?part=snippet&playlistId={pl_id}&maxResults=50"
            if page: url += f"&pageToken={page}"
            res = self._req(url)
            for it in res.get("items", []):
                vid = it["snippet"].get("resourceId", {}).get("videoId")
                if vid: tracks.append({"videoId": vid})
            page = res.get("nextPageToken", "")
            if not page or len(tracks) >= limit: break
        return {"tracks": tracks}

    def create_playlist(self, title, description=""):
        res = self._req(f"{self.BASE}/playlists?part=snippet,status", {"snippet": {"title": title, "description": description}, "status": {"privacyStatus": "private"}})
        return res["id"]

    def search(self, query, filter="songs", limit=3):
        q = urllib.parse.quote(query)
        res = self._req(f"{self.BASE}/search?part=snippet&type=video&videoCategoryId=10&maxResults={limit}&q={q}")
        return [{"videoId": it["id"]["videoId"], "title": it["snippet"]["title"], "artists": [{"name": it["snippet"]["channelTitle"]}]} for it in res.get("items", []) if it.get("id", {}).get("videoId")]

    def add_playlist_items(self, pl_id, video_ids, duplicates=False):
        for vid in video_ids:
            for attempt in range(4):
                try:
                    self._req(f"{self.BASE}/playlistItems?part=snippet", {"snippet": {"playlistId": pl_id, "resourceId": {"kind": "youtube#video", "videoId": vid}}})
                    time.sleep(0.25)
                    break
                except Exception:
                    if attempt == 3: raise
                    time.sleep(1.5 * (attempt + 1))
