#!/usr/bin/env python3
import sys
sys.path.insert(0, '/home/laura/bus-watch')
from trip_updates_fetcher_fixed import TripUpdatesFetcher

def fetch_and_store():
    fetcher = TripUpdatesFetcher()
    data, download_time, size = fetcher.fetch_trip_updates()
    if data:
        result = fetcher.parse_and_store_updates(data)
        # Result is just the number of updates stored
        print(f"Trip updates stored successfully")
        return True
    return False

if __name__ == "__main__":
    fetch_and_store()
