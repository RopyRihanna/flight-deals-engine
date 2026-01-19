#!/usr/bin/env python3
"""
✈️ Flight Deals Dashboard
Simple web UI for scanning and publishing flight deals.

Run with:
    streamlit run dashboard/app.py
"""

import streamlit as st
import sys
import os
from datetime import datetime

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Page config
st.set_page_config(
    page_title="✈️ Flight Deals Manager",
    page_icon="✈️",
    layout="wide"
)

# Custom CSS
st.markdown("""
<style>
    .deal-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 1rem;
        border-radius: 10px;
        color: white;
        margin-bottom: 1rem;
    }
    .stat-box {
        background: #f0f2f6;
        padding: 1rem;
        border-radius: 8px;
        text-align: center;
    }
    .success-box {
        background: #d4edda;
        border: 1px solid #c3e6cb;
        padding: 1rem;
        border-radius: 8px;
    }
</style>
""", unsafe_allow_html=True)


def init_session_state():
    """Initialize session state variables"""
    if 'deals' not in st.session_state:
        st.session_state.deals = []
    if 'scan_complete' not in st.session_state:
        st.session_state.scan_complete = False
    if 'published_count' not in st.session_state:
        st.session_state.published_count = 0


def scan_deals(max_price, airports, use_perplexity):
    """Scan for deals from all sources"""
    try:
        from run_publish_deals import scan_all_sources, UnifiedDeal
        
        deals = scan_all_sources(
            max_price=max_price,
            airports=airports,
            use_perplexity=use_perplexity
        )
        return deals
    except Exception as e:
        st.error(f"Błąd skanowania: {e}")
        return []


def publish_deals(deals, limit):
    """Publish deals to WordPress"""
    try:
        from wordpress.publisher import WordPressPublisher
        
        publisher = WordPressPublisher()
        
        if not publisher.test_connection():
            st.error("❌ Nie można połączyć z WordPress!")
            return 0
        
        published = 0
        progress = st.progress(0)
        
        for i, deal in enumerate(deals[:limit]):
            flight_data = {
                'airline': deal.airline or 'Unknown',
                'origin': deal.origin,
                'destination': deal.destination,
                'price': deal.price,
                'currency': deal.currency,
                'departure_date': deal.departure_date,
                'return_date': deal.return_date,
                'is_roundtrip': deal.is_roundtrip,
                'stops': 0,
                'booking_url': deal.booking_url
            }
            
            post_id = publisher.create_post(flight_data, status='publish')
            if post_id:
                published += 1
            
            progress.progress((i + 1) / min(limit, len(deals)))
        
        return published
        
    except Exception as e:
        st.error(f"Błąd publikacji: {e}")
        return 0


