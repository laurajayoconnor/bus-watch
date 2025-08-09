#!/usr/bin/env python3

import sqlite3
from datetime import datetime, timedelta
from math import radians, sin, cos, sqrt, atan2

class LateRunningTracker:
    def __init__(self, db_path='bus_data.db'):
        self.db_path = db_path
        
    def get_distance(self, lat1, lon1, lat2, lon2):
        """Calculate distance between two points in meters using Haversine formula"""
        R = 6371000  # Earth radius in meters
        
        lat1, lon1, lat2, lon2 = map(radians, [lat1, lon1, lat2, lon2])
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        
        a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
        c = 2 * atan2(sqrt(a), sqrt(1-a))
        
        return R * c
    
    def detect_stop_arrivals(self, distance_threshold=50):
        """Detect when buses arrive at stops based on GPS proximity"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Get latest vehicle positions
        cursor.execute('''
            SELECT DISTINCT 
                vp.vehicle_id,
                vp.trip_id,
                vp.route_id,
                vp.latitude,
                vp.longitude,
                vp.timestamp,
                vp.fetch_timestamp
            FROM vehicle_positions vp
            WHERE vp.fetch_timestamp = (
                SELECT MAX(fetch_timestamp) FROM vehicle_positions
            )
            AND vp.trip_id IS NOT NULL
        ''')
        
        vehicles = cursor.fetchall()
        arrivals_detected = []
        
        for vehicle in vehicles:
            vehicle_id, trip_id, route_id, lat, lon, timestamp, fetch_time = vehicle
            
            if not lat or not lon:
                continue
            
            # Get upcoming stops for this trip
            cursor.execute('''
                SELECT 
                    st.stop_id,
                    st.stop_sequence,
                    st.arrival_time,
                    s.stop_name,
                    s.stop_lat,
                    s.stop_lon
                FROM stop_times st
                JOIN stops s ON st.stop_id = s.stop_id
                WHERE st.trip_id = ?
                ORDER BY st.stop_sequence
            ''', (trip_id,))
            
            stops = cursor.fetchall()
            
            for stop in stops:
                stop_id, sequence, scheduled_time, stop_name, stop_lat, stop_lon = stop
                
                # Calculate distance to stop
                distance = self.get_distance(lat, lon, stop_lat, stop_lon)
                
                if distance <= distance_threshold:
                    # Bus is at or very close to the stop
                    arrivals_detected.append({
                        'vehicle_id': vehicle_id,
                        'trip_id': trip_id,
                        'route_id': route_id,
                        'stop_id': stop_id,
                        'stop_name': stop_name,
                        'scheduled_arrival': scheduled_time,
                        'actual_arrival': fetch_time,
                        'distance_meters': distance
                    })
                    
                    # Calculate delay
                    try:
                        # Parse scheduled time (HH:MM:SS format)
                        scheduled_parts = scheduled_time.split(':')
                        scheduled_hour = int(scheduled_parts[0])
                        scheduled_min = int(scheduled_parts[1])
                        
                        # Get current time
                        actual_dt = datetime.fromisoformat(fetch_time)
                        
                        # Create scheduled datetime for today
                        scheduled_dt = actual_dt.replace(
                            hour=scheduled_hour % 24,  # Handle times after midnight
                            minute=scheduled_min,
                            second=0,
                            microsecond=0
                        )
                        
                        # Calculate delay in seconds
                        delay_seconds = (actual_dt - scheduled_dt).total_seconds()
                        
                        # Store actual arrival
                        cursor.execute('''
                            INSERT OR IGNORE INTO actual_arrivals
                            (vehicle_id, trip_id, route_id, stop_id, 
                             scheduled_arrival, actual_arrival, delay_seconds)
                            VALUES (?, ?, ?, ?, ?, ?, ?)
                        ''', (
                            vehicle_id, trip_id, route_id, stop_id,
                            scheduled_time, fetch_time, int(delay_seconds)
                        ))
                        
                    except Exception as e:
                        print(f"Error calculating delay: {e}")
        
        conn.commit()
        conn.close()
        
        return arrivals_detected
    
    def calculate_route_performance(self, route_short_name=None, date=None):
        """Calculate late running statistics for routes"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        if not date:
            date = datetime.now().date()
        
        query = '''
            SELECT 
                aa.route_id,
                r.route_short_name,
                r.route_long_name,
                COUNT(*) as total_stops,
                SUM(CASE WHEN aa.delay_seconds <= 60 THEN 1 ELSE 0 END) as on_time,
                SUM(CASE WHEN aa.delay_seconds > 60 AND aa.delay_seconds <= 300 THEN 1 ELSE 0 END) as slightly_late,
                SUM(CASE WHEN aa.delay_seconds > 300 AND aa.delay_seconds <= 600 THEN 1 ELSE 0 END) as late,
                SUM(CASE WHEN aa.delay_seconds > 600 THEN 1 ELSE 0 END) as very_late,
                AVG(aa.delay_seconds) as avg_delay_seconds,
                MAX(aa.delay_seconds) as max_delay_seconds,
                MIN(aa.delay_seconds) as min_delay_seconds
            FROM actual_arrivals aa
            JOIN routes r ON aa.route_id = r.route_id
            WHERE DATE(aa.actual_arrival) = ?
        '''
        
        params = [str(date)]
        
        if route_short_name:
            query += ' AND r.route_short_name = ?'
            params.append(route_short_name)
        
        query += ' GROUP BY aa.route_id, r.route_short_name, r.route_long_name'
        
        cursor.execute(query, params)
        results = cursor.fetchall()
        conn.close()
        
        return [dict(row) for row in results]
    
    def get_current_delays(self):
        """Get current delays for all active buses"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT 
                vp.vehicle_id,
                vp.route_id,
                r.route_short_name,
                r.route_long_name,
                vp.latitude,
                vp.longitude,
                vp.speed,
                aa.stop_id,
                s.stop_name,
                aa.delay_seconds,
                aa.actual_arrival
            FROM vehicle_positions vp
            LEFT JOIN routes r ON vp.route_id = r.route_id
            LEFT JOIN (
                SELECT vehicle_id, stop_id, delay_seconds, actual_arrival,
                       ROW_NUMBER() OVER (PARTITION BY vehicle_id ORDER BY actual_arrival DESC) as rn
                FROM actual_arrivals
            ) aa ON vp.vehicle_id = aa.vehicle_id AND aa.rn = 1
            LEFT JOIN stops s ON aa.stop_id = s.stop_id
            WHERE vp.fetch_timestamp = (
                SELECT MAX(fetch_timestamp) FROM vehicle_positions
            )
            AND vp.route_id LIKE '2459_%'
            ORDER BY aa.delay_seconds DESC NULLS LAST
        ''')
        
        results = cursor.fetchall()
        conn.close()
        
        return [dict(row) for row in results]
    
    def generate_late_running_report(self):
        """Generate a comprehensive late running report"""
        print("\n" + "=" * 70)
        print("REGION 6 BUS LATE RUNNING REPORT")
        print("=" * 70)
        print(f"Report Time: {datetime.now()}")
        
        # Get current delays
        current_delays = self.get_current_delays()
        
        if current_delays:
            print(f"\nCurrently tracking {len(current_delays)} buses")
            
            # Count buses by delay category
            on_time = sum(1 for d in current_delays if d['delay_seconds'] and d['delay_seconds'] <= 60)
            late = sum(1 for d in current_delays if d['delay_seconds'] and d['delay_seconds'] > 60)
            very_late = sum(1 for d in current_delays if d['delay_seconds'] and d['delay_seconds'] > 600)
            
            print(f"  On time (<=1 min): {on_time}")
            print(f"  Late (>1 min): {late}")
            print(f"  Very late (>10 min): {very_late}")
            
            # Show most delayed buses
            delayed_buses = [d for d in current_delays if d['delay_seconds'] and d['delay_seconds'] > 60]
            if delayed_buses:
                print("\nMost Delayed Buses:")
                for bus in delayed_buses[:10]:
                    delay_min = bus['delay_seconds'] / 60
                    print(f"  Route {bus['route_short_name']}: {delay_min:.1f} min late")
                    print(f"    Vehicle: {bus['vehicle_id']}")
                    if bus['stop_name']:
                        print(f"    Last stop: {bus['stop_name']}")
        
        # Get route performance for today
        route_performance = self.calculate_route_performance()
        
        if route_performance:
            print("\n" + "-" * 70)
            print("TODAY'S ROUTE PERFORMANCE")
            print("-" * 70)
            
            # Sort by average delay
            route_performance.sort(key=lambda x: x['avg_delay_seconds'] or 0, reverse=True)
            
            print("\nWorst Performing Routes (by average delay):")
            for route in route_performance[:10]:
                if route['avg_delay_seconds']:
                    avg_delay_min = route['avg_delay_seconds'] / 60
                    on_time_pct = (route['on_time'] / route['total_stops']) * 100 if route['total_stops'] > 0 else 0
                    
                    print(f"\nRoute {route['route_short_name']}: {route['route_long_name']}")
                    print(f"  Average delay: {avg_delay_min:.1f} minutes")
                    print(f"  On-time performance: {on_time_pct:.1f}%")
                    print(f"  Total stops recorded: {route['total_stops']}")
        
        return {
            'current_buses': len(current_delays),
            'on_time': on_time if current_delays else 0,
            'late': late if current_delays else 0,
            'very_late': very_late if current_delays else 0,
            'route_performance': route_performance
        }

if __name__ == "__main__":
    tracker = LateRunningTracker()
    
    # Detect stop arrivals
    print("Detecting stop arrivals...")
    arrivals = tracker.detect_stop_arrivals()
    print(f"Detected {len(arrivals)} stop arrivals")
    
    # Generate report
    tracker.generate_late_running_report()