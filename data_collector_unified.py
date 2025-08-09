#!/usr/bin/env python3
"""
Unified data collector for bus tracking system.
Collects both vehicle positions and trip updates every 15 seconds.
"""

import os
import sys
import time
import threading
import signal
from datetime import datetime
import logging

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('data_collector.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger('DataCollector')

# Import collectors
from bus_fetcher import BusDataFetcher
from database import BusDatabase

# Track if we should keep running
running = True

def signal_handler(signum, frame):
    global running
    logger.info("Received signal to stop. Shutting down gracefully...")
    running = False

def collect_vehicle_positions():
    """Collect vehicle position data"""
    try:
        fetcher = BusDataFetcher()
        db = BusDatabase()
        
        # Fetch data
        raw_data, download_time, data_size = fetcher.fetch_realtime_data(region='6')
        
        if not raw_data:
            logger.error("Failed to fetch vehicle position data")
            return False
            
        # Parse data
        vehicles, parse_time = fetcher.parse_vehicle_data(raw_data, region='6')
        
        if not vehicles:
            logger.warning("No Region 6 vehicles found")
            return False
            
        # Store data
        stored, store_time = db.store_vehicle_batch(vehicles)
        
        logger.info(f"Vehicle positions: {len(vehicles)} buses, {stored} new records stored")
        return True
        
    except Exception as e:
        logger.error(f"Error collecting vehicle positions: {e}")
        return False

def collect_trip_updates():
    """Collect trip update data"""
    try:
        # Import here to use venv if needed
        sys.path.insert(0, '/home/laura/bus-watch')
        
        # Try to import, using venv Python if regular import fails
        try:
            from trip_updates_fetcher_fixed import TripUpdatesFetcher
        except ImportError:
            logger.warning("Failed to import trip updates fetcher with system Python")
            # Try running with venv
            import subprocess
            result = subprocess.run(
                ['/home/laura/bus-watch/venv/bin/python', '-c', 
                 'from trip_updates_fetcher_fixed import TripUpdatesFetcher; f = TripUpdatesFetcher(); f.fetch_and_store()'],
                capture_output=True,
                text=True,
                cwd='/home/laura/bus-watch'
            )
            if result.returncode == 0:
                logger.info("Trip updates collected via venv")
                # Parse output for stats
                if 'Late buses' in result.stdout:
                    for line in result.stdout.split('\n'):
                        if 'Late buses' in line or 'On-time' in line:
                            logger.info(f"Trip updates: {line.strip()}")
                return True
            else:
                logger.error(f"Failed to collect trip updates: {result.stderr}")
                return False
        
        # If import succeeded, use it directly
        fetcher = TripUpdatesFetcher()
        data, download_time, size = fetcher.fetch_trip_updates()
        
        if data:
            updates = fetcher.parse_and_store_updates(data)
            logger.info(f"Trip updates: {updates['region_6_trips']} trips, {updates['late_buses']} late buses")
            return True
        else:
            logger.error("Failed to fetch trip update data")
            return False
            
    except Exception as e:
        logger.error(f"Error collecting trip updates: {e}")
        return False

def wait_for_next_interval():
    """Wait until the next 15-second interval"""
    now = datetime.now()
    seconds_past = now.second % 15
    
    if seconds_past == 0 and now.microsecond < 100000:
        return  # Already at interval
        
    wait_seconds = 15 - seconds_past
    microseconds_to_wait = 1000000 - now.microsecond
    total_wait = wait_seconds - (microseconds_to_wait / 1000000)
    
    if total_wait > 0:
        time.sleep(total_wait)

def main():
    """Main collection loop"""
    global running
    
    # Set up signal handlers
    signal.signal(signal.SIGTERM, signal_handler)
    signal.signal(signal.SIGINT, signal_handler)
    
    logger.info("Starting unified data collector")
    logger.info("Will collect vehicle positions and trip updates every 15 seconds")
    
    collection_count = 0
    
    while running:
        try:
            # Wait for next 15-second interval
            wait_for_next_interval()
            
            collection_count += 1
            start_time = datetime.now()
            
            logger.info(f"[{collection_count:04d}] Starting collection at {start_time}")
            
            # Run collections in parallel
            vehicle_thread = threading.Thread(target=collect_vehicle_positions)
            trip_thread = threading.Thread(target=collect_trip_updates)
            
            vehicle_thread.start()
            
            # Only collect trip updates every 4th cycle (once per minute)
            # to avoid overloading the API
            if collection_count % 4 == 1:
                trip_thread.start()
                trip_thread.join(timeout=10)  # Give it max 10 seconds
            
            vehicle_thread.join(timeout=10)  # Give it max 10 seconds
            
            elapsed = (datetime.now() - start_time).total_seconds()
            logger.info(f"Collection completed in {elapsed:.2f}s")
            
            # Sleep briefly to ensure we don't run too fast
            if elapsed < 14:
                time.sleep(0.5)
                
        except Exception as e:
            logger.error(f"Error in main loop: {e}")
            time.sleep(1)  # Brief pause before retry
    
    logger.info("Data collector stopped")

if __name__ == "__main__":
    main()