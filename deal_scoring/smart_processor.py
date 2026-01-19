
import os
from typing import List, Dict, Any
from datetime import datetime
from collections import defaultdict

from data.airports import get_country_name, get_continent
from brain.perplexity import PerplexityAI

class SmartDealProcessor:
    """
    Hybrid Decision Engine with Tiered Pricing (World Coverage).
    Classifies deals into HOT, WARM, COLD categories based on regional tiers.
    """
    
    # =========================
    # TIER CONFIGURATION
    # =========================
    TIER_CONFIG = {
        1: {'name': 'Tania Europa', 'floor': 150, 'ceiling': 400},
        2: {'name': 'Wakacyjna Europa', 'floor': 350, 'ceiling': 800},
        3: {'name': 'Egzotyka / Long Haul', 'floor': 1800, 'ceiling': 2800},
        4: {'name': 'Fallback World', 'floor': 0, 'ceiling': 99999} # Forces AI check
    }

    # Country -> Tier Mapping
    COUNTRY_TO_TIER = {
        # Tier 1: Low-Cost Zone
        'Włochy': 1, 'Wielka Brytania': 1, 'Norwegia': 1, 
        'Belgia': 1, 'Szwecja': 1, 'Niemcy': 1, 'Francja': 1,
        'Dania': 1, 'Irlandia': 1,

        # Tier 2: Holiday Zone
        'Hiszpania': 2, 'Grecja': 2, 'Chorwacja': 2, 
        'Malta': 2, 'Cypr': 2, 'Portugalia': 2, 'Turcja': 2,
        'Bułgaria': 2, 'Albania': 2, 'Czarnogóra': 2,
        
        # Tier 3: Exotic / Long Haul
        'Tajlandia': 3, 'USA': 3, 'Wietnam': 3, 
        'Japonia': 3, 'Meksyk': 3, 'Zjednoczone Emiraty Arabskie': 3,
        'ZEA': 3, 'Dominikana': 3, 'Tanzania': 3
    }

    def __init__(self):
        self.perplexity = PerplexityAI() # API key loaded from env

    def process_deals(self, deals: List[Any]) -> Dict[str, Dict[str, List[Dict]]]:
        """
        Process a list of deals and group them by Country -> Status.
        """
        grouped_results = defaultdict(lambda: {"HOT": [], "WARM": [], "COLD": []})
        
        print(f"🤖 Smart Processing {len(deals)} deals (Tiered Hybrid Engine)...")

        for deal in deals:
            deal_data = self._normalize_deal(deal)
            
            # Context
            destination = deal_data.get('destination', '')
            country = get_country_name(destination)
            continent = deal_data.get('continent', 'Europa') # Fallback if not resolved
            
            # Metadata
            deal_data['duration_days'] = self._calculate_duration(deal_data)
            deal_data['trip_type'] = self._get_trip_type(deal_data['duration_days'])
            deal_data['country'] = country

            # Determine Tier & Limits
            limit_config = self._get_price_limits(country, destination)
            floor, ceiling = limit_config['floor'], limit_config['ceiling']
            tier_name = limit_config['name']

            # Score
            status, reason = self._score_deal(deal_data, floor, ceiling)
            
            # Enrich Reason with Tier info
            reason = f"[{tier_name}] {reason}"

            # Add metadata
            deal_data['smart_score'] = status
            deal_data['score_reason'] = reason
            deal_data['tier_info'] = limit_config
            
            # Group
            grouped_results[country][status].append(deal_data)
            
        return dict(grouped_results)

    def _get_price_limits(self, country: str, airport_code: str) -> Dict:
        """Resolve pricing tier for the country/airport"""
        
        # 1. Direct Country Match
        if country in self.COUNTRY_TO_TIER:
            tier_id = self.COUNTRY_TO_TIER[country]
            return self.TIER_CONFIG[tier_id]

        # 2. Regional Fallback (based on Continent logic implicitly)
        # We can use get_continent from data.airports if available
        try:
            continent = get_continent(airport_code)
        except:
            continent = "Europa"

        if continent == "Europa":
            # Fallback for Europe -> Tier 2 (Holiday Zone like) or Tier 1?
            # User suggested: "Dla Europy... Limit jak Tier 2"
            return self.TIER_CONFIG[2]
        
        if continent in ["Azja", "Ameryka Północna", "Ameryka Południowa", "Afryka", "Australia"]:
            # Fallback for World -> Tier 3
            return self.TIER_CONFIG[3]

        # 3. Fail Safe -> Force WARM (AI Scan)
        return self.TIER_CONFIG[4]

    def _score_deal(self, deal: Dict, floor: float, ceiling: float) -> (str, str):
        """
        3-Tier Logic:
        1. Fast Pass (HOT) if price < floor
        2. Rejection (COLD) if price > ceiling
        3. Grey Zone (AI Consult) if floor <= price <= ceiling
        """
        price = deal.get('price', 0)
        
        # 1. Fast Pass (HOT)
        if price < floor:
            return "HOT", f"Fast Pass: {price} < {floor} PLN"
        
        # 2. Rejection (COLD)
        if price > ceiling:
            return "COLD", f"Ceiling Hit: {price} > {ceiling} PLN"
        
        # 3. Grey Zone (AI)
        return self._consult_perplexity(deal, floor, ceiling)

    def _consult_perplexity(self, deal: Dict, floor: float, ceiling: float) -> (str, str):
        """Ask AI to classify Grey Zone deal"""
        if floor == 0 and ceiling >= 99999:
             zone_msg = "Unknown Tier"
        else:
             zone_msg = f"{floor}-{ceiling}"

        dest = deal.get('destination_city', deal.get('destination'))
        price = deal.get('price')
        date = deal.get('departure_date', 'future')
        origin = deal.get('origin', 'Warsaw')
        
        print(f"   🧠 Consulting AI (Grey Zone {zone_msg}): {dest} ({price} PLN)...")
        
        result = self.perplexity.analyze_deal_context(dest, price, date, origin)
        verdict = result['verdict'] # HOT, WARM, COLD
        reason = result['reason']
        
        return verdict, f"AI Verdict: {reason}"

    def _normalize_deal(self, deal: Any) -> Dict:
        """Convert UnifiedDeal object or dict to dict"""
        if hasattr(deal, '__dict__'):
             d = deal.__dict__.copy()
        else:
             d = dict(deal)
        
        if 'destination_city' not in d:
             from data.airports import get_city_name
             d['destination_city'] = get_city_name(d['destination'])
             
        return d

    def _calculate_duration(self, deal: Dict) -> int:
        """Calculate trip duration in days"""
        try:
            dep = datetime.strptime(deal.get('departure_date', ''), "%Y-%m-%d")
            ret = datetime.strptime(deal.get('return_date', ''), "%Y-%m-%d")
            return (ret - dep).days
        except:
            return 0

    def _get_trip_type(self, days: int) -> str:
        """Classify trip duration"""
        if days <= 0: return "Unknown"
        if days <= 4: return "City Break"
        if days <= 8: return "Tydzień"
        return "Długi Wyjazd"
