#!/usr/bin/env python3

from flask import Flask, jsonify, send_from_directory
import sqlite3
from datetime import datetime, timezone
import pytz
import os

app = Flask(__name__, static_folder='visualizer/public')
DATABASE = 'bus_data.db'

def get_db():
    """Get database connection"""
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def convert_to_sydney_time(timestamp_str):
    """Ensure timestamp is properly formatted with Sydney timezone"""
    if not timestamp_str:
        return None
    try:
        # Parse the timestamp 
        dt = datetime.fromisoformat(timestamp_str.replace(' ', 'T'))
        
        # The database appears to be storing UTC time (10 hours behind Sydney)
        # Check if the hour is suspiciously low (less than 12 when it should be afternoon/evening)
        current_hour = datetime.now().hour
        if dt.hour < 12 and current_hour >= 12:
            # Add 10 hours to correct from UTC to Sydney time
            from datetime import timedelta
            dt = dt + timedelta(hours=10)
        
        # Add Sydney timezone info
        sydney_tz = pytz.timezone('Australia/Sydney')
        if dt.tzinfo is None:
            dt = sydney_tz.localize(dt)
        
        return dt.isoformat()
    except:
        return timestamp_str

# Serve static files
@app.route('/')
def index():
    return send_from_directory('visualizer/public', 'index.html')

@app.route('/<path:path>')
def static_files(path):
    return send_from_directory('visualizer/public', path)

# API Routes
@app.route('/api/buses/current')
def get_current_buses():
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT 
            vp.vehicle_id,
            vp.trip_id,
            vp.route_id,
            r.route_short_name,
            r.route_long_name,
            vp.latitude,
            vp.longitude,
            vp.bearing,
            vp.speed,
            vp.timestamp,
            vp.vehicle_label,
            vp.fetch_timestamp
        FROM vehicle_positions vp
        LEFT JOIN routes r ON vp.route_id = r.route_id
        WHERE vp.fetch_timestamp = (
            SELECT MAX(fetch_timestamp) FROM vehicle_positions
        )
        AND vp.latitude IS NOT NULL
        AND vp.longitude IS NOT NULL
    ''')
    
    buses = [dict(row) for row in cursor.fetchall()]
    conn.close()
    
    return jsonify(buses)

@app.route('/api/routes')
def get_routes():
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT 
            route_id,
            route_short_name,
            route_long_name,
            route_color
        FROM routes
        WHERE route_id LIKE '2459_%'
        ORDER BY route_short_name
    ''')
    
    routes = [dict(row) for row in cursor.fetchall()]
    conn.close()
    
    return jsonify(routes)

@app.route('/api/routes/<route_id>/buses')
def get_route_buses(route_id):
    conn = get_db()
    cursor = conn.cursor()
    
    full_route_id = f'2459_{route_id}'
    
    cursor.execute('''
        SELECT 
            vp.*,
            r.route_short_name,
            r.route_long_name
        FROM vehicle_positions vp
        LEFT JOIN routes r ON vp.route_id = r.route_id
        WHERE vp.route_id = ?
        AND vp.fetch_timestamp = (
            SELECT MAX(fetch_timestamp) FROM vehicle_positions
        )
    ''', (full_route_id,))
    
    buses = [dict(row) for row in cursor.fetchall()]
    conn.close()
    
    return jsonify(buses)

@app.route('/api/routes/<route_id>/stops')
def get_route_stops(route_id):
    conn = get_db()
    cursor = conn.cursor()
    
    full_route_id = f'2459_{route_id}'
    
    cursor.execute('''
        SELECT DISTINCT 
            s.stop_id,
            s.stop_name,
            s.stop_lat,
            s.stop_lon,
            MIN(st.stop_sequence) as stop_sequence
        FROM stops s
        JOIN stop_times st ON s.stop_id = st.stop_id
        JOIN trips t ON st.trip_id = t.trip_id
        WHERE t.route_id = ?
        GROUP BY s.stop_id, s.stop_name, s.stop_lat, s.stop_lon
        ORDER BY stop_sequence
        LIMIT 100
    ''', (full_route_id,))
    
    stops = [dict(row) for row in cursor.fetchall()]
    conn.close()
    
    return jsonify(stops)

