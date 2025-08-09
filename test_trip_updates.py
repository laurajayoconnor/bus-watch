#!/usr/bin/env python3

import os
import requests
from google.transit import gtfs_realtime_pb2
from dotenv import load_dotenv
from datetime import datetime

load_dotenv()

def test_trip_updates():
    """Test the GTFS-RT trip updates feed for buses"""
    api_key = os.getenv('API_KEY')
    
    # Try the trip updates endpoint
    url = "https://api.transport.nsw.gov.au/v1/gtfs/realtime/buses"
    headers = {
        'Authorization': f'apikey {api_key}',
        'Accept': 'application/x-google-protobuf'
    }
    
    print("Fetching GTFS-RT Trip Updates for buses...")
    
    try:
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        
        print(f"Response size: {len(response.content):,} bytes")
        
        # Parse the protobuf
        feed = gtfs_realtime_pb2.FeedMessage()
        feed.ParseFromString(response.content)
        
        print(f"Feed timestamp: {datetime.fromtimestamp(feed.header.timestamp)}")
        print(f"Total entities: {len(feed.entity)}")
        
        # Count entity types
        trip_updates = 0
        vehicle_positions = 0
        alerts = 0
        region_6_updates = 0
        
        # Sample some trip updates
        sample_updates = []
        
        for entity in feed.entity:
            if entity.HasField('trip_update'):
                trip_updates += 1
                trip = entity.trip_update
                
                # Check if it's Region 6 (route_id starts with 2459)
                if trip.trip.route_id and trip.trip.route_id.startswith('2459'):
                    region_6_updates += 1
                    
                    # Get first few stop time updates
                    if len(sample_updates) < 3:
                        update_info = {
                            'trip_id': trip.trip.trip_id,
                            'route_id': trip.trip.route_id,
                            'vehicle_id': trip.vehicle.id if trip.HasField('vehicle') else None,
                            'stop_updates': []
                        }
                        
                        for stop_update in trip.stop_time_update[:3]:  # First 3 stops
                            stop_info = {
                                'stop_id': stop_update.stop_id,
                                'arrival_delay': stop_update.arrival.delay if stop_update.HasField('arrival') else None,
                                'departure_delay': stop_update.departure.delay if stop_update.HasField('departure') else None,
                                'arrival_time': stop_update.arrival.time if stop_update.HasField('arrival') else None,
                                'departure_time': stop_update.departure.time if stop_update.HasField('departure') else None
                            }
                            update_info['stop_updates'].append(stop_info)
                        
                        sample_updates.append(update_info)
            
            elif entity.HasField('vehicle'):
                vehicle_positions += 1
            elif entity.HasField('alert'):
                alerts += 1
        
        print(f"\nEntity breakdown:")
        print(f"  Trip Updates: {trip_updates}")
        print(f"  Vehicle Positions: {vehicle_positions}")
        print(f"  Alerts: {alerts}")
        print(f"\nRegion 6 trip updates: {region_6_updates}")
        
        if sample_updates:
            print("\nSample Region 6 Trip Updates:")
            for i, update in enumerate(sample_updates, 1):
                print(f"\n{i}. Route {update['route_id']}, Trip {update['trip_id']}")
                if update['vehicle_id']:
                    print(f"   Vehicle: {update['vehicle_id']}")
                
                for stop in update['stop_updates']:
                    print(f"   Stop {stop['stop_id']}:")
                    if stop['arrival_delay'] is not None:
                        delay_min = stop['arrival_delay'] / 60
                        status = "late" if stop['arrival_delay'] > 0 else "early" if stop['arrival_delay'] < 0 else "on time"
                        print(f"     Delay: {delay_min:.1f} min ({status})")
                    if stop['arrival_time']:
                        print(f"     Predicted arrival: {datetime.fromtimestamp(stop['arrival_time'])}")
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    test_trip_updates()