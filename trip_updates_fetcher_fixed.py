#!/usr/bin/env python3

import os
import time
import sqlite3
import requests
from datetime import datetime
from google.transit import gtfs_realtime_pb2
from dotenv import load_dotenv

load_dotenv()

class TripUpdatesFetcher:
    def __init__(self):
        self.api_key = os.getenv('API_KEY')
        if not self.api_key:
            raise ValueError("API_KEY not found in environment variables")
        
        self.base_url = "https://api.transport.nsw.gov.au/v1/gtfs/realtime/buses"
        self.headers = {
            'Authorization': f'apikey {self.api_key}',
            'Accept': 'application/x-google-protobuf'
        }
        self.db_path = 'bus_data.db'
        self.init_database()
    
    def init_database(self):
        """Create trip updates tables if they don't exist"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Current trip updates (replaced on each fetch)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS trip_updates_current (
                trip_id TEXT NOT NULL,
                route_id TEXT NOT NULL,
                vehicle_id TEXT,
                stop_id TEXT NOT NULL,
                stop_sequence INTEGER,
                arrival_delay INTEGER,
                departure_delay INTEGER,
                predicted_arrival DATETIME,
                predicted_departure DATETIME,
                fetch_timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (trip_id, stop_id)
            )
        ''')
        
        # Summary table for tracking performance over time
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS trip_performance_summary (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fetch_timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                total_trips INTEGER,
                late_trips INTEGER,
                on_time_trips INTEGER,
                avg_delay_seconds REAL,
                max_delay_seconds INTEGER,
                total_stop_predictions INTEGER
            )
        ''')
        
        # Create indexes
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_current_route ON trip_updates_current(route_id)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_current_delay ON trip_updates_current(arrival_delay)')
        
        conn.commit()
        conn.close()
    
    def fetch_trip_updates(self):
        """Fetch GTFS-RT trip updates"""
        print(f"Fetching trip updates at {datetime.now()}")
        
        download_start = time.time()
        
        try:
            response = requests.get(
                self.base_url,
                headers=self.headers
            )
            response.raise_for_status()
            
            download_time = time.time() - download_start
            data_size = len(response.content)
            
            print(f"Downloaded {data_size:,} bytes in {download_time:.2f} seconds")
            
            return response.content, download_time, data_size
            
        except requests.exceptions.RequestException as e:
            print(f"Error fetching data: {e}")
            return None, 0, 0
    
    def parse_and_store_updates(self, data):
        """Parse GTFS-RT trip updates and store in database"""
        if not data:
            return 0
        
        parse_start = time.time()
        
        feed = gtfs_realtime_pb2.FeedMessage()
        feed.ParseFromString(data)
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Clear current updates table before inserting new data
        cursor.execute('DELETE FROM trip_updates_current')
        
        region_6_updates = 0
        total_stop_updates = 0
        late_trips = set()
        on_time_trips = set()
        all_delays = []
        max_delay = 0
        
        fetch_time = datetime.now()
        
        for entity in feed.entity:
            if entity.HasField('trip_update'):
                trip = entity.trip_update
                
                # Filter for Region 6 routes (2459_*)
                if not trip.trip.route_id or not trip.trip.route_id.startswith('2459_'):
                    continue
                
                region_6_updates += 1
                
                trip_id = trip.trip.trip_id
                route_id = trip.trip.route_id
                vehicle_id = trip.vehicle.id if trip.HasField('vehicle') else None
                
                # Track if this trip is late
                trip_is_late = False
                
                for stop_update in trip.stop_time_update:
                    stop_id = stop_update.stop_id
                    stop_sequence = stop_update.stop_sequence if stop_update.HasField('stop_sequence') else None
                    
                    arrival_delay = None
                    departure_delay = None
                    predicted_arrival = None
                    predicted_departure = None
                    
                    if stop_update.HasField('arrival'):
                        arrival_delay = stop_update.arrival.delay if stop_update.arrival.HasField('delay') else 0
                        if stop_update.arrival.HasField('time'):
                            predicted_arrival = datetime.fromtimestamp(stop_update.arrival.time)
                        
                        # Track delays
                        if arrival_delay is not None:
                            all_delays.append(arrival_delay)
                            if arrival_delay > max_delay:
                                max_delay = arrival_delay
                            
                            # Check if late (more than 5 minutes)
                            if arrival_delay > 300:
                                trip_is_late = True
                    
                    if stop_update.HasField('departure'):
                        departure_delay = stop_update.departure.delay if stop_update.departure.HasField('delay') else 0
                        if stop_update.departure.HasField('time'):
                            predicted_departure = datetime.fromtimestamp(stop_update.departure.time)
                    
                    # Store the update (REPLACE existing)
                    try:
                        cursor.execute('''
                            INSERT OR REPLACE INTO trip_updates_current
                            (trip_id, route_id, vehicle_id, stop_id, stop_sequence,
                             arrival_delay, departure_delay, predicted_arrival, predicted_departure,
                             fetch_timestamp)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        ''', (
                            trip_id, route_id, vehicle_id, stop_id, stop_sequence,
                            arrival_delay, departure_delay, predicted_arrival, predicted_departure,
                            fetch_time
                        ))
                        total_stop_updates += 1
                    except sqlite3.Error as e:
                        print(f"Error inserting update: {e}")
                
                if trip_is_late:
                    late_trips.add(trip_id)
                else:
                    on_time_trips.add(trip_id)
        
        # Calculate summary statistics
        avg_delay = sum(all_delays) / len(all_delays) if all_delays else 0
        
        # Store summary
        cursor.execute('''
            INSERT INTO trip_performance_summary
            (fetch_timestamp, total_trips, late_trips, on_time_trips,
             avg_delay_seconds, max_delay_seconds, total_stop_predictions)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (
            fetch_time, region_6_updates, len(late_trips), len(on_time_trips),
            avg_delay, max_delay, total_stop_updates
        ))
        
        conn.commit()
        conn.close()
        
        parse_time = time.time() - parse_start
        
        print(f"Parsed in {parse_time:.2f} seconds")
        print(f"Region 6 trips: {region_6_updates}")
        print(f"Stop predictions stored: {total_stop_updates}")
        print(f"Late buses (>5 min): {len(late_trips)}")
        print(f"On-time buses: {len(on_time_trips)}")
        
        return total_stop_updates
    
    def get_current_performance(self):
        """Get current performance statistics"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        # Get overall stats
        cursor.execute('''
            SELECT 
                COUNT(DISTINCT trip_id) as total_trips,
                COUNT(CASE WHEN arrival_delay > 300 THEN 1 END) as late_stops,
                COUNT(CASE WHEN arrival_delay <= 60 THEN 1 END) as on_time_stops,
                AVG(arrival_delay) as avg_delay,
                MAX(arrival_delay) as max_delay,
                COUNT(*) as total_predictions
            FROM trip_updates_current
        ''')
        
        overall = dict(cursor.fetchone())
        
        # Get worst routes
        cursor.execute('''
            SELECT 
                route_id,
                COUNT(DISTINCT trip_id) as trips,
                AVG(arrival_delay) as avg_delay,
                MAX(arrival_delay) as max_delay,
                COUNT(CASE WHEN arrival_delay > 300 THEN 1 END) as late_stops
            FROM trip_updates_current
            GROUP BY route_id
            HAVING avg_delay > 120
            ORDER BY avg_delay DESC
            LIMIT 10
        ''')
        
        worst_routes = [dict(row) for row in cursor.fetchall()]
        
        conn.close()
        
        return {
            'overall': overall,
            'worst_routes': worst_routes
        }
    
    def cleanup_old_summaries(self, days_to_keep=7):
        """Clean up old summary data"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            DELETE FROM trip_performance_summary
            WHERE datetime(fetch_timestamp) < datetime('now', '-' || ? || ' days')
        ''', (days_to_keep,))
        
        deleted = cursor.rowcount
        conn.commit()
        conn.close()
        
        return deleted

if __name__ == "__main__":
    fetcher = TripUpdatesFetcher()
    
    # Fetch and parse trip updates
    data, download_time, size = fetcher.fetch_trip_updates()
    
    if data:
        updates = fetcher.parse_and_store_updates(data)
        
        print("\nCurrent Performance:")
        stats = fetcher.get_current_performance()
        
        if stats['overall']['avg_delay']:
            avg_delay_min = stats['overall']['avg_delay'] / 60
            print(f"  Average delay: {avg_delay_min:.1f} minutes")
            print(f"  Total trips: {stats['overall']['total_trips']}")
            print(f"  Total predictions: {stats['overall']['total_predictions']}")
            print(f"  Late stops (>5min): {stats['overall']['late_stops']}")
            print(f"  On-time stops: {stats['overall']['on_time_stops']}")
        
        if stats['worst_routes']:
            print("\nWorst performing routes:")
            for route in stats['worst_routes']:
                route_num = route['route_id'].split('_')[1] if '_' in route['route_id'] else route['route_id']
                avg_delay_min = route['avg_delay'] / 60 if route['avg_delay'] else 0
                print(f"  Route {route_num}: {avg_delay_min:.1f} min avg delay, {route['trips']} trips")