#!/usr/bin/env python3

import os
import zipfile
import csv
import requests
import tempfile
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

class GTFSStaticFetcher:
    def __init__(self):
        self.api_key = os.getenv('API_KEY')
        if not self.api_key:
            raise ValueError("API_KEY not found in environment variables")
        
        # Transport NSW GTFS static data URL
        self.gtfs_url = "https://api.transport.nsw.gov.au/v1/gtfs/schedule/buses"
        self.headers = {
            'Authorization': f'apikey {self.api_key}',
        }
        
    def download_gtfs_static(self):
        """Download GTFS static data ZIP file"""
        print(f"Downloading GTFS static data...")
        print(f"URL: {self.gtfs_url}")
        
        try:
            response = requests.get(
                self.gtfs_url,
                headers=self.headers,
                stream=True
            )
            response.raise_for_status()
            
            # Save to temporary file
            with tempfile.NamedTemporaryFile(delete=False, suffix='.zip') as tmp_file:
                for chunk in response.iter_content(chunk_size=8192):
                    tmp_file.write(chunk)
                temp_path = tmp_file.name
            
            file_size = os.path.getsize(temp_path)
            print(f"Downloaded {file_size:,} bytes ({file_size/1024/1024:.2f} MB)")
            return temp_path
            
        except requests.exceptions.RequestException as e:
            print(f"Error downloading GTFS data: {e}")
            return None
    
    def extract_and_filter_region_6(self, zip_path, output_dir='gtfs_data'):
        """Extract GTFS data and filter for Region 6"""
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
        
        print(f"Extracting GTFS data to {output_dir}/")
        
        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            # List all files in the ZIP
            file_list = zip_ref.namelist()
            print(f"Found {len(file_list)} files in GTFS archive")
            
            # Extract all files
            for file in file_list:
                if file.endswith('.txt'):
                    print(f"  Extracting {file}...")
                    zip_ref.extract(file, output_dir)
        
        # Clean up temp file
        os.remove(zip_path)
        print("Extraction complete")
        
        return output_dir
    
    def analyze_gtfs_files(self, gtfs_dir='gtfs_data'):
        """Analyze GTFS files to understand structure"""
        files_info = {}
        
        gtfs_files = [
            'agency.txt',
            'stops.txt', 
            'routes.txt',
            'trips.txt',
            'stop_times.txt',
            'calendar.txt',
            'calendar_dates.txt',
            'shapes.txt'
        ]
        
        for filename in gtfs_files:
            filepath = os.path.join(gtfs_dir, filename)
            if os.path.exists(filepath):
                with open(filepath, 'r', encoding='utf-8') as f:
                    reader = csv.DictReader(f)
                    rows = list(reader)
                    
                    files_info[filename] = {
                        'exists': True,
                        'row_count': len(rows),
                        'columns': reader.fieldnames,
                        'sample': rows[0] if rows else None
                    }
                    
                    # For routes, check for Region 6 routes
                    if filename == 'routes.txt' and rows:
                        region_6_routes = []
                        for row in rows:
                            route_id = row.get('route_id', '')
                            # Check if it's a Region 6 route (2459 prefix or known route numbers)
                            if '2459' in route_id or route_id in ['406', '410', '412', '418', '420', '422', '428', '430', '438X', '440']:
                                region_6_routes.append({
                                    'route_id': route_id,
                                    'route_short_name': row.get('route_short_name', ''),
                                    'route_long_name': row.get('route_long_name', '')
                                })
                        
                        files_info[filename]['region_6_count'] = len(region_6_routes)
                        files_info[filename]['region_6_sample'] = region_6_routes[:5]
            else:
                files_info[filename] = {'exists': False}
        
        return files_info

if __name__ == "__main__":
    fetcher = GTFSStaticFetcher()
    
    # Download GTFS data
    zip_path = fetcher.download_gtfs_static()
    
    if zip_path:
        # Extract files
        gtfs_dir = fetcher.extract_and_filter_region_6(zip_path)
        
        # Analyze files
        print("\n" + "=" * 60)
        print("GTFS FILES ANALYSIS")
        print("=" * 60)
        
        files_info = fetcher.analyze_gtfs_files(gtfs_dir)
        
        for filename, info in files_info.items():
            print(f"\n{filename}:")
            if info['exists']:
                print(f"  Rows: {info['row_count']:,}")
                print(f"  Columns: {', '.join(info['columns'][:5])}")
                if 'region_6_count' in info:
                    print(f"  Region 6 routes: {info['region_6_count']}")
                if info['sample']:
                    print(f"  Sample: {list(info['sample'].values())[:3]}")
            else:
                print("  Not found")