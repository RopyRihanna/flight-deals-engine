"""
Proxy Manager for IP Rotation

Manages a pool of proxy servers to rotate IPs and avoid bans.
Supports free and paid proxy providers.
"""

import os
import random
import time
from typing import List, Optional
from dataclasses import dataclass, field


@dataclass
class ProxyConfig:
    """Configuration for a proxy server"""
    server: str  # e.g., "http://proxy.example.com:8080"
    username: Optional[str] = None
    password: Optional[str] = None
    country: Optional[str] = None
    last_used: float = 0
    failures: int = 0
    
    @property
    def url(self) -> str:
        """Get proxy URL with auth if configured"""
        if self.username and self.password:
            # Extract protocol and host
            if '://' in self.server:
                protocol, rest = self.server.split('://', 1)
                return f"{protocol}://{self.username}:{self.password}@{rest}"
            return f"http://{self.username}:{self.password}@{self.server}"
        return self.server


class ProxyManager:
    """
    Manages proxy rotation to avoid IP bans.
    
    Usage:
        manager = ProxyManager()
        manager.add_proxy("http://proxy1.com:8080")
        manager.add_proxy("http://proxy2.com:8080")
        
        proxy = manager.get_next_proxy()  # Get rotating proxy
    """
    
    # Minimum time between using same proxy
    COOLDOWN_SECONDS = 60
    
    # Max failures before removing proxy
    MAX_FAILURES = 3
    
    def __init__(self):
        self.proxies: List[ProxyConfig] = []
        self._load_from_env()
    
    def _load_from_env(self):
        """Load proxies from environment variable"""
        # Format: PROXY_LIST="http://proxy1:8080,http://user:pass@proxy2:8080"
        proxy_list = os.getenv('PROXY_LIST', '')
        
        if proxy_list:
            for proxy in proxy_list.split(','):
                proxy = proxy.strip()
                if proxy:
                    self.add_proxy(proxy)
            
            if self.proxies:
                print(f"🔄 ProxyManager: Loaded {len(self.proxies)} proxies from env")
    
    def add_proxy(self, server: str, username: str = None, password: str = None, country: str = None):
        """Add a proxy to the pool"""
        # Check if it already contains auth
        if '@' in server and not username:
            # Parse auth from URL
            parts = server.split('@')
            auth_part = parts[0].replace('http://', '').replace('https://', '')
            if ':' in auth_part:
                username, password = auth_part.split(':', 1)
                server = parts[1]
                if not server.startswith('http'):
                    server = 'http://' + server
        
        self.proxies.append(ProxyConfig(
            server=server,
            username=username,
            password=password,
            country=country
        ))
    
    def get_next_proxy(self) -> Optional[str]:
        """Get next available proxy with rotation"""
        if not self.proxies:
            return None
        
        current_time = time.time()
        
        # Filter proxies that are available (cooldown passed, not too many failures)
        available = [
            p for p in self.proxies
            if p.failures < self.MAX_FAILURES
            and (current_time - p.last_used) >= self.COOLDOWN_SECONDS
        ]
        
        if not available:
            # All proxies on cooldown, wait or return None
            if self.proxies:
                # Return least recently used even if on cooldown
                available = sorted(self.proxies, key=lambda p: p.last_used)
                proxy = available[0]
            else:
                return None
        else:
            # Random selection from available
            proxy = random.choice(available)
        
        proxy.last_used = current_time
        return proxy.url
    
    def report_failure(self, proxy_url: str):
        """Report a proxy failure (ban, timeout, etc.)"""
        for p in self.proxies:
            if p.url == proxy_url or p.server == proxy_url:
                p.failures += 1
                print(f"⚠️ Proxy failure #{p.failures}: {p.server}")
                
                if p.failures >= self.MAX_FAILURES:
                    print(f"❌ Proxy disabled: {p.server}")
                break
    
    def report_success(self, proxy_url: str):
        """Report a successful use (resets failure counter)"""
        for p in self.proxies:
            if p.url == proxy_url or p.server == proxy_url:
                p.failures = 0
                break
    
    def get_stats(self) -> dict:
        """Get proxy pool statistics"""
        return {
            'total': len(self.proxies),
            'active': len([p for p in self.proxies if p.failures < self.MAX_FAILURES]),
            'disabled': len([p for p in self.proxies if p.failures >= self.MAX_FAILURES]),
        }
    
    @property
    def has_proxies(self) -> bool:
        """Check if any proxies are configured"""
        return len(self.proxies) > 0


# Free proxy providers (may have rate limits)
FREE_PROXY_SOURCES = """
# Free proxy services (quality varies):
# 
# 1. Bright Data Free (limited): https://brightdata.com/products/proxy-network
# 2. ProxyScrape: https://proxyscrape.com/free-proxy-list
# 3. Free-Proxy-List: https://free-proxy-list.net/
# 4. Webshare (10 free): https://www.webshare.io/
#
# Set in .env:
# PROXY_LIST="http://proxy1:8080,http://user:pass@proxy2:8080"
#
# For Google Flights, residential proxies work best.
# Datacenter proxies often get blocked.
"""


def test_proxy_manager():
    """Test proxy manager"""
    print("=" * 60)
    print("🧪 Proxy Manager Test")
    print("=" * 60)
    
    manager = ProxyManager()
    
    # Add some test proxies
    manager.add_proxy("http://proxy1.example.com:8080")
    manager.add_proxy("http://user:pass@proxy2.example.com:8080")
    
    print(f"\nStats: {manager.get_stats()}")
    
    # Get proxies
    for i in range(5):
        proxy = manager.get_next_proxy()
        print(f"Request {i+1}: {proxy}")
        time.sleep(0.1)


if __name__ == "__main__":
    test_proxy_manager()
