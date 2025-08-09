#!/usr/bin/env python3

import sqlite3
from datetime import datetime, timedelta
from math import radians, sin, cos, sqrt, atan2

class LateRunningTracker:
    def __init__(self, db_path='bus_data.db'):
        self.db_path = db_path
        # Track last known positions to detect actual arrivals
        self.last_positions = {}
        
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
            AND vp.latitude IS NOT NULL
            AND vp.longitude IS NOT NULL
        ''')
        
        vehicles = cursor.fetchall()
        arrivals_detected = []
        
        for vehicle in vehicles:
            vehicle_id, trip_id, route_id, lat, lon, timestamp, fetch_time = vehicle
            
            # Check if bus has moved significantly since last check
            last_pos = self.last_positions.get(vehicle_id)
            if last_pos:
                last_lat, last_lon, last_stop = last_pos
                movement = self.get_distance(last_lat, last_lon, lat, lon)
                
                # Skip if bus hasn't moved much (less than 10 meters)
                if movement < 10:
                    continue
            
            # Get the current service period based on time
            current_hour = datetime.now().hour
            
            # Find the most likely trip based on current time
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
                JOIN trips t ON st.trip_id = t.trip_id
                WHERE t.route_id = ?
                AND CAST(SUBSTR(st.arrival_time, 1, 2) AS INTEGER) BETWEEN ? AND ?
                ORDER BY st.stop_sequence
            ''', (route_id, current_hour - 1, current_hour + 1))
            
            stops = cursor.fetchall()
            
            for stop in stops:
                stop_id, sequence, scheduled_time, stop_name, stop_lat, stop_lon = stop
                
                # Calculate distance to stop
                distance = self.get_distance(lat, lon, stop_lat, stop_lon)
                
                if distance <= distance_threshold:
                    # Check if we already recorded this arrival recently
                    cursor.execute('''
                        SELECT COUNT(*) FROM actual_arrivals
                        WHERE vehicle_id = ?
                        AND stop_id = ?
                        AND datetime(actual_arrival) > datetime('now', '-5 minutes')
                    ''', (vehicle_id, stop_id))
                    
                    if cursor.fetchone()[0] > 0:
                        continue  # Skip if already recorded in last 5 minutes
                    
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
                    
                    # Calculate delay more accurately
                    try:
                        # Parse scheduled time (HH:MM:SS format)
                        scheduled_parts = scheduled_time.split(':')
                        scheduled_hour = int(scheduled_parts[0])
                        scheduled_min = int(scheduled_parts[1])
                        
                        # Get current time
                        actual_dt = datetime.fromisoformat(fetch_time)
                        
                        # Create scheduled datetime for today
                        scheduled_dt = actual_dt.replace(
                            hour=scheduled_hour % 24,
                            minute=scheduled_min,
                            second=0,
                            microsecond=0
                        )
                        
                        # If scheduled time is more than 12 hours different, skip
                        delay_seconds = (actual_dt - scheduled_dt).total_seconds()
                        if abs(delay_seconds) > 43200:  # 12 hours
                            continue
                        
                        # Store actual arrival only if delay is reasonable
                        if -1800 <= delay_seconds <= 3600:  # Between 30 min early and 60 min late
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
                        # Skip this arrival if we can't calculate delay properly
                        continue
            
            # Update last known position
            self.last_positions[vehicle_id] = (lat, lon, None)
        
        conn.commit()
        conn.close()
        
        return arrivals_detected
    
    def get_current_delays(self):
        """Get current delays for all active buses (only recent and reasonable delays)"""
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
                WHERE datetime(actual_arrival) > datetime('now', '-30 minutes')
                AND delay_seconds BETWEEN -1800 AND 3600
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
    
    def calculate_route_performance(self, route_short_name=None, date=None):
        """Calculate late running statistics for routes (only reasonable delays)"""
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
            AND aa.delay_seconds BETWEEN -1800 AND 3600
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
    
    def cleanup_invalid_arrivals(self):
        """Remove arrival records with unreasonable delays"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Delete arrivals with delays more than 12 hours
        cursor.execute('''
            DELETE FROM actual_arrivals
            WHERE ABS(delay_seconds) > 43200
        ''')
        
        deleted = cursor.rowcount
        conn.commit()
        conn.close()
        
        return deleted

if __name__ == "__main__":
    tracker = LateRunningTracker()
    
    # Clean up invalid arrivals first
    deleted = tracker.cleanup_invalid_arrivals()
    print(f"Cleaned up {deleted} invalid arrival records")
    
    # Detect stop arrivals
    print("Detecting stop arrivals...")
    arrivals = tracker.detect_stop_arrivals()
    print(f"Detected {len(arrivals)} stop arrivals")
    
    # Get current delays
    delays = tracker.get_current_delays()
    on_time = sum(1 for d in delays if d['delay_seconds'] and d['delay_seconds'] <= 60)
    late = sum(1 for d in delays if d['delay_seconds'] and d['delay_seconds'] > 300)
    
    print(f"\nCurrent status:")
    print(f"  On time: {on_time}")
    print(f"  Late (>5 min): {late}")