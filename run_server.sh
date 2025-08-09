#!/bin/bash

# Run the web server in background with nohup

cd /home/laura/bus-watch
source venv/bin/activate

echo "Starting Bus Watch Web Server in background..."

# Kill any existing Python web servers on port 5000
pkill -f "python.*web_server.py" 2>/dev/null

# Start server in background with nohup
nohup python web_server.py > server.log 2>&1 &

# Get the PID
SERVER_PID=$!
echo $SERVER_PID > server.pid

# Get IP address
IP=$(hostname -I | awk '{print $1}')

echo "=================================="
echo "Bus Watch Server Started!"
echo "=================================="
echo "PID: $SERVER_PID (saved to server.pid)"
echo ""
echo "Access the visualizer at:"
echo "  Local:    http://localhost:5000"
echo "  Network:  http://$IP:5000"
echo ""
echo "To check server status:"
echo "  tail -f server.log"
echo ""
echo "To stop server:"
echo "  ./stop_server.sh"
echo "=================================="