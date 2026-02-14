"""
Migration logic for YouTube Music.

This module handles the actual migration of songs between accounts,
including playlist creation and song matching.

Adapted from spotify2ytmusic by Sean Reifschneider.
Original: https://github.com/linsomniac/spotify_to_ytmusic
License: CC0-1.0
"""

import sys
import time
from typing import Optional, Iterator, Union, List
from ytmusicapi import YTMusic

from .export import SongInfo, get_ytmusic
from .matching import lookup_song


def create_playlist(
    yt: YTMusic,
    title: str,
    description: str = "",
    privacy_status: str = "PRIVATE",
) -> str:
    """
    Create a playlist on YouTube Music with retry logic.

    Args:
        yt: Authenticated YTMusic instance.
        title: Name of the playlist.
        description: Description of the playlist.
        privacy_status: PRIVATE, PUBLIC, or UNLISTED.

    Returns:
        The playlist ID.
    """
    exception_sleep = 5

    for attempt in range(10):
        try:
            playlist_id = yt.create_playlist(
                title=title,
                description=description or title,
                privacy_status=privacy_status,
            )

            if isinstance(playlist_id, dict):
                # Error response
                raise Exception(f"API returned error: {playlist_id}")

            time.sleep(1)  # Avoid race condition with playlist ID
            return playlist_id

        except Exception as e:
            print(f"ERROR: (Retry {attempt + 1}/10) Creating playlist '{title}': {e}")
            print(f"       Retrying in {exception_sleep} seconds...")
            time.sleep(exception_sleep)
            exception_sleep *= 2

    print(f"ERROR: Failed to create playlist '{title}' after 10 attempts")
    sys.exit(1)


def get_playlist_id_by_name(yt: YTMusic, title: str) -> Optional[str]:
    """
    Look up a YouTube Music playlist ID by name.

    Args:
        yt: Authenticated YTMusic instance.
        title: Name of the playlist to find.

    Returns:
        Playlist ID or None if not found.
    """
    try:
        playlists = yt.get_library_playlists(limit=5000)
    except KeyError as e:
        print(f"ERROR: Failed to list playlists: {e}")
        raise

    for pl in playlists:
        if pl["title"] == title:
            return pl["playlistId"]

    return None


def migrate_songs(
    src_tracks: Iterator[SongInfo],
    dst_playlist_id: Optional[str] = None,
    dry_run: bool = False,
    track_sleep: float = 0.1,
    search_algo: int = 0,
    use_video_id: bool = False,
    yt: Optional[YTMusic] = None,
) -> dict:
    """
    Migrate songs from source to destination YouTube Music account.

    If dst_playlist_id is None, songs will be added to liked songs.

    Args:
        src_tracks: Iterator of SongInfo tuples from the source account.
        dst_playlist_id: Destination playlist ID, or None for liked songs.
        dry_run: If True, don't actually add songs.
        track_sleep: Seconds to sleep between tracks.
        search_algo: Search algorithm (0=exact, 1=extended, 2=fuzzy).
        use_video_id: If True, try to use video IDs directly when available.
        yt: Authenticated YTMusic instance for destination account.

    Returns:
        Dictionary with migration statistics.
    """
    if yt is None:
        yt = get_ytmusic("oauth_dest.json")

    if dst_playlist_id is not None:
        # Retry with backoff - newly created playlists may not be immediately available
        playlist_sleep = 3
        for playlist_attempt in range(5):
            try:
                yt_pl = yt.get_playlist(playlistId=dst_playlist_id)
                print(f"== Destination Playlist: {yt_pl['title']}")
                break
            except Exception as e:
                if playlist_attempt < 4:
                    print(f"  Playlist not ready yet (attempt {playlist_attempt + 1}/5), retrying in {playlist_sleep}s...")
                    time.sleep(playlist_sleep)
                    playlist_sleep *= 2
                else:
                    print(f"ERROR: Unable to find playlist {dst_playlist_id} after 5 attempts: {e}")
                    sys.exit(1)
    else:
        print("== Destination: Liked Songs")

    tracks_added = set()
    duplicate_count = 0
    error_count = 0
    skipped_count = 0

    for src_track in src_tracks:
        print(f"Source:  {src_track.title} - {src_track.artist} - {src_track.album}")

        dst_track = None

        # Try using video ID directly first if available and enabled
        if use_video_id and src_track.video_id:
            # Video IDs are universal, so we can try to add directly
            dst_track = {"videoId": src_track.video_id, "title": src_track.title}
            print(f"  Using video ID: {src_track.video_id}")

        # If no video ID or not using it, do a search
        if dst_track is None or not use_video_id:
            try:
                dst_track = lookup_song(
                    yt,
                    src_track.title,
                    src_track.artist,
                    src_track.album,
                    search_algo,
                )
            except Exception as e:
                print(f"  ERROR: Unable to find song: {e}")
                error_count += 1
                continue

        # Display what we found
        yt_artist = "<Unknown>"
        if "artists" in dst_track and dst_track["artists"]:
            yt_artist = dst_track["artists"][0]["name"]

        yt_album = dst_track.get("album")
        if isinstance(yt_album, dict):
            yt_album = yt_album.get("name", "<Unknown>")
        elif not yt_album:
            yt_album = "<Unknown>"

        print(f"  Found: {dst_track.get('title', '?')} - {yt_artist} - {yt_album}")

        # Check for duplicates
        video_id = dst_track.get("videoId")
        if video_id in tracks_added:
            print("  (DUPLICATE - already added)")
            duplicate_count += 1
            continue

        tracks_added.add(video_id)

        # Add the track
        if not dry_run:
            exception_sleep = 5
            for attempt in range(10):
                try:
                    if dst_playlist_id is not None:
                        yt.add_playlist_items(
                            playlistId=dst_playlist_id,
                            videoIds=[video_id],
                            duplicates=False,
                        )
                    else:
                        yt.rate_song(video_id, "LIKE")
                    break
                except Exception as e:
                    print(f"  ERROR: (Retry {attempt + 1}/10) {e}")
                    time.sleep(exception_sleep)
                    exception_sleep *= 2
            else:
                print(f"  ERROR: Failed to add after 10 attempts")
                error_count += 1
                continue

        if track_sleep:
            time.sleep(track_sleep)

    # Summary
    print()
    print("=" * 60)
    print(f"Migration complete!")
    print(f"  Added: {len(tracks_added)} tracks")
    print(f"  Duplicates skipped: {duplicate_count}")
    print(f"  Errors: {error_count}")

    return {
        "added": len(tracks_added),
        "duplicates": duplicate_count,
        "errors": error_count,
    }


