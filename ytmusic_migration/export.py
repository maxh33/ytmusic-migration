"""
Export data from a YouTube Music account.

This module handles reading playlists, liked songs, and library data
from a source YouTube Music account.
"""

import json
import sys
import os
import time
from typing import Optional, Iterator, Dict, List, Any
from collections import namedtuple
from ytmusicapi import YTMusic
from ytmusicapi.auth.oauth import OAuthCredentials


SongInfo = namedtuple("SongInfo", ["title", "artist", "album", "video_id"])

# Custom OAuth credentials (TV/Limited Input device type)
# Load from environment variables - set these before running:
# export YTMUSIC_CLIENT_ID="your-client-id"
# export YTMUSIC_CLIENT_SECRET="your-client-secret"
# Or add them to ~/.secrets (sourced by ~/.bashrc)
OAUTH_CLIENT_ID = os.environ.get("YTMUSIC_CLIENT_ID", "")
OAUTH_CLIENT_SECRET = os.environ.get("YTMUSIC_CLIENT_SECRET", "")


def get_ytmusic(oauth_path: str = "oauth.json") -> YTMusic:
    """
    Initialize YTMusic client with the specified OAuth file.

    Args:
        oauth_path: Path to the OAuth credentials file.

    Returns:
        Authenticated YTMusic instance.
    """
    if not os.path.exists(oauth_path):
        print(f"ERROR: No file '{oauth_path}' exists.")
        print("       Run 'ytm-migrate auth source' or 'ytm-migrate auth dest' to login")
        sys.exit(1)

    try:
        # Load the OAuth file to check if it has credentials embedded
        with open(oauth_path, "r") as f:
            oauth_data = json.load(f)

        # Check if this is a custom OAuth (has refresh_token but no credentials block)
        if "refresh_token" in oauth_data and "credentials" not in oauth_data:
            # Use custom OAuth credentials
            oauth_creds = OAuthCredentials(
                client_id=OAUTH_CLIENT_ID,
                client_secret=OAUTH_CLIENT_SECRET
            )
            return YTMusic(oauth_path, oauth_credentials=oauth_creds)
        else:
            # Standard auth (browser-based or has embedded credentials)
            return YTMusic(oauth_path)
    except json.decoder.JSONDecodeError as e:
        print(f"ERROR: JSON Decode error while trying to start YTMusic: {e}")
        print(f"       This typically means a problem with '{oauth_path}'.")
        print("       Run 'ytm-migrate auth source' or 'ytm-migrate auth dest' to login")
        sys.exit(1)


def export_liked_songs(
    yt: YTMusic,
    limit: int = 10000,
) -> List[Dict[str, Any]]:
    """
    Export liked songs from YouTube Music.

    Args:
        yt: Authenticated YTMusic instance.
        limit: Maximum number of songs to retrieve.

    Returns:
        List of liked song dictionaries.
    """
    print("Fetching liked songs...")
    liked = yt.get_liked_songs(limit=limit)
    tracks = liked.get("tracks", [])
    print(f"Found {len(tracks)} liked songs")
    return tracks


def export_library_playlists(
    yt: YTMusic,
    limit: int = 5000,
    include_tracks: bool = True,
) -> List[Dict[str, Any]]:
    """
    Export all playlists from YouTube Music library.

    Args:
        yt: Authenticated YTMusic instance.
        limit: Maximum number of playlists to retrieve.
        include_tracks: Whether to fetch full track lists for each playlist.

    Returns:
        List of playlist dictionaries with track data.
    """
    print("Fetching library playlists...")
    playlists = yt.get_library_playlists(limit=limit)
    print(f"Found {len(playlists)} playlists")

    if include_tracks:
        for i, pl in enumerate(playlists):
            print(f"  Fetching tracks for: {pl['title']} ({i+1}/{len(playlists)})")
            try:
                full_playlist = yt.get_playlist(pl["playlistId"], limit=5000)
                pl["tracks"] = full_playlist.get("tracks", [])
            except Exception as e:
                print(f"    WARNING: Could not fetch tracks: {e}")
                pl["tracks"] = []
            time.sleep(0.5)  # Rate limiting

    return playlists


def export_library_albums(
    yt: YTMusic,
    limit: int = 5000,
) -> List[Dict[str, Any]]:
    """
    Export saved albums from YouTube Music library.

    Args:
        yt: Authenticated YTMusic instance.
        limit: Maximum number of albums to retrieve.

    Returns:
        List of album dictionaries.
    """
    print("Fetching library albums...")
    albums = yt.get_library_albums(limit=limit)
    print(f"Found {len(albums)} albums")
    return albums


