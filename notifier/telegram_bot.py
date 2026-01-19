"""
Telegram Notifier Module

Sends deal notifications to users via Telegram Bot
"""

import os
from typing import Dict
from telegram import Bot
from telegram.error import TelegramError
from dotenv import load_dotenv

load_dotenv()


class TelegramNotifier:
    """Handles sending notifications via Telegram"""
    
    def __init__(self):
        """Initialize Telegram bot"""
        token = os.getenv('TELEGRAM_BOT_TOKEN')
        if not token:
            raise ValueError("TELEGRAM_BOT_TOKEN not found in environment variables")
        
        self.bot = Bot(token=token)
        self.default_chat_id = os.getenv('TELEGRAM_CHAT_ID')
    
    def send_deal_alert(
        self,
        flight: Dict,
        discount_percent: float,
        historical_avg: float,
        chat_id: str = None
    ):
        """
        Send a deal alert to a Telegram chat
        
        Args:
            flight: Flight dictionary with details
            discount_percent: Percentage discount from historical average
            historical_avg: Historical average price
            chat_id: Telegram chat ID (uses default if not provided)
        """
        if chat_id is None:
            chat_id = self.default_chat_id
        
        if not chat_id:
            print("Error: No chat_id provided and no default TELEGRAM_CHAT_ID set")
            return
        
        # Format the message with emojis and structure
        message = self._format_deal_message(flight, discount_percent, historical_avg)
        
        try:
            self.bot.send_message(
                chat_id=chat_id,
                text=message,
                parse_mode='HTML',
                disable_web_page_preview=False
            )
            print(f"✓ Notification sent to {chat_id}")
        except TelegramError as e:
            print(f"Error sending Telegram message: {e}")
    
    def _format_deal_message(
        self,
        flight: Dict,
        discount_percent: float,
        historical_avg: float
    ) -> str:
        """
        Format a deal notification message
        
        Args:
            flight: Flight details
            discount_percent: Discount percentage
            historical_avg: Historical average price
            
        Returns:
            Formatted message string
        """
        airline = flight.get('airline', 'Unknown')
        origin = flight.get('origin', '???')
        destination = flight.get('destination', '???')
        date = flight.get('departure_date', 'N/A')
        time = flight.get('departure_time', 'N/A')
        price = flight.get('price', 0)
        currency = flight.get('currency', 'PLN')
        flight_num = flight.get('flight_number', 'N/A')
        
        # Build booking URL (if available)
        booking_url = self._generate_booking_url(airline, origin, destination, date)
        
        message = f"""🚨 <b>OKAZJA!</b> 🚨

<b>{airline}</b>
{origin} ✈️ {destination}

📅 <b>Data:</b> {date} ({time})
💰 <b>Cena:</b> {price:.2f} {currency}
📊 <b>Średnia:</b> {historical_avg:.2f} {currency}
🎯 <b>Zniżka:</b> -{discount_percent:.0f}%

✈️ <b>Lot:</b> {flight_num}

{booking_url if booking_url else ''}
⏰ Ta cena może zniknąć w każdej chwili!"""
        
        return message
    
    def _generate_booking_url(
        self,
        airline: str,
        origin: str,
        destination: str,
        date: str
    ) -> str:
        """Generate a booking URL for the airline"""
        if 'Ryanair' in airline:
            return f"🔗 <a href='https://www.ryanair.com/pl/pl/booking/flight-search?origin={origin}&destination={destination}&dateOut={date}'>Zarezerwuj na Ryanair.com</a>"
        elif 'Wizz' in airline:
            return f"🔗 <a href='https://wizzair.com/pl-pl#/booking/select-flight/{origin}/{destination}/{date}'>Zarezerwuj na WizzAir.com</a>"
        return ""
    
    def send_test_message(self, chat_id: str = None):
        """
        Send a test message to verify bot is working
        
        Args:
            chat_id: Telegram chat ID (uses default if not provided)
        """
        if chat_id is None:
            chat_id = self.default_chat_id
        
        try:
            self.bot.send_message(
                chat_id=chat_id,
                text="✅ Flight Deals AI Agent is online and ready to find amazing deals! 🛫",
                parse_mode='HTML'
            )
            print("Test message sent successfully!")
        except TelegramError as e:
            print(f"Error sending test message: {e}")


if __name__ == '__main__':
    # Test the notifier
    try:
        notifier = TelegramNotifier()
        
        # Send test message
        print("Sending test message...")
        notifier.send_test_message()
        
        # Send example deal
        print("\nSending example deal...")
        example_flight = {
            'airline': 'Ryanair',
            'origin': 'WAW',
            'destination': 'STN',
            'departure_date': '2025-05-15',
            'departure_time': '08:30',
            'price': 90.0,
            'currency': 'PLN',
            'flight_number': 'FR1234'
        }
        
        notifier.send_deal_alert(
            flight=example_flight,
            discount_percent=64.0,
            historical_avg=250.0
        )
        
    except ValueError as e:
        print(f"Setup error: {e}")
        print("Make sure to set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in .env file")
