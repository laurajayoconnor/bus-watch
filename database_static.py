import sqlite3
import csv
import os
from datetime import datetime

class BusStaticDatabase:
    def __init__(self, db_path='bus_data.db'):
        self.db_path = db_path
        self.init_static_tables()
    
    def init_static_tables(self):
        """Initialize static GTFS tables and late running tracking"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # ============== STATIC GTFS TABLES ==============
        
        # Routes table - Bus route information
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS routes (
                route_id TEXT PRIMARY KEY,
                agency_id TEXT,
                route_short_name TEXT,
                route_long_name TEXT,
                route_desc TEXT,
                route_type INTEGER,
                route_color TEXT,
                route_text_color TEXT
            )
        ''')
        
        # Stops table - Bus stop locations
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS stops (
                stop_id TEXT PRIMARY KEY,
                stop_code TEXT,
                stop_name TEXT NOT NULL,
                stop_desc TEXT,
                stop_lat REAL NOT NULL,
                stop_lon REAL NOT NULL,
                zone_id TEXT,
                stop_url TEXT,
                location_type INTEGER,
                parent_station TEXT,
                stop_timezone TEXT,
                wheelchair_boarding INTEGER
            )
        ''')
        
        # Trips table - Individual bus trips
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS trips (
                trip_id TEXT PRIMARY KEY,
                route_id TEXT NOT NULL,
                service_id TEXT NOT NULL,
                trip_headsign TEXT,
                trip_short_name TEXT,
                direction_id INTEGER,
                block_id TEXT,
                shape_id TEXT,
                wheelchair_accessible INTEGER,
                bikes_allowed INTEGER,
                FOREIGN KEY (route_id) REFERENCES routes(route_id)
            )
        ''')
        
        # Stop Times table - Scheduled arrival/departure times
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS stop_times (
                trip_id TEXT NOT NULL,
                arrival_time TEXT NOT NULL,
                departure_time TEXT NOT NULL,
                stop_id TEXT NOT NULL,
                stop_sequence INTEGER NOT NULL,
                stop_headsign TEXT,
                pickup_type INTEGER,
                drop_off_type INTEGER,
                shape_dist_traveled REAL,
                timepoint INTEGER,
                PRIMARY KEY (trip_id, stop_sequence),
                FOREIGN KEY (trip_id) REFERENCES trips(trip_id),
                FOREIGN KEY (stop_id) REFERENCES stops(stop_id)
            )
        ''')
        
        # Calendar table - Service dates
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS calendar (
                service_id TEXT PRIMARY KEY,
                monday INTEGER NOT NULL,
                tuesday INTEGER NOT NULL,
                wednesday INTEGER NOT NULL,
                thursday INTEGER NOT NULL,
                friday INTEGER NOT NULL,
                saturday INTEGER NOT NULL,
                sunday INTEGER NOT NULL,
                start_date TEXT NOT NULL,
                end_date TEXT NOT NULL
            )
        ''')
        
        # Calendar Dates table - Service exceptions
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS calendar_dates (
                service_id TEXT NOT NULL,
                date TEXT NOT NULL,
                exception_type INTEGER NOT NULL,
                PRIMARY KEY (service_id, date),
                FOREIGN KEY (service_id) REFERENCES calendar(service_id)
            )
        ''')
        
        # Shapes table - Route geometry (optional, can be large)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS shapes (
                shape_id TEXT NOT NULL,
                shape_pt_lat REAL NOT NULL,
                shape_pt_lon REAL NOT NULL,
                shape_pt_sequence INTEGER NOT NULL,
                shape_dist_traveled REAL,
                PRIMARY KEY (shape_id, shape_pt_sequence)
            )
        ''')
        
        # ============== LATE RUNNING TRACKING TABLES ==============
        
        # Arrival Predictions table - Store predicted arrival times
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS arrival_predictions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                vehicle_id TEXT NOT NULL,
                trip_id TEXT NOT NULL,
                route_id TEXT NOT NULL,
                stop_id TEXT NOT NULL,
                stop_sequence INTEGER,
                scheduled_arrival TEXT NOT NULL,
                predicted_arrival TEXT,
                prediction_timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (trip_id) REFERENCES trips(trip_id),
                FOREIGN KEY (stop_id) REFERENCES stops(stop_id)
            )
        ''')
        
        # Actual Arrivals table - Store when buses actually arrived
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS actual_arrivals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                vehicle_id TEXT NOT NULL,
                trip_id TEXT NOT NULL,
                route_id TEXT NOT NULL,
                stop_id TEXT NOT NULL,
                scheduled_arrival TEXT NOT NULL,
                actual_arrival DATETIME NOT NULL,
                delay_seconds INTEGER,
                detection_timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (trip_id) REFERENCES trips(trip_id),
                FOREIGN KEY (stop_id) REFERENCES stops(stop_id)
            )
        ''')
        
        # Late Running Summary table - Aggregate late running stats
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS late_running_summary (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                route_id TEXT NOT NULL,
                date DATE NOT NULL,
                total_trips INTEGER,
                on_time_trips INTEGER,
                late_trips INTEGER,
                very_late_trips INTEGER,
                cancelled_trips INTEGER,
                avg_delay_seconds REAL,
                max_delay_seconds INTEGER,
                calculation_timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(route_id, date)
            )
        ''')
        
        # Create indexes for performance
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_trips_route ON trips(route_id)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_stop_times_trip ON stop_times(trip_id)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_stop_times_stop ON stop_times(stop_id)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_arrivals_vehicle ON actual_arrivals(vehicle_id, actual_arrival)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_arrivals_route ON actual_arrivals(route_id, actual_arrival)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_predictions_vehicle ON arrival_predictions(vehicle_id, prediction_timestamp)')
        
        conn.commit()
        conn.close()
    
    def load_gtfs_data(self, gtfs_dir='gtfs_data', region_filter='2459'):
        """Load GTFS static data into database, filtering for Region 6"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        print("Loading GTFS static data...")
        
        # Load routes (filtered for Region 6)
        routes_file = os.path.join(gtfs_dir, 'routes.txt')
        if os.path.exists(routes_file):
            with open(routes_file, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                routes_loaded = 0
                for row in reader:
                    if region_filter and not row['route_id'].startswith(f'{region_filter}_'):
                        continue
                    
                    cursor.execute('''
                        INSERT OR REPLACE INTO routes 
                        (route_id, agency_id, route_short_name, route_long_name, 
                         route_desc, route_type, route_color, route_text_color)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (
                        row.get('route_id'),
                        row.get('agency_id'),
                        row.get('route_short_name'),
                        row.get('route_long_name'),
                        row.get('route_desc'),
                        row.get('route_type'),
                        row.get('route_color'),
                        row.get('route_text_color')
                    ))
                    routes_loaded += 1
            print(f"  Loaded {routes_loaded} Region 6 routes")
        
        # Get Region 6 route IDs for filtering
        cursor.execute('SELECT route_id FROM routes')
        region_6_routes = set(row[0] for row in cursor.fetchall())
        
        # Load trips (only for Region 6 routes)
        trips_file = os.path.join(gtfs_dir, 'trips.txt')
        if os.path.exists(trips_file):
            with open(trips_file, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                trips_loaded = 0
                region_6_trips = set()
                for row in reader:
                    if row['route_id'] not in region_6_routes:
                        continue
                    
                    cursor.execute('''
                        INSERT OR REPLACE INTO trips 
                        (trip_id, route_id, service_id, trip_headsign, trip_short_name,
                         direction_id, block_id, shape_id, wheelchair_accessible, bikes_allowed)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (
                        row.get('trip_id'),
                        row.get('route_id'),
                        row.get('service_id'),
                        row.get('trip_headsign'),
                        row.get('trip_short_name'),
                        row.get('direction_id'),
                        row.get('block_id'),
                        row.get('shape_id'),
                        row.get('wheelchair_accessible'),
                        row.get('bikes_allowed')
                    ))
                    region_6_trips.add(row['trip_id'])
                    trips_loaded += 1
            print(f"  Loaded {trips_loaded} Region 6 trips")
        
        # Load stops (all stops, as buses may travel outside region)
        stops_file = os.path.join(gtfs_dir, 'stops.txt')
        if os.path.exists(stops_file):
            with open(stops_file, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                stops_loaded = 0
                for row in reader:
                    cursor.execute('''
                        INSERT OR REPLACE INTO stops 
                        (stop_id, stop_code, stop_name, stop_desc, stop_lat, stop_lon,
                         zone_id, stop_url, location_type, parent_station, stop_timezone, wheelchair_boarding)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (
                        row.get('stop_id'),
                        row.get('stop_code'),
                        row.get('stop_name'),
                        row.get('stop_desc'),
                        row.get('stop_lat'),
                        row.get('stop_lon'),
                        row.get('zone_id'),
                        row.get('stop_url'),
                        row.get('location_type'),
                        row.get('parent_station'),
                        row.get('stop_timezone'),
                        row.get('wheelchair_boarding')
                    ))
                    stops_loaded += 1
            print(f"  Loaded {stops_loaded} stops")
        
        # Load stop times (only for Region 6 trips)
        stop_times_file = os.path.join(gtfs_dir, 'stop_times.txt')
        if os.path.exists(stop_times_file):
            with open(stop_times_file, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                stop_times_loaded = 0
                batch = []
                for row in reader:
                    if row['trip_id'] not in region_6_trips:
                        continue
                    
                    batch.append((
                        row.get('trip_id'),
                        row.get('arrival_time'),
                        row.get('departure_time'),
                        row.get('stop_id'),
                        row.get('stop_sequence'),
                        row.get('stop_headsign'),
                        row.get('pickup_type'),
                        row.get('drop_off_type'),
                        row.get('shape_dist_traveled'),
                        row.get('timepoint')
                    ))
                    
                    # Insert in batches for performance
                    if len(batch) >= 1000:
                        cursor.executemany('''
                            INSERT OR REPLACE INTO stop_times 
                            (trip_id, arrival_time, departure_time, stop_id, stop_sequence,
                             stop_headsign, pickup_type, drop_off_type, shape_dist_traveled, timepoint)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        ''', batch)
                        stop_times_loaded += len(batch)
                        batch = []
                
                # Insert remaining batch
                if batch:
                    cursor.executemany('''
                        INSERT OR REPLACE INTO stop_times 
                        (trip_id, arrival_time, departure_time, stop_id, stop_sequence,
                         stop_headsign, pickup_type, drop_off_type, shape_dist_traveled, timepoint)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ''', batch)
                    stop_times_loaded += len(batch)
            
            print(f"  Loaded {stop_times_loaded} Region 6 stop times")
        
        # Load calendar data
        calendar_file = os.path.join(gtfs_dir, 'calendar.txt')
        if os.path.exists(calendar_file):
            with open(calendar_file, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                calendar_loaded = 0
                for row in reader:
                    cursor.execute('''
                        INSERT OR REPLACE INTO calendar 
                        (service_id, monday, tuesday, wednesday, thursday, friday, saturday, sunday, start_date, end_date)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (
                        row.get('service_id'),
                        row.get('monday'),
                        row.get('tuesday'),
                        row.get('wednesday'),
                        row.get('thursday'),
                        row.get('friday'),
                        row.get('saturday'),
                        row.get('sunday'),
                        row.get('start_date'),
                        row.get('end_date')
                    ))
                    calendar_loaded += 1
            print(f"  Loaded {calendar_loaded} calendar entries")
        
        conn.commit()
        conn.close()
        
        print("GTFS static data loading complete!")
    
    def get_route_info(self, route_short_name):
        """Get route information by short name"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM routes 
            WHERE route_short_name = ? 
            AND route_id LIKE '2459_%'
        ''', (route_short_name,))
        
        result = cursor.fetchone()
        conn.close()
        
        return dict(result) if result else None
    
    def get_stops_for_route(self, route_short_name):
        """Get all stops for a route"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT DISTINCT s.*, st.stop_sequence
            FROM stops s
            JOIN stop_times st ON s.stop_id = st.stop_id
            JOIN trips t ON st.trip_id = t.trip_id
            JOIN routes r ON t.route_id = r.route_id
            WHERE r.route_short_name = ?
            AND r.route_id LIKE '2459_%'
            ORDER BY st.stop_sequence
        ''', (route_short_name,))
        
        results = cursor.fetchall()
        conn.close()
        
        return [dict(row) for row in results]

if __name__ == "__main__":
    db = BusStaticDatabase()
    db.load_gtfs_data('gtfs_data', region_filter='2459')