def migrate_playlist(
    export_data: dict,
    src_playlist_name: Optional[str] = None,
    src_playlist_id: Optional[str] = None,
    dst_playlist_name: Optional[str] = None,
    dst_playlist_id: Optional[str] = None,
    dry_run: bool = False,
    track_sleep: float = 0.1,
    search_algo: int = 0,
    privacy_status: str = "PRIVATE",
    use_video_id: bool = False,
    yt: Optional[YTMusic] = None,
) -> dict:
    """
    Migrate a single playlist between YouTube Music accounts.

    Args:
        export_data: Dictionary from load_export().
        src_playlist_name: Name of the source playlist.
        src_playlist_id: ID of the source playlist.
        dst_playlist_name: Name for the destination playlist (creates if needed).
        dst_playlist_id: ID of existing destination playlist.
        dry_run: If True, don't actually add songs.
        track_sleep: Seconds to sleep between tracks.
        search_algo: Search algorithm (0=exact, 1=extended, 2=fuzzy).
        privacy_status: Privacy for new playlists (PRIVATE, PUBLIC, UNLISTED).
        use_video_id: If True, try to use video IDs directly.
        yt: Authenticated YTMusic instance for destination.

    Returns:
        Dictionary with migration statistics.
    """
    from .export import iter_playlist_songs

    if yt is None:
        yt = get_ytmusic("oauth_dest.json")

    # Find source playlist to get its name if needed
    if dst_playlist_name is None and src_playlist_name:
        dst_playlist_name = src_playlist_name
    elif dst_playlist_name is None and src_playlist_id:
        for pl in export_data.get("playlists", []):
            if pl.get("playlistId") == src_playlist_id:
                dst_playlist_name = pl.get("title", "Migrated Playlist")
                break

    # Get or create destination playlist
    if dst_playlist_id is None and dst_playlist_name:
        # Check if it already exists
        dst_playlist_id = get_playlist_id_by_name(yt, dst_playlist_name)

        if dst_playlist_id is None:
            print(f"Creating playlist: {dst_playlist_name}")
            if not dry_run:
                dst_playlist_id = create_playlist(
                    yt,
                    dst_playlist_name,
                    privacy_status=privacy_status,
                )
                print(f"Created playlist with ID: {dst_playlist_id}")

    # Get source tracks
    src_tracks = iter_playlist_songs(
        export_data,
        playlist_name=src_playlist_name,
        playlist_id=src_playlist_id,
    )

    return migrate_songs(
        src_tracks,
        dst_playlist_id,
        dry_run=dry_run,
        track_sleep=track_sleep,
        search_algo=search_algo,
        use_video_id=use_video_id,
        yt=yt,
    )


def migrate_liked_songs(
    export_data: dict,
    dry_run: bool = False,
    track_sleep: float = 0.1,
    search_algo: int = 0,
    use_video_id: bool = False,
    yt: Optional[YTMusic] = None,
) -> dict:
    """
    Migrate liked songs between YouTube Music accounts.

    Args:
        export_data: Dictionary from load_export().
        dry_run: If True, don't actually add songs.
        track_sleep: Seconds to sleep between tracks.
        search_algo: Search algorithm (0=exact, 1=extended, 2=fuzzy).
        use_video_id: If True, try to use video IDs directly.
        yt: Authenticated YTMusic instance for destination.

    Returns:
        Dictionary with migration statistics.
    """
    from .export import iter_liked_songs

    if yt is None:
        yt = get_ytmusic("oauth_dest.json")

    print("== Migrating Liked Songs")

    src_tracks = iter_liked_songs(export_data)

    return migrate_songs(
        src_tracks,
        dst_playlist_id=None,  # None = liked songs
        dry_run=dry_run,
        track_sleep=track_sleep,
        search_algo=search_algo,
        use_video_id=use_video_id,
        yt=yt,
    )