def main():
    init_session_state()
    
    # Header
    st.title("✈️ Flight Deals Manager")
    st.markdown("Skanuj okazje lotnicze i publikuj na WordPress")
    
    # Sidebar - Settings
    with st.sidebar:
        st.header("⚙️ Ustawienia")
        
        max_price = st.slider(
            "Maksymalna cena (PLN)",
            min_value=50,
            max_value=1500,
            value=500,
            step=50
        )
        
        airports = st.multiselect(
            "Lotniska wylotu",
            options=[
                'WAW',  # Warszawa Chopin
                'WMI',  # Warszawa Modlin
                'KRK',  # Kraków
                'KTW',  # Katowice
                'GDN',  # Gdańsk
                'WRO',  # Wrocław
                'POZ',  # Poznań
                'RZE',  # Rzeszów
                'SZZ',  # Szczecin
                'BZG',  # Bydgoszcz
                'LCJ',  # Łódź
                'LUZ',  # Lublin
            ],
            default=['WAW', 'KRK', 'KTW', 'GDN', 'WRO'],
            format_func=lambda x: {
                'WAW': '🛫 WAW - Warszawa Chopin',
                'WMI': '🛫 WMI - Warszawa Modlin',
                'KRK': '🛫 KRK - Kraków',
                'KTW': '🛫 KTW - Katowice',
                'GDN': '🛫 GDN - Gdańsk',
                'WRO': '🛫 WRO - Wrocław',
                'POZ': '🛫 POZ - Poznań',
                'RZE': '🛫 RZE - Rzeszów',
                'SZZ': '🛫 SZZ - Szczecin',
                'BZG': '🛫 BZG - Bydgoszcz',
                'LCJ': '🛫 LCJ - Łódź',
                'LUZ': '🛫 LUZ - Lublin',
            }.get(x, x)
        )
        
        use_perplexity = st.checkbox("Użyj Perplexity AI", value=False)
        
        publish_limit = st.number_input(
            "Ile okazji publikować",
            min_value=1,
            max_value=20,
            value=5
        )
        
        st.markdown("---")
        st.caption("💡 Tip: Uruchom cron dla automatycznego skanowania")
    
    # Main content
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.markdown('<div class="stat-box">', unsafe_allow_html=True)
        st.metric("🎯 Znalezione", len(st.session_state.deals))
        st.markdown('</div>', unsafe_allow_html=True)
    
    with col2:
        st.markdown('<div class="stat-box">', unsafe_allow_html=True)
        st.metric("📤 Opublikowane", st.session_state.published_count)
        st.markdown('</div>', unsafe_allow_html=True)
    
    with col3:
        st.markdown('<div class="stat-box">', unsafe_allow_html=True)
        st.metric("💰 Max cena", f"{max_price} PLN")
        st.markdown('</div>', unsafe_allow_html=True)
    
    st.markdown("---")
    
    # Action buttons
    col_scan, col_publish = st.columns(2)
    
    with col_scan:
        if st.button("🔍 Skanuj okazje", type="primary", use_container_width=True):
            with st.spinner("Skanowanie w toku..."):
                st.session_state.deals = scan_deals(max_price, airports, use_perplexity)
                st.session_state.scan_complete = True
            
            if st.session_state.deals:
                st.success(f"✅ Znaleziono {len(st.session_state.deals)} okazji!")
            else:
                st.warning("Nie znaleziono okazji spełniających kryteria")
    
    with col_publish:
        publish_disabled = len(st.session_state.deals) == 0
        
        if st.button("📤 Publikuj na WordPress", 
                     type="secondary", 
                     use_container_width=True,
                     disabled=publish_disabled):
            with st.spinner("Publikowanie..."):
                published = publish_deals(st.session_state.deals, publish_limit)
                st.session_state.published_count += published
            
            if published > 0:
                st.success(f"✅ Opublikowano {published} okazji!")
                st.balloons()
            else:
                st.error("Nie udało się opublikować okazji")
    
    # Deals table
    if st.session_state.deals:
        st.markdown("---")
        st.subheader("📋 Znalezione okazje")
        
        # Convert to display format
        display_data = []
        for i, deal in enumerate(st.session_state.deals[:20], 1):
            source_icon = {
                'ryanair_api': '🟢',
                'fly4free': '🔵',
                'perplexity': '🧠'
            }.get(deal.source, '⚪')
            
            display_data.append({
                '#': i,
                'Źródło': f"{source_icon} {deal.source}",
                'Trasa': f"{deal.origin} → {deal.destination}",
                'Cena': f"{deal.price:.0f} {deal.currency}",
                'Linia': deal.airline or '-',
                'Daty': deal.departure_date or '-'
            })
        
        st.dataframe(
            display_data,
            use_container_width=True,
            hide_index=True
        )
        
        # Best deals highlight
        if len(st.session_state.deals) >= 3:
            st.markdown("---")
            st.subheader("🏆 TOP 3 Okazje")
            
            cols = st.columns(3)
            for i, deal in enumerate(st.session_state.deals[:3]):
                with cols[i]:
                    st.markdown(f"""
                    <div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); 
                                padding: 1.5rem; border-radius: 12px; color: white; text-align: center;">
                        <h3 style="margin:0; color: white;">{deal.origin} → {deal.destination}</h3>
                        <h1 style="margin: 0.5rem 0; color: #fff;">{deal.price:.0f} {deal.currency}</h1>
                        <p style="margin:0; opacity: 0.9;">✈️ {deal.airline or 'Unknown'}</p>
                    </div>
                    """, unsafe_allow_html=True)
    
    # Footer
    st.markdown("---")
    st.caption(f"🕐 Ostatnia aktualizacja: {datetime.now().strftime('%Y-%m-%d %H:%M')}")


if __name__ == "__main__":
    main()
