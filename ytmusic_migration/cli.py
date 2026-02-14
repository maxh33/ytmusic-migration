#!/usr/bin/env python3
"""
Command-line interface for YouTube Music Migration.

Usage:
    ytm-migrate auth source          # Authenticate source account
    ytm-migrate auth dest            # Authenticate destination account
    ytm-migrate export               # Export from source account
    ytm-migrate list                 # List playlists in export
    ytm-migrate migrate --liked      # Migrate liked songs
    ytm-migrate migrate --playlist "Name"  # Migrate specific playlist
    ytm-migrate migrate --all        # Migrate everything
"""

import sys
from argparse import ArgumentParser, RawDescriptionHelpFormatter


def auth():
    """Authenticate with YouTube Music (source or destination account)."""
    parser = ArgumentParser(
        description="Authenticate with YouTube Music",
        formatter_class=RawDescriptionHelpFormatter,
        epilog="""
Instructions:
    1. Open YouTube Music in your browser (music.youtube.com)
    2. Make sure you're logged into the correct account
    3. Open Developer Tools (F12 or right-click -> Inspect)
    4. Go to the Network tab
    5. Filter by 'browse' (type it in the filter box)
    6. Click on any playlist or do any action on YouTube Music
    7. Find a request to 'browse' and click on it
    8. In the Headers tab, find 'Request Headers'
    9. Copy ALL the request headers (right-click -> Copy all)
    10. Paste them here when prompted
        """,
    )
    parser.add_argument(
        "account",
        choices=["source", "dest"],
        help="Which account to authenticate: 'source' (to export from) or 'dest' (to import to)",
    )
    parser.add_argument(
        "--output",
        "-o",
        help="Custom output path for auth file (default: oauth_source.json or oauth_dest.json)",
    )

    args = parser.parse_args(sys.argv[2:])

    from ytmusicapi import setup

    if args.output:
        auth_path = args.output
    else:
        auth_path = f"oauth_{args.account}.json"

    print(f"Setting up authentication for {args.account.upper()} account...")
    print(f"Auth file will be saved to: {auth_path}")
    print()
    print("=" * 60)
    print("INSTRUCTIONS:")
    print("=" * 60)
    print("1. Open https://music.youtube.com in your browser")
    print(f"2. Make sure you're logged into the {args.account.upper()} account:")
    if args.account == "source":
        print("   (The account you want to migrate FROM)")
    else:
        print("   (The account you want to migrate TO)")
    print("3. Open Developer Tools (F12)")
    print("4. Go to Network tab, filter by 'browse'")
    print("5. Click any playlist or navigate in YouTube Music")
    print("6. Click on a 'browse' request in Network tab")
    print("7. In Headers tab, copy ALL 'Request Headers'")
    print("=" * 60)
    print()

    setup(filepath=auth_path)

    print()
    print(f"Authentication successful! Saved to: {auth_path}")


def export():
    """Export playlists and liked songs from source account."""
    parser = ArgumentParser(
        description="Export YouTube Music library from source account",
    )
    parser.add_argument(
        "--source",
        "-s",
        default="oauth_source.json",
        help="Path to source account OAuth file (default: oauth_source.json)",
    )
    parser.add_argument(
        "--output",
        "-o",
        default="ytmusic_export.json",
        help="Output file path (default: ytmusic_export.json)",
    )
    parser.add_argument(
        "--no-liked",
        action="store_true",
        help="Skip exporting liked songs",
    )
    parser.add_argument(
        "--no-playlists",
        action="store_true",
        help="Skip exporting playlists",
    )
    parser.add_argument(
        "--no-albums",
        action="store_true",
        help="Skip exporting saved albums",
    )

    args = parser.parse_args(sys.argv[2:])

    from .export import export_full_library

    export_full_library(
        oauth_path=args.source,
        output_path=args.output,
        include_liked=not args.no_liked,
        include_playlists=not args.no_playlists,
        include_albums=not args.no_albums,
    )


