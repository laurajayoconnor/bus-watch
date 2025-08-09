#!/bin/bash

# Stop the web server

if [ -f server.pid ]; then
    PID=$(cat server.pid)
    echo "Stopping Bus Watch Server (PID: $PID)..."
    kill $PID 2>/dev/null
    
    if [ $? -eq 0 ]; then
        echo "Server stopped successfully"
        rm server.pid
    else
        echo "Server was not running"
        rm server.pid
    fi
else
    echo "No server.pid file found"
    echo "Trying to find and stop any running web_server.py processes..."
    pkill -f "python.*web_server.py"
    
    if [ $? -eq 0 ]; then
        echo "Server processes stopped"
    else
        echo "No server processes found"
    fi
fi