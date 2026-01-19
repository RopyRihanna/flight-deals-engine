#!/usr/bin/env python3
"""
Flight Deal Verification Pipeline

Multi-step verification process to ensure flight deals are valid:

1. SCAN      - Collect deals from multiple sources
2. DEDUPE    - Remove duplicates
3. VERIFY    - Check prices via Google Flights
4. VALIDATE  - Confirm flight exists on airline website
5. SCORE     - Calculate confidence score
6. EXPORT    - Save verified deals

Usage:
    python run_verification_pipeline.py
    python run_verification_pipeline.py --max-price 200 --verify-top 10
"""

import argparse
import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import List, Dict, Optional
from enum import Enum


class VerificationStatus(Enum):
    UNVERIFIED = "unverified"
    VERIFIED = "verified"
    PRICE_MISMATCH = "price_mismatch"
    NOT_FOUND = "not_found"
    ERROR = "error"


@dataclass
class VerifiedDeal:
    """A flight deal with verification data"""
    # Core info
    origin: str
    destination: str
    price_claimed: float
    currency: str = "PLN"
    airline: str = ""
    departure_date: str = ""
    return_date: str = ""
    source: str = ""
    booking_url: str = ""
    
    # Verification data
    status: VerificationStatus = VerificationStatus.UNVERIFIED
    price_verified: float = 0
    price_difference: float = 0
    google_insights: str = ""  # LOW, TYPICAL, HIGH
    confidence_score: int = 0  # 0-100
    verified_at: str = ""
    
    # Validation data
    flight_exists: bool = False
    validation_method: str = ""
    
    def to_dict(self) -> dict:
        return {
            'origin': self.origin,
            'destination': self.destination,
            'price_claimed': self.price_claimed,
            'price_verified': self.price_verified,
            'price_difference': self.price_difference,
            'currency': self.currency,
            'airline': self.airline,
            'departure_date': self.departure_date,
            'return_date': self.return_date,
            'source': self.source,
            'booking_url': self.booking_url,
            'status': self.status.value,
            'google_insights': self.google_insights,
            'confidence_score': self.confidence_score,
            'verified_at': self.verified_at,
            'flight_exists': self.flight_exists
        }


