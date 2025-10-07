# Je fais une connection avec Yfinance_ratios.py et lui dis d'aller importer ces classes
#Pourquoi je le fais ? Pour faciliter l'ajout d'autres API ou connections si besoin dans le futur
# Et faciliter la lecture et l'usage dans app.py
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
        info: dict = self.yf.intro_data()
        self.ticker: str = ticker.upper()
        self.name: str = info.get("shortName", "")
        self.company: str = info.get("longName", "")
        self.currency: str = info.get("currency", "")
        self.price : float = info.get("currentPrice", 0)
        self.market_cap: float = info.get("marketCap", 0)
        self.instru_type: str = info.get("quoteType","")

        #Je voulais faire un moyen de checker pour ne pas avoir d'erreur sur le site, j'ai consilidé les formuules qui se regroupe en dessous
        try:
            self.market_cap_ly: float = self.market.Market_Cap_LY()
        except Exception:
            self.market_cap_ly = None

        try:
            self.cagr: float = self.market.CAGR()
        except Exception:
            self.cagr = None

        try:
            self.cumul_return: float = self.returns.cumul_return()
            self.annual_return: float = self.returns.annual_return()
            self.max_drawdown: tuple = self.returns.max_drawdown()
        except Exception:
            self.cumul_return = self.annual_return = self.max_drawdown = None

        try:
            self.volatility: float = self.volat.Volatility_yearly()
            self.sharpe: float = self.volat.sharpe_ratio()
        except Exception:
            self.volatility = self.sharpe = None

        try:
            self.major_holders: dict = self.holders.major_holders_new()
            self.insider_transac = self.holders.get_insider_transactions()
        except Exception:
            self.insider_transac = self.insider_transac = None

        try:
            self.mutualfund_holders : list = self.holders.mutualfund_holders()
            self.ESG_score : dict = self.holders.ESG_score_simple()
        except Exception:
            self.mutualfund_holders = self.ESG_score = None
        try:
            self.holdings: list = []
            
        except Exception:
            self.holdings: list = []
            self.mutualfund_holders: list = []
            self.major_holders: dict = {}
            self.ESG_score: dict = {}

        #Quand je veux faire du testing
        #print(self.ESG_score)
        #print(self.holdings)
        #hist = self.pricevol.prix_vol_histo_1_year()
        #print(hist.head())
 

                    
