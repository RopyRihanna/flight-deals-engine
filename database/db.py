"""
Database Module

Handles all database operations including:
- Storing price history
- Tracking user alerts
- Logging found deals to prevent duplicates
"""

import sqlite3
from typing import Dict, List, Optional
from datetime import datetime
import os


class FlightDatabase:
    def __init__(self, db_path: str = 'flight_deals.db'):
        """
        Initialize the database connection
        
        Args:
            db_path: Path to the SQLite database file
        """
        self.db_path = db_path
        self.conn = None
        self._connect()
        self._create_tables()
    
    def _connect(self):
        """Establish database connection"""
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row  # Access columns by name
    
    def _create_tables(self):
        """Create database tables if they don't exist"""
        cursor = self.conn.cursor()
        
        # Price History Table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS price_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                airline TEXT NOT NULL,
                origin TEXT NOT NULL,
                destination TEXT NOT NULL,
                departure_date TEXT NOT NULL,
                price REAL NOT NULL,
                currency TEXT NOT NULL,
                flight_number TEXT,
                scraped_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(airline, origin, destination, departure_date, flight_number, scraped_at)
            )
        ''')
        
        # User Alerts Table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                origin TEXT NOT NULL,
                destination TEXT NOT NULL,
                date_out TEXT,
                date_in TEXT,
                max_price REAL,
                adults INTEGER DEFAULT 1,
                children INTEGER DEFAULT 0,
                infants INTEGER DEFAULT 0,
                tags TEXT,
                active BOOLEAN DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Found Deals Table (to prevent duplicate notifications)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS found_deals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                alert_id INTEGER NOT NULL,
                airline TEXT NOT NULL,
                origin TEXT NOT NULL,
                destination TEXT NOT NULL,
                departure_date TEXT NOT NULL,
                price REAL NOT NULL,
                flight_number TEXT,
                notified_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (alert_id) REFERENCES alerts(id),
                UNIQUE(alert_id, airline, flight_number, departure_date)
            )
        ''')
        
        # Pearls Table - for Pearl Hunter deals
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS pearls (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                deal_hash TEXT UNIQUE NOT NULL,
                origin TEXT NOT NULL,
                destination TEXT NOT NULL,
                outbound_date TEXT NOT NULL,
                return_date TEXT NOT NULL,
                price REAL NOT NULL,
                typical_price REAL NOT NULL,
                pearl_score INTEGER NOT NULL,
                airline TEXT NOT NULL,
                stops INTEGER DEFAULT 0,
                duration_minutes INTEGER,
                wp_post_id INTEGER,
                status TEXT DEFAULT 'active',
                price_history TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                expires_at TIMESTAMP
            )
        ''')
        
        # Create indexes for pearls table
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_pearls_status ON pearls(status)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_pearls_route ON pearls(origin, destination)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_pearls_score ON pearls(pearl_score DESC)')
        
        # Create indexes for price_history table (performance optimization)
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_price_history_route ON price_history(origin, destination)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_price_history_route_date ON price_history(origin, destination, scraped_at)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_price_history_scraped ON price_history(scraped_at)')
        
        self.conn.commit()
    
    def add_price_record(self, record: Dict):
        """
        Add a price record to history
        
        Args:
            record: Dictionary with keys: airline, origin, destination, 
                   departure_date, price, currency, flight_number
        """
        cursor = self.conn.cursor()
        try:
            cursor.execute('''
                INSERT OR IGNORE INTO price_history 
                (airline, origin, destination, departure_date, price, currency, flight_number)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                record['airline'],
                record['origin'],
                record['destination'],
                record['departure_date'],
                record['price'],
                record['currency'],
                record.get('flight_number')
            ))
            self.conn.commit()
        except sqlite3.Error as e:
            print(f"Database error: {e}")
    
    def get_average_price(
        self,
        origin: str,
        destination: str,
        days: int = 90
    ) -> Optional[float]:
        """
        Calculate average price for a route over the last N days
        
        Args:
            origin: Origin airport code
            destination: Destination airport code
            days: Number of days to look back (default: 90)
            
        Returns:
            Average price or None if no data
        """
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT AVG(price) as avg_price
            FROM price_history
            WHERE origin = ? AND destination = ?
            AND scraped_at >= datetime('now', '-' || ? || ' days')
        ''', (origin, destination, days))
        
        result = cursor.fetchone()
        return result['avg_price'] if result['avg_price'] else None
    
    def add_alert(
        self,
        user_id: str,
        origin: str,
        destination: str,
        **kwargs
    ) -> int:
        """
        Add a user alert
        
        Args:
            user_id: Telegram user ID or identifier
            origin: Origin airport code
            destination: Destination airport code
            **kwargs: Additional parameters (date_out, max_price, etc.)
            
        Returns:
            Alert ID
        """
        cursor = self.conn.cursor()
        cursor.execute('''
            INSERT INTO alerts 
            (user_id, origin, destination, date_out, date_in, max_price, adults, children, infants, tags)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            user_id,
            origin,
            destination,
            kwargs.get('date_out'),
            kwargs.get('date_in'),
            kwargs.get('max_price'),
            kwargs.get('adults', 1),
            kwargs.get('children', 0),
            kwargs.get('infants', 0),
            kwargs.get('tags')
        ))
        self.conn.commit()
        return cursor.lastrowid
    
    def get_active_alerts(self) -> List[Dict]:
        """
        Get all active alerts
        
        Returns:
            List of alert dictionaries
        """
        cursor = self.conn.cursor()
        cursor.execute('SELECT * FROM alerts WHERE active = 1')
        return [dict(row) for row in cursor.fetchall()]
    
    def log_deal(
        self,
        alert_id: int,
        airline: str,
        origin: str,
        destination: str,
        departure_date: str,
        price: float,
        flight_number: str
    ):
        """
        Log a found deal to prevent duplicate notifications
        
        Args:
            alert_id: ID of the alert that triggered this deal
            airline: Airline name
            origin: Origin airport code
            destination: Destination airport code
            departure_date: Departure date
            price: Flight price
            flight_number: Flight number
        """
        cursor = self.conn.cursor()
        try:
            cursor.execute('''
                INSERT OR IGNORE INTO found_deals 
                (alert_id, airline, origin, destination, departure_date, price, flight_number)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (alert_id, airline, origin, destination, departure_date, price, flight_number))
            self.conn.commit()
        except sqlite3.Error as e:
            print(f"Database error: {e}")
    
    def is_deal_already_sent(
        self,
        alert_id: int,
        airline: str,
        flight_number: str,
        departure_date: str
    ) -> bool:
        """
        Check if a deal has already been sent for this alert
        
        Returns:
            True if already sent, False otherwise
        """
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT COUNT(*) as count FROM found_deals
            WHERE alert_id = ? AND airline = ? AND flight_number = ? AND departure_date = ?
        ''', (alert_id, airline, flight_number, departure_date))
        
        result = cursor.fetchone()
        return result['count'] > 0
    
    def close(self):
        """Close database connection"""
        if self.conn:
            self.conn.close()
    
    # ==================== PEARL HUNTER METHODS ====================
    
    def save_pearl(self, pearl: Dict) -> int:
        """
        Save a new pearl to the database
        
        Args:
            pearl: Pearl dictionary with deal info
            
        Returns:
            Pearl ID
        """
        import json
        cursor = self.conn.cursor()
        
        price_history = json.dumps([{
            'price': pearl['price'],
            'timestamp': datetime.now().isoformat()
        }])
        
        try:
            cursor.execute('''
                INSERT INTO pearls 
                (deal_hash, origin, destination, outbound_date, return_date, 
                 price, typical_price, pearl_score, airline, stops, 
                 duration_minutes, wp_post_id, status, price_history, expires_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                pearl['deal_hash'],
                pearl['origin'],
                pearl['destination'],
                pearl['outbound_date'],
                pearl['return_date'],
                pearl['price'],
                pearl['typical_price'],
                pearl['pearl_score'],
                pearl['airline'],
                pearl.get('stops', 0),
                pearl.get('duration_minutes'),
                pearl.get('wp_post_id'),
                pearl.get('status', 'active'),
                price_history,
                pearl.get('expires_at')
            ))
            self.conn.commit()
            return cursor.lastrowid
        except sqlite3.IntegrityError:
            # Pearl already exists
            return -1
    
    def get_pearl_by_hash(self, deal_hash: str) -> Optional[Dict]:
        """
        Get a pearl by its hash
        
        Args:
            deal_hash: Unique hash of the pearl
            
        Returns:
            Pearl dictionary or None
        """
        cursor = self.conn.cursor()
        cursor.execute('SELECT * FROM pearls WHERE deal_hash = ?', (deal_hash,))
        row = cursor.fetchone()
        return dict(row) if row else None
    
    # Whitelist of allowed fields for update_pearl (SQL injection prevention)
    PEARL_UPDATABLE_FIELDS = {
        'price', 'pearl_score', 'status', 'updated_at', 'price_history',
        'wp_post_id', 'expires_at', 'duration_minutes', 'stops'
    }
    
    def update_pearl(self, deal_hash: str, updates: Dict) -> bool:
        """
        Update an existing pearl with SQL injection protection.
        
        Args:
            deal_hash: Unique hash of the pearl
            updates: Dictionary with fields to update (only whitelisted fields allowed)
            
        Returns:
            True if successful
            
        Security:
            Only fields in PEARL_UPDATABLE_FIELDS are allowed to prevent SQL injection.
        """
        import json
        cursor = self.conn.cursor()
        
        # Sanitize updates - only allow whitelisted fields
        sanitized_updates = {
            k: v for k, v in updates.items() 
            if k in self.PEARL_UPDATABLE_FIELDS
        }
        
        if not sanitized_updates:
            print(f"⚠️ No valid fields to update (allowed: {self.PEARL_UPDATABLE_FIELDS})")
            return False
        
        # Validate deal_hash format (MD5 hash should be 32 hex characters)
        if not deal_hash or len(deal_hash) != 32 or not all(c in '0123456789abcdef' for c in deal_hash.lower()):
            print(f"⚠️ Invalid deal_hash format")
            return False
        
        # Get existing pearl to update price history
        existing = self.get_pearl_by_hash(deal_hash)
        if not existing:
            return False
        
        # Update price history if price changed
        if 'price' in sanitized_updates:
            try:
                price_history = json.loads(existing.get('price_history', '[]'))
            except (json.JSONDecodeError, TypeError):
                price_history = []
            
            price_history.append({
                'price': sanitized_updates['price'],
                'timestamp': datetime.now().isoformat()
            })
            sanitized_updates['price_history'] = json.dumps(price_history)
        
        sanitized_updates['updated_at'] = datetime.now().isoformat()
        
        # Build dynamic update query with parameterized values
        # Keys are from whitelist so they're safe for interpolation
        set_clause = ', '.join([f'{k} = ?' for k in sanitized_updates.keys()])
        values = list(sanitized_updates.values()) + [deal_hash]
        
        cursor.execute(f'''
            UPDATE pearls SET {set_clause} WHERE deal_hash = ?
        ''', values)
        self.conn.commit()
        return cursor.rowcount > 0
    
    def archive_pearl(self, deal_hash: str) -> bool:
        """
        Archive a pearl (mark as expired)
        
        Args:
            deal_hash: Unique hash of the pearl
            
        Returns:
            True if successful
        """
        return self.update_pearl(deal_hash, {
            'status': 'archived',
            'expires_at': datetime.now().isoformat()
        })
    
    def get_active_pearls(self) -> List[Dict]:
        """
        Get all active pearls
        
        Returns:
            List of pearl dictionaries
        """
        cursor = self.conn.cursor()
        cursor.execute('SELECT * FROM pearls WHERE status = "active" ORDER BY pearl_score DESC')
        return [dict(row) for row in cursor.fetchall()]
    
    def get_price_percentile(
        self,
        origin: str,
        destination: str,
        days: int = 30,
        percentile: int = 15
    ) -> Optional[float]:
        """
        Get a price percentile for a route.
        E.g., percentile=15 means only 15% of observed prices were lower.
        
        Args:
            origin: Origin airport code
            destination: Destination airport code
            days: Number of days to look back
            percentile: Which percentile to calculate (0-100)
            
        Returns:
            Price at the given percentile, or None if not enough data
        """
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT price FROM price_history
            WHERE origin = ? AND destination = ?
            AND scraped_at >= datetime('now', '-' || ? || ' days')
            ORDER BY price ASC
        ''', (origin, destination, days))
        
        prices = [row['price'] for row in cursor.fetchall()]
        
        if len(prices) < 5:  # Need minimum data points
            return None
        
        # Calculate percentile index
        index = int(len(prices) * percentile / 100)
        return prices[index] if index < len(prices) else prices[-1]
    
    def get_price_24h_ago(
        self,
        origin: str,
        destination: str
    ) -> Optional[float]:
        """
        Get the price from approximately 24 hours ago for freshness detection.
        
        Args:
            origin: Origin airport code
            destination: Destination airport code
            
        Returns:
            Price from ~24h ago, or None if not available
        """
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT price FROM price_history
            WHERE origin = ? AND destination = ?
            AND scraped_at <= datetime('now', '-20 hours')
            AND scraped_at >= datetime('now', '-28 hours')
            ORDER BY scraped_at DESC
            LIMIT 1
        ''', (origin, destination))
        
        row = cursor.fetchone()
        return row['price'] if row else None


if __name__ == '__main__':
    # Test database operations
    db = FlightDatabase('test.db')
    
    # Add a test price record
    db.add_price_record({
        'airline': 'Ryanair',
        'origin': 'WAW',
        'destination': 'STN',
        'departure_date': '2025-05-15',
        'price': 150.0,
        'currency': 'PLN',
        'flight_number': 'FR1234'
    })
    
    # Get average price
    avg = db.get_average_price('WAW', 'STN')
    print(f"Average price WAW->STN: {avg} PLN")
    
    # Add a test alert
    alert_id = db.add_alert(
        user_id='123456789',
        origin='WAW',
        destination='STN',
        max_price=100.0
    )
    print(f"Created alert ID: {alert_id}")
    
    db.close()
