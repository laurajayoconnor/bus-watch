#!/usr/bin/env python3

import sqlite3
from datetime import datetime
from database_static import BusStaticDatabase
from late_running_tracker import LateRunningTracker

def generate_comprehensive_report():
    """Generate a comprehensive report of Region 6 bus operations"""
    
    db = BusStaticDatabase()
    tracker = LateRunningTracker()
    conn = sqlite3.connect('bus_data.db')
    cursor = conn.cursor()
    
    print("\n" + "=" * 80)
    print("REGION 6 BUS OPERATIONS REPORT")
    print("=" * 80)
    print(f"Generated: {datetime.now()}")
    
    # 1. STATIC DATA SUMMARY
    print("\n" + "-" * 80)
    print("STATIC DATA SUMMARY")
    print("-" * 80)
    
    cursor.execute("SELECT COUNT(*) FROM routes WHERE route_id LIKE '2459_%'")
    route_count = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM trips WHERE route_id LIKE '2459_%'")
    trip_count = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(DISTINCT stop_id) FROM stop_times st JOIN trips t ON st.trip_id = t.trip_id WHERE t.route_id LIKE '2459_%'")
    stop_count = cursor.fetchone()[0]
    
    print(f"  Total Routes: {route_count}")
    print(f"  Total Trips: {trip_count:,}")
    print(f"  Total Stops Served: {stop_count:,}")
    
    # Sample routes
    cursor.execute("""
        SELECT route_short_name, route_long_name 
        FROM routes 
        WHERE route_id LIKE '2459_%' 
        ORDER BY route_short_name 
        LIMIT 10
    """)
    
    print("\n  Sample Routes:")
    for route in cursor.fetchall():
        print(f"    {route[0]}: {route[1]}")
    
    # 2. REAL-TIME DATA SUMMARY
    print("\n" + "-" * 80)
    print("REAL-TIME TRACKING")
    print("-" * 80)
    
    cursor.execute("""
        SELECT 
            COUNT(DISTINCT vehicle_id) as vehicles,
            COUNT(DISTINCT route_id) as active_routes,
            MIN(fetch_timestamp) as first_fetch,
            MAX(fetch_timestamp) as last_fetch
        FROM vehicle_positions
    """)
    
    realtime = cursor.fetchone()
    print(f"  Total Vehicles Tracked: {realtime[0]}")
    print(f"  Active Routes: {realtime[1]}")
    print(f"  First Data: {realtime[2]}")
    print(f"  Latest Data: {realtime[3]}")
    
    # Current positions
    cursor.execute("""
        SELECT 
            r.route_short_name,
            COUNT(DISTINCT vp.vehicle_id) as vehicles
        FROM vehicle_positions vp
        JOIN routes r ON vp.route_id = r.route_id
        WHERE vp.fetch_timestamp = (SELECT MAX(fetch_timestamp) FROM vehicle_positions)
        GROUP BY r.route_short_name
        ORDER BY vehicles DESC
        LIMIT 10
    """)
    
    print("\n  Most Active Routes (by vehicle count):")
    for route in cursor.fetchall():
        print(f"    Route {route[0]}: {route[1]} vehicles")
    
    # 3. PERFORMANCE METRICS
    print("\n" + "-" * 80)
    print("SYSTEM PERFORMANCE")
    print("-" * 80)
    
    cursor.execute("""
        SELECT 
            AVG(download_time_seconds) as avg_download,
            AVG(parse_time_seconds) as avg_parse,
            AVG(total_time_seconds) as avg_total,
            AVG(vehicle_count) as avg_vehicles,
            COUNT(*) as total_fetches
        FROM fetch_metrics
        WHERE success = 1
    """)
    
    metrics = cursor.fetchone()
    if metrics[0]:
        print(f"  Average Download Time: {metrics[0]:.3f} seconds")
        print(f"  Average Parse Time: {metrics[1]:.3f} seconds")
        print(f"  Average Total Time: {metrics[2]:.3f} seconds")
        print(f"  Average Vehicles per Fetch: {metrics[3]:.0f}")
        print(f"  Total Successful Fetches: {metrics[4]}")
    
    # 4. DATABASE SIZE
    cursor.execute("""
        SELECT 
            name,
            SUM("pgsize") as size
        FROM dbstat
        GROUP BY name
        ORDER BY size DESC
        LIMIT 5
    """)
    
    print("\n  Largest Tables:")
    for table in cursor.fetchall():
        size_mb = table[1] / (1024 * 1024)
        print(f"    {table[0]}: {size_mb:.2f} MB")
    
    # 5. LATE RUNNING ANALYSIS
    print("\n" + "-" * 80)
    print("LATE RUNNING ANALYSIS")
    print("-" * 80)
    
    cursor.execute("""
        SELECT COUNT(*) FROM actual_arrivals
    """)
    arrival_count = cursor.fetchone()[0]
    
    print(f"  Stop Arrivals Detected: {arrival_count}")
    
    if arrival_count > 0:
        cursor.execute("""
            SELECT 
                r.route_short_name,
                COUNT(*) as stops,
                AVG(aa.delay_seconds) / 60 as avg_delay_min
            FROM actual_arrivals aa
            JOIN routes r ON aa.route_id = r.route_id
            GROUP BY r.route_short_name
            ORDER BY avg_delay_min DESC
            LIMIT 5
        """)
        
        print("\n  Routes by Average Delay:")
        for route in cursor.fetchall():
            print(f"    Route {route[0]}: {route[2]:.1f} min (from {route[1]} stops)")
    
    # 6. KEY ROUTES DETAIL
    print("\n" + "-" * 80)
    print("KEY ROUTES DETAIL")
    print("-" * 80)
    
    key_routes = ['438X', '440', '412', '418', '420']
    for route_name in key_routes:
        route_info = db.get_route_info(route_name)
        if route_info:
            print(f"\n  Route {route_name}: {route_info['route_long_name']}")
            
            # Get current vehicles on this route
            cursor.execute("""
                SELECT COUNT(DISTINCT vehicle_id)
                FROM vehicle_positions
                WHERE route_id = ?
                AND fetch_timestamp = (SELECT MAX(fetch_timestamp) FROM vehicle_positions)
            """, (route_info['route_id'],))
            
            active = cursor.fetchone()[0]
            print(f"    Currently Active: {active} vehicles")
            
            # Get stop count
            cursor.execute("""
                SELECT COUNT(DISTINCT st.stop_id)
                FROM stop_times st
                JOIN trips t ON st.trip_id = t.trip_id
                WHERE t.route_id = ?
            """, (route_info['route_id'],))
            
            stops = cursor.fetchone()[0]
            print(f"    Total Stops: {stops}")
    
    conn.close()
    
    print("\n" + "=" * 80)
    print("END OF REPORT")
    print("=" * 80)

if __name__ == "__main__":
    generate_comprehensive_report()