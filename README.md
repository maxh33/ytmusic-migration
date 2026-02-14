# YouTube Music Migration

**Migrate playlists and liked songs between YouTube Music accounts.**

A free, open-source tool to transfer your entire music library from one YouTube Music account to another. Perfect for consolidating accounts, switching Google accounts, or backing up your music library.

<p align="center">
  <img src="assets/projectRunning.png" alt="Migration in Progress" width="700">
</p>

<p align="center">
  <em>Migration running: matching songs, detecting duplicates, and smart sync showing 770/786 tracks migrated</em>
</p>

## Why This Project?

When I needed to migrate from **Spotify to YouTube Music**, I found the excellent [spotify_to_ytmusic](https://github.com/linsomniac/spotify_to_ytmusic) by Sean Reifschneider. It worked perfectly.

But when I needed to migrate **from one YouTube Music account to another** (consolidating personal and work accounts), I couldn't find any solution. Paid services like FreeYourMusic, TuneMyMusic, and Soundiiz either don't support YTMusic-to-YTMusic transfers or charge for it.

So I built this tool, inspired by and adapting code from spotify_to_ytmusic. Now you can migrate your entire YouTube Music library for free.

## Features

- **Full Library Migration** - Liked songs, playlists, and albums
- **Smart Sync** - Automatically skip already-migrated playlists
- **Skip Options** - Exclude specific playlists or liked songs
- **Intelligent Matching** - Multiple search algorithms to find songs
- **Long-Running Sessions** - Browser cookies last 12+ hours (tested!)
- **Duplicate Detection** - Won't add songs twice
- **Dry-Run Mode** - Preview changes before migrating
- **Cross-Platform** - Works on Linux, Windows, and macOS

## Requirements

### All Platforms

- **Python 3.10+**
- **A web browser** (Chrome, Firefox, Edge)
- **Two YouTube Music accounts** (source and destination)

### Linux (Ubuntu/Debian)

```bash
# Python is usually pre-installed
python3 --version

# If not installed:
sudo apt update
sudo apt install python3 python3-pip python3-venv
```

### Windows

1. Download Python from [python.org](https://www.python.org/downloads/)
2. During installation, check **"Add Python to PATH"**
3. Open Command Prompt or PowerShell

### macOS

```bash
# Using Homebrew (recommended)
brew install python

# Or download from python.org
```

## Installation

### Option 1: Install from PyPI (Coming Soon)

```bash
pip install ytmusic-migration
```

### Option 2: Install from Source

```bash
# Clone the repository
git clone https://github.com/maxh33/ytmusic-migration.git
cd ytmusic-migration

# Create virtual environment (recommended)
python3 -m venv .venv

# Activate virtual environment
# Linux/macOS:
source .venv/bin/activate
# Windows:
.venv\Scripts\activate

# Install the package
pip install -e .
```

## OAuth Configuration (Optional)

If you're using OAuth credentials (TV/Limited Input device flow), you'll need to set environment variables:

### Set OAuth Credentials

```bash
# Option 1: Export in current session
export YTMUSIC_CLIENT_ID="your-client-id"
export YTMUSIC_CLIENT_SECRET="your-client-secret"

# Option 2: Add to ~/.secrets for persistence (recommended)
echo 'export YTMUSIC_CLIENT_ID="your-client-id"' >> ~/.secrets
echo 'export YTMUSIC_CLIENT_SECRET="your-client-secret"' >> ~/.secrets
chmod 600 ~/.secrets

# Make sure ~/.secrets is sourced in ~/.bashrc
echo 'source ~/.secrets' >> ~/.bashrc
source ~/.bashrc
```

### Get OAuth Credentials

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project or select existing one
3. Enable **YouTube Data API v3**
4. Create OAuth 2.0 credentials (TV/Limited Input device type)
5. Copy the Client ID and Client Secret

See `.env.example` for a template.

**Security Note:** Never commit your actual credentials to git. The `.gitignore` file protects `.env` and other sensitive files.

## Tutorial: Complete Migration Guide

### Step 1: Authenticate Your Source Account

This is the account you're migrating **FROM** (the one with all your playlists).

```bash
ytm-migrate auth source
```

You'll be prompted to paste browser headers. Here's how to get them:

1. Open **YouTube Music** in your browser (Chrome/Firefox)
2. Make sure you're logged into your **SOURCE** account
3. Open **Developer Tools** (F12 or right-click → Inspect)
4. Go to the **Network** tab
5. Click on any request to `music.youtube.com` (look for `browse` requests)
6. Find the **Request Headers** section

<p align="center">
  <img src="assets/grabCookie.png" alt="How to get browser cookies" width="800">
</p>

<p align="center">
  <em>Firefox DevTools showing the Network tab with request headers - copy the cookie value from here</em>
</p>

7. Copy the headers in this format and paste into the terminal:

```
cookie: YOUR_COOKIE_VALUE_HERE
x-goog-authuser: 0
```

8. Press **Ctrl+D** (Linux/macOS) or **Ctrl+Z then Enter** (Windows) to finish

### Step 2: Authenticate Your Destination Account

This is the account you're migrating **TO**.

```bash
ytm-migrate auth dest
```

**Important:** Use an **incognito/private window** or log out first to ensure you're authenticating the correct account.

Repeat the same process as Step 1, but logged into your destination account.

### Step 3: Export Your Library

Export all your music data from the source account:

```bash
ytm-migrate export
```

This creates `ytmusic_export.json` containing:
- All liked songs
- All playlists with their tracks
- Saved albums

### Step 4: Preview What Will Be Migrated

```bash
ytm-migrate list
```

This shows all playlists and track counts that will be migrated.

### Step 5: Start the Migration

```bash
# Migrate everything
ytm-migrate migrate --all

# Or with smart options (recommended for large libraries)
ytm-migrate migrate --all --skip-liked --smart-sync
```

#### Recommended Options

| Option | What it does |
|--------|--------------|
| `--skip-liked` | Skip liked songs (migrate playlists only) |
| `--smart-sync` | Skip playlists that already exist with same track count |
| `--skip "Name"` | Skip specific playlist by name |
| `--dry-run` | Preview without making changes |

### Step 6: Monitor Progress

The migration will show progress for each song:

```
Migrating playlist: My Favorites (150 tracks)
============================================================
Source:  Song Name - Artist - Album
  Found: Song Name - Artist - Album
Source:  Another Song - Another Artist - Album
  Found: Another Song - Another Artist - Album
...
```

**Good news:** During testing, browser sessions lasted **12+ hours** without interruption! The initial concern about 45-minute timeouts was unfounded.

## Command Reference

### Authentication

```bash
ytm-migrate auth source    # Authenticate source account
ytm-migrate auth dest      # Authenticate destination account
```

### Export

```bash
ytm-migrate export                    # Export everything
ytm-migrate export --no-liked         # Skip liked songs
ytm-migrate export --no-playlists     # Skip playlists
ytm-migrate export --output file.json # Custom output file
```

### List

```bash
ytm-migrate list           # Show playlists in export
ytm-migrate list --dest    # Also show destination playlists
```

### Migrate

```bash
# What to migrate
ytm-migrate migrate --all              # Everything
ytm-migrate migrate --liked            # Liked songs only
ytm-migrate migrate --playlist "Name"  # Specific playlist
ytm-migrate migrate --all-playlists    # All playlists (no liked songs)

# Skip options
ytm-migrate migrate --all --skip-liked           # Skip liked songs
ytm-migrate migrate --all --skip "Playlist Name" # Skip specific playlist
ytm-migrate migrate --all --smart-sync           # Skip already-synced playlists

# Other options
ytm-migrate migrate --all --dry-run              # Preview only
ytm-migrate migrate --all --algo 2               # Fuzzy matching
ytm-migrate migrate --all --track-sleep 0.5      # Slower (rate limiting)
```

### Search (Testing)

```bash
ytm-migrate search "Song Name" --artist "Artist" --album "Album"
```

## Search Algorithms

| Algorithm | Flag | Description |
|-----------|------|-------------|
| Exact | `--algo 0` | Returns first search result (default, fastest) |
| Extended | `--algo 1` | Requires exact match on title, artist, album |
| Fuzzy | `--algo 2` | Handles variations, brackets, tries videos |

Use `--algo 2` if you're getting many "Unable to find song" errors.

## Troubleshooting

### "Unable to find song" errors

Some songs may not be available or have different metadata. The migration continues and logs errors. Try:

```bash
ytm-migrate migrate --all --algo 2  # Fuzzy matching
```

### Authentication errors

If you see HTTP 401/403 errors:

1. Re-authenticate: `ytm-migrate auth dest`
2. Make sure you're logged into the correct account
3. Try using an incognito window

### Rate limiting

If you see many retry errors:

```bash
ytm-migrate migrate --all --track-sleep 0.5  # Slower, safer
```

### "Liked Music" playlist appears

This is an auto-playlist and is automatically skipped. Use `--liked` to migrate liked songs separately.

## Files Created

| File | Description | Sensitive? |
|------|-------------|------------|
| `oauth_source.json` | Source account session | **Yes** - Don't share! |
| `oauth_dest.json` | Destination account session | **Yes** - Don't share! |
| `ytmusic_export.json` | Your exported library | Personal data |

All these files are in `.gitignore` by default.

## Limitations

- **No album migration** - Albums can be exported but migration focuses on playlists/liked songs
- **Song availability** - Some songs may not be available in all regions
- **Metadata differences** - Some songs may have slightly different names/artists

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

### Development Setup

```bash
git clone https://github.com/maxh33/ytmusic-migration.git
cd ytmusic-migration
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Acknowledgments

This project is inspired by and includes adapted code from:

- **[spotify_to_ytmusic](https://github.com/linsomniac/spotify_to_ytmusic)** by Sean Reifschneider - The original inspiration. If you need to migrate from Spotify to YouTube Music, use this excellent tool!
- **[ytmusicapi](https://github.com/sigma67/ytmusicapi)** by sigma67 - The underlying API library that makes this possible.

## License

MIT License - see [LICENSE](LICENSE) for details.

---

**Made with love for the music community. Star the repo if this helped you!**
