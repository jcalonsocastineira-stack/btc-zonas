# Bot DCA tipo 3Commas con velas de 1 h (Bitstamp BTC/EUR). Comisión 0,5 % (la real de Bit2Me Pro).
# Si en la misma vela se tocan una orden de seguridad y la toma de beneficio, se supone lo peor: primero la compra
# y la venta no se cuenta hasta la vela siguiente.
import json, time, urllib.request
import pandas as pd, numpy as np
exec(open("herramientas/prueba_trading.py").read().split("def supertrend")[0].split("import pandas as pd, numpy as np")[1])
x = bajar(3600, "2019-01-01")
def sim(ini, fin, tp=0.015, dev=0.02, n_so=6, escala=1.5, paso=1.3, fee=0.005):
    s = x[ini:fin]; tam = [1.0] + [escala**k for k in range(1, n_so + 1)]; unidad = 1 / sum(tam)
    cap = 1.0; ciclos = []; vals = []; dentro = False
    for hi, lo, cl in s[["h", "l", "c"]].values:
        if not dentro:
            p0 = cl; btc = cap*unidad*(1-fee)/p0; gastado = cap*unidad; libre = cap-gastado; k = 0; dentro = True
            niveles = [p0*(1-dev*sum(paso**j for j in range(i))) for i in range(1, n_so+1)]
            vals.append(libre+btc*cl); continue
        compro = False
        while k < n_so and lo <= niveles[k]:
            e = cap*unidad*tam[k+1]; btc += e*(1-fee)/niveles[k]; gastado += e; libre -= e; k += 1; compro = True
        medio = gastado/btc
        if not compro and hi >= medio*(1+tp):
            cap = libre + btc*medio*(1+tp)*(1-fee); ciclos.append(cap); dentro = False
        vals.append((libre+btc*cl) if dentro else cap)
    v = pd.Series(vals, index=s.index); años = (v.index[-1]-v.index[0]).days/365.25
    atasco = 0
    return f"x{v.iloc[-1]:.2f} ({(v.iloc[-1]**(1/años)-1)*100:5.1f} %/año)  caída {(v/v.cummax()-1).min()*100:4.0f} %  ciclos {len(ciclos)}"
for nom, kw in [("estándar: TP 1,5 %, seguridad cada 2 %, 6 órdenes", {}), ("TP 3 %", dict(tp=0.03)),
                ("seguridad cada 3 %, 8 órdenes", dict(dev=0.03, n_so=8)), ("TP 1 %, comisión 0,1 % (3Commas en Binance)", dict(tp=0.01, fee=0.001))]:
    print(nom)
    for a, b in [("2019-01-01", "2022-12-31"), ("2023-01-01", "2030-01-01")]: print("   ", a, sim(a, b, **kw))
