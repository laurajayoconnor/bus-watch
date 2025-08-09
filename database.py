import sqlite3
from datetime import datetime
import json

class BusDatabase:
    def __init__(self, db_path='bus_data.db'):
        self.db_path = db_path
        self.init_database()
    
    def init_database(self):
        """Initialize the database with required tables"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Create main vehicle positions table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS vehicle_positions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                vehicle_id TEXT NOT NULL,
                trip_id TEXT,
                route_id TEXT,
                latitude REAL,
                longitude REAL,
                bearing REAL,
                speed REAL,
                timestamp INTEGER,
                vehicle_label TEXT,
                license_plate TEXT,
                fetch_timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(vehicle_id, timestamp)
            )
        ''')
        
        # Create index for faster queries
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_vehicle_timestamp 
            ON vehicle_positions(vehicle_id, timestamp)
        ''')
        
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_fetch_timestamp 
            ON vehicle_positions(fetch_timestamp)
        ''')
        
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_route_id 
            ON vehicle_positions(route_id)
        ''')
        
        # Create fetch metrics table for tracking performance
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS fetch_metrics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fetch_timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                download_time_seconds REAL,
                parse_time_seconds REAL,
                total_time_seconds REAL,
                data_size_bytes INTEGER,
                vehicle_count INTEGER,
                success BOOLEAN
            )
        ''')
        
        conn.commit()
        conn.close()
    
    def insert_vehicles(self, vehicles, timing_info=None):
        """Insert vehicle data into database"""
        if not vehicles:
            return 0
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        inserted_count = 0
        
        for vehicle in vehicles:
            try:
                cursor.execute('''
                    INSERT OR IGNORE INTO vehicle_positions (
                        vehicle_id, trip_id, route_id, 
                        latitude, longitude, bearing, speed,
                        timestamp, vehicle_label, license_plate
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    vehicle['vehicle_id'],
                    vehicle['trip_id'],
                    vehicle['route_id'],
                    vehicle['latitude'],
                    vehicle['longitude'],
                    vehicle['bearing'],
                    vehicle['speed'],
                    vehicle['timestamp'],
                    vehicle['vehicle_label'],
                    vehicle['license_plate']
                ))
                
                if cursor.rowcount > 0:
                    inserted_count += 1
                    
            except sqlite3.Error as e:
                print(f"Error inserting vehicle {vehicle['vehicle_id']}: {e}")
        
        # Log fetch metrics if provided
        if timing_info:
            cursor.execute('''
                INSERT INTO fetch_metrics (
                    download_time_seconds, parse_time_seconds, 
                    total_time_seconds, data_size_bytes, 
                    vehicle_count, success
                ) VALUES (?, ?, ?, ?, ?, ?)
            ''', (
                timing_info['download_time'],
                timing_info['parse_time'],
                timing_info['total_time'],
                timing_info['data_size'],
                timing_info['vehicle_count'],
                timing_info['success']
            ))
        
        conn.commit()
        conn.close()
        
        return inserted_count
    
    def get_latest_positions(self, limit=10):
        """Get the latest vehicle positions"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM vehicle_positions 
            ORDER BY fetch_timestamp DESC 
            LIMIT ?
        ''', (limit,))
        
        rows = cursor.fetchall()
        conn.close()
        
        return [dict(row) for row in rows]
    
    def get_fetch_metrics(self):
        """Get fetch performance metrics"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT 
                COUNT(*) as total_fetches,
                AVG(download_time_seconds) as avg_download_time,
                AVG(parse_time_seconds) as avg_parse_time,
                AVG(total_time_seconds) as avg_total_time,
                AVG(data_size_bytes) as avg_data_size,
                AVG(vehicle_count) as avg_vehicle_count,
                SUM(CASE WHEN success = 1 THEN 1 ELSE 0 END) as successful_fetches,
                MAX(fetch_timestamp) as last_fetch
            FROM fetch_metrics
        ''')
        
        result = cursor.fetchone()
        conn.close()
        
        return dict(result) if result else None
    
    def get_database_size(self):
        """Get the database file size in MB"""
        import os
        if os.path.exists(self.db_path):
            size_bytes = os.path.getsize(self.db_path)
            return size_bytes / (1024 * 1024)  # Convert to MB
        return 0
    
    def cleanup_old_data(self, days_to_keep=7):
        """Remove data older than specified days"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            DELETE FROM vehicle_positions 
            WHERE fetch_timestamp < datetime('now', '-' || ? || ' days')
        ''', (days_to_keep,))
        
        deleted_count = cursor.rowcount
        
        cursor.execute('''
            DELETE FROM fetch_metrics 
            WHERE fetch_timestamp < datetime('now', '-' || ? || ' days')
        ''', (days_to_keep,))
        
        conn.commit()
        conn.close()
        
        # Vacuum to reclaim space
        conn = sqlite3.connect(self.db_path)
        conn.execute('VACUUM')
        conn.close()
        
        return deleted_count