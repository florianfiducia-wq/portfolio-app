from flask import Blueprint, render_template
from flask import render_template, request, jsonify, redirect, url_for, Blueprint
import yfinance as yf
from yahooquery import search
from services.instrument_data import InstrumentData
import plotly
import plotly.graph_objects as go
import plotly.express as px
import json
import pandas as pd
import mistune

bp_screener: Blueprint = Blueprint('bp_screener', __name__, template_folder='templates', static_folder='static', url_prefix='')

@bp_screener.route('/screener')
def screener():
    #Ici je lui dit de prendre la variable indiqué par le client ou valeur de base AAPL au lieu de Error Attribute
    query: str = request.args.get("query", "").strip()
    if not query:
        query: str = "AAPL"
    #Je prend le ticker du client et le garde en mémoire
    ticker = yf.Ticker(query)
    #la je prend les info dans Yfinance
    info: dict = ticker.info
    currency: str = info.get('currency','')
    change_raw: float | int = info.get('regularMarketChange', 0)  
    percent_raw: float | int = info.get('regularMarketChangePercent', 0)
    #Ici je viens mapper avec ce que j'ai mis dans le fichier InstrumentData pour faire les connection avec ticker et autres data a remonter
    instrument = InstrumentData(query)
    news_list: list = instrument.news.news_of_today()
    ESG_score: list = instrument.holders.ESG_score_simple()
    major_holders: dict = instrument.holders.major_holders_new()
    insider_transac: pd.DataFrame = instrument.holders.get_insider_transactions()
    mutualfund_holders: dict = instrument.holders.mutualfund_holders()
    #Déterminer le signe +/- de variation
    sign = "+" if change_raw >= 0 else "-"
    #Formatter les valeurs absolues
    change_formatted: str = f"{abs(change_raw):,.2f}".replace(",", " ")
    percent_formatted: str = f"{abs(percent_raw):,.2f}".replace(",", " ")
    regularMarketChangeSign: str = f"{sign}{change_formatted}"
    regularMarketChangePercentSign: str = f"{sign}{percent_formatted}"
    
    #Formater l'overview avec mistune
    overview_formatted = mistune.create_markdown(renderer=mistune.HTMLRenderer())

    #Espace Créa du Graphique sur 1y
    df: pd.DataFrame = instrument.pricevol.prix_vol_histo_1_year()
    df.index = pd.to_datetime(df.index)
    fig = go.Figure()
    #Je génére le graph avec les données d'indiqué
    p = px.line(df, x=df.index, 
                y=["Close","Low","High"], 
                title=f"Evolution of {instrument.company}", 
                labels={"value":f"Price in {instrument.currency}"})
    p.update_layout(
        font_color="white",
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',
    )
    #Convertir en JSON pour le template
    graph_json: str = json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)

    #Les données que je renvoi sur le screener
    instrument: dict = {
        "ticker": query.upper(),
        "name": info.get('shortName',""),
        "price": f"{info.get('currentPrice',0)}"+" "+f"{info.get('currency',0)}",
        "change": regularMarketChangeSign,
        "percent": regularMarketChangePercentSign,
        "stats": {
            "Company":info.get("longName"),
            "Type": info.get("quoteType"),
            "country & market": (info.get("country")or "") +" - "+ (info.get("fullExchangeName","")or""),
            "Industry": info.get('industry',""),
            "YTD Return": f"{instrument.cumul_return*100:,.2f}%"if instrument.cumul_return is not None else "",
            "Market Cap.": f"{info.get('marketCap',0):,.2f}".replace(",", ",").replace(".", ".")+" "+info.get('currency',""),
            "Employees" : "{:,}".format(info.get('fullTimeEmployees',0)).replace(",", ","),
            #"Sharpe Ratio": f"{instrument.sharpe:,.2f}",
            "Dividend Yield": info.get('dividendRate',0),
            #"Beta (SV)": f"{info.get('beta',0):,.3f}"
        },
        "overview": {
            "overview": overview_formatted(info.get("longBusinessSummary","")),
        },
        "performance":[
            {"ratio" : "Return on Equity (ROE)", "valeur" : f"{info.get('returnOnEquity',0)*100:,.2f}%", "description": "Rentabilité des capitaux propres", "status": "✅ to compare with the market." if info.get('returnOnEquity', 0) >= 0.15 else ("⚠️ to compare with the market." if info.get('returnOnEquity', 0) >= 0.08 else "🔴 to compare with the market.")},
            {"ratio" : "Return on Assets (ROA)", "valeur" : f"{info.get('returnOnAssets',0)*100:,.2f}%", "description": "Efficacité d'utilisation des actifs", "status": "✅ to compare with the market." if info.get('returnOnAssets', 0) >= 0.08 else ("⚠️ to compare with the market." if info.get('returnOnAssets', 0) >= 0.04 else "🔴 to compare with the market.")},
            {"ratio": "CAGR", "valeur": f"{instrument.cagr*100:,.2f}%" if instrument.cagr is not None else "N/A", "description": "Taux de croissance annuel composé", "status": "✅ to compare with the market." if instrument.cagr is not None and instrument.cagr >= 0.15 else ("⚠️ to compare with the market." if instrument.cagr is not None and instrument.cagr >= 0.05 else ("🔴 to compare with the market." if instrument.cagr is not None else "N/A"))},
            {"ratio" : "Revenue Growth", "valeur" : f"{info.get('revenueGrowth',0)*100:,.2f}%", "description": "Croissance du chiffre d'affaires", "status": "✅ to compare with the market." if info.get('revenueGrowth', 0) >= 0.1 else ("⚠️ to compare with the market." if info.get('revenueGrowth', 0) >= 0 else "🔴 to compare with the market.")},
            {"ratio" : "Earnings Growth", "valeur" :  f"{info.get('earningsGrowth',0)*100:,.2f}%", "description": "Croissance du bénéfice net", "status": "✅ to compare with the market." if info.get('earningsGrowth', 0) >= 0.1 else ("⚠️ to compare with the market." if info.get('earningsGrowth', 0) >= 0 else "🔴 to compare with the market.")},
            {"ratio" : "Dividend Yield", "valeur" : f"{info.get('dividendYield',0):,.2f}%", "description": "Rendement du dividende", "status": "✅ to compare with the market." if info.get('dividendYield', 0) >= 0.04 else ("⚠️ to compare with the market." if info.get('dividendYield', 0) >= 0.02 else "🔴 to compare with the market.")},
            {"ratio" : "5Y Avg Dividend Yield", "valeur" :  f"{info.get('fiveYearAvgDividendYield',0):,.2f}%", "description": "Rendement moyen historique", "status": "✅ to compare with the market." if info.get('fiveYearAvgDividendYield', 0) >= 0.05 else ("⚠️ to compare with the market." if info.get('fiveYearAvgDividendYield', 0) >= 0.03 else "🔴 to compare with the market.")},
        ],
        "riskandvolatility":[
            {"ratio" : "Beta", "valeur" : f"{info.get('beta',0):,.2f}", "description": "Volatilité vs marché", "status": "✅ to compare with the market." if info.get('beta', 0) <= 1 else ("⚠️ to compare with the market." if info.get('beta', 0) <= 1.5 else "🔴 to compare with the market.")},
            {"ratio" : "Volatilité Annuelle", "valeur" : f"{instrument.volatility*100:,.2f}%" if instrument.volatility is not None else "", "description": "Risque de prix annuel", "status": "✅ to compare with the market." if instrument.volatility is not None and instrument.volatility <0.2 else ("⚠️ to compare with the market." if instrument.volatility is not None and instrument.volatility <= 0.35 else "🔴 to compare with the market.")},
            {"ratio": "Max Drawdown", "valeur": f"{instrument.max_drawdown[0]*100:,.2f}%" if instrument.max_drawdown is not None else "N/A", "description": "Pire perte sur l'année", "status": "✅ to compare with the market." if instrument.max_drawdown is not None and instrument.max_drawdown[0] > -0.15 else ("⚠️ to compare with the market." if instrument.max_drawdown is not None and instrument.max_drawdown[0] >= -0.30 else ("🔴 to compare with the market." if instrument.max_drawdown is not None else "N/A"))},
            {"ratio" : "Sharpe Ratio", "valeur" : f"{instrument.sharpe:,.2f}" if instrument.sharpe is not None else "", "description": "Rendement ajusté du risque", "status": "🔴 to compare with the market." if instrument.sharpe is None else "✅ to compare with the market." if instrument.sharpe == 1 else ("⚠️ to compare with the market." if instrument.sharpe >= 0.5 else "🔴 to compare with the market.")},
            {"ratio" : "Current Ratio", "valeur" :  f"{info.get('currentRatio',0):,.2f}", "description": "Liquidité à court terme", "status": "✅ to compare with the market." if info.get('currentRatio', 0) == 1 else ("⚠️ to compare with the market." if info.get('currentRatio', 0) >= 0.8 else "🔴 to compare with the market.")},
            {"ratio" : "Quick Ratio", "valeur" : f"{info.get('quickRatio',0):,.2f}", "description": "Liquidité immédiate", "status": "✅ to compare with the market." if info.get('quickRatio', 0) == 1 else ("⚠️ to compare with the market." if info.get('quickRatio', 0) >= 0.8 else "🔴 to compare with the market.")},
            {"ratio" : "Debt to Equity", "valeur" :  f"{info.get('debtToEquity',0):,.2f}%", "description": "Niveau d'endettement", "status": "✅ to compare with the market." if info.get('debtToEquity', 0) <= 1 else ("⚠️ to compare with the market." if 1 < info.get('debtToEquity', 0) > 2 else "🔴 to compare with the market.")},
        ],
        "fundamentals":[
            {"ratio" : "P/E Trailing", "valeur" : f"{info.get('trailingPE',0):,.2f}", "description": "Prix/bénéfice passé", "status": "✅ to compare with the market." if 10 <= info.get('trailingPE', 0) <= 20 else ("⚠️ to compare with the market." if 20 < info.get('trailingPE', 0) <= 30 else "🔴 to compare with the market.")},
            {"ratio" : "P/E Forward", "valeur" : f"{info.get('forwardPE',0):,.2f}", "description": "Prix/bénéfice futur", "status": "✅ to compare with the market." if info.get('forwardPE',0) is not None and 10 <= info.get('forwardPE',0) <= 20 else ("⚠️ to compare with the market." if info.get('forwardPE',0) is not None and 20 < info.get('forwardPE',0) <= 30 else "🔴 to compare with the market.")},
            {"ratio": "EPS Current Year", "valeur": f"{info.get('epsCurrentYear',0):,.2f} {info.get('currency',0)}" if f"{info.get('epsCurrentYear',0):,.2f}" is not None else "N/A", "description": "Gains par actions", "status": "✅ to compare with the market." if info.get('epsCurrentYear',0) is not None and  info.get('epsCurrentYear',0) >= 5 else ("⚠️ to compare with the market." if {info.get('epsCurrentYear',0)} is not None and 2 <= info.get('epsCurrentYear',0) <= 5 else ("🔴 to compare with the market." if f"{info.get('epsCurrentYear',0):,.2f}" is not None else "N/A"))},
            {"ratio" : "Profit Margin", "valeur" : f"{info.get('profitMargins',0):,.2f}", "description": "Marge nette", "status": "✅ to compare with the market." if info.get('profitMargins',0) > 0.10 else ("⚠️ to compare with the market." if 0.05 <= info.get('profitMargins',0) <= 0.10 else "🔴 to compare with the market.")},
            {"ratio" : "Gross Margin", "valeur" :  f"{info.get('grossMargins',0):,.2f}", "description": "Marge brute", "status": "✅ to compare with the market." if info.get('grossMargins', 0) > 0.40 else ("⚠️ to compare with the market." if 0.2 <= info.get('grossMargins', 0) <= 0.4 else "🔴 to compare with the market.")},
            {"ratio" : "Operating Margin", "valeur" : f"{info.get('operatingMargins',0):,.2f}", "description": "Marge opérationnelle", "status": "✅ to compare with the market." if info.get('operatingMargins', 0) >= 0.15 else ("⚠️ to compare with the market." if 0.08 <= info.get('operatingMargins', 0) <= 0.15 else "🔴 to compare with the market.")},
            {"ratio" : "EBITDA Margin", "valeur" :  f"{info.get('ebitdaMargins',0):,.2f}", "description": "Marge d'exploitation", "status": "✅ to compare with the market." if info.get('ebitdaMargins', 0) >= 0.2 else ("⚠️ to compare with the market." if 0.1 < info.get('ebitdaMargins', 0) < 0.2 else "🔴 to compare with the market.")},
            {"ratio" : "Payout Ratio", "valeur" :  f"{info.get('payoutRatio',0):,.2f}", "description": "Part du bénéfice versée", "status": "✅ to compare with the market." if 0.25 < info.get('payoutRatio', 0) <= 0.5 else ("⚠️ to compare with the market." if 0.5 < info.get('payoutRatio', 0) < 0.7 else "🔴 to compare with the market.")},

        ],
        "holders": [
            #{"major_holders": major_holders},
            {"ESG_score": ESG_score},
            {"major_holders": major_holders},
            {"mutualfund_holders":mutualfund_holders},
            #Ajouter les tops managers et salaires
            
        ],
        "news": news_list,
    }
    #Ici je fais le lien entre le html et variable commune vers le fichier .py
    return render_template('screener.html', 
                           instrument=instrument,
                           news=news_list,
                           currency=currency, 
                           ESG_score=ESG_score,
                           major_holders=major_holders,
                           mutualfund_holders=mutualfund_holders,
                           graphJSON=graph_json,
                           px_graph=p.to_html(full_html=False),
                           regularMarketChangeSign=regularMarketChangeSign, 
                           regularMarketChangePercentSign=regularMarketChangePercentSign)


@bp_screener.route('/api/search-suggestions')
#Ici je viens faire une recherche API pour ressortir les 5 instruments qui se rapproche de ce qui est demandé
def search_suggestions():
    query: str = request.args.get("q","").strip()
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

#Tout béte mais utile, si on se trouve sur la route / il me renvoit sur mon screener
@bp_screener.route('/')
def homepage():
    return redirect(url_for('bp_screener.screener'))