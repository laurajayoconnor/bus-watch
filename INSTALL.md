# Bus Watch Installation & Setup Guide

## Quick Start

1. **Start Data Collection** (every 15 seconds at :00, :15, :30, :45)
```bash
./run_collector.sh
```

2. **Start Web Visualizer** (accessible at http://localhost:5000)
```bash
./run_server.sh
```

3. **Monitor Status**
```bash
tail -f collector.log    # Watch data collection
tail -f server.log        # Watch web server
```

## Components

### Data Collector
- Fetches bus data every 15 seconds at exact intervals (:00, :15, :30, :45)
- Stores in SQLite database
- Tracks late running buses
- Auto-cleanup of old data (>7 days)

### Web Visualizer
- Real-time map of Region 6 buses
- Route filtering and statistics
- Performance metrics
- Auto-refresh every 30 seconds

## Managing Services

### Data Collector
```bash
./run_collector.sh    # Start collector
./stop_collector.sh   # Stop collector
tail -f collector.log # Monitor logs
```

### Web Server
```bash
./run_server.sh      # Start web server
./stop_server.sh     # Stop web server
tail -f server.log   # Monitor logs
```

## System Service (Optional)

To run collector automatically at startup:

```bash
# Copy service file
sudo cp bus-watch.service /etc/systemd/system/

# Enable service
sudo systemctl enable bus-watch

# Start service
sudo systemctl start bus-watch

# Check status
sudo systemctl status bus-watch

# View logs
sudo journalctl -u bus-watch -f
```

## Database Management

### View Statistics
```bash
source venv/bin/activate
python monitor.py      # Database stats
python report.py       # Comprehensive report
```

### Manual Data Collection
```bash
source venv/bin/activate
python main.py         # Single test fetch
```

## Troubleshooting

### Collector Not Running
```bash
ps aux | grep main_scheduled
cat collector.pid
./stop_collector.sh
./run_collector.sh
```

### Web Server Not Accessible
```bash
ps aux | grep web_server
cat server.pid
./stop_server.sh
./run_server.sh
```

### Database Issues
```bash
# Check database size
ls -lh bus_data.db

# Check recent data
source venv/bin/activate
python -c "from database import BusDatabase; db = BusDatabase(); print(f'DB Size: {db.get_database_size():.2f} MB')"

# Clean old data manually
python -c "from database import BusDatabase; db = BusDatabase(); deleted = db.cleanup_old_data(days_to_keep=1); print(f'Deleted {deleted} records')"
```

### Port Already in Use
```bash
# Find process using port 5000
lsof -i :5000

# Kill process
kill -9 <PID>
```

## Performance Metrics

Expected performance on Raspberry Pi 4:
- Download time: ~0.3-0.5 seconds
- Parse time: ~0.01 seconds
- Store time: ~0.1 seconds
- Total cycle: <1 second
- Database growth: ~65 MB/day

## Files Overview

- `main_scheduled.py` - Scheduled data collector (15-second intervals)
- `web_server.py` - Flask web visualizer
- `bus_fetcher.py` - GTFS real-time fetcher
- `database.py` - SQLite database handler
- `late_running_tracker.py` - Delay detection
- `run_collector.sh` - Start collector script
- `run_server.sh` - Start web server script
- `bus_data.db` - SQLite database
- `collector.log` - Collector logs
- `server.log` - Server logs