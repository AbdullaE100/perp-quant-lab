"""Fetch daily klines + funding history for a curated liquid-crypto perp universe.
Caches to research/prices.csv and research/funding.csv. Public Binance data."""
import json, time, urllib.request, sys
import pandas as pd

BASE = "https://fapi.binance.com"
# Curated liquid crypto perps (exclude tokenized stocks/commodities). We keep
# only those with enough daily history after fetching.
CANDIDATES = ["BTCUSDT","ETHUSDT","BNBUSDT","SOLUSDT","XRPUSDT","DOGEUSDT","ADAUSDT",
 "AVAXUSDT","LINKUSDT","LTCUSDT","DOTUSDT","TRXUSDT","UNIUSDT","ATOMUSDT","ETCUSDT",
 "XLMUSDT","BCHUSDT","FILUSDT","NEARUSDT","APTUSDT","ARBUSDT","OPUSDT","INJUSDT",
 "SUIUSDT","AAVEUSDT","ICPUSDT","ALGOUSDT","SANDUSDT","GALAUSDT","GRTUSDT","1000PEPEUSDT",
 "WLDUSDT","SEIUSDT","TIAUSDT","RUNEUSDT","ENAUSDT","ORDIUSDT","DYDXUSDT","JUPUSDT","ZECUSDT"]

def get(url):
    for _ in range(4):
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                return json.load(r)
        except Exception as e:
            time.sleep(1)
    raise RuntimeError(f"failed: {url}")

def fetch_klines(sym, interval="1d", limit=1500):
    url = f"{BASE}/fapi/v1/klines?symbol={sym}&interval={interval}&limit={limit}"
    raw = get(url)
    return pd.DataFrame({
        "date": pd.to_datetime([k[0] for k in raw], unit="ms"),
        sym: [float(k[4]) for k in raw],  # close
    }).set_index("date")

def fetch_funding(sym, limit=1000):
    # 8h funding; paginate back ~2 years
    out=[]; end=None
    for _ in range(6):
        url=f"{BASE}/fapi/v1/fundingRate?symbol={sym}&limit={limit}"
        if end: url+=f"&endTime={end}"
        chunk=get(url)
        if not chunk: break
        out=chunk+out
        end=chunk[0]["fundingTime"]-1
        if len(chunk)<limit: break
        time.sleep(0.1)
    if not out: return None
    return pd.DataFrame({
        "date": pd.to_datetime([f["fundingTime"] for f in out], unit="ms"),
        sym: [float(f["fundingRate"]) for f in out],
    }).set_index("date")

MIN_BARS = 400
prices=[]; fundings=[]; kept=[]
for s in CANDIDATES:
    try:
        k=fetch_klines(s)
        if len(k)>=MIN_BARS:
            prices.append(k); kept.append(s)
            f=fetch_funding(s)
            if f is not None: fundings.append(f)
            print(f"  {s}: {len(k)} daily bars")
        else:
            print(f"  {s}: only {len(k)} bars — dropped")
        time.sleep(0.12)
    except Exception as e:
        print(f"  {s}: error {e}")

px=pd.concat(prices,axis=1).sort_index()
px.to_csv("research/prices.csv")
fund=pd.concat(fundings,axis=1).sort_index()
# resample funding to daily sum (3 funding periods/day)
fund_daily=fund.resample("1D").sum()
fund_daily.to_csv("research/funding.csv")
print(f"\nKept {len(kept)} symbols. Price panel: {px.shape}, dates {px.index[0].date()}..{px.index[-1].date()}")
print(f"Funding panel: {fund_daily.shape}")
