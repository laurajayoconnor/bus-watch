#!/usr/bin/env python3
"""Create aggregation tables for trip journey tracking and database statistics"""

import sqlite3
from datetime import datetime

def create_tables():
    conn = sqlite3.connect('bus_data.db')
    cursor = conn.cursor()
    
    # Create trip journey log table for aggregating trip data
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS trip_journey_log (
            -- Primary identifiers
            trip_id TEXT NOT NULL,
            stop_sequence INTEGER NOT NULL,
            
            -- Trip information
            route_id TEXT,
            route_short_name TEXT,
            route_long_name TEXT,
            direction INTEGER,  -- 0=outbound, 1=inbound (from trip_id pattern)
            trip_headsign TEXT,
            
            -- Vehicle information
            vehicle_id TEXT,
            vehicle_label TEXT,  -- 4-digit bus number
            
            -- Stop information
            stop_id TEXT,
            stop_name TEXT,
            
            -- Time information (continuously updated)
            scheduled_arrival TEXT,
            scheduled_departure TEXT,
            actual_arrival TEXT,  -- Best known actual/predicted
            actual_departure TEXT,  -- Best known actual/predicted
            arrival_delay INTEGER,
            departure_delay INTEGER,
            
            -- Metadata
            last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            data_source TEXT,  -- 'predicted' or 'actual'
            
            PRIMARY KEY (trip_id, stop_sequence)
        )
    ''')
    
    # Create database statistics table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS database_statistics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            
            -- Processing metrics
            download_time_seconds REAL,
            processing_time_seconds REAL,
            total_time_seconds REAL,
            
            -- Database metrics
            database_size_mb REAL,
            total_rows_all_tables INTEGER,
            rows_vehicle_positions INTEGER,
            rows_trip_updates INTEGER,
            rows_trip_journey_log INTEGER,
            
            -- Growth metrics
            daily_growth_mb REAL,
            hourly_growth_mb REAL,
            
            -- Data metrics
            trips_processed INTEGER,
            stops_processed INTEGER,
            updates_applied INTEGER
        )
    ''')
    
    # Create indexes for better performance
    cursor.execute('''
        CREATE INDEX IF NOT EXISTS idx_journey_trip 
        ON trip_journey_log(trip_id)
    ''')
    
    cursor.execute('''
        CREATE INDEX IF NOT EXISTS idx_journey_route 
        ON trip_journey_log(route_id, route_short_name)
    ''')
    
    cursor.execute('''
        CREATE INDEX IF NOT EXISTS idx_journey_vehicle 
        ON trip_journey_log(vehicle_label)
    ''')
    
    cursor.execute('''
        CREATE INDEX IF NOT EXISTS idx_journey_updated 
        ON trip_journey_log(last_updated)
    ''')
    
    conn.commit()
    conn.close()
    print("Aggregation tables created successfully!")

if __name__ == "__main__":
    create_tables()