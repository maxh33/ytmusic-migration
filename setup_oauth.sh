#!/bin/bash
cd /mnt/storage/Programacao/Repositorios/ytmusic-migration
source .venv/bin/activate

# OAuth credentials should be set as environment variables:
# export YTMUSIC_CLIENT_ID="your-client-id"
# export YTMUSIC_CLIENT_SECRET="your-client-secret"
# Or add them to ~/.secrets (sourced by ~/.bashrc)

if [ -z "$YTMUSIC_CLIENT_ID" ] || [ -z "$YTMUSIC_CLIENT_SECRET" ]; then
  echo "ERROR: OAuth credentials not found in environment"
  echo "Please set YTMUSIC_CLIENT_ID and YTMUSIC_CLIENT_SECRET environment variables"
  echo ""
  echo "Example:"
  echo '  export YTMUSIC_CLIENT_ID="your-client-id"'
  echo '  export YTMUSIC_CLIENT_SECRET="your-client-secret"'
  echo ""
  echo "Or add them to ~/.secrets for persistence"
  exit 1
fi

ytmusicapi oauth \
  --file oauth_dest.json \
  --client-id "$YTMUSIC_CLIENT_ID" \
  --client-secret "$YTMUSIC_CLIENT_SECRET"
