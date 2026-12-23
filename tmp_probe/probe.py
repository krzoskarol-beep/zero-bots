import json,urllib.request
def get(u):
    return urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"zero-bots (research; github.com/krzoskarol-beep/zero-bots)"}),timeout=30).read().decode()
B="https://api.kraken.com/0/public/"
try:
    j=json.loads(get(B+"AssetPairs?aclass_base=tokenized_asset")); r=j.get("result",{})
    print("PAIRS",len(r),j.get("error")); print("LIST",sorted(v.get("wsname",k) for k,v in r.items()))
    for t in ("SPY","EFA","VEA","IEFA","IEF","TLT","GLD","DBC","GSG","VNQ","IBIT","ETHA"):
        m=[(k,v) for k,v in r.items() if v.get("wsname","").upper() in (t+"X/USD",)]
        for k,v in m[:1]:
            o=json.loads(get(B+f"OHLC?pair={k}&interval=1440&asset_class=tokenized_asset")); q=[x for a,x in o.get("result",{}).items() if a!="last"]
            c=json.loads(get(B+f"Ticker?pair={k}&asset_class=tokenized_asset")); z=list(c.get("result",{}).values())
            print("X",t,k,len(q[0]) if q else o.get("error"),q[0][0][:5] if q else "",q[0][-2][:5] if q else "",z[0]["b"][0] if z else c.get("error"),z[0]["a"][0] if z else "")
except Exception as e: print("KR",repr(e))
for s in ("spy.us","ibit.us"):
    try: x=get(f"https://stooq.com/q/d/l/?s={s}&i=d&d1=20261201&d2=20261222"); print("ST",s,x[:200].replace("\n","|"))
    except Exception as e: print("ST",s,repr(e))