@app.route('/api/stats')
def get_stats():
    conn = get_db()
    cursor = conn.cursor()
    
    stats = {}
    
    # Active vehicles
    cursor.execute('''
        SELECT COUNT(DISTINCT vehicle_id) as count
        FROM vehicle_positions
        WHERE fetch_timestamp = (
            SELECT MAX(fetch_timestamp) FROM vehicle_positions
        )
    ''')
    stats['activeVehicles'] = dict(cursor.fetchone())
    
    # Active routes
    cursor.execute('''
        SELECT COUNT(DISTINCT route_id) as count
        FROM vehicle_positions
        WHERE fetch_timestamp = (
            SELECT MAX(fetch_timestamp) FROM vehicle_positions
        )
    ''')
    stats['activeRoutes'] = dict(cursor.fetchone())
    
    # Last update
    cursor.execute('''
        SELECT MAX(fetch_timestamp) as timestamp
        FROM vehicle_positions
    ''')
    last_update = dict(cursor.fetchone())
    if last_update['timestamp']:
        last_update['timestamp'] = convert_to_sydney_time(last_update['timestamp'])
    stats['lastUpdate'] = last_update
    
    # Fetch metrics
    cursor.execute('''
        SELECT 
            AVG(download_time_seconds) as avg_download,
            AVG(parse_time_seconds) as avg_parse,
            AVG(vehicle_count) as avg_vehicles
        FROM fetch_metrics
        WHERE success = 1
    ''')
    stats['fetchMetrics'] = dict(cursor.fetchone())
    
    # Database statistics (latest entry)
    cursor.execute('''
        SELECT 
            database_size_mb,
            total_rows_all_tables,
            rows_trip_journey_log,
            daily_growth_mb,
            hourly_growth_mb,
            download_time_seconds,
            processing_time_seconds,
            trips_processed,
            stops_processed,
            updates_applied
        FROM database_statistics
        ORDER BY timestamp DESC
        LIMIT 1
    ''')
    db_stats_row = cursor.fetchone()
    if db_stats_row:
        stats['databaseStats'] = dict(db_stats_row)
    
    # Late running from trip updates (real TfNSW data)
    # TfNSW official definitions:
    # - On time: -59 to +359 seconds (no more than 59s early, no more than 5min 59s late) 
    # - Late: 360+ seconds (6 minutes or more late)
    # - Early: < -60 seconds (more than 1 minute early)
    # Group by trip first to count trips, not individual stop predictions
    # Show all trips in database (may include recently completed trips)
    cursor.execute('''
        WITH trip_delays AS (
            SELECT 
                trip_id,
                MAX(arrival_delay) as max_delay,
                AVG(arrival_delay) as avg_delay
            FROM trip_updates_current
            WHERE arrival_delay IS NOT NULL
            GROUP BY trip_id
        )
        SELECT 
            COUNT(CASE WHEN max_delay >= 360 THEN 1 END) as late_count,
            COUNT(CASE WHEN max_delay >= -59 AND max_delay <= 359 THEN 1 END) as ontime_count,
            COUNT(CASE WHEN max_delay < -59 THEN 1 END) as early_count,
            AVG(max_delay) as avg_delay,
            COUNT(*) as total_trips
        FROM trip_delays
    ''')
    stats['lateRunning'] = dict(cursor.fetchone())
    
    conn.close()
    
    return jsonify(stats)

