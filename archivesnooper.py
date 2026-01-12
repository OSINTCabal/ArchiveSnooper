#!/usr/bin/env python3
"""
Archive Snooper - Web archive and historical data retrieval tool
Searches archived versions of websites and retrieves historical information
"""

import requests
import argparse
import json
import sys
from datetime import datetime
from typing import Dict, List, Optional
from urllib.parse import quote, urlparse

class ArchiveSnooper:
    def __init__(self):
        # Wayback Machine - No API key required
        self.wayback_url = "https://web.archive.org"
        
        # Archive.today - No API key required
        self.archive_today_url = "https://archive.today"
        
        # Common Crawl - No API key required
        self.commoncrawl_url = "https://index.commoncrawl.org"
        
        self.results = {}
        
    def search_wayback(self, url: str, year: Optional[str] = None) -> Dict:
        """Search Wayback Machine for archived versions"""
        print(f"[*] Searching Wayback Machine for: {url}")
        
        try:
            # CDX Server API for getting snapshots
            cdx_url = f"{self.wayback_url}/cdx/search/cdx"
            params = {
                "url": url,
                "output": "json",
                "fl": "timestamp,original,statuscode,mimetype",
                "limit": 100
            }
            
            if year:
                params["from"] = f"{year}0101"
                params["to"] = f"{year}1231"
            
            response = requests.get(cdx_url, params=params, timeout=15)
            
            if response.status_code == 200:
                data = response.json()
                
                # Skip header row
                if data and len(data) > 1:
                    snapshots = []
                    for row in data[1:]:  # Skip header
                        timestamp, original, status, mimetype = row
                        snapshots.append({
                            "timestamp": timestamp,
                            "url": original,
                            "status_code": status,
                            "mime_type": mimetype,
                            "archive_url": f"{self.wayback_url}/web/{timestamp}/{original}"
                        })
                    
                    return {
                        "url": url,
                        "snapshots_found": len(snapshots),
                        "snapshots": snapshots,
                        "first_capture": snapshots[0]["timestamp"] if snapshots else None,
                        "last_capture": snapshots[-1]["timestamp"] if snapshots else None
                    }
                else:
                    return {
                        "url": url,
                        "snapshots_found": 0,
                        "status": "No snapshots found"
                    }
            else:
                return {"error": f"Wayback API error: {response.status_code}"}
        except Exception as e:
            return {"error": str(e)}
    
    def get_wayback_availability(self, url: str) -> Dict:
        """Get availability information from Wayback Machine"""
        print(f"[*] Checking Wayback availability for: {url}")
        
        try:
            api_url = f"{self.wayback_url}/wayback/available"
            params = {"url": url}
            
            response = requests.get(api_url, params=params, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                
                if data.get("archived_snapshots"):
                    closest = data["archived_snapshots"].get("closest", {})
                    if closest:
                        return {
                            "url": url,
                            "available": True,
                            "closest_snapshot": {
                                "timestamp": closest.get("timestamp"),
                                "archive_url": closest.get("url"),
                                "status": closest.get("status")
                            }
                        }
                
                return {
                    "url": url,
                    "available": False,
                    "status": "No archived versions found"
                }
            else:
                return {"error": f"Wayback availability API error: {response.status_code}"}
        except Exception as e:
            return {"error": str(e)}
    
    def search_archive_today(self, url: str) -> Dict:
        """Search Archive.today for archived versions"""
        print(f"[*] Searching Archive.today for: {url}")
        
        try:
            # Archive.today search endpoint
            api_url = f"{self.archive_today_url}/timemap/json/{url}"
            
            response = requests.get(api_url, timeout=15)
            
            if response.status_code == 200:
                try:
                    data = response.json()
                    
                    # Archive.today returns array of [timestamp, url]
                    snapshots = []
                    for item in data:
                        if len(item) >= 2:
                            snapshots.append({
                                "timestamp": item[0],
                                "archive_url": item[1]
                            })
                    
                    return {
                        "url": url,
                        "snapshots_found": len(snapshots),
                        "snapshots": snapshots[:50],  # Limit output
                        "first_capture": snapshots[0]["timestamp"] if snapshots else None,
                        "last_capture": snapshots[-1]["timestamp"] if snapshots else None
                    }
                except json.JSONDecodeError:
                    return {
                        "url": url,
                        "snapshots_found": 0,
                        "status": "No snapshots found or invalid response"
                    }
            elif response.status_code == 404:
                return {
                    "url": url,
                    "snapshots_found": 0,
                    "status": "No snapshots found"
                }
            else:
                return {"error": f"Archive.today API error: {response.status_code}"}
        except Exception as e:
            return {"error": str(e)}
    
    def search_commoncrawl(self, url: str) -> Dict:
        """Search Common Crawl index for URL"""
        print(f"[*] Searching Common Crawl for: {url}")
        
        try:
            # Get list of available indexes
            index_url = "https://index.commoncrawl.org/collinfo.json"
            index_response = requests.get(index_url, timeout=10)
            
            if index_response.status_code != 200:
                return {"error": "Failed to get Common Crawl indexes"}
            
            indexes = index_response.json()
            
            # Use the most recent index
            if not indexes:
                return {"error": "No Common Crawl indexes available"}
            
            latest_index = indexes[0]["cdx-api"]
            
            # Search in the latest index
            search_url = latest_index
            params = {
                "url": url,
                "output": "json"
            }
            
            response = requests.get(search_url, params=params, timeout=15)
            
            if response.status_code == 200:
                results = []
                for line in response.text.strip().split('\n'):
                    if line:
                        try:
                            data = json.loads(line)
                            results.append({
                                "timestamp": data.get("timestamp"),
                                "url": data.get("url"),
                                "mime_type": data.get("mime"),
                                "status": data.get("status"),
                                "filename": data.get("filename"),
                                "offset": data.get("offset"),
                                "length": data.get("length")
                            })
                        except json.JSONDecodeError:
                            continue
                
                return {
                    "url": url,
                    "crawls_found": len(results),
                    "crawls": results[:20],  # Limit output
                    "index_used": indexes[0]["id"]
                }
            else:
                return {"error": f"Common Crawl API error: {response.status_code}"}
        except Exception as e:
            return {"error": str(e)}
    
    def get_url_timeline(self, url: str) -> Dict:
        """Get a timeline of all captures across archives"""
        print(f"[*] Building timeline for: {url}")
        
        timeline = {
            "url": url,
            "archives": {}
        }
        
        # Wayback Machine
        wayback_data = self.search_wayback(url)
        if "error" not in wayback_data:
            timeline["archives"]["wayback_machine"] = {
                "snapshots": wayback_data.get("snapshots_found", 0),
                "first": wayback_data.get("first_capture"),
                "last": wayback_data.get("last_capture")
            }
        
        # Archive.today
        archive_today_data = self.search_archive_today(url)
        if "error" not in archive_today_data:
            timeline["archives"]["archive_today"] = {
                "snapshots": archive_today_data.get("snapshots_found", 0),
                "first": archive_today_data.get("first_capture"),
                "last": archive_today_data.get("last_capture")
            }
        
        return timeline
    
    def run_investigation(self, url: str, search_types: List[str], year: Optional[str] = None) -> Dict:
        """Run all enabled searches on the URL"""
        print(f"\n[+] Starting archive investigation on: {url}")
        print(f"[+] Timestamp: {datetime.now().isoformat()}\n")
        
        results = {
            "url": url,
            "timestamp": datetime.now().isoformat(),
            "archives": {}
        }
        
        if "wayback" in search_types:
            results["archives"]["wayback_machine"] = self.search_wayback(url, year)
            results["archives"]["wayback_availability"] = self.get_wayback_availability(url)
        
        if "archive_today" in search_types:
            results["archives"]["archive_today"] = self.search_archive_today(url)
        
        if "commoncrawl" in search_types:
            results["archives"]["common_crawl"] = self.search_commoncrawl(url)
        
        if "timeline" in search_types:
            results["timeline"] = self.get_url_timeline(url)
        
        return results
    
    def save_results(self, results: Dict, output_file: str):
        """Save results to JSON file"""
        with open(output_file, 'w') as f:
            json.dump(results, f, indent=2)
        print(f"\n[+] Results saved to: {output_file}")
    
    def print_results(self, results: Dict):
        """Print results to console"""
        print("\n" + "="*60)
        print("ARCHIVE INVESTIGATION RESULTS")
        print("="*60)
        print(f"URL: {results['url']}")
        print(f"Timestamp: {results['timestamp']}")
        print("="*60)
        
        for archive_name, data in results.get('archives', {}).items():
            print(f"\n[{archive_name.upper().replace('_', ' ')}]")
            
            if "error" in data:
                print(f"  Error: {data['error']}")
            else:
                snapshots_count = data.get('snapshots_found', data.get('crawls_found', 0))
                print(f"  Captures found: {snapshots_count}")
                
                if data.get('first_capture'):
                    print(f"  First capture: {data['first_capture']}")
                if data.get('last_capture'):
                    print(f"  Last capture: {data['last_capture']}")
                
                # Show first few snapshots
                snapshots = data.get('snapshots', data.get('crawls', []))
                if snapshots and len(snapshots) > 0:
                    print(f"\n  Recent captures:")
                    for snap in snapshots[:5]:
                        timestamp = snap.get('timestamp', 'Unknown')
                        archive_url = snap.get('archive_url', snap.get('url', 'N/A'))
                        print(f"    - {timestamp}: {archive_url}")
        
        if 'timeline' in results:
            print(f"\n[TIMELINE SUMMARY]")
            for archive, info in results['timeline'].get('archives', {}).items():
                print(f"  {archive}: {info.get('snapshots', 0)} snapshots")
        
        print("\n" + "="*60)

def main():
    parser = argparse.ArgumentParser(
        description="Archive Snooper - Web archive and historical data retrieval tool",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument("url", help="Target URL to search in archives")
    parser.add_argument(
        "-a", "--archives",
        nargs="+",
        choices=["wayback", "archive_today", "commoncrawl", "timeline", "all"],
        default=["all"],
        help="Archives to search (default: all)"
    )
    parser.add_argument(
        "-y", "--year",
        help="Filter Wayback results by year (e.g., 2020)"
    )
    parser.add_argument(
        "-o", "--output",
        help="Output file for JSON results"
    )
    
    args = parser.parse_args()
    
    # Determine which archives to search
    if "all" in args.archives:
        search_types = ["wayback", "archive_today", "commoncrawl"]
    else:
        search_types = args.archives
    
    # Run investigation
    snooper = ArchiveSnooper()
    results = snooper.run_investigation(args.url, search_types, args.year)
    
    # Print results
    snooper.print_results(results)
    
    # Save if output file specified
    if args.output:
        snooper.save_results(results, args.output)

if __name__ == "__main__":
    main()