def list_cmd():
    """List playlists in export file or from account."""
    parser = ArgumentParser(
        description="List playlists",
    )
    parser.add_argument(
        "--export",
        "-e",
        default="ytmusic_export.json",
        help="Path to export file (default: ytmusic_export.json)",
    )
    parser.add_argument(
        "--dest",
        action="store_true",
        help="Also list playlists in destination account",
    )
    parser.add_argument(
        "--dest-oauth",
        default="oauth_dest.json",
        help="Path to destination OAuth file (default: oauth_dest.json)",
    )

    args = parser.parse_args(sys.argv[2:])

    from .export import load_export, list_playlists_from_export, get_ytmusic

    export_data = load_export(args.export)
    list_playlists_from_export(export_data)

    if "liked_songs" in export_data:
        print()
        print(f"== Liked Songs: {len(export_data['liked_songs'])} tracks")

    if args.dest:
        print()
        print("== Destination Account Playlists")
        yt = get_ytmusic(args.dest_oauth)
        for pl in yt.get_library_playlists(limit=5000):
            print(f"{pl['playlistId']:45} - {pl['title']:40} ({pl.get('count', '?')} tracks)")


def migrate():
    """Migrate playlists and/or liked songs to destination account."""
    parser = ArgumentParser(
        description="Migrate to destination YouTube Music account",
        formatter_class=RawDescriptionHelpFormatter,
        epilog="""
Examples:
    ytm-migrate migrate --liked                     # Migrate liked songs
    ytm-migrate migrate --playlist "My Playlist"   # Migrate specific playlist
    ytm-migrate migrate --all-playlists            # Migrate all playlists
    ytm-migrate migrate --all                      # Migrate everything
        """,
    )
    parser.add_argument(
        "--export",
        "-e",
        default="ytmusic_export.json",
        help="Path to export file (default: ytmusic_export.json)",
    )
    parser.add_argument(
        "--dest",
        "-d",
        default="oauth_dest.json",
        help="Path to destination OAuth file (default: oauth_dest.json)",
    )
    parser.add_argument(
        "--liked",
        action="store_true",
        help="Migrate liked songs",
    )
    parser.add_argument(
        "--playlist",
        "-p",
        help="Name of specific playlist to migrate",
    )
    parser.add_argument(
        "--playlist-id",
        help="ID of specific playlist to migrate",
    )
    parser.add_argument(
        "--all-playlists",
        action="store_true",
        help="Migrate all playlists",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Migrate everything (liked songs + all playlists)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Don't actually add songs, just show what would happen",
    )
    parser.add_argument(
        "--track-sleep",
        type=float,
        default=0.1,
        help="Seconds to wait between tracks (default: 0.1)",
    )
    parser.add_argument(
        "--algo",
        type=int,
        default=0,
        choices=[0, 1, 2],
        help="Search algorithm: 0=exact (default), 1=extended, 2=fuzzy",
    )
    parser.add_argument(
        "--privacy",
        default="PRIVATE",
        choices=["PRIVATE", "PUBLIC", "UNLISTED"],
        help="Privacy setting for new playlists (default: PRIVATE)",
    )
    parser.add_argument(
        "--use-video-id",
        action="store_true",
        help="Try to use video IDs directly (faster but may fail if IDs differ between accounts)",
    )
    parser.add_argument(
        "--skip-liked",
        action="store_true",
        help="Skip liked songs migration",
    )
    parser.add_argument(
        "--skip",
        action="append",
        default=[],
        metavar="PLAYLIST",
        help="Skip specific playlist by name (can be repeated)",
    )
    parser.add_argument(
        "--dst-playlist-id",
        help="Use an existing destination playlist ID (for retrying failed migrations)",
    )
    parser.add_argument(
        "--smart-sync",
        action="store_true",
        help="Skip playlists that already have the same track count on destination",
    )

    args = parser.parse_args(sys.argv[2:])

    # Validate that at least one migration option is specified
    if not any([args.liked, args.playlist, args.playlist_id, args.all_playlists, args.all]):
        parser.print_help()
        print()
        print("ERROR: Must specify what to migrate (--liked, --playlist, --all-playlists, or --all)")
        sys.exit(1)

    from .export import load_export, get_ytmusic
    from .migrate import migrate_liked_songs, migrate_playlist, migrate_all_playlists

    export_data = load_export(args.export)
    yt = get_ytmusic(args.dest)

    if args.all:
        # Migrate everything
        print("=" * 60)
        print("Migrating ALL content to destination account")
        print("=" * 60)

        # Liked songs first (unless skipped)
        if args.skip_liked:
            print("\n[SKIPPED] Liked songs (--skip-liked)")
        else:
            migrate_liked_songs(
                export_data,
                dry_run=args.dry_run,
                track_sleep=args.track_sleep,
                search_algo=args.algo,
                use_video_id=args.use_video_id,
                yt=yt,
            )

        # Then all playlists
        migrate_all_playlists(
            export_data,
            dry_run=args.dry_run,
            track_sleep=args.track_sleep,
            search_algo=args.algo,
            privacy_status=args.privacy,
            use_video_id=args.use_video_id,
            yt=yt,
            skip_playlists=args.skip,
            smart_sync=args.smart_sync,
        )

    else:
        if args.liked:
            migrate_liked_songs(
                export_data,
                dry_run=args.dry_run,
                track_sleep=args.track_sleep,
                search_algo=args.algo,
                use_video_id=args.use_video_id,
                yt=yt,
            )

        if args.playlist or args.playlist_id:
            migrate_playlist(
                export_data,
                src_playlist_name=args.playlist,
                src_playlist_id=args.playlist_id,
                dst_playlist_id=args.dst_playlist_id,
                dry_run=args.dry_run,
                track_sleep=args.track_sleep,
                search_algo=args.algo,
                privacy_status=args.privacy,
                use_video_id=args.use_video_id,
                yt=yt,
            )

        if args.all_playlists:
            migrate_all_playlists(
                export_data,
                dry_run=args.dry_run,
                track_sleep=args.track_sleep,
                search_algo=args.algo,
                privacy_status=args.privacy,
                use_video_id=args.use_video_id,
                yt=yt,
                skip_playlists=args.skip,
                smart_sync=args.smart_sync,
            )


