"""Fetch multi-year HOURLY klines for a focused set of majors, for single-coin
intraday signal research. Paginates forward from a start time. Public Binance."""
import json, time, urllib.request
import pandas as pd

BASE="https://fapi.binance.com"
COINS=["BTCUSDT","ETHUSDT","SOLUSDT","BNBUSDT","XRPUSDT","DOGEUSDT"]
START=int(pd.Timestamp("2022-01-01").timestamp()*1000)

def get(url):
    for _ in range(5):
        try:
            with urllib.request.urlopen(url,timeout=30) as r: return json.load(r)
        except Exception: time.sleep(1)
    raise RuntimeError(url)

def fetch(sym):
    rows=[]; start=START
    while True:
        url=f"{BASE}/fapi/v1/klines?symbol={sym}&interval=1h&limit=1500&startTime={start}"
        chunk=get(url)
        if not chunk: break
        rows+=chunk
        nxt=chunk[-1][0]+3600_000
        if nxt<=start or len(chunk)<1500: break
        start=nxt; time.sleep(0.08)
    return rows

frames={}
for c in COINS:
    r=fetch(c)
    df=pd.DataFrame({
        "ts":[k[0] for k in r],
        "open":[float(k[1]) for k in r],"high":[float(k[2]) for k in r],
        "low":[float(k[3]) for k in r],"close":[float(k[4]) for k in r],
        "vol":[float(k[5]) for k in r],
    })
    df["date"]=pd.to_datetime(df["ts"],unit="ms")
    df=df.drop_duplicates("ts").set_index("date").drop(columns="ts")
    df.to_csv(f"research/hourly_{c}.csv")
    print(f"  {c}: {len(df)} hourly bars  {df.index[0]} .. {df.index[-1]}")
print("done")
