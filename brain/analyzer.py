"""
Brain Module - The Intelligence Layer

This module contains the logic for:
1. Analyzing if a price is a "deal" (30% below historical average)
2. NLP parsing of natural language queries using OpenAI
3. Decision-making logic
"""

import os
from typing import Dict, Optional
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()


class DealEngine:
    """Analyzes prices to determine if they constitute a deal"""
    
    DEAL_THRESHOLD = 0.70  # 30% discount = price is 70% of average
    
    @staticmethod
    def is_deal(current_price: float, historical_average: Optional[float]) -> bool:
        """
        Determine if a price is a deal
        
        Args:
            current_price: Current price found
            historical_average: Average price over last 90 days
            
        Returns:
            True if it's a deal (30%+ discount), False otherwise
        """
        if historical_average is None or historical_average == 0:
            # No historical data - can't determine if it's a deal
            return False
        
        # Check if current price is 30% or more below average
        return current_price <= (historical_average * DealEngine.DEAL_THRESHOLD)
    
    @staticmethod
    def calculate_discount_percentage(
        current_price: float,
        historical_average: float
    ) -> float:
        """
        Calculate discount percentage
        
        Returns:
            Discount percentage (e.g., 35.5 for 35.5% off)
        """
        if historical_average == 0:
            return 0.0
        return ((historical_average - current_price) / historical_average) * 100


class NLPParser:
    """Natural Language Parser using OpenAI GPT-4"""
    
    def __init__(self):
        """Initialize Perplexity client (OpenAI-compatible)"""
        api_key = os.getenv('PERPLEXITY_API_KEY') or os.getenv('OPENAI_API_KEY')
        if not api_key:
            raise ValueError("PERPLEXITY_API_KEY or OPENAI_API_KEY not found in environment variables")
        
        # Perplexity uses OpenAI-compatible API
        self.client = OpenAI(
            api_key=api_key,
            base_url="https://api.perplexity.ai"
        )
        self.model = "sonar"  # Perplexity's default model
    
    def parse_query(self, user_query: str) -> Dict:
        """
        Parse a natural language query into structured search parameters
        
        Args:
            user_query: Natural language string like 
                       "Somewhere warm and cheap for a long weekend in May"
            
        Returns:
            Dictionary with structured parameters:
            {
                "month": "May",
                "duration_days": 3,
                "tags": ["warm", "beach"],
                "max_price": 150,
                "origin": None,
                "destination": None
            }
        """
        system_prompt = """You are a flight search assistant. Parse user queries into structured JSON.

Output format:
{
    "origin": "IATA code or null",
    "destination": "IATA code or null", 
    "date_out": "YYYY-MM-DD or null",
    "date_in": "YYYY-MM-DD or null",
    "month": "month name or null",
    "duration_days": number or null,
    "max_price": number or null,
    "tags": ["tag1", "tag2"],
    "flexible_dates": boolean
}

Tags can include: "warm", "beach", "city", "mountains", "cheap", etc.
If user says "long weekend" assume 3-4 days.
If user says "warm" or "beach" infer warm destinations.
Return null for unknown values."""

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_query}
                ],
                temperature=0.3
            )
            
            import json
            # Try to extract JSON from the response text
            content = response.choices[0].message.content
            
            # Try to parse as JSON
            try:
                result = json.loads(content)
                return result
            except json.JSONDecodeError:
                # If not valid JSON, try to extract JSON block from markdown
                if '```json' in content:
                    json_start = content.find('```json') + 7
                    json_end = content.find('```', json_start)
                    json_str = content[json_start:json_end].strip()
                    result = json.loads(json_str)
                    return result
                else:
                    print(f"Could not parse JSON from response: {content[:200]}")
                    return {}
            
        except Exception as e:
            print(f"Error parsing query with Perplexity: {e}")
            return {}


if __name__ == '__main__':
    # Test Deal Engine
    print("=== Testing Deal Engine ===")
    engine = DealEngine()
    
    current = 90.0
    average = 250.0
    
    is_deal = engine.is_deal(current, average)
    discount = engine.calculate_discount_percentage(current, average)
    
    print(f"Current: {current} PLN, Average: {average} PLN")
    print(f"Is Deal: {is_deal}")
    print(f"Discount: {discount:.1f}%")
    
    # Test NLP Parser (requires OPENAI_API_KEY)
    print("\n=== Testing NLP Parser ===")
    try:
        parser = NLPParser()
        query = "Chcę gdzieś ciepło i tanio na długi weekend w maju"
        result = parser.parse_query(query)
        print(f"Query: {query}")
        print(f"Parsed: {result}")
    except ValueError as e:
        print(f"Skipping NLP test: {e}")
