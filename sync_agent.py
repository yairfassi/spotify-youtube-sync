import os
import json
import spotipy
from spotipy.oauth2 import SpotifyOAuth
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

SPOTIFY_CLIENT_ID = os.environ["SPOTIFY_CLIENT_ID"]
SPOTIFY_CLIENT_SECRET = os.environ["SPOTIFY_CLIENT_SECRET"]
SPOTIFY_PLAYLIST_ID = os.environ["SPOTIFY_PLAYLIST_ID"]
SPOTIFY_TOKEN_JSON = os.environ["SPOTIFY_TOKEN_JSON"]
YOUTUBE_PLAYLIST_ID = os.environ["YOUTUBE_PLAYLIST_ID"]
YT_TOKEN_JSON = os.environ["YT_TOKEN_JSON"]

STATE_FILE = "synced_tracks.json"

def get_spotify_tracks():
    with open(".spotify_cache", "w", encoding="utf-8") as f:
        f.write(SPOTIFY_TOKEN_JSON)

    auth_manager = SpotifyOAuth(
        client_id=SPOTIFY_CLIENT_ID,
        client_secret=SPOTIFY_CLIENT_SECRET,
        redirect_uri="http://127.0.0.1:8888/callback",
        scope="playlist-read-private playlist-read-collaborative",
        cache_path=".spotify_cache"
    )
    sp = spotipy.Spotify(auth_manager=auth_manager)
    results = sp.playlist_items(SPOTIFY_PLAYLIST_ID)
    tracks = []
    while results:
        for item in results["items"]:
            track = item.get("track") or item.get("item")
            if track and track.get("id"):
                artists = ", ".join(a["name"] for a in track["artists"])
                tracks.append({
                    "id": track["id"],
                    "query": f"{artists} - {track['name']} official audio"
                })
        results = sp.next(results) if results["next"] else None
    return tracks

def get_youtube_client():
    token_data = json.loads(YT_TOKEN_JSON)
    creds = Credentials.from_authorized_user_info(token_data)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
    return build("youtube", "v3", credentials=creds)

def main():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            synced_ids = set(json.load(f))
    else:
        synced_ids = set()

    spotify_tracks = get_spotify_tracks()
    new_tracks = [t for t in spotify_tracks if t["id"] not in synced_ids]

    if not new_tracks:
        print("אין שירים חדשים לסנכרון.")
        return

    youtube = get_youtube_client()

    for track in reversed(new_tracks[:60]):
        search_res = youtube.search().list(
            q=track["query"],
            part="id",
            type="video",
            maxResults=1
        ).execute()

        items = search_res.get("items", [])
        if items:
            video_id = items[0]["id"]["videoId"]
            youtube.playlistItems().insert(
                part="snippet",
                body={
                    "snippet": {
                        "playlistId": YOUTUBE_PLAYLIST_ID,
                        "position": 0,
                        "resourceId": {
                            "kind": "youtube#video",
                            "videoId": video_id
                        }
                    }
                }
            ).execute()
            synced_ids.add(track["id"])
            print(f"נוסף לראש הפלייליסט: {track['query']}")

    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(list(synced_ids), f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
