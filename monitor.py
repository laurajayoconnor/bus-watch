#!/usr/bin/env python3

from database import BusDatabase
from datetime import datetime

def monitor():
    db = BusDatabase()
    
    print("\n" + "=" * 60)
    print("BUS WATCH DATABASE MONITOR")
    print("=" * 60)
    print(f"Report generated: {datetime.now()}")
    
    # Database size
    print(f"\nDatabase size: {db.get_database_size():.2f} MB")
    
    # Fetch metrics
    metrics = db.get_fetch_metrics()
    if metrics:
        print("\nFetch Statistics:")
        print(f"  Total fetches:       {metrics['total_fetches']}")
        print(f"  Successful fetches:  {metrics['successful_fetches']}")
        if metrics['total_fetches'] > 0:
            success_rate = (metrics['successful_fetches'] / metrics['total_fetches']) * 100
            print(f"  Success rate:        {success_rate:.1f}%")
        print(f"  Last fetch:          {metrics['last_fetch']}")
        
        print("\nPerformance Averages:")
        print(f"  Download time:       {metrics['avg_download_time']:.3f} seconds")
        print(f"  Parse time:          {metrics['avg_parse_time']:.3f} seconds")
        print(f"  Total time:          {metrics['avg_total_time']:.3f} seconds")
        print(f"  Data size:           {metrics['avg_data_size']/1024:.1f} KB")
        print(f"  Vehicles per fetch:  {metrics['avg_vehicle_count']:.0f}")
    
    # Latest positions
    print("\nLatest Vehicle Positions (last 5):")
    latest = db.get_latest_positions(5)
    for pos in latest:
        print(f"  {pos['vehicle_id']}: Route {pos['route_id']}, "
              f"({pos['latitude']:.4f}, {pos['longitude']:.4f}) "
              f"at {pos['fetch_timestamp']}")
    
    print("\n" + "=" * 60)

if __name__ == "__main__":
    monitor()