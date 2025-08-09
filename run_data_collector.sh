#!/bin/bash
# Unified data collector startup script

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR"

echo "Starting unified data collector..."
echo "Working directory: $(pwd)"

# Kill any existing collectors
echo "Stopping any existing collectors..."
pkill -f "main_scheduled.py" 2>/dev/null
pkill -f "trip_updates_fetcher" 2>/dev/null
pkill -f "data_collector_unified" 2>/dev/null
sleep 2

# Ensure venv exists and has dependencies
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

echo "Installing/updating dependencies..."
venv/bin/pip install -q --upgrade pip
venv/bin/pip install -q gtfs-realtime-bindings protobuf requests python-dotenv

# Create a simple trip update runner that works with venv
cat > run_trip_update.py << 'EOF'
#!/usr/bin/env python3
import sys
sys.path.insert(0, '/home/laura/bus-watch')
from trip_updates_fetcher_fixed import TripUpdatesFetcher

def fetch_and_store():
    fetcher = TripUpdatesFetcher()
    data, download_time, size = fetcher.fetch_trip_updates()
    if data:
        result = fetcher.parse_and_store_updates(data)
        # Result is just the number of updates stored
        print(f"Trip updates stored successfully")
        return True
    return False

if __name__ == "__main__":
    fetch_and_store()
EOF

# Start the main vehicle position collector
echo "Starting vehicle position collector..."
venv/bin/python main_scheduled.py > collector.log 2>&1 &
VEHICLE_PID=$!
echo $VEHICLE_PID > collector.pid
echo "Vehicle collector started with PID $VEHICLE_PID"

# Start trip updates collector loop
echo "Starting trip updates collector..."
(
    while true; do
        echo "[$(date '+%Y-%m-%d %H:%M:%S')] Fetching trip updates..."
        venv/bin/python run_trip_update.py 2>&1
        sleep 60
    done
) > trip_updates.log 2>&1 &
TRIP_PID=$!
echo $TRIP_PID > trip_updates.pid
echo "Trip updates collector started with PID $TRIP_PID"

echo ""
echo "Data collection started successfully!"
echo "Vehicle positions: Every 15 seconds (PID $VEHICLE_PID)"
echo "Trip updates: Every 60 seconds (PID $TRIP_PID)"
echo ""
echo "Logs:"
echo "  - Vehicle positions: collector.log"
echo "  - Trip updates: trip_updates.log"
echo ""
echo "To stop: ./stop_collector.sh"