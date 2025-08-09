#!/bin/bash
# Install systemd services for automatic startup

echo "Installing Bus Watch systemd services..."

# Check if running as root or with sudo
if [ "$EUID" -ne 0 ]; then 
    echo "Please run with sudo: sudo ./install_services.sh"
    exit 1
fi

# Copy service files
echo "Installing service files..."
cp /home/laura/bus-watch/bus-data-collector.service /etc/systemd/system/
cp /home/laura/bus-watch/bus-web-server.service /etc/systemd/system/

# Reload systemd
echo "Reloading systemd..."
systemctl daemon-reload

# Enable services for automatic startup
echo "Enabling services for automatic startup..."
systemctl enable bus-data-collector.service
systemctl enable bus-web-server.service

# Start services
echo "Starting services..."
systemctl start bus-data-collector.service
systemctl start bus-web-server.service

# Wait a moment
sleep 2

# Check status
echo ""
echo "Service status:"
systemctl status bus-data-collector.service --no-pager | head -n 5
echo ""
systemctl status bus-web-server.service --no-pager | head -n 5

echo ""
echo "Installation complete!"
echo ""
echo "Useful commands:"
echo "  View logs: sudo journalctl -u bus-data-collector -f"
echo "  Stop services: sudo systemctl stop bus-data-collector bus-web-server"
echo "  Start services: sudo systemctl start bus-data-collector bus-web-server"
echo "  Check status: sudo systemctl status bus-data-collector bus-web-server"
echo "  Disable autostart: sudo systemctl disable bus-data-collector bus-web-server"