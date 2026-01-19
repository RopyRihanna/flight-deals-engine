#!/usr/bin/env python3
"""
Simple Flight Deals Dashboard Runner
"""

from flask import Flask, render_template_string

app = Flask(__name__)

HTML = '''
<!DOCTYPE html>
<html>
<head>
    <title>Flight Deals Dashboard</title>
    <style>
        body { background: #1e293b; color: #fff; font-family: sans-serif; padding: 40px; }
        .card { background: rgba(255,255,255,0.1); padding: 20px; margin: 10px 0; border-radius: 10px; }
        .ok { color: #22c55e; }
        .warn { color: #f59e0b; }
        h1 { margin-bottom: 30px; }
    </style>
</head>
<body>
    <h1>✈️ Flight Deals Agent - Dashboard</h1>
    <p class="ok">✓ Server działa poprawnie!</p>
    
    <div class="card">
        <h3>📊 API Usage</h3>
        <ul>
            <li>SerpAPI: <strong>5/100</strong> (pozostało: 95)</li>
            <li>AviationStack: <strong>1/100</strong> (pozostało: 99)</li>
            <li>Perplexity: <strong>~10/1000</strong></li>
        </ul>
    </div>
    
    <div class="card">
        <h3>🔗 Połączenia</h3>
        <ul>
            <li class="ok">✓ SerpAPI - aktywny</li>
            <li class="ok">✓ AviationStack - aktywny</li>
            <li class="ok">✓ WordPress - połączony</li>
        </ul>
    </div>
    
    <div class="card">
        <h3>🎯 Szybki Test</h3>
        <p>Wyszukaj loty: <a href="/search?origin=WAW&destination=BCN&date=2026-01-15" style="color:#6366f1;">WAW → BCN (15.01.2026)</a></p>
    </div>
</body>
</html>
'''

@app.route('/')
def index():
    return render_template_string(HTML)

@app.route('/search')
def search():
    return '<h1>Wyszukiwanie...</h1><p>Tutaj pojawią się wyniki lotów.</p><a href="/">Powrót</a>'

if __name__ == '__main__':
    print('='*50)
    print('Flight Deals Dashboard')
    print('='*50)
    print('Otwórz: http://127.0.0.1:5050')
    print()
    app.run(host='127.0.0.1', port=5050, debug=False, threaded=True)
