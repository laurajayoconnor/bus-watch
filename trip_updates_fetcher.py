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
        """Create trip updates table if it doesn't exist"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS trip_updates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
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
                UNIQUE(trip_id, stop_id, fetch_timestamp)
            )
        ''')
        
        # Create indexes
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_trip_updates_route ON trip_updates(route_id)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_trip_updates_fetch ON trip_updates(fetch_timestamp)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_trip_updates_delay ON trip_updates(arrival_delay)')
        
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
        
        region_6_updates = 0
        total_stop_updates = 0
        late_buses = 0
        on_time_buses = 0
        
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
                        
                        # Check if late (more than 5 minutes)
                        if arrival_delay and arrival_delay > 300:
                            trip_is_late = True
                    
                    if stop_update.HasField('departure'):
                        departure_delay = stop_update.departure.delay if stop_update.departure.HasField('delay') else 0
                        if stop_update.departure.HasField('time'):
                            predicted_departure = datetime.fromtimestamp(stop_update.departure.time)
                    
                    # Store the update
                    try:
                        cursor.execute('''
                            INSERT OR REPLACE INTO trip_updates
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
                    late_buses += 1
                else:
                    on_time_buses += 1
        
        conn.commit()
        conn.close()
        
        parse_time = time.time() - parse_start
        
        print(f"Parsed in {parse_time:.2f} seconds")
        print(f"Region 6 trips: {region_6_updates}")
        print(f"Stop updates stored: {total_stop_updates}")
        print(f"Late buses (>5 min): {late_buses}")
        print(f"On-time buses: {on_time_buses}")
        
        return total_stop_updates
    
    def get_current_delays(self):
        """Get current delay statistics"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT 
                route_id,
                COUNT(DISTINCT trip_id) as trips,
                AVG(arrival_delay) as avg_delay,
                MAX(arrival_delay) as max_delay,
                SUM(CASE WHEN arrival_delay > 300 THEN 1 ELSE 0 END) as late_stops,
                SUM(CASE WHEN arrival_delay <= 60 THEN 1 ELSE 0 END) as on_time_stops
            FROM trip_updates
            WHERE fetch_timestamp = (SELECT MAX(fetch_timestamp) FROM trip_updates)
            GROUP BY route_id
            ORDER BY avg_delay DESC
            LIMIT 10
        ''')
        
        results = cursor.fetchall()
        conn.close()
        
        return [dict(row) for row in results]

if __name__ == "__main__":
    fetcher = TripUpdatesFetcher()
    
    # Fetch and parse trip updates
    data, download_time, size = fetcher.fetch_trip_updates()
    
    if data:
        updates = fetcher.parse_and_store_updates(data)
        
        print("\nTop 10 routes by average delay:")
        delays = fetcher.get_current_delays()
        for route in delays:
            route_num = route['route_id'].split('_')[1] if '_' in route['route_id'] else route['route_id']
            avg_delay_min = route['avg_delay'] / 60 if route['avg_delay'] else 0
            print(f"  Route {route_num}: {avg_delay_min:.1f} min avg delay, {route['trips']} trips")