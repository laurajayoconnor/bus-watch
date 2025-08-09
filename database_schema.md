# Bus Watch Database Schema

## Database: SQLite (bus_data.db)

SQLite was chosen for this Raspberry Pi 4 application because:
- Lightweight with minimal resource usage
- No separate database server required
- Fast for this data volume (~225 buses per fetch)
- Built into Python standard library
- Single file storage makes backups simple

## Tables

### 1. vehicle_positions
Stores real-time position data for Region 6 (Inner West Sydney) buses.

| Column | Type | Constraints | Description |
|--------|------|------------|-------------|
| id | INTEGER | PRIMARY KEY AUTOINCREMENT | Unique record identifier |
| vehicle_id | TEXT | NOT NULL | Unique vehicle identifier (e.g., "43054_214606337_2459_412") |
| trip_id | TEXT | NULL | Trip identifier from GTFS |
| route_id | TEXT | NULL | Route identifier (format: "2459_XXX" where 2459 is Region 6 code) |
| latitude | REAL | NULL | Vehicle latitude position |
| longitude | REAL | NULL | Vehicle longitude position |
| bearing | REAL | NULL | Vehicle bearing/heading in degrees |
| speed | REAL | NULL | Vehicle speed in meters/second |
| timestamp | INTEGER | NULL | GTFS timestamp of position report |
| vehicle_label | TEXT | NULL | Vehicle fleet number/label |
| license_plate | TEXT | NULL | Vehicle license plate |
| fetch_timestamp | DATETIME | DEFAULT CURRENT_TIMESTAMP | When this record was fetched |

**Constraints:**
- UNIQUE(vehicle_id, timestamp) - Prevents duplicate position records

**Indexes:**
- `idx_vehicle_timestamp` on (vehicle_id, timestamp) - Fast lookup by vehicle
- `idx_fetch_timestamp` on (fetch_timestamp) - Fast queries by fetch time
- `idx_route_id` on (route_id) - Fast filtering by route

### 2. fetch_metrics
Tracks performance metrics for each data fetch operation.

| Column | Type | Constraints | Description |
|--------|------|------------|-------------|
| id | INTEGER | PRIMARY KEY AUTOINCREMENT | Unique record identifier |
| fetch_timestamp | DATETIME | DEFAULT CURRENT_TIMESTAMP | When the fetch occurred |
| download_time_seconds | REAL | NULL | Time to download data from API |
| parse_time_seconds | REAL | NULL | Time to parse GTFS protobuf data |
| total_time_seconds | REAL | NULL | Total fetch + parse time |
| data_size_bytes | INTEGER | NULL | Size of downloaded data |
| vehicle_count | INTEGER | NULL | Number of vehicles in this fetch |
| success | BOOLEAN | NULL | Whether fetch was successful |

## Sample Data

### vehicle_positions table sample:
```sql
id: 1
vehicle_id: 43054_214606337_2459_412
trip_id: 1630571
route_id: 2459_412
latitude: -33.926731
longitude: 151.129227
bearing: 182.0
speed: 4.6
timestamp: 1754718730
vehicle_label: 8028
license_plate: null
fetch_timestamp: 2025-08-09 16:32:11
```

### fetch_metrics table sample:
```sql
id: 1
fetch_timestamp: 2025-08-09 16:32:11
download_time_seconds: 0.328
parse_time_seconds: 0.013
total_time_seconds: 0.341
data_size_bytes: 257599
vehicle_count: 225
success: 1
```

## Region 6 Route Identifiers

All Region 6 routes use the prefix `2459_` in their route_id. Examples:
- 2459_412 (Route 412: Campsie to City)
- 2459_438X (Route 438X: Abbotsford to City Express)
- 2459_440 (Route 440: Rozelle to City)
- 2459_418 (Route 418: Burwood to Bondi Junction)

## Storage Estimates

Based on current performance:
- Per fetch: ~225 vehicles × ~200 bytes = ~45 KB
- Per hour (60-second intervals): ~2.7 MB
- Per day: ~65 MB
- Per week: ~455 MB

The application includes automatic cleanup of data older than 7 days to manage storage.

## Query Examples

### Get latest position for each vehicle:
```sql
SELECT DISTINCT ON (vehicle_id) 
    vehicle_id, route_id, latitude, longitude, 
    speed, fetch_timestamp
FROM vehicle_positions
ORDER BY vehicle_id, fetch_timestamp DESC;
```

### Get all buses on a specific route:
```sql
SELECT * FROM vehicle_positions 
WHERE route_id = '2459_438X'
ORDER BY fetch_timestamp DESC
LIMIT 10;
```

### Get performance metrics for the last 24 hours:
```sql
SELECT 
    AVG(download_time_seconds) as avg_download,
    AVG(parse_time_seconds) as avg_parse,
    AVG(vehicle_count) as avg_vehicles,
    COUNT(*) as total_fetches
FROM fetch_metrics
WHERE fetch_timestamp > datetime('now', '-1 day');
```

### Find buses currently in a geographic area:
```sql
SELECT DISTINCT vehicle_id, route_id, latitude, longitude
FROM vehicle_positions
WHERE latitude BETWEEN -33.88 AND -33.86
  AND longitude BETWEEN 151.17 AND 151.20
  AND fetch_timestamp = (SELECT MAX(fetch_timestamp) FROM vehicle_positions);
```

## Maintenance

### Vacuum database (reclaim space):
```sql
VACUUM;
```

### Delete old data (older than 7 days):
```sql
DELETE FROM vehicle_positions 
WHERE fetch_timestamp < datetime('now', '-7 days');

DELETE FROM fetch_metrics 
WHERE fetch_timestamp < datetime('now', '-7 days');
```