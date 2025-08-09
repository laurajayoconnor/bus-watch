#!/usr/bin/env python3
"""
Fetches trip updates from Transport NSW GTFS-RT feed and stores in database
Enhanced version with aggregation table support and statistics tracking
"""

import requests
import sqlite3
import time
import os
from datetime import datetime
from google.transit import gtfs_realtime_pb2

class TripUpdatesFetcher:
    def __init__(self):
        self.api_key = os.environ.get('TRANSPORT_NSW_API_KEY') or os.environ.get('API_KEY')
        if not self.api_key:
            # Try to read from .env file
            try:
                with open('.env', 'r') as f:
                    for line in f:
                        if line.startswith('API_KEY='):
                            self.api_key = line.strip().split('=', 1)[1]
                            break
            except:
                pass
        
        if not self.api_key:
            raise ValueError("API_KEY not found in environment or .env file")
        
        self.url = "https://api.transport.nsw.gov.au/v1/gtfs/realtime/buses"
        self.headers = {
            'Authorization': f'apikey {self.api_key}',
            'Accept': 'application/x-protobuf'
        }
        self.db_path = 'bus_data.db'
    
    def get_database_stats(self):
        """Calculate database statistics"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Get database file size
        db_size_bytes = os.path.getsize(self.db_path)
        db_size_mb = db_size_bytes / (1024 * 1024)
        
        # Count rows in main tables
        cursor.execute("SELECT COUNT(*) FROM vehicle_positions")
        rows_vp = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM trip_updates")
        rows_tu = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM trip_journey_log")
        rows_tjl = cursor.fetchone()[0]
        
        total_rows = rows_vp + rows_tu + rows_tjl
        
        # Calculate growth rates (compare with 24h ago and 1h ago)
        cursor.execute('''
            SELECT database_size_mb 
            FROM database_statistics 
            WHERE timestamp >= datetime('now', '-24 hours')
            ORDER BY timestamp ASC LIMIT 1
        ''')
        day_old = cursor.fetchone()
        daily_growth = (db_size_mb - day_old[0]) if day_old else 0
        
        cursor.execute('''
            SELECT database_size_mb 
            FROM database_statistics 
            WHERE timestamp >= datetime('now', '-1 hour')
            ORDER BY timestamp ASC LIMIT 1
        ''')
        hour_old = cursor.fetchone()
        hourly_growth = (db_size_mb - hour_old[0]) if hour_old else 0
        
        conn.close()
        
        return {
            'database_size_mb': db_size_mb,
            'total_rows_all_tables': total_rows,
            'rows_vehicle_positions': rows_vp,
            'rows_trip_updates': rows_tu,
            'rows_trip_journey_log': rows_tjl,
            'daily_growth_mb': daily_growth,
            'hourly_growth_mb': hourly_growth
        }
    
    def update_journey_log(self, cursor, trip_update, fetch_time):
        """Update the trip journey log with aggregated data"""
        trip_id = trip_update.trip.trip_id
        route_id = trip_update.trip.route_id
        vehicle_id = trip_update.vehicle.id if trip_update.HasField('vehicle') else None
        vehicle_label = trip_update.vehicle.label if trip_update.HasField('vehicle') and trip_update.vehicle.HasField('label') else None
        
        # Extract route short name from route_id (format: 2459_XXX)
        route_short_name = route_id.split('_')[1] if '_' in route_id else route_id
        
        # Get route long name and trip info from static GTFS
        cursor.execute('''
            SELECT r.route_long_name, t.trip_headsign, t.direction_id
            FROM trips t
            LEFT JOIN routes r ON t.route_id = r.route_id
            WHERE t.trip_id = ?
        ''', (trip_id,))
        trip_info = cursor.fetchone()
        
        route_long_name = trip_info[0] if trip_info else None
        trip_headsign = trip_info[1] if trip_info else None
        direction = trip_info[2] if trip_info else 0
        
        updates_applied = 0
        current_time = datetime.now()
        
        for stop_update in trip_update.stop_time_update:
            stop_id = stop_update.stop_id
            stop_sequence = stop_update.stop_sequence
            
            # Get stop name
            cursor.execute('SELECT stop_name FROM stops WHERE stop_id = ?', (stop_id,))
            stop_row = cursor.fetchone()
            stop_name = stop_row[0] if stop_row else None
            
            # Get scheduled times from static GTFS
            cursor.execute('''
                SELECT arrival_time, departure_time
                FROM stop_times
                WHERE trip_id = ? AND stop_sequence = ?
            ''', (trip_id, stop_sequence))
            scheduled = cursor.fetchone()
            scheduled_arrival = scheduled[0] if scheduled else None
            scheduled_departure = scheduled[1] if scheduled else None
            
            # Process actual/predicted times
            arrival_delay = None
            departure_delay = None
            actual_arrival = None
            actual_departure = None
            
            if stop_update.HasField('arrival'):
                arrival_delay = stop_update.arrival.delay if stop_update.arrival.HasField('delay') else 0
                if stop_update.arrival.HasField('time'):
                    actual_arrival = datetime.fromtimestamp(stop_update.arrival.time).isoformat()
            
            if stop_update.HasField('departure'):
                departure_delay = stop_update.departure.delay if stop_update.departure.HasField('delay') else 0
                if stop_update.departure.HasField('time'):
                    actual_departure = datetime.fromtimestamp(stop_update.departure.time).isoformat()
            
            # Determine if this is actual (past) or predicted (future)
            data_source = 'actual' if actual_arrival and datetime.fromisoformat(actual_arrival) < current_time else 'predicted'
            
            # UPSERT into journey log
            cursor.execute('''
                INSERT OR REPLACE INTO trip_journey_log
                (trip_id, stop_sequence, route_id, route_short_name, route_long_name,
                 direction, trip_headsign, vehicle_id, vehicle_label,
                 stop_id, stop_name, scheduled_arrival, scheduled_departure,
                 actual_arrival, actual_departure, arrival_delay, departure_delay,
                 last_updated, data_source)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                trip_id, stop_sequence, route_id, route_short_name, route_long_name,
                direction, trip_headsign, vehicle_id, vehicle_label,
                stop_id, stop_name, scheduled_arrival, scheduled_departure,
                actual_arrival, actual_departure, arrival_delay, departure_delay,
                fetch_time, data_source
            ))
            updates_applied += 1
        
        return updates_applied
    
    def fetch_and_process(self):
        """Fetch trip updates and process them"""
        print(f"Fetching trip updates at {datetime.now()}")
        
        # Track total processing time
        total_start = time.time()
        
        # Download the feed
        download_start = time.time()
        response = requests.get(self.url, headers=self.headers)
        download_time = time.time() - download_start
        
        if response.status_code != 200:
            print(f"Error fetching data: {response.status_code}")
            return None
        
        print(f"Downloaded {len(response.content):,} bytes in {download_time:.2f} seconds")
        
        # Parse the feed
        parse_start = time.time()
        feed = gtfs_realtime_pb2.FeedMessage()
        feed.ParseFromString(response.content)
        
        # Process updates
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        fetch_time = datetime.now().isoformat()
        
        # Clear current trip updates
        cursor.execute('DELETE FROM trip_updates_current')
        
        # Region 6 prefixes
        region_6_prefixes = ['2459_']
        
        region_6_updates = 0
        total_stop_updates = 0
        journey_updates = 0
        late_trips = set()
        on_time_trips = set()
        all_delays = []
        max_delay = 0
        
        for entity in feed.entity:
            if not entity.HasField('trip_update'):
                continue
            
            trip_update = entity.trip_update
            trip_id = trip_update.trip.trip_id
            route_id = trip_update.trip.route_id
            
            # Check if this is a Region 6 trip
            if not any(route_id.startswith(prefix) for prefix in region_6_prefixes):
                continue
            
            region_6_updates += 1
            vehicle_id = trip_update.vehicle.id if trip_update.HasField('vehicle') else None
            trip_is_late = False
            
            # Update journey log
            journey_updates += self.update_journey_log(cursor, trip_update, fetch_time)
            
            # Process stop time updates for current table
            for stop_update in trip_update.stop_time_update:
                stop_id = stop_update.stop_id
                stop_sequence = stop_update.stop_sequence
                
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
                
                # Store in current table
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
            
            if trip_is_late:
                late_trips.add(trip_id)
            else:
                on_time_trips.add(trip_id)
        
        # Calculate summary statistics
        avg_delay = sum(all_delays) / len(all_delays) if all_delays else 0
        
        # Store performance summary
        cursor.execute('''
            INSERT INTO trip_performance_summary
            (fetch_timestamp, total_trips, late_trips, on_time_trips,
             avg_delay_seconds, max_delay_seconds, total_stop_predictions)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (
            fetch_time, region_6_updates, len(late_trips), len(on_time_trips),
            avg_delay, max_delay, total_stop_updates
        ))
        
        # Calculate processing time
        processing_time = time.time() - parse_start
        total_time = time.time() - total_start
        
        # Get database statistics
        db_stats = self.get_database_stats()
        
        # Store database statistics
        cursor.execute('''
            INSERT INTO database_statistics
            (download_time_seconds, processing_time_seconds, total_time_seconds,
             database_size_mb, total_rows_all_tables, rows_vehicle_positions,
             rows_trip_updates, rows_trip_journey_log, daily_growth_mb,
             hourly_growth_mb, trips_processed, stops_processed, updates_applied)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            download_time, processing_time, total_time,
            db_stats['database_size_mb'], db_stats['total_rows_all_tables'],
            db_stats['rows_vehicle_positions'], db_stats['rows_trip_updates'],
            db_stats['rows_trip_journey_log'], db_stats['daily_growth_mb'],
            db_stats['hourly_growth_mb'], region_6_updates, total_stop_updates,
            journey_updates
        ))
        
        conn.commit()
        conn.close()
        
        print(f"Parsed in {processing_time:.2f} seconds")
        print(f"Region 6 trips: {region_6_updates}")
        print(f"Stop predictions stored: {total_stop_updates}")
        print(f"Journey log updates: {journey_updates}")
        print(f"Late buses (>5 min): {len(late_trips)}")
        print(f"On-time buses: {len(on_time_trips)}")
        print(f"Database size: {db_stats['database_size_mb']:.2f} MB")
        print(f"Daily growth: {db_stats['daily_growth_mb']:.2f} MB")
        print("Trip updates stored successfully")
        
        return total_stop_updates

def main():
    fetcher = TripUpdatesFetcher()
    
    while True:
        try:
            print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Fetching trip updates...")
            fetcher.fetch_and_process()
        except Exception as e:
            print(f"Error: {e}")
            import traceback
            traceback.print_exc()
        
        # Wait before next fetch
        time.sleep(60)  # Fetch every minute

if __name__ == "__main__":
    main()