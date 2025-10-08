#YFINANCE
#IMPORT DES LIBRAIRIES
import yfinance as yf
import requests, io 
import json
import pandas as pd
from datetime import datetime, timedelta
import time
import numpy as np


"""
GARDER LES DATA POUR EVITER DE FAIRE TROP DE CALL API
"""
class YfinanceData:
    def __init__(self, ticker: str):
        self.ticker = yf.Ticker(ticker)
        self.info = None
        self._financials = None
        self._hist_1y = None
        self._hist_5y = None
    
    def intro_data(self) -> dict:
        if self.info is None:
            #ON TELCHARGE 1 FOIS LA DATA
            self.info = self.ticker.info
        return self.info
    
    def financials_data(self) -> pd.DataFrame:
        if self._financials is None:
            #Pareil on check si vide sinon on prend la valeur
            self._financials = self.ticker.financials
        return self._financials

    def history_1y(self) -> pd.DataFrame:
        if self._hist_1y is None:
            #ON TELCHARGE 1 FOIS LA DATA
            self._hist_1y = self.ticker.history(period="1y", interval="1d")
        return self._hist_1y

    def history_5y(self) -> pd.DataFrame:
        if self._hist_5y is None:
            #ON TELCHARGE 1 FOIS LA DATA
            self._hist_5y = self.ticker.history(period="5y", interval="1d")
        return self._hist_5y
    
    def risk_free_eur(self) -> float:
        #Risk-Free Europe
        # Pour 1 an taux officiel (ECB) : YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_1Y
        # Pour 3 mois taux officiel (ECB): YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_3M
        url = ("https://data-api.ecb.europa.eu/service/data/"
            "YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_3M"
            "?lastNObservations=1&format=csvdata")
        r = requests.get(url, timeout=10)
        df = pd.read_csv(io.StringIO(r.text))
        latest_yield_percent = df['OBS_VALUE'].iloc[-1]
        risk_free_eur = float(latest_yield_percent) / 100.0
        return risk_free_eur
    
"""
PRIX & VOLUMES HISTORIQUES
"""
class PrixVolHistoriques(YfinanceData):
    def prix_cours(self)-> float:
        #PRIX COURS
        return self.intro_data().get('currentPrice')
 
    def prix_vol_histo_1_year(self) -> pd.DataFrame:
        #PRIX HISTO + VOL 1 AN
        hist_1y = self.history_1y()
        return hist_1y[['Open','High','Low','Close','Volume']]
    
    def prix_vol_histo_5_years(self) -> pd.DataFrame:
        #PRIX HISTO + VOL 5 ANS
        hist_5y = self.history_5y()
        return hist_5y[['Open','High','Low','Close','Volume']]

"""
COACS : DIVIDENDS & SPLITS HISTO
"""
class DivSplitsHistoriques(YfinanceData):
    def dividends_split_events(self) -> pd.DataFrame:
        #DIVIDENDES + STOCK SPLIT <<< LES ANNONCES SONT SENSE SE TROUVER ICI, EN DESSOUS ONLY HISTORIC >>>:
        dividends_split_events = self.ticker.actions
        #print(dividends_split_events)
        return dividends_split_events

    def dividends_5_years(self) -> pd.DataFrame:
        #DIVIDENDES HISTORIQUE 5 YEARS (Faire moins en période useless 5y)
        #hist = ticker.history(period="5y", interval="1d")
        Dividends_column = ['Dividends']
        hist_filtered_div = self.history_5y()[Dividends_column]
        dividends_5_years = hist_filtered_div[hist_filtered_div["Dividends"]!=0]
        return dividends_5_years

    def splits_5_years(self) -> pd.DataFrame:
        #STOCK SPLITS HISTORIQUE 5 YEARS (Faire moins en période useless 5y)
        #hist = self.ticker.history(period="25y", interval="1d")
        Stocks_Split_column = ["Stock Splits"]
        Stock_splits = self.history_5y()[Stocks_Split_column]
        splits_5_years = Stock_splits[Stock_splits['Stock Splits']!=0]
        return splits_5_years

"""
VALUES FROM 'financial' DOCS : Average Shares
"""
class FinancialsData(YfinanceData):
    def last_diluted_average_shares(self)-> float | int:
        # GETTING LAST DILUTED AVERAGE SHARES
        for ligne in self.financials_data().loc["Diluted Average Shares"] :
            if pd.notna(ligne):
                last_diluted_average_shares = ligne
                return last_diluted_average_shares

