import json,urllib.request
def get(u):
    return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"zero-bots"}),timeout=30))["result"]
B="https://api.kraken.com/0/public/"
for t in ("SPYx","GLDx","SCHFx","VXUSx","VGKx","IEMGx"):
    try:
        o=get(B+f"OHLC?pair={t}USD&interval=1440&asset_class=tokenized_asset"); q=[x for a,x in o.items() if a!="last"][0]
        c=list(get(B+f"Ticker?pair={t}USD&asset_class=tokenized_asset").values())[0]
        print("X",t,len(q),"bid",c["b"][0],"ask",c["a"][0],"gaps",sum(b[0]-a[0]!=86400 for a,b in zip(q,q[1:])))
        if t in("SPYx","GLDx"): print("C",t," ".join(f"{x[0]//86400}:{x[4]}" for x in q))
    except Exception as e: print("X",t,repr(e))