@app.route('/api/late-running')
def get_late_running():
    """Get currently active late running buses"""
    conn = get_db()
    cursor = conn.cursor()
    
    # Get the top 10 most delayed trips from trip updates
    # Include trip start time and next stop info
    cursor.execute('''
        WITH trip_max_delays AS (
            SELECT 
                trip_id,
                route_id,
                vehicle_id,
                MAX(arrival_delay) as max_delay,
                MIN(predicted_arrival) as first_predicted_arrival,
                MAX(predicted_arrival) as last_predicted_arrival
            FROM trip_updates_current
            WHERE arrival_delay IS NOT NULL
                -- Only include trips that are active or should be active
                -- Either has a future predicted arrival OR first stop should have already happened
                AND (
                    EXISTS (
                        SELECT 1 FROM trip_updates_current tu2 
                        WHERE tu2.trip_id = trip_updates_current.trip_id 
                        AND tu2.predicted_arrival > datetime('now', 'localtime')
                    )
                    OR 
                    EXISTS (
                        SELECT 1 FROM trip_updates_current tu3
                        WHERE tu3.trip_id = trip_updates_current.trip_id
                        AND tu3.stop_sequence = (
                            SELECT MIN(stop_sequence) FROM trip_updates_current tu4
                            WHERE tu4.trip_id = trip_updates_current.trip_id
                        )
                        AND tu3.predicted_arrival <= datetime('now', 'localtime')
                    )
                )
            GROUP BY trip_id, route_id, vehicle_id
        ),
        trip_worst_stops AS (
            SELECT 
                tu.trip_id,
                MIN(tu.stop_id) as stop_id  -- Use MIN to get just one stop when multiple have same delay
            FROM trip_updates_current tu
            INNER JOIN trip_max_delays tmd 
                ON tu.trip_id = tmd.trip_id 
                AND tu.arrival_delay = tmd.max_delay
            GROUP BY tu.trip_id
        ),
        trip_early_stops AS (
            -- Get the second stop since first often has no delay data
            SELECT 
                tu.trip_id,
                tu.arrival_delay as early_stop_delay
            FROM trip_updates_current tu
            WHERE tu.stop_sequence = (
                SELECT MIN(stop_sequence) + 1
                FROM trip_updates_current tu2 
                WHERE tu2.trip_id = tu.trip_id
            )
        ),
        trip_info AS (
            -- Get trip start time and next stop
            SELECT 
                t.trip_id,
                MIN(st.departure_time) as trip_start_time,
                t.trip_headsign
            FROM trips t
            LEFT JOIN stop_times st ON t.trip_id = st.trip_id
            GROUP BY t.trip_id, t.trip_headsign
        ),
        next_stops AS (
            -- Get the next upcoming stop for each trip
            SELECT 
                tu.trip_id,
                tu.stop_id as next_stop_id,
                tu.predicted_arrival as next_arrival,
                s.stop_name as next_stop_name
            FROM trip_updates_current tu
            LEFT JOIN stops s ON tu.stop_id = s.stop_id
            WHERE tu.predicted_arrival IS NOT NULL
                AND tu.predicted_arrival > datetime('now', 'localtime')
                AND tu.stop_sequence = (
                    SELECT MIN(tu2.stop_sequence)
                    FROM trip_updates_current tu2
                    WHERE tu2.trip_id = tu.trip_id
                        AND tu2.predicted_arrival > datetime('now', 'localtime')
                )
        )
        SELECT DISTINCT
            tmd.trip_id,
            tmd.vehicle_id,
            tmd.route_id,
            r.route_short_name,
            r.route_long_name,
            tmd.max_delay as delay_seconds,
            s.stop_name,
            vp.latitude as current_lat,
            vp.longitude as current_lon,
            vp.vehicle_label,
            COALESCE(tes.early_stop_delay, 0) as early_stop_delay,
            ti.trip_start_time,
            ti.trip_headsign,
            ns.next_stop_name,
            ns.next_arrival,
            tmd.first_predicted_arrival,
            tmd.last_predicted_arrival,
            CASE 
                WHEN tmd.first_predicted_arrival > datetime('now', 'localtime') THEN 'Not Started'
                WHEN tmd.last_predicted_arrival < datetime('now', 'localtime') THEN 'Completed'
                ELSE 'In Progress'
            END as trip_status
        FROM trip_max_delays tmd
        LEFT JOIN trip_worst_stops tws ON tmd.trip_id = tws.trip_id
        LEFT JOIN trip_early_stops tes ON tmd.trip_id = tes.trip_id
        LEFT JOIN trip_info ti ON tmd.trip_id = ti.trip_id
        LEFT JOIN next_stops ns ON tmd.trip_id = ns.trip_id
        LEFT JOIN routes r ON tmd.route_id = r.route_id
        LEFT JOIN stops s ON tws.stop_id = s.stop_id
        LEFT JOIN vehicle_positions vp ON tmd.vehicle_id = vp.vehicle_id
            AND vp.fetch_timestamp = (
                SELECT MAX(fetch_timestamp) FROM vehicle_positions
            )
        WHERE tmd.max_delay > 0  -- Show any late buses (removed 6-minute minimum)
            -- Either has current GPS position OR has upcoming stops (some buses may not have GPS yet)
            AND (vp.vehicle_id IS NOT NULL OR ns.next_stop_id IS NOT NULL)
        ORDER BY tmd.max_delay DESC
        LIMIT 10
    ''')
    
    late_buses = []
    for row in cursor.fetchall():
        bus = dict(row)
        # Convert next_arrival to Sydney time
        if bus.get('next_arrival'):
            bus['next_arrival'] = convert_to_sydney_time(bus['next_arrival'])
        late_buses.append(bus)
    
    conn.close()
    
    return jsonify(late_buses)

