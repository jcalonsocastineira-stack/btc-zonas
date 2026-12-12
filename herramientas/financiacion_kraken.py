# Descarga la financiación histórica de los perpetuos de Kraken y la resume por año (rendimiento anual del carry).
import json, urllib.request, pandas as pd
for sym in ["PF_XBTUSD", "PI_XBTUSD"]:
    u = f"https://futures.kraken.com/derivatives/api/v4/historicalfundingrates?symbol={sym}"
    j = json.load(urllib.request.urlopen(u, timeout=60))
    d = pd.DataFrame(j["rates"]); d["t"] = pd.to_datetime(d.timestamp); d = d.set_index("t")
    print(sym, len(d), d.index[0], d.index[-1]); print(d.tail(3).to_string())
    y = d.relativeFundingRate.resample("YE").agg(["sum", "count"]); y["anual_%"] = y["sum"] / y["count"] * 24 * 365 * 100
    print(y.round(4).to_string())
    d.relativeFundingRate.resample("D").sum().to_csv(f"herramientas/financiacion_{sym}.csv")