"""
MARKET CAPS + CAGR
"""
class MarketCapsCAGR(YfinanceData):
    def Market_Cap_LY(self) -> float | int:
        #objet ticker est l'objet yfinance.ticker avec double ticker on obtient le symbol
        fd = FinancialsData(self.ticker.ticker)
        # GETTING CLOSE PRICE 1Y AGO
        for i in self.history_1y()['Close']:
            if pd.notna(i):
                close_price_LY = i
                break
        # CALCUL MARKETCAP LY
        #Mix last year price * Diluted Average Shares
        Market_Cap_LY = close_price_LY * fd.last_diluted_average_shares()
        return Market_Cap_LY

    def Market_Cap_Current(self) -> float | int:
        #GETTING MARKETCAP CURRENT
        Market_Cap_Current = self.intro_data()["marketCap"]
        return Market_Cap_Current

    def market_cap_YF_Curr_LY_date_delta(self):
        #Diff dates for CAGR
        market_cap_YF_Current_date = self.history_1y().index[-1].date()
        market_cap_YF_LY_date = self.history_1y().index[0].date()
        market_cap_YF_Curr_LY_date_delta = market_cap_YF_Current_date - market_cap_YF_LY_date
        return market_cap_YF_Curr_LY_date_delta

    def CAGR(self) -> float:
        #CAGR
        years = self.market_cap_YF_Curr_LY_date_delta().days / 365.0
        CAGR = (self.Market_Cap_Current() / self.Market_Cap_LY()) ** (1 / years) - 1
        return CAGR

"""
RETURNS + DRAWDOWN
"""
class ReturnsDrawdown:
    def __init__(self, ticker):
        self.ydata = YfinanceData(ticker)
        self.MktCAGR = MarketCapsCAGR(ticker)

    def cumul_return(self) -> float:
        #Calculer cumul_return : (Market Cap Y-1 (calculer soit même) / Market Cap Y (info MarketCap))
        cumul_return = (self.MktCAGR.Market_Cap_Current() / self.MktCAGR.Market_Cap_LY())-1
        return cumul_return

    def annual_return(self) -> float:
        #Annual_return = (1 + cumul_return) ** (252/len(returns)) - 1
        annual_return = (1 + self.cumul_return()) ** (252/len(self.ydata.history_1y()['Close']))-1
        return annual_return

    def drawdown(self) -> tuple:
        #Drawdown 
        prices_yf = self.MktCAGR.history_1y()['Close'].dropna()
        daily_returns = prices_yf.pct_change().dropna()
        #valeur cumulée normalisée à 1
        cumulative = (1 + daily_returns).cumprod()
        cumulative.iloc[0] = 1.0  # s'assure que la série commence à 1 si besoin
        #plus haut historique à chaque date
        rolling_max = cumulative.cummax()
        #Drawdown et max drawdown
        drawdown = cumulative / rolling_max - 1
        return drawdown, cumulative

    def max_drawdown(self) -> tuple:
        drawdown_series, cumulative = self.drawdown()
        max_drawdown = drawdown_series.min()   # valeur négative
        #dates associées (date du trough et date du peak précédent)
        trough_date = drawdown_series.idxmin()
        period_drawdown = peak_date_before_trough = cumulative[:trough_date].idxmax()
        return max_drawdown, period_drawdown, peak_date_before_trough, trough_date

"""
VOLATILITY + SHARPE RATIO
"""
class VolatSharpeRatio:
    def __init__(self, ticker):
        self.ydata = YfinanceData(ticker)
        self.RetDraw = ReturnsDrawdown(ticker) 
        self.MktCAGR = MarketCapsCAGR(ticker)

    def Volatility_close(self) -> float:
        #Volat close
        prices_yf = self.MktCAGR.history_1y()['Close'].dropna()
        Daily_return_Close = np.log(prices_yf / prices_yf.shift(1))
        Volatility_close = Daily_return_Close.std()
        return Volatility_close

    def Volatility_yearly(self) -> float:
        #Volat yearly
        prices_yf = self.MktCAGR.history_1y()['Close'].dropna()
        Volatility_yearly = self.Volatility_close() * np.sqrt(len(prices_yf))
        return Volatility_yearly
        
    def sharpe_ratio(self) -> float:
        #Sharpe Ratio Calcul
        sharpe_ratio = (self.RetDraw.annual_return() - self.ydata.risk_free_eur())/self.Volatility_yearly()    
        return sharpe_ratio