@app.route('/api/late-running-daily')
def get_late_running_daily():
    """Get top 10 late running buses for the entire day"""
    conn = get_db()
    cursor = conn.cursor()
    
    # Get historical data from trip_performance_summary table
    cursor.execute('''
        WITH daily_worst AS (
            SELECT 
                DATE(fetch_timestamp) as date,
                total_trips,
                late_trips,
                on_time_trips,
                avg_delay_seconds,
                max_delay_seconds,
                fetch_timestamp
            FROM trip_performance_summary
            WHERE DATE(fetch_timestamp) = DATE('now')
            ORDER BY max_delay_seconds DESC
            LIMIT 100
        ),
        daily_aggregated AS (
            SELECT 
                MAX(max_delay_seconds) as worst_delay,
                AVG(avg_delay_seconds) as avg_delay_today,
                SUM(late_trips) as total_late_trips,
                COUNT(DISTINCT fetch_timestamp) as sample_count
            FROM daily_worst
        )
        SELECT * FROM daily_aggregated
    ''')
    
    daily_stats = dict(cursor.fetchone() or {})
    
    # Get worst delays from both historical and current data
    cursor.execute('''
        WITH all_delays AS (
            -- Current data
            SELECT 
                tu.trip_id,
                tu.route_id,
                MAX(tu.arrival_delay) as max_delay,
                tu.vehicle_id,
                tu.fetch_timestamp
            FROM trip_updates_current tu
            WHERE tu.arrival_delay IS NOT NULL
            GROUP BY tu.trip_id, tu.route_id, tu.vehicle_id
            
            UNION ALL
            
            -- Historical data from today
            SELECT 
                tu.trip_id,
                tu.route_id,
                MAX(tu.arrival_delay) as max_delay,
                tu.vehicle_id,
                tu.fetch_timestamp
            FROM trip_updates tu
            WHERE tu.arrival_delay IS NOT NULL
            AND DATE(tu.fetch_timestamp) = DATE('now')
            GROUP BY tu.trip_id, tu.route_id, tu.vehicle_id
        )
        SELECT 
            ad.trip_id,
            ad.route_id,
            r.route_short_name,
            r.route_long_name,
            ad.max_delay,
            ad.vehicle_id,
            t.trip_headsign,
            COALESCE(
                (SELECT MIN(departure_time) FROM stop_times WHERE trip_id = ad.trip_id),
                substr(ad.trip_id, -8, 5)  -- Extract time from trip_id if no stop_times
            ) as trip_start_time
        FROM all_delays ad
        LEFT JOIN routes r ON ad.route_id = r.route_id
        LEFT JOIN trips t ON ad.trip_id = t.trip_id
        WHERE ad.max_delay IS NOT NULL
        ORDER BY ad.max_delay DESC
        LIMIT 10
    ''')
    
    worst_trips_today = []
    for row in cursor.fetchall():
        trip = dict(row)
        worst_trips_today.append(trip)
    
    conn.close()
    
    return jsonify({
        'daily_stats': daily_stats,
        'worst_trips': worst_trips_today
    })

@app.route('/api/trip/<trip_id>/stops')
def get_trip_stops(trip_id):
    """Get detailed stop information for a trip"""
    conn = get_db()
    cursor = conn.cursor()
    
    # Get stop details from current trip updates
    cursor.execute('''
        SELECT 
            tu.stop_sequence,
            tu.stop_id,
            s.stop_name,
            st.arrival_time as scheduled_arrival,
            st.departure_time as scheduled_departure,
            tu.predicted_arrival,
            tu.predicted_departure,
            tu.arrival_delay,
            tu.departure_delay
        FROM trip_updates_current tu
        LEFT JOIN stops s ON tu.stop_id = s.stop_id
        LEFT JOIN stop_times st ON tu.trip_id = st.trip_id AND tu.stop_sequence = st.stop_sequence
        WHERE tu.trip_id = ?
        ORDER BY tu.stop_sequence
    ''', (trip_id,))
    
    stops = []
    for row in cursor.fetchall():
        stop = dict(row)
        # Convert times to Sydney timezone
        if stop.get('predicted_arrival'):
            stop['predicted_arrival'] = convert_to_sydney_time(stop['predicted_arrival'])
        if stop.get('predicted_departure'):
            stop['predicted_departure'] = convert_to_sydney_time(stop['predicted_departure'])
        stops.append(stop)
    
    # Get trip info
    cursor.execute('''
        SELECT 
            t.trip_id,
            t.route_id,
            r.route_short_name,
            r.route_long_name,
            t.trip_headsign
        FROM trips t
        LEFT JOIN routes r ON t.route_id = r.route_id
        WHERE t.trip_id = ?
    ''', (trip_id,))
    
    trip_info = dict(cursor.fetchone() or {})
    
    conn.close()
    
    return jsonify({
        'trip_info': trip_info,
        'stops': stops
    })

if __name__ == '__main__':
    print("Bus Watch Web Visualizer")
    print("-" * 40)
    print(f"Starting server on http://localhost:5000")
    print(f"Access from other devices: http://<raspberry-pi-ip>:5000")
    print("-" * 40)
    app.run(host='0.0.0.0', port=5000, debug=False)