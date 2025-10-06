from flask import render_template, request, jsonify, redirect, url_for, Blueprint, session
import yfinance as yf
from yahooquery import search
import plotly
import plotly.graph_objects as go
import plotly.express as px
import json
import pandas as pd
from services.instrument_data import InstrumentData

bp_portfolio = Blueprint('bp_portfolio', __name__, template_folder='templates', static_folder='static', url_prefix='')

def normalize_asset_type(raw_type: str) -> str:
    """Normalise la chaîne de type d'actif..."""
    
    # AJOUT ESSENTIEL pour éviter l'erreur si raw_type est None (extrêmement rare)
    if raw_type is None:
        raw_type = "Unknown"
        
    raw_type = raw_type.upper()

    # Catégories d'actions et assimilés (ETF, ETN, etc.)
    if raw_type in ['EQUITY', 'STOCK', 'ETF', 'ETN']:
        return 'Equity'
    
    # Catégories de Futures et dérivés
    elif raw_type in ['FUTURE', 'FUTURES', 'INDEXTRACKER']: 
        # Si le débug révèle d'autres types pour vos Futures, ajoutez-les ici.
        return 'Future'
    
    # Catégories d'obligations
    elif raw_type in ['BOND', 'BONDS', 'FIXEDINCOME']:
        return 'Bond'
    
    # Catégories de matières premières
    elif raw_type in ['COMMODITY', 'COMMODITIES']:
        return 'Commodity'
    
    # Catégories de devises / trésorerie
    elif raw_type in ['CASH', 'CURRENCY', 'MONEYMARKET']:
        return 'Cash'
    
    # Cas par défaut pour tout le reste (INDEX, etc.)
    return raw_type



@bp_portfolio.route('/portfolio', methods=['GET', 'POST'])
def portfolio():
    # Initialiser le dictionnaire de session si besoin
    if 'portfolio_allocation' not in session:
        session['portfolio_allocation'] = {}   # ✅ dictionnaire {type: valeur}

    if request.method == 'POST':
        query = request.form.get('ticker', 'AAPL').upper()
        shares = request.form.get('shares', "0.00")
        average_price = request.form.get('average_price', "0.00")
    else:
        query = request.args.get('ticker', 'AAPL').upper()
        shares = request.args.get('shares', "0.00")
        average_price = request.args.get('average_price', "0.00")

    # Conversions sécurisées
    try:
        shares = float(shares) if shares else 0.0
    except (ValueError, TypeError):
        shares = 0.0
    try:
        average_price = float(average_price) if average_price else 0.0
    except (ValueError, TypeError):
        average_price = 0.0

    average_price_by_shares = average_price * shares

    try:
        ticker = yf.Ticker(query)
        instrument_data = InstrumentData(query)
        info = ticker.info
        raw_type = info.get("quoteType", "Unknown")
        instrument_type = normalize_asset_type(raw_type)

        # ✅--- Cumuler les valeurs par type ---
        allocations = session['portfolio_allocation']
        allocations[instrument_type] = allocations.get(instrument_type, 0) + average_price_by_shares
        session['portfolio_allocation'] = allocations
        session.modified = True

        # Préparer une liste pour le template avec pourcentages
        total_value = sum(allocations.values()) or 1
        portfolio_allocation = [
            {"type": t, "value": v, "percentage": (v / total_value) * 100}
            for t, v in allocations.items()
        ]

        return render_template(
            "portfolio.html",
            instrument=instrument_data,
            shares=shares,
            average_price=average_price,
            average_price_by_shares=average_price_by_shares,
            ticker=query,
            portfolio_allocation=portfolio_allocation
        )

    except Exception as e:
        print(f"Erreur avec le ticker {query}: {e}")

        # Même structure en cas d'erreur
        allocations = session['portfolio_allocation']
        total_value = sum(allocations.values()) or 1
        portfolio_allocation = [
            {"type": t, "value": v, "percentage": (v / total_value) * 100}
            for t, v in allocations.items()
        ]

        return render_template(
            "portfolio.html",
            instrument={"ticker": query, "name": "Instrument non trouvé"},
            shares=shares,
            average_price=average_price,
            average_price_by_shares=average_price_by_shares,
            ticker=query,
            portfolio_allocation=portfolio_allocation,
            instrument_type=instrument_type,
        )




@bp_portfolio.route('/api/search-suggestions')
def search_suggestions():
    query = request.args.get("q","").strip()
    if len(query) < 2:
        return jsonify([])

    results = search(query).get("quotes", [])
    suggestions = []
    for r in results[:5]:
        suggestions.append({
            "symbol": r.get("symbol"),
            "name": r.get("shortname") or r.get("longname", ""),
            "type": r.get("quoteType", "Unknown")
        })
    return jsonify(suggestions)


@bp_portfolio.route('/reset', methods=['POST'])
def reset_portfolio():
    session.pop('portfolio_allocation', None)
    return redirect(url_for('bp_portfolio.portfolio'))
