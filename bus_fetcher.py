import os
import time
import sqlite3
import requests
from datetime import datetime
from google.transit import gtfs_realtime_pb2
from dotenv import load_dotenv

load_dotenv()

class BusDataFetcher:
    def __init__(self):
        self.api_key = os.getenv('API_KEY')
        if not self.api_key:
            raise ValueError("API_KEY not found in environment variables")
        
        self.base_url = "https://api.transport.nsw.gov.au/v1/gtfs/vehiclepos/buses"
        self.headers = {
            'Authorization': f'apikey {self.api_key}',
            'Accept': 'application/x-google-protobuf'
        }
        
    def fetch_realtime_data(self, region=None):
        """Fetch real-time bus data for specified region with timing"""
        print(f"Starting data fetch at {datetime.now()}")
        if region:
            print(f"Fetching for region: {region}")
        
        # Time the download
        download_start = time.time()
        
        params = {}
        if region:
            params['region'] = region
        
        try:
            response = requests.get(
                self.base_url,
                headers=self.headers,
                params=params
            )
            response.raise_for_status()
            
            download_time = time.time() - download_start
            data_size = len(response.content)
            
            print(f"Download completed in {download_time:.2f} seconds")
            print(f"Data size: {data_size:,} bytes ({data_size/1024:.2f} KB)")
            
            return response.content, download_time, data_size
            
        except requests.exceptions.RequestException as e:
            print(f"Error fetching data: {e}")
            return None, 0, 0
    
    def parse_gtfs_data(self, data, filter_region_6=True):
        """Parse GTFS real-time protobuf data with timing"""
        if not data:
            return None, 0
        
        parse_start = time.time()
        
        feed = gtfs_realtime_pb2.FeedMessage()
        feed.ParseFromString(data)
        
        vehicles = []
        total_vehicles = 0
        for entity in feed.entity:
            if entity.HasField('vehicle'):
                total_vehicles += 1
                vehicle = entity.vehicle
                route_id = vehicle.trip.route_id if vehicle.HasField('trip') else None
                
                # Filter for Region 6 (code 2459) if requested
                if filter_region_6 and route_id:
                    if not route_id.startswith('2459_'):
                        continue
                
                vehicles.append({
                    'vehicle_id': entity.id,
                    'trip_id': vehicle.trip.trip_id if vehicle.HasField('trip') else None,
                    'route_id': route_id,
                    'latitude': vehicle.position.latitude if vehicle.HasField('position') else None,
                    'longitude': vehicle.position.longitude if vehicle.HasField('position') else None,
                    'bearing': vehicle.position.bearing if vehicle.HasField('position') else None,
                    'speed': vehicle.position.speed if vehicle.HasField('position') else None,
                    'timestamp': vehicle.timestamp if vehicle.HasField('timestamp') else None,
                    'vehicle_label': vehicle.vehicle.label if vehicle.HasField('vehicle') else None,
                    'license_plate': vehicle.vehicle.license_plate if vehicle.HasField('vehicle') else None
                })
        
        parse_time = time.time() - parse_start
        print(f"Parsing completed in {parse_time:.2f} seconds")
        if filter_region_6:
            print(f"Found {len(vehicles)} Region 6 vehicles (out of {total_vehicles} total)")
        else:
            print(f"Found {len(vehicles)} vehicles")
        
        return vehicles, parse_time
    
    def test_single_fetch(self, region='6'):
        """Perform a single fetch and parse to measure timing"""
        print("=" * 50)
        print("Testing single data fetch and parse")
        print("=" * 50)
        
        # Fetch data
        raw_data, download_time, data_size = self.fetch_realtime_data(region=region)
        
        if raw_data:
            # Parse data
            vehicles, parse_time = self.parse_gtfs_data(raw_data)
            
            if vehicles:
                # Display summary
                total_time = download_time + parse_time
                print("\n" + "=" * 50)
                print("TIMING SUMMARY")
                print("=" * 50)
                print(f"Download time: {download_time:.2f} seconds")
                print(f"Parse time: {parse_time:.2f} seconds")
                print(f"Total time: {total_time:.2f} seconds")
                print(f"Data size: {data_size:,} bytes")
                print(f"Vehicles found: {len(vehicles)}")
                
                if vehicles:
                    print(f"\nSample vehicle data:")
                    sample = vehicles[0]
                    for key, value in sample.items():
                        if value is not None:
                            print(f"  {key}: {value}")
                
                return vehicles, total_time
        
        return None, 0

if __name__ == "__main__":
    fetcher = BusDataFetcher()
    fetcher.test_single_fetch()