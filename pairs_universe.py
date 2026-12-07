"""
pairs_universe.py - Suggested pairs for the Pairs Trading page.

Sources:
  - The course notebook's commodity and crypto examples (gold, crude oil, bitcoin)
  - "50 well-known pairs That Hedge Funds implement in Pairs Trading Algo" (T Z J Y, Medium, 2024).
    The article calls its list hypothetical candidates: they still need a cointegration test.
Pairs whose tickers have since been delisted or renamed are noted or excluded.
"""
SOURCE_URL = ("https://medium.com/@tzjy/"
              "50-well-known-pairs-that-hedge-funds-implement-in-pairs-trading-algo-ce7e8e449a76")
NOTEBOOK_LABEL = "Course notebook (commodities & crypto)"

# (sector, ticker X, name X, ticker Y, name Y, note)
_PAIRS = [
    (NOTEBOOK_LABEL, "GC=F", "Gold futures", "BTC-USD", "Bitcoin", "The notebook's backtest example."),
    (NOTEBOOK_LABEL, "GC=F", "Gold futures", "CL=F", "Crude oil futures", ""),
    (NOTEBOOK_LABEL, "CL=F", "Crude oil futures", "BTC-USD", "Bitcoin", ""),

    ("Technology", "AAPL", "Apple", "MSFT", "Microsoft", ""),
    ("Technology", "GOOGL", "Alphabet (Google)", "META", "Meta (Facebook)", ""),
    ("Technology", "CSCO", "Cisco", "JNPR", "Juniper Networks",
     "Juniper was acquired by HPE in 2025, so its price data stops in 2025."),
    ("Technology", "INTC", "Intel", "AMD", "AMD", ""),
    ("Technology", "NVDA", "NVIDIA", "AMD", "AMD", ""),

    ("Consumer Goods", "KO", "Coca-Cola", "PEP", "PepsiCo", ""),
    ("Consumer Goods", "PG", "Procter & Gamble", "CL", "Colgate-Palmolive", ""),
    ("Consumer Goods", "F", "Ford", "GM", "General Motors",
     "Listed under both Consumer Goods and Consumer Discretionary in the article."),
    ("Consumer Goods", "NKE", "Nike", "ADDYY", "Adidas (US ADR)", ""),
    ("Consumer Goods", "PM", "Philip Morris", "MO", "Altria", ""),

    ("Energy", "XOM", "ExxonMobil", "CVX", "Chevron", ""),
    ("Energy", "SLB", "Schlumberger", "HAL", "Halliburton", ""),
    ("Energy", "COP", "ConocoPhillips", "OXY", "Occidental Petroleum", ""),
    ("Energy", "BP", "BP", "SHEL", "Shell", ""),
    ("Energy", "MRO", "Marathon Oil", "DVN", "Devon Energy",
     "Marathon Oil was acquired by ConocoPhillips in 2024, so its price data stops in 2024."),

    ("Financial", "JPM", "JPMorgan Chase", "BAC", "Bank of America", ""),
    ("Financial", "GS", "Goldman Sachs", "MS", "Morgan Stanley", ""),
    ("Financial", "C", "Citigroup", "WFC", "Wells Fargo", ""),
    ("Financial", "SCHW", "Charles Schwab", "AMTD", "TD Ameritrade",
     "TD Ameritrade was acquired by Schwab in 2020; little or no price data is available."),
    ("Financial", "BLK", "BlackRock", "STT", "State Street", ""),

    ("Healthcare", "PFE", "Pfizer", "MRK", "Merck", ""),
    ("Healthcare", "JNJ", "Johnson & Johnson", "PG", "Procter & Gamble",
     "A cross-sector pair: healthcare vs consumer goods."),
    ("Healthcare", "ABBV", "AbbVie", "LLY", "Eli Lilly", ""),
    ("Healthcare", "UNH", "UnitedHealth", "ELV", "Elevance Health (formerly Anthem)",
     "Anthem renamed itself Elevance Health in 2022; ticker ANTM is now ELV."),
    ("Healthcare", "AMGN", "Amgen", "GILD", "Gilead Sciences", ""),

    ("Retail", "WMT", "Walmart", "TGT", "Target", ""),
    ("Retail", "HD", "Home Depot", "LOW", "Lowe's", ""),
    ("Retail", "M", "Macy's", "JWN", "Nordstrom",
     "Nordstrom was taken private in 2025, so its price data stops in 2025."),
    ("Retail", "COST", "Costco", "BJ", "BJ's Wholesale Club", ""),
    ("Retail", "BBY", "Best Buy", "GME", "GameStop", ""),

    ("Telecommunications", "T", "AT&T", "VZ", "Verizon", ""),
    ("Telecommunications", "CMCSA", "Comcast", "CHTR", "Charter Communications", ""),
    ("Telecommunications", "LUMN", "Lumen (formerly CenturyLink)", "FYBR", "Frontier Communications",
     "Frontier was acquired by Verizon; its last trading day was 16 January 2026."),

    ("Industrial", "BA", "Boeing", "LMT", "Lockheed Martin", ""),
    ("Industrial", "CAT", "Caterpillar", "DE", "Deere & Co.", ""),
    ("Industrial", "HON", "Honeywell", "GE", "General Electric", ""),
    ("Industrial", "RTX", "RTX (Raytheon)", "NOC", "Northrop Grumman", ""),
    ("Industrial", "UNP", "Union Pacific", "NSC", "Norfolk Southern", ""),

    ("Utilities", "DUK", "Duke Energy", "SO", "Southern Co.", ""),
    ("Utilities", "EXC", "Exelon", "D", "Dominion Energy", ""),
    ("Utilities", "NEE", "NextEra Energy", "AEP", "American Electric Power", ""),
    ("Utilities", "PCG", "PG&E", "ED", "Consolidated Edison", ""),
    ("Utilities", "XEL", "Xcel Energy", "FE", "FirstEnergy", ""),

    ("Consumer Discretionary", "MCD", "McDonald's", "SBUX", "Starbucks", ""),
    ("Consumer Discretionary", "YUM", "Yum! Brands", "DPZ", "Domino's Pizza", ""),
    ("Consumer Discretionary", "TSLA", "Tesla", "NIO", "Nio", ""),
    ("Consumer Discretionary", "BKNG", "Booking Holdings", "EXPE", "Expedia Group", ""),
]

PAIRS = [
    {"sector": s, "x": x, "x_name": xn, "y": y, "y_name": yn, "note": note}
    for s, x, xn, y, yn, note in _PAIRS
]

# Pairs from the article that can't be tested any more
EXCLUDED = [
    ("T-Mobile (TMUS) vs Sprint (S)",
     "Sprint merged into T-Mobile in 2020, and the ticker S now belongs to a different company."),
    ("Dish Network (DISH) vs DirecTV",
     "DirecTV is not traded separately, and Dish merged into EchoStar."),
]

SECTORS = list(dict.fromkeys(p["sector"] for p in PAIRS))


def pairs_in(sector):
    return [p for p in PAIRS if p["sector"] == sector]


def pair_label(p):
    return f"{p['x_name']} ({p['x']}) vs {p['y_name']} ({p['y']})"