"""
Song matching logic for YouTube Music.

This module contains the fuzzy matching algorithms to find songs
on YouTube Music. Adapted from spotify2ytmusic by Sean Reifschneider.

Original: https://github.com/linsomniac/spotify_to_ytmusic
License: CC0-1.0
"""

import re
import unicodedata
from typing import Optional, List, Dict
from dataclasses import dataclass, field
from ytmusicapi import YTMusic


@dataclass
class SearchDetails:
    """Details about a song search for debugging/logging."""
    query: Optional[str] = field(default=None)
    songs: Optional[List[Dict]] = field(default=None)
    suggestions: Optional[List[str]] = field(default=None)


def sanitize_query(text: str) -> str:
    """
    Sanitize a search query string to avoid HTTP 400 errors.

    Removes or replaces special characters that cause API issues.

    Args:
        text: The original text string.

    Returns:
        Sanitized string safe for API queries.
    """
    if not text:
        return ""

    # Normalize unicode characters (e.g., Ü -> U)
    text = unicodedata.normalize('NFKD', text)
    text = text.encode('ascii', 'ignore').decode('ascii')

    # Remove content in parentheses/brackets that often causes issues
    # e.g., "(2004 Remaster)", "[Remix]", "(feat. Artist)"
    text = re.sub(r'\s*[\[(][^)\]]*[\])]', '', text)

    # Remove special characters that cause API errors
    # Keep alphanumeric, spaces, hyphens, and apostrophes
    text = re.sub(r'[^\w\s\-\'\.]', ' ', text)

    # Collapse multiple spaces
    text = re.sub(r'\s+', ' ', text)

    return text.strip()


def lookup_song(
    yt: YTMusic,
    track_name: str,
    artist_name: str,
    album_name: str,
    search_algo: int = 0,
    details: Optional[SearchDetails] = None,
) -> dict:
    """
    Look up a song on YouTube Music.

    Given track information, it does a lookup for the album by the same
    artist on YTMusic, then looks at the first 3 hits looking for a track
    with exactly the same name. If it can't find that exact track, it then
    does a search of songs for the track name by the same artist and returns
    the first hit.

    Args:
        yt: Authenticated YTMusic instance.
        track_name: The name of the track to find.
        artist_name: The name of the artist.
        album_name: The name of the album.
        search_algo: Search algorithm to use:
            0 = exact matching (returns first result)
            1 = extended matching (requires exact match on all fields)
            2 = fuzzy matching (handles brackets, searches videos as fallback)
        details: Optional SearchDetails object to populate with search info.

    Raises:
        ValueError: If no matching track is found.

    Returns:
        Dictionary containing the matched song information.
    """
    # Sanitize inputs for search
    clean_track = sanitize_query(track_name)
    clean_artist = sanitize_query(artist_name)
    clean_album = sanitize_query(album_name) if album_name else ""

    # First try to find the exact track in the album
    if clean_album and clean_artist:
        try:
            albums = yt.search(query=f"{clean_album} by {clean_artist}", filter="albums")
            for album in albums[:3]:
                try:
                    for track in yt.get_album(album["browseId"])["tracks"]:
                        if track["title"] == track_name:
                            return track
                except Exception as e:
                    print(f"Unable to lookup album ({e}), continuing...")
        except Exception as e:
            print(f"Album search failed ({e}), trying song search...")

    # Fall back to song search
    query = f"{clean_track} by {clean_artist}"
    if details:
        details.query = query
        details.suggestions = yt.get_search_suggestions(query=query)

    try:
        songs = yt.search(query=query, filter="songs")
    except Exception as e:
        # If sanitized query still fails, try with just track name
        try:
            songs = yt.search(query=clean_track, filter="songs")
        except Exception:
            raise ValueError(f"Search failed for {track_name} by {artist_name}: {e}")

    if search_algo == 0:
        # Exact matching - return first result
        if details:
            details.songs = songs
        if not songs:
            raise ValueError(f"No results for {track_name} by {artist_name}")
        return songs[0]

    elif search_algo == 1:
        # Extended matching - require exact match on all fields
        for song in songs:
            if (
                song["title"] == track_name
                and song["artists"][0]["name"] == artist_name
                and song.get("album", {}).get("name") == album_name
            ):
                return song

        raise ValueError(
            f"Did not find exact match for {track_name} by {artist_name} from {album_name}"
        )

    elif search_algo == 2:
        # Fuzzy matching - handles variations
        for song in songs:
            # Remove everything in brackets in the song title
            song_title_clean = re.sub(r"[\[(].*?[])]", "", song["title"]).strip()

            title_matches = (
                song_title_clean == track_name
                or song_title_clean in track_name
                or track_name in song_title_clean
            )

            artist_matches = (
                song["artists"][0]["name"] == artist_name
                or artist_name in song["artists"][0]["name"]
            )

            album_matches = (
                not album_name
                or song.get("album", {}).get("name") == album_name
            )

            if title_matches and artist_matches:
                if album_matches or not album_name:
                    return song

        # Try searching videos as last resort
        track_name_lower = track_name.lower()
        if songs:
            first_song_title = songs[0]["title"].lower()
            if (
                track_name_lower in first_song_title
                and songs[0]["artists"][0]["name"] == artist_name
            ):
                return songs[0]

        print("Not found in songs, searching videos...")
        videos = yt.search(query=f"{clean_track} by {clean_artist}", filter="videos")

        for video in videos:
            video_title = video["title"].lower()
            artist_lower = artist_name.lower()

            if (
                (track_name_lower in video_title and artist_lower in video_title)
                or track_name_lower in video_title
            ):
                print("Found a video")
                return video

        raise ValueError(
            f"Did not find {track_name} by {artist_name} from {album_name}"
        )

    else:
        raise ValueError(f"Unknown search algorithm: {search_algo}")


def lookup_song_by_id(
    yt: YTMusic,
    video_id: str,
) -> Optional[dict]:
    """
    Look up a song on YouTube Music by its video ID.

    This is useful when migrating between accounts where you already
    have the video ID from the source account.

    Args:
        yt: Authenticated YTMusic instance.
        video_id: The YouTube video ID.

    Returns:
        Song information dictionary or None if not found.
    """
    try:
        # Search for the video ID
        results = yt.search(query=video_id, filter="songs")
        for result in results:
            if result.get("videoId") == video_id:
                return result

        # Also check videos
        results = yt.search(query=video_id, filter="videos")
        for result in results:
            if result.get("videoId") == video_id:
                return result

    except Exception as e:
        print(f"Error looking up video ID {video_id}: {e}")

    return None