def migrate_all_playlists(
    export_data: dict,
    dry_run: bool = False,
    track_sleep: float = 0.1,
    search_algo: int = 0,
    privacy_status: str = "PRIVATE",
    use_video_id: bool = False,
    yt: Optional[YTMusic] = None,
    skip_playlists: Optional[List[str]] = None,
    smart_sync: bool = False,
) -> dict:
    """
    Migrate all playlists from export to destination account.

    Args:
        export_data: Dictionary from load_export().
        dry_run: If True, don't actually add songs.
        track_sleep: Seconds to sleep between tracks.
        search_algo: Search algorithm (0=exact, 1=extended, 2=fuzzy).
        privacy_status: Privacy for new playlists.
        use_video_id: If True, try to use video IDs directly.
        yt: Authenticated YTMusic instance for destination.
        skip_playlists: List of playlist names to skip.
        smart_sync: If True, skip playlists with matching track counts.

    Returns:
        Dictionary with total migration statistics.
    """
    if yt is None:
        yt = get_ytmusic("oauth_dest.json")

    if skip_playlists is None:
        skip_playlists = []

    # Normalize skip list to lowercase for case-insensitive matching
    skip_lower = [s.lower() for s in skip_playlists]

    # Auto-playlists that should always be skipped (they're system-managed)
    auto_playlists = ["liked music", "episodes for later"]

    playlists = export_data.get("playlists", [])

    # Get destination playlists for smart sync
    dst_playlists = {}
    if smart_sync:
        print("Fetching destination playlists for smart sync...")
        try:
            dst_library = yt.get_library_playlists(limit=5000)
            for dst_pl in dst_library:
                dst_playlists[dst_pl["title"].lower()] = dst_pl
        except Exception as e:
            print(f"Warning: Could not fetch destination playlists: {e}")

    total_stats = {
        "playlists_migrated": 0,
        "playlists_skipped": 0,
        "total_added": 0,
        "total_duplicates": 0,
        "total_errors": 0,
    }

    for pl in playlists:
        pl_name = pl.get("title", "Unknown Playlist")
        pl_name_lower = pl_name.lower()
        src_track_count = len(pl.get("tracks", []))

        print()
        print("=" * 60)

        # Check if this is an auto-playlist (system-managed, can't be modified)
        if pl_name_lower in auto_playlists:
            print(f"[SKIPPED] {pl_name} (auto-playlist - use --liked for liked songs)")
            total_stats["playlists_skipped"] += 1
            continue

        # Check if should skip by name
        if pl_name_lower in skip_lower:
            print(f"[SKIPPED] {pl_name} (in skip list)")
            total_stats["playlists_skipped"] += 1
            continue

        # Check smart sync - compare track counts
        if smart_sync and pl_name_lower in dst_playlists:
            dst_pl = dst_playlists[pl_name_lower]
            # count can be string (with commas) or int depending on API response
            count_val = dst_pl.get("count", 0) or 0
            if isinstance(count_val, str):
                count_val = count_val.replace(",", "").replace(".", "")
            dst_track_count = int(count_val)

            if dst_track_count >= src_track_count:
                print(f"[SKIPPED] {pl_name} (smart sync: dest has {dst_track_count} tracks, source has {src_track_count})")
                total_stats["playlists_skipped"] += 1
                continue
            else:
                print(f"[SYNC] {pl_name}: dest has {dst_track_count}/{src_track_count} tracks - continuing migration")

        print(f"Migrating playlist: {pl_name} ({src_track_count} tracks)")
        print("=" * 60)

        stats = migrate_playlist(
            export_data,
            src_playlist_id=pl.get("playlistId"),
            dry_run=dry_run,
            track_sleep=track_sleep,
            search_algo=search_algo,
            privacy_status=privacy_status,
            use_video_id=use_video_id,
            yt=yt,
        )

        total_stats["playlists_migrated"] += 1
        total_stats["total_added"] += stats["added"]
        total_stats["total_duplicates"] += stats["duplicates"]
        total_stats["total_errors"] += stats["errors"]

    print()
    print("=" * 60)
    print("All playlists migrated!")
    print(f"  Playlists migrated: {total_stats['playlists_migrated']}")
    print(f"  Playlists skipped: {total_stats['playlists_skipped']}")
    print(f"  Total tracks added: {total_stats['total_added']}")
    print(f"  Total duplicates: {total_stats['total_duplicates']}")
    print(f"  Total errors: {total_stats['total_errors']}")

    return total_stats
