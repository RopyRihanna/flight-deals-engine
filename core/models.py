"""
Data Models for Pearl Hunter

Dataclasses for type-safe flight and deal handling.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, List, Dict
from enum import Enum


class FlightType(Enum):
    """Type of flight"""
    ONE_WAY = "one_way"
    ROUND_TRIP = "round_trip"


class TripType(Enum):
    """Type of trip/vacation"""
    CITY_BREAK = "city_break"
    WEEKEND = "weekend"
    WAKACJE = "wakacje"
    PRZYGODA = "przygoda"
    EGZOTYKA = "egzotyka"


class PearlStatus(Enum):
    """Status of a pearl deal"""
    ACTIVE = "active"
    ARCHIVED = "archived"
    EXPIRED = "expired"


@dataclass
class Airport:
    """Airport information"""
    code: str  # IATA code
    name: str
    city: str
    country: str = ""
    priority: int = 99


@dataclass
class FlightDeal:
    """
    Represents a flight deal from the scraper.
    
    Immutable data class for type safety and validation.
    """
    origin: str
    destination: str
    price: float
    currency: str
    airline: str
    departure_date: str
    departure_time: str = ""
    return_date: Optional[str] = None
    arrival_time: str = ""
    stops: int = 0
    duration: int = 0  # in minutes
    flight_number: str = ""
    booking_token: str = ""
    
    @property
    def is_round_trip(self) -> bool:
        """Check if this is a round-trip flight"""
        return bool(self.return_date)
    
    @property
    def flight_type(self) -> FlightType:
        """Get flight type enum"""
        return FlightType.ROUND_TRIP if self.is_round_trip else FlightType.ONE_WAY
    
    def to_dict(self) -> Dict:
        """Convert to dictionary for API/database operations"""
        return {
            'origin': self.origin,
            'destination': self.destination,
            'price': self.price,
            'currency': self.currency,
            'airline': self.airline,
            'departure_date': self.departure_date,
            'departure_time': self.departure_time,
            'return_date': self.return_date,
            'arrival_time': self.arrival_time,
            'stops': self.stops,
            'duration': self.duration,
            'flight_number': self.flight_number,
            'is_round_trip': self.is_round_trip,
        }
    
    @classmethod
    def from_dict(cls, data: Dict) -> 'FlightDeal':
        """Create from dictionary"""
        return cls(
            origin=data.get('origin', ''),
            destination=data.get('destination', ''),
            price=float(data.get('price', 0)),
            currency=data.get('currency', 'PLN'),
            airline=data.get('airline', 'Unknown'),
            departure_date=data.get('departure_date', ''),
            departure_time=data.get('departure_time', ''),
            return_date=data.get('return_date'),
            arrival_time=data.get('arrival_time', ''),
            stops=int(data.get('stops', 0)),
            duration=int(data.get('duration', 0)),
            flight_number=data.get('flight_number', ''),
            booking_token=data.get('booking_token', ''),
        )


@dataclass
class PearlScore:
    """Breakdown of pearl score components"""
    price_impact: int = 0       # 0-40 points
    quality_impact: int = 0     # 0-25 points
    timing_impact: int = 0      # 0-20 points
    freshness_impact: int = 0   # 0-15 points
    
    @property
    def total(self) -> int:
        """Calculate total score"""
        return self.price_impact + self.quality_impact + self.timing_impact + self.freshness_impact
    
    @property
    def is_pearl(self) -> bool:
        """Check if qualifies as a pearl (>= 70 points)"""
        return self.total >= 70
    
    def to_dict(self) -> Dict:
        """Convert to dictionary"""
        return {
            'price': self.price_impact,
            'quality': self.quality_impact,
            'timing': self.timing_impact,
            'freshness': self.freshness_impact,
            'total': self.total,
            'is_pearl': self.is_pearl,
        }


@dataclass
class Pearl:
    """
    A discovered pearl deal.
    
    Contains flight data plus pearl-specific metadata.
    """
    deal_hash: str
    flight: FlightDeal
    score: PearlScore
    typical_price: float
    continent: str = "Europa"
    region: str = ""
    trip_type: TripType = TripType.CITY_BREAK
    wp_post_id: Optional[int] = None
    status: PearlStatus = PearlStatus.ACTIVE
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    expires_at: Optional[datetime] = None
    price_history: List[Dict] = field(default_factory=list)
    
    @property
    def discount_percent(self) -> float:
        """Calculate discount percentage"""
        if self.typical_price > 0:
            return ((self.typical_price - self.flight.price) / self.typical_price) * 100
        return 0.0
    
    def to_dict(self) -> Dict:
        """Convert to dictionary for database storage"""
        return {
            'deal_hash': self.deal_hash,
            'origin': self.flight.origin,
            'destination': self.flight.destination,
            'outbound_date': self.flight.departure_date,
            'return_date': self.flight.return_date or '',
            'price': self.flight.price,
            'typical_price': self.typical_price,
            'pearl_score': self.score.total,
            'airline': self.flight.airline,
            'stops': self.flight.stops,
            'duration_minutes': self.flight.duration,
            'wp_post_id': self.wp_post_id,
            'status': self.status.value,
            'continent': self.continent,
            'trip_type': self.trip_type.value,
            'expires_at': self.expires_at.isoformat() if self.expires_at else None,
        }


@dataclass
class Destination:
    """Destination configuration"""
    code: str
    name: str
    country: str
    continent: str = "Europa"
    region: str = ""
    trip_type: TripType = TripType.CITY_BREAK
    max_price_rnd_trip_pln: int = 500
    typical_price_rnd_trip_pln: int = 400
    typical_duration_minutes: int = 180
    tags: List[str] = field(default_factory=list)
    
    @classmethod
    def from_dict(cls, code: str, data: Dict) -> 'Destination':
        """Create from YAML config dict"""
        trip_type_str = data.get('trip_type', 'city_break')
        try:
            trip_type = TripType(trip_type_str)
        except ValueError:
            trip_type = TripType.CITY_BREAK
        
        return cls(
            code=code,
            name=data.get('name', code),
            country=data.get('country', ''),
            continent=data.get('continent', 'Europa'),
            region=data.get('region', ''),
            trip_type=trip_type,
            max_price_rnd_trip_pln=data.get('max_price_rnd_trip_pln', 500),
            typical_price_rnd_trip_pln=data.get('typical_price_rnd_trip_pln', 400),
            typical_duration_minutes=data.get('typical_duration_minutes', 180),
            tags=data.get('tags', []),
        )


@dataclass
class ScanResult:
    """Result of a scan operation"""
    routes_scanned: int = 0
    flights_found: int = 0
    pearls_found: int = 0
    rejected_price: int = 0
    rejected_quality: int = 0
    rejected_score: int = 0
    rejected_blacklist: int = 0
    duration_seconds: float = 0.0
    errors: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict:
        """Convert to dictionary"""
        return {
            'routes_scanned': self.routes_scanned,
            'flights_found': self.flights_found,
            'pearls_found': self.pearls_found,
            'rejected': {
                'price': self.rejected_price,
                'quality': self.rejected_quality,
                'score': self.rejected_score,
                'blacklist': self.rejected_blacklist,
            },
            'duration_seconds': self.duration_seconds,
            'errors': self.errors,
        }
