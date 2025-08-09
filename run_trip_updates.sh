#!/bin/bash
# Run trip updates fetcher every 60 seconds

echo "Starting continuous trip updates fetcher..."
echo "Updates will run every 60 seconds"

while true; do
    echo ""
    echo "========================================="
    echo "Running trip updates at $(date '+%Y-%m-%d %H:%M:%S')"
    python3 trip_updates_fetcher_fixed.py
    echo "Waiting 60 seconds until next update..."
    sleep 60
done