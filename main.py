#!/usr/bin/env python3

import time
import sys
from datetime import datetime
from bus_fetcher import BusDataFetcher
from database import BusDatabase

class BusWatchApp:
    def __init__(self):
        self.fetcher = BusDataFetcher()
        self.db = BusDatabase()
        
    def run_single_test(self):
        """Run a single fetch/parse/store cycle with detailed timing"""
        print("\n" + "=" * 60)
        print("BUS WATCH - Single Fetch Test")
        print("=" * 60)
        print(f"Started at: {datetime.now()}")
        print(f"Database location: bus_data.db")
        print(f"Database size: {self.db.get_database_size():.2f} MB")
        
        # Fetch data with timing for region 6
        raw_data, download_time, data_size = self.fetcher.fetch_realtime_data(region='6')
        
        if not raw_data:
            print("Failed to fetch data")
            return False
        
        # Parse data with timing
        vehicles, parse_time = self.fetcher.parse_gtfs_data(raw_data)
        
        if not vehicles:
            print("No vehicles found in data")
            return False
        
        # Store data with timing
        store_start = time.time()
        inserted = self.db.insert_vehicles(
            vehicles,
            timing_info={
                'download_time': download_time,
                'parse_time': parse_time,
                'total_time': download_time + parse_time,
                'data_size': data_size,
                'vehicle_count': len(vehicles),
                'success': True
            }
        )
        store_time = time.time() - store_start
        
        # Display results
        total_time = download_time + parse_time + store_time
        
        print("\n" + "=" * 60)
        print("PERFORMANCE SUMMARY")
        print("=" * 60)
        print(f"Download time:     {download_time:.3f} seconds")
        print(f"Parse time:        {parse_time:.3f} seconds")
        print(f"Store time:        {store_time:.3f} seconds")
        print(f"TOTAL TIME:        {total_time:.3f} seconds")
        print()
        print(f"Data downloaded:   {data_size:,} bytes ({data_size/1024:.2f} KB)")
        print(f"Vehicles found:    {len(vehicles)}")
        print(f"New records saved: {inserted}")
        
        # Show sample data
        print("\n" + "=" * 60)
        print("SAMPLE VEHICLE DATA (First 3)")
        print("=" * 60)
        
        for i, vehicle in enumerate(vehicles[:3], 1):
            print(f"\nVehicle {i}:")
            print(f"  ID: {vehicle['vehicle_id']}")
            if vehicle['route_id']:
                print(f"  Route: {vehicle['route_id']}")
            if vehicle['latitude'] and vehicle['longitude']:
                print(f"  Position: {vehicle['latitude']:.6f}, {vehicle['longitude']:.6f}")
            if vehicle['speed'] is not None:
                print(f"  Speed: {vehicle['speed']:.1f} m/s")
        
        # Show metrics
        metrics = self.db.get_fetch_metrics()
        if metrics and metrics['total_fetches'] > 0:
            print("\n" + "=" * 60)
            print("HISTORICAL METRICS")
            print("=" * 60)
            print(f"Total fetches:     {metrics['total_fetches']}")
            print(f"Successful:        {metrics['successful_fetches']}")
            print(f"Avg download time: {metrics['avg_download_time']:.3f} seconds")
            print(f"Avg parse time:    {metrics['avg_parse_time']:.3f} seconds")
            print(f"Avg total time:    {metrics['avg_total_time']:.3f} seconds")
            print(f"Avg vehicles:      {metrics['avg_vehicle_count']:.0f}")
        
        return True
    
    def run_continuous(self, interval_seconds=60):
        """Run continuous data collection"""
        print("\n" + "=" * 60)
        print("BUS WATCH - Continuous Mode")
        print("=" * 60)
        print(f"Fetching every {interval_seconds} seconds")
        print("Press Ctrl+C to stop")
        print()
        
        fetch_count = 0
        error_count = 0
        
        try:
            while True:
                fetch_count += 1
                print(f"\n[Fetch #{fetch_count}] {datetime.now()}")
                
                try:
                    # Fetch data for region 6
                    raw_data, download_time, data_size = self.fetcher.fetch_realtime_data(region='6')
                    
                    if raw_data:
                        # Parse data
                        vehicles, parse_time = self.fetcher.parse_gtfs_data(raw_data)
                        
                        if vehicles:
                            # Store data
                            inserted = self.db.insert_vehicles(
                                vehicles,
                                timing_info={
                                    'download_time': download_time,
                                    'parse_time': parse_time,
                                    'total_time': download_time + parse_time,
                                    'data_size': data_size,
                                    'vehicle_count': len(vehicles),
                                    'success': True
                                }
                            )
                            
                            print(f"  ✓ Saved {inserted} new vehicle positions")
                            print(f"  Total time: {download_time + parse_time:.2f}s")
                            print(f"  DB size: {self.db.get_database_size():.2f} MB")
                        else:
                            print("  ⚠ No vehicles found")
                    else:
                        error_count += 1
                        print("  ✗ Failed to fetch data")
                        
                        # Log failed fetch
                        self.db.insert_vehicles(
                            [],
                            timing_info={
                                'download_time': 0,
                                'parse_time': 0,
                                'total_time': 0,
                                'data_size': 0,
                                'vehicle_count': 0,
                                'success': False
                            }
                        )
                    
                except Exception as e:
                    error_count += 1
                    print(f"  ✗ Error: {e}")
                
                # Cleanup old data every 100 fetches
                if fetch_count % 100 == 0:
                    print("\n  Cleaning up old data...")
                    deleted = self.db.cleanup_old_data(days_to_keep=7)
                    print(f"  Deleted {deleted} old records")
                
                # Wait for next cycle
                print(f"\n  Next fetch in {interval_seconds} seconds...")
                time.sleep(interval_seconds)
                
        except KeyboardInterrupt:
            print("\n\n" + "=" * 60)
            print("SHUTDOWN SUMMARY")
            print("=" * 60)
            print(f"Total fetches: {fetch_count}")
            print(f"Errors: {error_count}")
            print(f"Success rate: {((fetch_count-error_count)/fetch_count*100):.1f}%")
            
            metrics = self.db.get_fetch_metrics()
            if metrics:
                print(f"\nDatabase statistics:")
                print(f"  Total records: {metrics['total_fetches']}")
                print(f"  Database size: {self.db.get_database_size():.2f} MB")
            
            print("\nGoodbye!")

def main():
    app = BusWatchApp()
    
    if len(sys.argv) > 1 and sys.argv[1] == '--continuous':
        # Run in continuous mode
        interval = int(sys.argv[2]) if len(sys.argv) > 2 else 60
        app.run_continuous(interval_seconds=interval)
    else:
        # Run single test
        app.run_single_test()

if __name__ == "__main__":
    main()