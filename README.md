# Bus Watch - NSW Transport Region 6 Real-time Bus Tracker

A Python application for collecting and storing real-time bus data from Transport NSW's GTFS API for Region 6, optimized for Raspberry Pi 4.

## Performance Results

Based on testing on Raspberry Pi 4:
- **Download time**: ~0.36 seconds
- **Parse time**: ~0.03 seconds  
- **Database storage**: ~0.08 seconds
- **Total time per fetch**: ~0.47 seconds
- **Data size**: ~247 KB per fetch
- **Vehicles tracked**: ~1,300 buses

## Setup

1. Ensure your API key is in the `.env` file (already configured)

2. Install dependencies:
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Usage

### Single Test Fetch
Run a single fetch to test performance:
```bash
source venv/bin/activate
python main.py
```

### Continuous Collection
Run continuous data collection (default 60 seconds interval):
```bash
source venv/bin/activate
python main.py --continuous
```

Or specify a custom interval (e.g., 30 seconds):
```bash
python main.py --continuous 30
```

### Monitor Database
Check database status and statistics:
```bash
source venv/bin/activate
python monitor.py
```

## Database

The application uses SQLite, which is ideal for Raspberry Pi because:
- Low memory footprint
- No separate database server required
- Fast for this data volume
- Built into Python

Data is stored in `bus_data.db` with automatic cleanup of data older than 7 days.

## Web Visualizer

A web-based dashboard is available for real-time visualization:

```bash
./start_visualizer.sh
# Access at http://localhost:5000
```

Features:
- Interactive map with real-time bus positions
- Route filtering and statistics
- Late running detection
- Auto-refresh every 30 seconds

See `VISUALIZER_README.md` for details.

## Files

- `main.py` - Main application with test and continuous modes
- `bus_fetcher.py` - GTFS real-time data fetcher
- `database.py` - SQLite database handler
- `database_static.py` - Static GTFS data handler
- `late_running_tracker.py` - Late running detection
- `monitor.py` - Database monitoring tool
- `report.py` - Comprehensive reporting tool
- `web_server.py` - Flask web visualizer
- `requirements.txt` - Python dependencies
- `.env` - API key configuration (not in version control)

## API Documentation

Using Transport NSW GTFS Real-time API for Region 6 (Sydney buses).
- API Endpoint: https://api.transport.nsw.gov.au/v1/gtfs/vehiclepos/buses
- Data format: GTFS-realtime Protocol Buffer
- Update frequency: Real-time

## Storage Estimates

At ~1,300 vehicles per fetch:
- Per fetch: ~0.5 MB
- Per hour (60-second intervals): ~30 MB
- Per day: ~720 MB
- Per week: ~5 GB

The application automatically cleans up data older than 7 days to manage storage.