# Je vais la connection avec Yfinance_ratios.py et lui dis d'aller importer ces classes
from .yfinance_ratios import (
    YfinanceData,
    PrixVolHistoriques,
    DivSplitsHistoriques,
    FinancialsData,
    MarketCapsCAGR,
    ReturnsDrawdown,
    VolatSharpeRatio,
    NewsYfinance,
    HoldingsESG,
)

#Je fais une classe générale pour renvoyer plus facilement vers app.py et réfléter ensuite sur le site
class InstrumentData:
    def __init__(self, ticker: str):
        self.yf = YfinanceData(ticker)
        self.pricevol = PrixVolHistoriques(ticker)
        self.divsplits = DivSplitsHistoriques(ticker)
        self.financials = FinancialsData(ticker)
        self.market = MarketCapsCAGR(ticker)
        self.returns = ReturnsDrawdown(ticker)
        self.volat = VolatSharpeRatio(ticker)
        self.news = NewsYfinance(ticker) 
        self.holders = HoldingsESG(ticker)

        #Ajout de quelques info utilisable plus souvent que les autres (currency etc)
        info = self.yf.intro_data()
        self.ticker = ticker.upper()
        self.name = info.get("shortName", "")
        self.company = info.get("longName", "")
        self.currency = info.get("currency", "")
        self.price = info.get("currentPrice", 0)
        self.market_cap = info.get("marketCap", 0)
        self.instru_type = info.get("quoteType","")

        #Je voulais faire un moyen de checker pour ne pas avoir d'erreur sur le site, ChatGPT m'a donné ça je l'ai gardé sur le moment
        #Mais en soit, si je l'avais fait je l'aurais réadapté one by one pour toutes les formules (en vrai pas sur que j'aurais eu le temps)
        try:
            self.market_cap_ly = self.market.Market_Cap_LY()
        except Exception:
            self.market_cap_ly = None

        try:
            self.cagr = self.market.CAGR()
        except Exception:
            self.cagr = None

        try:
            self.cumul_return = self.returns.cumul_return()
            self.annual_return = self.returns.annual_return()
            self.max_drawdown = self.returns.max_drawdown()
        except Exception:
            self.cumul_return = self.annual_return = self.max_drawdown = None

        try:
            self.volatility = self.volat.Volatility_yearly()
            self.sharpe = self.volat.sharpe_ratio()
        except Exception:
            self.volatility = self.sharpe = None

        try:
            self.major_holders = self.holders.major_holders_new()
            self.insider_transac = self.holders.get_insider_transactions()
        except Exception:
            self.insider_transac = self.insider_transac = None

        try:
            self.mutualfund_holders = self.holders.mutualfund_holders()
            self.ESG_score = self.holders.ESG_score_simple()
        except Exception:
            self.mutualfund_holders = self.ESG_score = None
        try:
            self.holdings = []
            
        except Exception:
            self.holdings = []
            self.mutualfund_holders = []
            self.major_holders = {}
            self.ESG_score = {}

        #Quand je veux faire du testing
        #print(self.ESG_score)
        #print(self.holdings)
        #hist = self.pricevol.prix_vol_histo_1_year()
        #print(hist.head())
 

                    
