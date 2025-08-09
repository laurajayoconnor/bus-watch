#!/bin/bash

# Run the scheduled data collector in background

cd /home/laura/bus-watch
source venv/bin/activate

echo "Starting Bus Watch Scheduled Collector in background..."

# Kill any existing collectors
pkill -f "python.*main_scheduled.py" 2>/dev/null

# Start collector in background with nohup (unbuffered)
nohup python -u main_scheduled.py > collector.log 2>&1 &

# Get the PID
COLLECTOR_PID=$!
echo $COLLECTOR_PID > collector.pid

echo "=================================="
echo "Bus Watch Collector Started!"
echo "=================================="
echo "PID: $COLLECTOR_PID (saved to collector.pid)"
echo ""
echo "Collecting every 15 seconds at:"
echo "  :00, :15, :30, :45"
echo ""
echo "To monitor collection:"
echo "  tail -f collector.log"
echo ""
echo "To stop collector:"
echo "  ./stop_collector.sh"
echo "=================================="