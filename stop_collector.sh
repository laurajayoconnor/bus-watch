#!/bin/bash

# Stop the data collector

if [ -f collector.pid ]; then
    PID=$(cat collector.pid)
    echo "Stopping Bus Watch Collector (PID: $PID)..."
    kill $PID 2>/dev/null
    
    if [ $? -eq 0 ]; then
        echo "Collector stopped successfully"
        rm collector.pid
    else
        echo "Collector was not running"
        rm collector.pid
    fi
else
    echo "No collector.pid file found"
    echo "Trying to find and stop any running main_scheduled.py processes..."
    pkill -f "python.*main_scheduled.py"
    
    if [ $? -eq 0 ]; then
        echo "Collector processes stopped"
    else
        echo "No collector processes found"
    fi
fi