"""
LES NEWS DES TICKERS SELECTIONNES
"""
class NewsYfinance(YfinanceData):
    def news_of_today(self) -> list:
        news = self.ticker.news
        news_today: list = []
        if not news:
            print("Aucune news disponible pour cet instrument.")

        else:
            for i, article in enumerate(news):
                if i < 5: 
                    header: str = f"📰 ARTICLE {i+1}"
                    # Accéder aux données via le sous-dictionnaire 'content'
                    content= article.get('content', {})
                    publisher = content.get('provider',{})

                    # Récupération des données avec valeurs par défaut
                    title = content.get('title', 'Titre non disponible')
                    summary = content.get('summary', 'Aucun résumé disponible')
                    pub_date = content.get('pubDate', 'Date non disponible')
                    publisher = publisher.get('displayName', 'Source non disponible')

                    #Changemeent de la date pour que ce soit plus clean
                    formated_date: str = pub_date.replace('T'," ").replace("Z","")

                    news_today.append({
                            "Header": header,
                            "Title": title,
                            "Summary" : summary,
                            "Date":formated_date,
                            "Source":publisher,
                    })
            return news_today

"""
Holders & ESG
"""

class HoldingsESG(YfinanceData):
    
    def major_holders_new(self) -> dict:
        major_holders_rank = self.ticker.major_holders
        #Prendre la première colonne
        #Check en cas de total missing et eviter erreurs a nouveau 
        if major_holders_rank is None or major_holders_rank.empty:
        # retourne un dict vide ou des valeurs par défaut
            return {
                'insidersPercentHeld': 'N/A',
                'institutionsPercentHeld': 'N/A',
                'institutionsFloatPercentHeld': 'N/A',
            }
        first_col = major_holders_rank.iloc[:, 0]
        insidersPercentHeld = first_col.get('insidersPercentHeld', 'N/A')
        institutionsPercentHeld = first_col.get('institutionsPercentHeld', 'N/A')
        institutionsFloatPercentHeld = first_col.get('institutionsFloatPercentHeld', 'N/A')
                
        #Extraire les valeurs
        major_holders : dict = {
                    'Insiders % Held': f"{float(insidersPercentHeld)*100:,.2f}%",
                    'Institutions % Held': f"{float(institutionsPercentHeld)*100:,.2f}%",
                    'Institutions Float % Held': f"{float(institutionsFloatPercentHeld)*100:,.2f}%",
                }   
        return major_holders
    
    
    def get_insider_transactions(self) -> pd.DataFrame:
        get_insider_transactions_rank = self.ticker.insider_transactions
        #print(get_insider_transactions_rank)
        return get_insider_transactions_rank
    
    def mutualfund_holders(self)-> dict:
        mf_df: pd.DataFrame = self.ticker.mutualfund_holders
        # garder les 5 premières lignes, ou plus si vous voulez
        mf_df = mf_df.head(5)

        # convertir en liste de dictionnaires
        data: list = []
        for _, row in mf_df.iterrows():
            data.append({
                "Holder": row["Holder"],
                "pctHeld": f"{float(row['pctHeld'])*100:.2f}%",   # en %
                "Value": f"{int(row['Value']):,}"                # formatage nombre
            })
        return data

    def ESG_score_simple(self) -> dict:
        ESG_score_sustain: pd.DataFrame = self.ticker.sustainability
        #Check en cas de total missing et eviter erreurs a nouveau 
        if ESG_score_sustain is None or ESG_score_sustain.empty:
        # retourne un dict vide ou des valeurs par défaut
            return {
                'totalEsg': 'N/A',
                'environmentScore': 'N/A',
                'socialScore': 'N/A',
                'governanceScore': 'N/A',
            }
        #Prendre la première colonne
        first_col = ESG_score_sustain.iloc[:, 0]
                
        #Extraire les valeurs
        scores: dict = {
                    'Total ESG': first_col.get('totalEsg', 'N/A'),
                    'Environment Score': first_col.get('environmentScore', 'N/A'),
                    'Social Score': first_col.get('socialScore', 'N/A'),
                    'Governance Score': first_col.get('governanceScore', 'N/A'),
                }
                
        #print("\nRESULTAT:")
        #for k, v in scores.items():
        #            print(f"{k}: {v}")
        return scores

"""
#obj = HoldingsESG("AAPL")
#print(obj.major_holders_new())
#{'insidersPercentHeld': '1.97%', 'institutionsPercentHeld': '63.64%', 'institutionsFloatPercentHeld': '64.92%'}
#obj = HoldingsESG("AAPL")
#print(obj.get_insider_transactions())
#big list of positions of insiders

#obj = HoldingsESG("AAPL")
#print(obj.mutualfund_holders())
#  Date Reported                                             Holder  pctHeld     Shares         Value  pctChange
#0    2025-06-30  VANGUARD INDEX FUNDS-Vanguard Total Stock Mark...   0.0324  480283704  120995473595     0.0120
#1    2025-06-30       VANGUARD INDEX FUNDS-Vanguard 500 Index Fund   0.0286  423950930  106803839334     0.0157
#2    2025-07-31  Fidelity Concord Street Trust-Fidelity 500 Ind...   0.0128  189326715   47696133254     0.0004
"""