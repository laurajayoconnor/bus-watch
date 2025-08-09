#!/bin/bash

# Start Bus Watch Visualizer

echo "=================================="
echo "   BUS WATCH VISUALIZER"
echo "=================================="
echo

# Activate virtual environment
source venv/bin/activate

# Get IP address
IP=$(hostname -I | awk '{print $1}')

echo "Starting web server..."
echo
echo "Access the visualizer at:"
echo "  Local:    http://localhost:5000"
echo "  Network:  http://$IP:5000"
echo
echo "Press Ctrl+C to stop"
echo "----------------------------------"

# Start the server
python web_server.py