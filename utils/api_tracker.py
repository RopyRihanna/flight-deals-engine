"""
API Usage Tracker

Monitors API usage across all services and sends alerts when limits approach.
"""

import json
import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Optional


class APIUsageTracker:
    """Track API usage across all services"""
    
    def __init__(self, data_file: str = None):
        self.data_file = data_file or os.path.join(
            os.path.dirname(__file__), '..', 'data', 'api_usage.json'
        )
        
        # Create data directory if needed
        Path(self.data_file).parent.mkdir(parents=True, exist_ok=True)
        
        # API limits (free tiers)
        self.limits = {
            'serpapi': {'monthly': 100, 'name': 'SerpAPI (Google Flights)'},
            'aviationstack': {'monthly': 100, 'name': 'AviationStack'},
            'perplexity': {'monthly': 1000, 'name': 'Perplexity AI'},  # Approximate
        }
        
        self.usage = self._load_usage()
    
    def _load_usage(self) -> Dict:
        """Load usage data from file"""
        if os.path.exists(self.data_file):
            try:
                with open(self.data_file, 'r') as f:
                    data = json.load(f)
                    
                # Reset if new month
                stored_month = data.get('month', '')
                current_month = datetime.now().strftime('%Y-%m')
                
                if stored_month != current_month:
                    return self._new_month_data()
                    
                return data
            except:
                return self._new_month_data()
        return self._new_month_data()
    
    def _new_month_data(self) -> Dict:
        """Create new month's usage data"""
        return {
            'month': datetime.now().strftime('%Y-%m'),
            'serpapi': 0,
            'aviationstack': 0,
            'perplexity': 0,
            'history': []
        }
    
    def _save_usage(self):
        """Save usage data to file"""
        try:
            with open(self.data_file, 'w') as f:
                json.dump(self.usage, f, indent=2)
        except Exception as e:
            print(f"⚠️ Could not save usage data: {e}")
    
    def record_request(self, service: str, count: int = 1):
        """Record API request(s)"""
        if service in self.usage:
            self.usage[service] += count
            
            # Add to history
            self.usage['history'].append({
                'service': service,
                'timestamp': datetime.now().isoformat(),
                'count': count
            })
            
            # Keep history manageable
            if len(self.usage['history']) > 1000:
                self.usage['history'] = self.usage['history'][-500:]
            
            self._save_usage()
            
            # Check if approaching limit
            self._check_limits(service)
    
    def _check_limits(self, service: str):
        """Check if approaching API limits"""
        if service not in self.limits:
            return
            
        limit = self.limits[service]['monthly']
        used = self.usage.get(service, 0)
        percent = (used / limit) * 100
        
        if percent >= 100:
            print(f"🚨 ALERT: {self.limits[service]['name']} limit EXCEEDED! ({used}/{limit})")
            print(f"   Action: Create new API key immediately!")
        elif percent >= 90:
            print(f"⚠️  WARNING: {self.limits[service]['name']} at {percent:.0f}% ({used}/{limit})")
        elif percent >= 80:
            print(f"📊 Note: {self.limits[service]['name']} at {percent:.0f}% usage")
    
    def get_all_stats(self) -> Dict:
        """Get usage stats for all APIs"""
        stats = {
            'month': self.usage.get('month', ''),
            'services': {}
        }
        
        for service, info in self.limits.items():
            used = self.usage.get(service, 0)
            limit = info['monthly']
            
            stats['services'][service] = {
                'name': info['name'],
                'used': used,
                'limit': limit,
                'remaining': limit - used,
                'percent': round((used / limit) * 100, 1),
                'status': self._get_status(used, limit)
            }
        
        return stats
    
    def _get_status(self, used: int, limit: int) -> str:
        """Get status emoji based on usage"""
        percent = (used / limit) * 100
        if percent >= 100:
            return '🔴 EXCEEDED'
        elif percent >= 90:
            return '🟠 CRITICAL'
        elif percent >= 80:
            return '🟡 WARNING'
        elif percent >= 50:
            return '🟢 OK'
        else:
            return '✅ GOOD'
    
    def get_summary(self) -> str:
        """Get printable summary"""
        stats = self.get_all_stats()
        
        lines = [
            f"📊 API Usage Summary - {stats['month']}",
            "-" * 40
        ]
        
        for service, data in stats['services'].items():
            lines.append(
                f"{data['status']} {data['name']}: "
                f"{data['used']}/{data['limit']} ({data['percent']}%)"
            )
        
        return '\n'.join(lines)


# Global tracker instance
_tracker = None

def get_tracker() -> APIUsageTracker:
    """Get or create global tracker instance"""
    global _tracker
    if _tracker is None:
        _tracker = APIUsageTracker()
    return _tracker


def record_api_call(service: str, count: int = 1):
    """Convenience function to record API call"""
    get_tracker().record_request(service, count)


def get_api_stats() -> Dict:
    """Convenience function to get stats"""
    return get_tracker().get_all_stats()


def print_api_summary():
    """Print API usage summary"""
    print(get_tracker().get_summary())


if __name__ == '__main__':
    # Test the tracker
    tracker = APIUsageTracker()
    
    print("Testing API Usage Tracker\n")
    
    # Simulate some usage
    tracker.record_request('serpapi', 5)
    tracker.record_request('aviationstack', 3)
    tracker.record_request('perplexity', 10)
    
    print("\n" + tracker.get_summary())