def export_full_library(
    oauth_path: str = "oauth_source.json",
    output_path: str = "ytmusic_export.json",
    include_liked: bool = True,
    include_playlists: bool = True,
    include_albums: bool = True,
) -> Dict[str, Any]:
    """
    Export full YouTube Music library to a JSON file.

    Args:
        oauth_path: Path to source account OAuth file.
        output_path: Path to save the export JSON.
        include_liked: Whether to export liked songs.
        include_playlists: Whether to export playlists.
        include_albums: Whether to export saved albums.

    Returns:
        Dictionary containing all exported data.
    """
    yt = get_ytmusic(oauth_path)

    export_data = {
        "version": "1.0",
        "source": "ytmusic-migration",
    }

    if include_liked:
        export_data["liked_songs"] = export_liked_songs(yt)

    if include_playlists:
        export_data["playlists"] = export_library_playlists(yt)

    if include_albums:
        export_data["albums"] = export_library_albums(yt)

    # Save to file
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(export_data, f, indent=2, ensure_ascii=False)

    print(f"\nExport saved to: {output_path}")
    return export_data


def load_export(export_path: str = "ytmusic_export.json") -> Dict[str, Any]:
    """
    Load a previously exported YouTube Music library.

    Args:
        export_path: Path to the export JSON file.

    Returns:
        Dictionary containing the exported data.
    """
    if not os.path.exists(export_path):
        print(f"ERROR: Export file '{export_path}' not found.")
        print("       Run 'ytm-migrate export' first to create an export.")
        sys.exit(1)

    with open(export_path, "r", encoding="utf-8") as f:
        return json.load(f)


def iter_liked_songs(
    export_data: Dict[str, Any],
) -> Iterator[SongInfo]:
    """
    Iterate over liked songs from export data.

    Args:
        export_data: Dictionary from load_export().

    Yields:
        SongInfo tuples for each liked song.
    """
    tracks = export_data.get("liked_songs", [])

    for track in tracks:
        if track is None:
            continue

        title = track.get("title", "")
        video_id = track.get("videoId", "")

        # Get artist name
        artists = track.get("artists", [])
        artist = artists[0]["name"] if artists else ""

        # Get album name
        album_info = track.get("album")
        album = album_info.get("name", "") if album_info else ""

        yield SongInfo(title, artist, album, video_id)


def iter_playlist_songs(
    export_data: Dict[str, Any],
    playlist_name: Optional[str] = None,
    playlist_id: Optional[str] = None,
) -> Iterator[SongInfo]:
    """
    Iterate over songs from a specific playlist in export data.

    Args:
        export_data: Dictionary from load_export().
        playlist_name: Name of the playlist to iterate (optional).
        playlist_id: ID of the playlist to iterate (optional).

    Yields:
        SongInfo tuples for each song in the playlist.
    """
    playlists = export_data.get("playlists", [])

    # Find the target playlist
    target_playlist = None
    for pl in playlists:
        if playlist_id and pl.get("playlistId") == playlist_id:
            target_playlist = pl
            break
        if playlist_name and pl.get("title") == playlist_name:
            target_playlist = pl
            break

    if target_playlist is None:
        if playlist_name:
            raise ValueError(f"Playlist '{playlist_name}' not found in export")
        elif playlist_id:
            raise ValueError(f"Playlist ID '{playlist_id}' not found in export")
        else:
            raise ValueError("Must specify playlist_name or playlist_id")

    print(f"== Source Playlist: {target_playlist.get('title', 'Unknown')}")

    for track in target_playlist.get("tracks", []):
        if track is None:
            continue

        title = track.get("title", "")
        video_id = track.get("videoId", "")

        artists = track.get("artists", [])
        artist = artists[0]["name"] if artists else ""

        album_info = track.get("album")
        album = album_info.get("name", "") if album_info else ""

        yield SongInfo(title, artist, album, video_id)


def list_playlists_from_export(export_data: Dict[str, Any]) -> None:
    """
    Print a list of playlists from export data.

    Args:
        export_data: Dictionary from load_export().
    """
    playlists = export_data.get("playlists", [])

    print("== Playlists in Export")
    for pl in playlists:
        track_count = len(pl.get("tracks", []))
        print(f"{pl.get('playlistId', 'N/A'):45} - {pl.get('title', 'Unknown'):40} ({track_count} tracks)")
