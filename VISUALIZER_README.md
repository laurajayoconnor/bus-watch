# Bus Watch Web Visualizer

A real-time web-based visualization dashboard for Region 6 (Inner West Sydney) bus tracking data.

## Features

### 🗺️ Interactive Map
- Real-time bus positions on OpenStreetMap
- Color-coded route markers
- Click on buses for detailed information
- Optional stop locations display

### 📊 Live Statistics
- Active bus count
- Route performance metrics
- Late running detection
- System performance monitoring

### 🔄 Auto-Refresh
- Updates every 30 seconds (configurable)
- Toggle auto-refresh on/off
- Manual refresh available

### 🚌 Route Filtering
- Search and filter by specific routes
- View route-specific buses and stops
- Detailed route information

## Starting the Visualizer

### Quick Start
```bash
cd /home/laura/bus-watch
./start_visualizer.sh
```

### Manual Start
```bash
cd /home/laura/bus-watch
source venv/bin/activate
python web_server.py
```

## Accessing the Dashboard

Once running, access the visualizer at:
- **Local**: http://localhost:5000
- **Network**: http://<raspberry-pi-ip>:5000

Replace `<raspberry-pi-ip>` with your Raspberry Pi's IP address (e.g., 192.168.1.18)

## Web Interface Components

### Main Dashboard
- **Map View**: Central map showing all bus positions
- **Header Stats**: Active buses, routes, last update time
- **Route Selector**: Filter by specific routes (left sidebar)
- **Performance Metrics**: On-time vs late statistics
- **Late Running Panel**: List of significantly delayed buses

### Bus Information
Click on any bus marker to see:
- Route number and name
- Vehicle ID
- Current speed
- Heading/bearing
- Last update time

### Route Information
Select a route to:
- Filter map to show only that route's buses
- Display route stops on map
- View route-specific statistics

## API Endpoints

The visualizer provides REST API endpoints:

- `GET /api/buses/current` - Current bus positions
- `GET /api/routes` - List of all routes
- `GET /api/routes/{id}/buses` - Buses for specific route
- `GET /api/routes/{id}/stops` - Stops for specific route
- `GET /api/stats` - System statistics
- `GET /api/late-running` - Late running buses

## System Requirements

- Python 3.11+ with Flask
- SQLite database with bus data
- Modern web browser (Chrome, Firefox, Safari, Edge)
- Network connection for map tiles

## Performance

The visualizer is optimized for Raspberry Pi 4:
- Lightweight Flask server
- Efficient SQLite queries
- Client-side rendering
- Minimal resource usage

## Troubleshooting

### Server won't start
- Check if port 5000 is already in use
- Ensure virtual environment is activated
- Verify database file exists (`bus_data.db`)

### Map not loading
- Check internet connection (needed for map tiles)
- Verify browser allows JavaScript
- Check browser console for errors

### No buses showing
- Ensure data collection is running (`python main.py`)
- Check database has recent data
- Verify Region 6 filter is working

## Customization

### Change refresh interval
Edit `app.js` line ~296:
```javascript
autoRefreshInterval = setInterval(refreshData, 30000); // 30 seconds
```

### Change map center
Edit `app.js` line ~13:
```javascript
map = L.map('map').setView([-33.88, 151.15], 12); // [latitude, longitude], zoom
```

### Change port
Edit `web_server.py` last line:
```python
app.run(host='0.0.0.0', port=5000, debug=False)
```

## Browser Compatibility

Tested and working on:
- Chrome 90+
- Firefox 88+
- Safari 14+
- Edge 90+
- Mobile browsers (iOS Safari, Chrome Mobile)

## Mobile Access

The visualizer is mobile-responsive. Access from your phone/tablet using:
`http://<raspberry-pi-ip>:5000`

## Security Note

This visualizer is designed for local network use. If exposing to the internet:
1. Add authentication
2. Use HTTPS
3. Implement rate limiting
4. Run behind a reverse proxy (nginx)

## Related Files

- `web_server.py` - Flask backend server
- `visualizer/public/index.html` - Main HTML page
- `visualizer/public/app.js` - Frontend JavaScript
- `visualizer/public/styles.css` - Styling
- `start_visualizer.sh` - Startup script