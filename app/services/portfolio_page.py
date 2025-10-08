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

"""
Ci-dessous, je viens créer mon espace pour le portfolio.
Je commence avec la catégorisation de chacun des instru que je met dans le portefeuille
Pour que par la suite je redéfinisse le % de chaque catégorie dans le portefeuille
"""

def normalize_asset_type(raw_type: str) -> str:

    if raw_type is None:
        raw_type = "Unknown"
    raw_type = raw_type.upper()

    if raw_type in ['EQUITY', 'STOCK', 'ETF', 'ETN']:
        return 'Equity'
    
    elif raw_type in ['FUTURE', 'FUTURES', 'INDEXTRACKER']: 
        return 'Future'
    
    elif raw_type in ['OPTION', 'Option', 'Options']: 
        return 'Option'
    
    elif raw_type in ['BOND', 'BONDS', 'FIXEDINCOME']:
        return 'Bond'
    
    elif raw_type in ['COMMODITY', 'COMMODITIES']:
        return 'Commodity'
    
    elif raw_type in ['CASH', 'CURRENCY', 'MONEYMARKET']:
        return 'Cash'
    
    return raw_type



@bp_portfolio.route('/portfolio', methods=['GET', 'POST'])
def portfolio():
    # Correction 1 : Initialisation à une chaîne vide. Cela garantit que le champ caché HTML est vide.
    instrument_type: str = "" 
    
    # Check si session existante avec cet utilisateur sinon on part d'un nouveau dict video
    if 'portfolio_allocation' not in session:
        session['portfolio_allocation'] = {} 
        
    # On récupére les data sinon je met celles indiquées par défaut
    # Note : Votre JS envoie les paramètres dans l'URL (GET), pas dans le formulaire (POST).
    if request.method == 'POST':
        # On assume que le formulaire POST utilise 'ticker'
        query: str = request.form.get('ticker', '').upper()
        shares: str = request.form.get('shares', "0.00")
        average_price: str = request.form.get('average_price', "0.00")
    
    else:
        # Votre code HTML/JS utilise probablement 'query' dans l'URL. On standardise.
        query:str = request.args.get('query', '').upper()
        shares:str = request.args.get('shares', "0.00")
        average_price:str = request.args.get('average_price', "0.00")


    # Correction 2 : Sortie précoce si le ticker est vide
    if not query:
        # Calcule l'allocation actuelle pour l'affichage du camembert
        allocations = session['portfolio_allocation']
        total_value: float | int = sum(allocations.values()) or 1
        portfolio_allocation: list = [
            {"type": t, "value": v, "percentage": (v / total_value) * 100}
            for t, v in allocations.items()
        ]
        
        # Retourne le template avec des valeurs par défaut
        return render_template(
            "portfolio.html",
            # Les valeurs par défaut doivent être vides ou 0.0
            instrument={"ticker": "", "name": ""},
            shares=0.0,
            average_price=0.0,
            average_price_by_shares=0.0,
            ticker="",
            portfolio_allocation=portfolio_allocation,
            instrument_type=instrument_type, # Ceci est ""
        )

    
    # --- La logique suivante ne s'exécute que si 'query' n'est PAS vide ---

    try:
        # Je m'assure que le prix de l'action et les quantités sont des float sinon je met 0.0 pour ne pas créer de bug
        shares:float = float(shares) if shares else 0.0
    except (ValueError, TypeError):
        shares = 0.0
    try:
        average_price: float = float(average_price) if average_price else 0.0
    except (ValueError, TypeError):
        average_price = 0.0

    average_price_by_shares: float = average_price * shares

    try:
        # Je fais comme vu précédemment, je tape l'API pour prendre son type
        ticker = yf.Ticker(query)
        instrument_data = InstrumentData(query)
        info = ticker.info
        raw_type: str = info.get("quoteType", "Unknown")
        instrument_type: str = normalize_asset_type(raw_type)

        # J'associe à sa session
        allocations = session['portfolio_allocation']
        # Ajout conditionnel pour s'assurer que l'on n'ajoute pas de position de valeur 0
        if average_price_by_shares > 0:
            allocations[instrument_type] = allocations.get(instrument_type, 0) + average_price_by_shares
            session['portfolio_allocation'] = allocations
            session.modified = True

        # Je vérifie que le total n'est pas 0 pour éviter une division par 0
        total_value: float | int  = sum(allocations.values()) or 1
        portfolio_allocation: list = [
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
            portfolio_allocation=portfolio_allocation,
            instrument_type=instrument_type,
        )

    except Exception as e:
        # Correction si élément manquant avant pour le ticker (ou en tout cas pas d'instru type)
        print(f"Erreur avec le ticker {query}: {e}")
        # On utilise une valeur neutre "N/A" ou "Unknown" pour le type si l'API échoue
        instrument_type: str = "N/A" 

        # Same as above
        allocations = session['portfolio_allocation']
        total_value: float | int = sum(allocations.values()) or 1
        portfolio_allocation: list = [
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


"""
J'ajoute un espace pour obtenir des suggestions d'entreprises
"""
@bp_portfolio.route('/api/search-suggestions')
def search_suggestions():
    query:str = request.args.get("q","").strip()
    if len(query) < 2:
        return jsonify([])

    results: list = search(query).get("quotes", [])
    suggestions: list = []
    for r in results[:5]:
        suggestions.append({
            "symbol": r.get("symbol"),
            "name": r.get("shortname") or r.get("longname", ""),
            "type": r.get("quoteType", "Unknown")
        })
    return jsonify(suggestions)


"""
Ajout d'un reset pour le bouton et remettre tout à jour
"""
@bp_portfolio.route('/reset', methods=['POST'])
def reset_portfolio():
    session.pop('portfolio_allocation', None)
    return redirect(url_for('bp_portfolio.portfolio'))
