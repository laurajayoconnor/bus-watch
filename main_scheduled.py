#!/usr/bin/env python3

import time
import sys
from datetime import datetime, timedelta
from bus_fetcher import BusDataFetcher
from database import BusDatabase
from late_running_tracker import LateRunningTracker

class ScheduledBusWatchApp:
    def __init__(self):
        self.fetcher = BusDataFetcher()
        self.db = BusDatabase()
        self.tracker = LateRunningTracker()
        
    def wait_for_next_interval(self):
        """Wait until the next 15-second interval (:00, :15, :30, :45)"""
        now = datetime.now()
        current_second = now.second
        current_microsecond = now.microsecond
        
        # Calculate seconds until next 15-second mark
        seconds_past_interval = current_second % 15
        
        if seconds_past_interval == 0 and current_microsecond < 100000:
            # We're already at an interval (within 100ms), don't wait
            return
        
        # Calculate wait time
        seconds_to_wait = 15 - seconds_past_interval
        microseconds_to_wait = 1000000 - current_microsecond
        
        total_wait = seconds_to_wait - (microseconds_to_wait / 1000000)
        
        if total_wait > 0:
            print(f"  Waiting {total_wait:.1f}s for next interval...")
            time.sleep(total_wait)
    
    def fetch_and_store(self):
        """Perform a single fetch and store operation"""
        start_time = datetime.now()
        
        # Fetch data
        raw_data, download_time, data_size = self.fetcher.fetch_realtime_data(region='6')
        
        if not raw_data:
            print(f"  [FAIL] Failed to fetch data")
            return False
        
        # Parse data
        vehicles, parse_time = self.fetcher.parse_gtfs_data(raw_data, filter_region_6=True)
        
        if not vehicles:
            print(f"  [WARN] No vehicles found")
            return False
        
        # Store data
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
        
        # Skip arrival detection for now - it's creating false positives
        # arrivals = self.tracker.detect_stop_arrivals()
        
        # Calculate total time
        total_time = (datetime.now() - start_time).total_seconds()
        
        # Log results
        print(f"  [OK] {len(vehicles)} buses | {inserted} new | "
              f"{download_time:.2f}s download | {parse_time:.2f}s parse | "
              f"{store_time:.2f}s store | {total_time:.2f}s total")
        
        return True
    
    def run_scheduled(self):
        """Run continuous data collection at 15-second intervals"""
        print("\n" + "=" * 70)
        print("BUS WATCH - SCHEDULED COLLECTION MODE")
        print("=" * 70)
        print(f"Started at: {datetime.now()}")
        print("Collecting at: :00, :15, :30, :45 seconds of each minute")
        print("Press Ctrl+C to stop")
        print("-" * 70)
        
        fetch_count = 0
        error_count = 0
        last_cleanup = datetime.now()
        
        try:
            while True:
                # Wait for next interval
                self.wait_for_next_interval()
                
                # Record exact fetch time
                fetch_time = datetime.now()
                fetch_count += 1
                
                print(f"\n[{fetch_count:04d}] {fetch_time.strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]}")
                
                try:
                    success = self.fetch_and_store()
                    if not success:
                        error_count += 1
                    
                except Exception as e:
                    error_count += 1
                    print(f"  [ERROR] {e}")
                    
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
                
                # Database cleanup every hour
                if (datetime.now() - last_cleanup).total_seconds() > 3600:
                    print("\n  [CLEANUP] Performing hourly cleanup...")
                    deleted = self.db.cleanup_old_data(days_to_keep=7)
                    print(f"  Deleted {deleted} old records")
                    print(f"  DB size: {self.db.get_database_size():.2f} MB")
                    last_cleanup = datetime.now()
                
                # Show statistics every 20 fetches (5 minutes)
                if fetch_count % 20 == 0:
                    success_rate = ((fetch_count - error_count) / fetch_count * 100)
                    print("\n  [STATS] Performance summary:")
                    print(f"     Fetches: {fetch_count} | Errors: {error_count} | "
                          f"Success: {success_rate:.1f}% | "
                          f"DB: {self.db.get_database_size():.1f} MB")
                
        except KeyboardInterrupt:
            print("\n\n" + "=" * 70)
            print("SHUTDOWN SUMMARY")
            print("=" * 70)
            print(f"Total fetches: {fetch_count}")
            print(f"Errors: {error_count}")
            if fetch_count > 0:
                print(f"Success rate: {((fetch_count-error_count)/fetch_count*100):.1f}%")
            print(f"Database size: {self.db.get_database_size():.2f} MB")
            
            # Get final metrics
            metrics = self.db.get_fetch_metrics()
            if metrics:
                print(f"\nPerformance averages:")
                print(f"  Download: {metrics['avg_download_time']:.3f}s")
                print(f"  Parse: {metrics['avg_parse_time']:.3f}s")
                print(f"  Total: {metrics['avg_total_time']:.3f}s")
                print(f"  Vehicles: {metrics['avg_vehicle_count']:.0f}")
            
            print("\nGoodbye!")

def main():
    app = ScheduledBusWatchApp()
    
    if len(sys.argv) > 1 and sys.argv[1] == '--test':
        # Test mode - run once
        print("Test mode - running single fetch")
        app.fetch_and_store()
    else:
        # Scheduled continuous mode
        app.run_scheduled()

if __name__ == "__main__":
    main()