def search():
    """Search for a track on YouTube Music."""
    parser = ArgumentParser(
        description="Search for a track on YouTube Music",
    )
    parser.add_argument(
        "track",
        help="Track name to search for",
    )
    parser.add_argument(
        "--artist",
        "-a",
        help="Artist name",
    )
    parser.add_argument(
        "--album",
        help="Album name",
    )
    parser.add_argument(
        "--dest",
        "-d",
        default="oauth_dest.json",
        help="OAuth file to use (default: oauth_dest.json)",
    )
    parser.add_argument(
        "--algo",
        type=int,
        default=0,
        choices=[0, 1, 2],
        help="Search algorithm: 0=exact, 1=extended, 2=fuzzy",
    )

    args = parser.parse_args(sys.argv[2:])

    from .export import get_ytmusic
    from .matching import lookup_song, SearchDetails
    import pprint

    yt = get_ytmusic(args.dest)
    details = SearchDetails()

    try:
        result = lookup_song(
            yt,
            args.track,
            args.artist or "",
            args.album or "",
            args.algo,
            details=details,
        )
        print(f"Query: '{details.query}'")
        print()
        print("Found:")
        pprint.pprint(result)
    except ValueError as e:
        print(f"Not found: {e}")
        if details.suggestions:
            print(f"Suggestions: {details.suggestions}")


def main():
    """Main entry point for the CLI."""
    parser = ArgumentParser(
        description="YouTube Music Migration Tool - Migrate between YTMusic accounts",
        formatter_class=RawDescriptionHelpFormatter,
        epilog="""
Commands:
    auth        Authenticate with YouTube Music (source or dest account)
    export      Export library from source account
    list        List playlists in export file
    migrate     Migrate to destination account
    search      Search for a track

Examples:
    ytm-migrate auth source              # Login to source account
    ytm-migrate auth dest                # Login to destination account
    ytm-migrate export                   # Export from source
    ytm-migrate list                     # List exported playlists
    ytm-migrate migrate --all            # Migrate everything
    ytm-migrate migrate --liked          # Migrate liked songs only
    ytm-migrate migrate -p "My Playlist" # Migrate specific playlist

For more help on a command:
    ytm-migrate <command> --help
        """,
    )
    parser.add_argument(
        "command",
        nargs="?",
        choices=["auth", "export", "list", "migrate", "search"],
        help="Command to run",
    )

    # Parse just the command
    args = parser.parse_args(sys.argv[1:2])

    if not args.command:
        parser.print_help()
        sys.exit(0)

    # Dispatch to subcommand
    commands = {
        "auth": auth,
        "export": export,
        "list": list_cmd,
        "migrate": migrate,
        "search": search,
    }

    commands[args.command]()


if __name__ == "__main__":
    main()