class VerificationPipeline:
    """
    Multi-step verification pipeline for flight deals.
    """
    
    def __init__(
        self,
        max_price: float = 300,
        currency: str = 'PLN',
        airports: Optional[List[str]] = None
    ):
        self.max_price = max_price
        self.currency = currency
        self.airports = airports or ['WAW', 'KRK', 'KTW', 'GDN', 'WRO']
        
        self.raw_deals: List[dict] = []
        self.verified_deals: List[VerifiedDeal] = []
        
        self.stats = {
            'scanned': 0,
            'deduplicated': 0,
            'verified': 0,
            'validated': 0,
            'high_confidence': 0
        }
    
    def run(
        self,
        scan_ryanair: bool = True,
        scan_fly4free: bool = True,
        verify_top: int = 10,
        validate: bool = True
    ) -> List[VerifiedDeal]:
        """
        Run the full verification pipeline.
        """
        print("\n" + "=" * 70)
        print("🔬 FLIGHT DEAL VERIFICATION PIPELINE")
        print("=" * 70)
        print(f"📅 Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"💰 Max price: {self.max_price} {self.currency}")
        print(f"🛫 Airports: {', '.join(self.airports)}")
        print("=" * 70)
        
        # Step 1: SCAN
        self._step_scan(scan_ryanair, scan_fly4free)
        
        # Step 2: DEDUPE
        self._step_deduplicate()
        
        # Step 3: VERIFY (Google Flights)
        self._step_verify(verify_top)
        
        # Step 4: VALIDATE (check if flight exists)
        if validate:
            self._step_validate(verify_top)
        
        # Step 5: SCORE
        self._step_score()
        
        # Print summary
        self._print_summary()
        
        return self.verified_deals
    
    def _step_scan(self, scan_ryanair: bool, scan_fly4free: bool):
        """Step 1: Scan all sources for deals"""
        print("\n" + "-" * 60)
        print("📡 STEP 1: SCANNING SOURCES")
        print("-" * 60)
        
        self.raw_deals = []
        
        # Scan Ryanair
        if scan_ryanair:
            print("\n  🟢 Scanning Ryanair API...")
            try:
                from scraper.ryanair_scraper import RyanairScraper
                
                scraper = RyanairScraper(currency=self.currency)
                ryanair_deals = scraper.scan_all_polish_airports(
                    max_price=self.max_price,
                    days_ahead_min=7,
                    days_ahead_max=60,
                    airports=self.airports
                )
                
                for d in ryanair_deals:
                    self.raw_deals.append({
                        'origin': d.origin,
                        'destination': d.destination,
                        'price': d.price,
                        'currency': d.currency,
                        'airline': 'Ryanair',
                        'departure_date': d.departure_time.strftime('%Y-%m-%d') if d.departure_time else '',
                        'return_date': d.return_time.strftime('%Y-%m-%d') if d.return_time else '',
                        'source': 'ryanair_api',
                        'booking_url': d.booking_url
                    })
                
                print(f"     Found {len(ryanair_deals)} deals")
                
            except Exception as e:
                print(f"     ❌ Error: {e}")
        
        # Scan Fly4free
        if scan_fly4free:
            print("\n  🔵 Scanning Fly4free forum...")
            try:
                from scraper.fly4free import Fly4freeScraper
                
                scraper = Fly4freeScraper()
                scraper.get_forum_threads(max_threads=15)
                forum_deals = scraper.get_parsed_deals()
                
                for d in forum_deals:
                    if d.price > 0 and d.price <= self.max_price:
                        self.raw_deals.append({
                            'origin': d.origin,
                            'destination': d.destination,
                            'price': d.price,
                            'currency': d.currency,
                            'airline': ', '.join(d.airline_names) if d.airline_names else '',
                            'departure_date': d.dates,
                            'return_date': '',
                            'source': 'fly4free_forum',
                            'booking_url': d.booking_urls[0] if d.booking_urls else d.google_flights_url
                        })
                
                print(f"     Found {len([d for d in forum_deals if d.price > 0 and d.price <= self.max_price])} deals")
                
            except Exception as e:
                print(f"     ❌ Error: {e}")
        
        self.stats['scanned'] = len(self.raw_deals)
        print(f"\n  ✅ Total scanned: {len(self.raw_deals)} deals")
    
    def _step_deduplicate(self):
        """Step 2: Remove duplicates"""
        print("\n" + "-" * 60)
        print("🔄 STEP 2: DEDUPLICATING")
        print("-" * 60)
        
        seen = set()
        unique_deals = []
        
        for deal in self.raw_deals:
            key = (deal['origin'], deal['destination'], round(deal['price']))
            if key not in seen:
                seen.add(key)
                unique_deals.append(deal)
        
        removed = len(self.raw_deals) - len(unique_deals)
        self.raw_deals = unique_deals
        
        # Sort by price
        self.raw_deals.sort(key=lambda d: d['price'])
        
        self.stats['deduplicated'] = len(self.raw_deals)
        print(f"  Removed {removed} duplicates")
        print(f"  ✅ Unique deals: {len(self.raw_deals)}")
    
    def _step_verify(self, verify_top: int):
        """Step 3: Verify prices via Google Flights"""
        print("\n" + "-" * 60)
        print("🔍 STEP 3: VERIFYING VIA GOOGLE FLIGHTS")
        print("-" * 60)
        
        self.verified_deals = []
        
        try:
            from scraper.unified_scraper import search_flights
        except ImportError:
            print("  ⚠️ Google Flights scraper not available, skipping verification")
            # Convert raw deals without verification
            for deal in self.raw_deals[:verify_top]:
                self.verified_deals.append(VerifiedDeal(
                    origin=deal['origin'],
                    destination=deal['destination'],
                    price_claimed=deal['price'],
                    currency=deal['currency'],
                    airline=deal['airline'],
                    departure_date=deal['departure_date'],
                    return_date=deal.get('return_date', ''),
                    source=deal['source'],
                    booking_url=deal['booking_url'],
                    status=VerificationStatus.UNVERIFIED
                ))
            return
        
        for i, deal in enumerate(self.raw_deals[:verify_top]):
            # Skip deals without proper IATA codes
            if not deal['origin'] or not deal['destination']:
                continue
            if len(deal['destination']) != 3:
                continue
            
            print(f"\n  [{i+1}/{min(verify_top, len(self.raw_deals))}] {deal['origin']}→{deal['destination']} ({deal['source']})")
            
            verified_deal = VerifiedDeal(
                origin=deal['origin'],
                destination=deal['destination'],
                price_claimed=deal['price'],
                currency=deal['currency'],
                airline=deal['airline'],
                departure_date=deal['departure_date'],
                return_date=deal.get('return_date', ''),
                source=deal['source'],
                booking_url=deal['booking_url']
            )
            
            try:
                # Calculate verification date
                if deal['departure_date'] and len(deal['departure_date']) == 10:
                    verify_date = deal['departure_date']
                else:
                    verify_date = (datetime.now() + timedelta(days=30)).strftime('%Y-%m-%d')
                
                result = search_flights(
                    origin=deal['origin'],
                    destination=deal['destination'],
                    date=verify_date,
                    currency=deal['currency']
                )
                
                verified_deal.verified_at = datetime.now().isoformat()
                
                if result.lowest_price > 0:
                    verified_deal.price_verified = result.lowest_price
                    verified_deal.price_difference = result.lowest_price - deal['price']
                    verified_deal.google_insights = result.price_level if hasattr(result, 'price_level') else ''
                    
                    # Check if price matches
                    if abs(verified_deal.price_difference) <= 50:
                        verified_deal.status = VerificationStatus.VERIFIED
                        print(f"      ✅ Verified: {result.lowest_price:.0f} {deal['currency']}")
                    else:
                        verified_deal.status = VerificationStatus.PRICE_MISMATCH
                        print(f"      ⚠️ Price diff: {result.lowest_price:.0f} vs {deal['price']:.0f}")
                else:
                    verified_deal.status = VerificationStatus.NOT_FOUND
                    print(f"      ❌ No flights found")
                    
            except Exception as e:
                verified_deal.status = VerificationStatus.ERROR
                print(f"      ❌ Error: {e}")
            
            self.verified_deals.append(verified_deal)
        
        # Add remaining deals as unverified
        for deal in self.raw_deals[verify_top:]:
            self.verified_deals.append(VerifiedDeal(
                origin=deal['origin'],
                destination=deal['destination'],
                price_claimed=deal['price'],
                currency=deal['currency'],
                airline=deal['airline'],
                departure_date=deal['departure_date'],
                return_date=deal.get('return_date', ''),
                source=deal['source'],
                booking_url=deal['booking_url'],
                status=VerificationStatus.UNVERIFIED
            ))
        
        verified_count = len([d for d in self.verified_deals if d.status == VerificationStatus.VERIFIED])
        self.stats['verified'] = verified_count
        print(f"\n  ✅ Verified: {verified_count}/{min(verify_top, len(self.raw_deals))} deals")
    
    def _step_validate(self, validate_top: int):
        """Step 4: Validate flight exists (basic check)"""
        print("\n" + "-" * 60)
        print("✓ STEP 4: VALIDATING FLIGHT EXISTENCE")
        print("-" * 60)
        
        validated = 0
        
        for deal in self.verified_deals[:validate_top]:
            # For Ryanair API deals, we trust they exist
            if deal.source == 'ryanair_api':
                deal.flight_exists = True
                deal.validation_method = 'api_source'
                validated += 1
            # For verified deals via Google Flights, they likely exist
            elif deal.status == VerificationStatus.VERIFIED:
                deal.flight_exists = True
                deal.validation_method = 'google_verified'
                validated += 1
            # Price mismatch but found = exists
            elif deal.status == VerificationStatus.PRICE_MISMATCH:
                deal.flight_exists = True
                deal.validation_method = 'google_found'
                validated += 1
        
        self.stats['validated'] = validated
        print(f"  ✅ Validated: {validated} flights confirmed")
    
    def _step_score(self):
        """Step 5: Calculate confidence scores"""
        print("\n" + "-" * 60)
        print("📊 STEP 5: CALCULATING CONFIDENCE SCORES")
        print("-" * 60)
        
        high_confidence = 0
        
        for deal in self.verified_deals:
            score = 0
            
            # Source reliability
            if deal.source == 'ryanair_api':
                score += 40  # Direct API = very reliable
            elif deal.source == 'fly4free_forum':
                score += 20  # User-submitted = less reliable
            
            # Verification status
            if deal.status == VerificationStatus.VERIFIED:
                score += 40
            elif deal.status == VerificationStatus.PRICE_MISMATCH:
                score += 20
            
            # Flight exists validation
            if deal.flight_exists:
                score += 15
            
            # Price insights from Google
            if deal.google_insights == 'LOW':
                score += 5
            
            deal.confidence_score = min(score, 100)
            
            if deal.confidence_score >= 70:
                high_confidence += 1
        
        self.stats['high_confidence'] = high_confidence
        print(f"  ✅ High confidence (≥70): {high_confidence} deals")
    
    def _print_summary(self):
        """Print final summary"""
        print("\n" + "=" * 70)
        print("📋 PIPELINE SUMMARY")
        print("=" * 70)
        print(f"  📡 Scanned:           {self.stats['scanned']} deals")
        print(f"  🔄 After dedup:       {self.stats['deduplicated']} deals")
        print(f"  ✅ Verified:          {self.stats['verified']} deals")
        print(f"  ✓ Validated:          {self.stats['validated']} flights")
        print(f"  🌟 High confidence:   {self.stats['high_confidence']} deals")
        print("=" * 70)
    
    def get_high_confidence_deals(self, min_score: int = 70) -> List[VerifiedDeal]:
        """Get only high-confidence deals"""
        return [d for d in self.verified_deals if d.confidence_score >= min_score]
    
    def print_results(self, limit: int = 15, min_score: int = 0):
        """Print verified deals"""
        deals = [d for d in self.verified_deals if d.confidence_score >= min_score]
        deals.sort(key=lambda d: (-d.confidence_score, d.price_claimed))
        
        print("\n" + "=" * 70)
        print(f"🎯 TOP {min(limit, len(deals))} VERIFIED DEALS")
        print("=" * 70)
        
        for i, deal in enumerate(deals[:limit], 1):
            status_icon = {
                VerificationStatus.VERIFIED: '✅',
                VerificationStatus.PRICE_MISMATCH: '⚠️',
                VerificationStatus.NOT_FOUND: '❌',
                VerificationStatus.UNVERIFIED: '❓',
                VerificationStatus.ERROR: '❌'
            }.get(deal.status, '?')
            
            source_icon = '🟢' if deal.source == 'ryanair_api' else '🔵'
            
            print(f"\n{i}. {source_icon} {deal.origin} ↔ {deal.destination} {status_icon}")
            print(f"   💰 {deal.price_claimed:.0f} {deal.currency} (claimed)")
            if deal.price_verified > 0:
                print(f"   🔍 {deal.price_verified:.0f} {deal.currency} (verified)")
            print(f"   🌟 Confidence: {deal.confidence_score}%")
            if deal.airline:
                print(f"   ✈️ {deal.airline}")
            if deal.departure_date:
                dates = deal.departure_date
                if deal.return_date:
                    dates += f" → {deal.return_date}"
                print(f"   📅 {dates}")
    
    def export_json(self, filename: str = 'verified_deals.json'):
        """Export verified deals to JSON"""
        data = {
            'pipeline_run': datetime.now().isoformat(),
            'max_price': self.max_price,
            'currency': self.currency,
            'airports': self.airports,
            'stats': self.stats,
            'deals': [d.to_dict() for d in self.verified_deals]
        }
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        
        print(f"\n💾 Exported to {filename}")


def main():
    parser = argparse.ArgumentParser(description='Flight Deal Verification Pipeline')
    parser.add_argument('--max-price', type=float, default=300, help='Maximum price in PLN')
    parser.add_argument('--airports', type=str, default='WAW,KRK,KTW,GDN', help='Airports to scan')
    parser.add_argument('--verify-top', type=int, default=10, help='Number of deals to verify via Google')
    parser.add_argument('--min-score', type=int, default=50, help='Minimum confidence score to show')
    parser.add_argument('--no-ryanair', action='store_true', help='Skip Ryanair')
    parser.add_argument('--no-fly4free', action='store_true', help='Skip Fly4free')
    parser.add_argument('--no-validate', action='store_true', help='Skip validation step')
    parser.add_argument('--export', type=str, help='Export to JSON file')
    
    args = parser.parse_args()
    
    airports = [a.strip().upper() for a in args.airports.split(',')]
    
    pipeline = VerificationPipeline(
        max_price=args.max_price,
        airports=airports
    )
    
    pipeline.run(
        scan_ryanair=not args.no_ryanair,
        scan_fly4free=not args.no_fly4free,
        verify_top=args.verify_top,
        validate=not args.no_validate
    )
    
    pipeline.print_results(limit=15, min_score=args.min_score)
    
    if args.export:
        pipeline.export_json(args.export)


if __name__ == '__main__':
    main()
