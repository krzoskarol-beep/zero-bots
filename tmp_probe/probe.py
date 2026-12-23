import json,urllib.request
U={"q":"https://cdn.cboe.com/api/global/delayed_quotes/quotes/{}.json","h":"https://cdn.cboe.com/api/global/delayed_quotes/charts/historical/{}.json"}
for s in ("SPY","IBIT","ETHA","EFA","DBC"):
    for k,u in U.items():
        try:
            r=urllib.request.urlopen(urllib.request.Request(u.format(s),headers={"User-Agent":"Mozilla/5.0 zero-bots"}),timeout=30)
            j=json.load(r); d=j["data"]
            if k=="q": print(s,j.get("timestamp"),{a:d.get(a) for a in ("bid","ask","close","current_price","prev_day_close","last_trade_time","security_type")})
            else:
                print(s,len(d),d[0],d[-1]); x={a["date"]:a["close"] for a in d}; print({q:x.get(q) for q in ("2005-06-08","2005-06-09","2026-10-05","2026-10-06","2026-12-18","2026-12-21")})
        except Exception as e: print(s,k,repr(e))
