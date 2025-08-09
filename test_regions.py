#!/usr/bin/env python3

from bus_fetcher import BusDataFetcher
import sys

def test_region(region_code):
    fetcher = BusDataFetcher()
    print(f"\nTesting region: {region_code}")
    print("-" * 40)
    
    raw_data, download_time, data_size = fetcher.fetch_realtime_data(region=region_code)
    
    if raw_data:
        vehicles, parse_time = fetcher.parse_gtfs_data(raw_data)
        if vehicles:
            print(f"Found {len(vehicles)} vehicles")
            # Show first few routes
            routes = set()
            for v in vehicles[:100]:
                if v['route_id']:
                    route_num = v['route_id'].split('_')[1] if '_' in v['route_id'] else v['route_id']
                    routes.add(route_num)
            
            print(f"Sample routes: {', '.join(sorted(list(routes))[:10])}")
            
            # Check location of first vehicle with position
            for v in vehicles:
                if v['latitude'] and v['longitude']:
                    print(f"Sample location: {v['latitude']:.4f}, {v['longitude']:.4f}")
                    break
    else:
        print("No data returned")

if __name__ == "__main__":
    # Test different region codes
    regions = ['6', '06', 'SWS', 'sws', 'NWMS', 'nwms']
    
    if len(sys.argv) > 1:
        regions = [sys.argv[1]]
    
    for region in regions:
        test_region(region)