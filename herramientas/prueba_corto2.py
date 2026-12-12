# Segunda tanda de estrategias de plazo corto (12 dic 2026): rejilla, ruptura de volatilidad, rebote tras desplome,
# compra en caídas de 4 h con tendencia diaria. Datos 1 h Bitstamp BTC/EUR 2019–hoy. Diseño 2019–2022, examen 2023–hoy.
import json, time, urllib.request
import pandas as pd, numpy as np
exec(open("herramientas/prueba_trading.py").read().split("def supertrend")[0].split("import pandas as pd, numpy as np")[1])

def rsi(c, n):
    d = c.diff(); g = d.clip(lower=0).ewm(alpha=1/n, adjust=False).mean(); p = (-d.clip(upper=0)).ewm(alpha=1/n, adjust=False).mean()
    return 100 - 100/(1 + g/p)

h = bajar(3600, "2019-01-01")
print("velas 1 h:", len(h), h.index[0], h.index[-1])
TR = {"diseño": ("2019-01-01", "2022-12-31"), "examen": ("2023-01-01", "2030-01-01")}

def resumen(nombre, ops, eq):
    for tramo, (a, b) in TR.items():
        o = [r for t, r in ops if a <= str(t.date()) <= b]
        e = eq[a:b]; e = e / e.iloc[0]
        años = (e.index[-1] - e.index[0]).days / 365.25
        dd = (e / e.cummax() - 1).min() * 100
        print(f"  {nombre:34} {tramo:7} x{e.iloc[-1]:6.2f} ({(e.iloc[-1]**(1/años)-1)*100:6.1f} %/año)  caída {dd:5.0f} %  ops {len(o):4}  aciertos {np.mean(np.array(o)>0)*100 if o else 0:3.0f} %")

def por_operaciones(entradas, salida_fn, coste, precios):
    """entradas: índices (posiciones) donde se entra al cierre; salida_fn(i) -> índice de salida"""
    c = precios.c.values; idx = precios.index
    eq = np.ones(len(c)); ops = []; v = 1.0; i = 0; libre = 0
    ent = set(entradas)
    k = 0
    while k < len(c):
        if k in ent and k >= libre:
            j = salida_fn(k)
            if j is None or j >= len(c): break
            r = c[j] / c[k] * (1 - coste) ** 2 - 1
            for m in range(k + 1, j + 1): eq[m] = v * (c[m] / c[k]) * (1 - coste)
            v *= 1 + r; eq[j] = v; ops.append((idx[j], r)); libre = j + 1
            for m in range(j + 1, min(len(c), j + 2)): eq[m] = v
            k = j + 1; continue
        eq[k] = v; k += 1
    return ops, pd.Series(eq, index=idx)

for coste in (0.001, 0.003):
    print(f"\n######## coste por operación {coste*100:.1f} %")
    # 1) Ruptura de volatilidad diaria (Larry Williams): entra si el precio supera apertura + 0,5 × rango de ayer, sale al cierre del día
    d = h.resample("D").agg({"o": "first", "h": "max", "l": "min", "c": "last"}).dropna()
    rango = (d.h - d.l).shift(1); nivel = d.o + 0.5 * rango
    sma = d.c.rolling(50).mean().shift(1)
    for filtro in (False, True):
        dentro = (d.h >= nivel) & ((d.o > sma) if filtro else True)
        r = np.where(dentro, d.c / np.maximum(nivel, d.o) * (1 - coste) ** 2 - 1, 0.0)
        eq = pd.Series((1 + r).cumprod(), index=d.index)
        ops = [(t, x) for t, x, ok in zip(d.index, r, dentro) if ok]
        resumen("Ruptura volatilidad" + (" + tendencia" if filtro else ""), ops, eq)
    # 2) Rebote tras desplome: cae > 6 % desde el máximo de 24 h y RSI 1 h < 25 → compra; sale a +4 % o a las 48 h
    c = h.c; caida = c / c.rolling(24).max() - 1; r1 = rsi(c, 14)
    señal = np.where((caida < -0.06) & (r1 < 25))[0]
    cv = c.values
    def salida_rebote(k):
        for j in range(k + 1, min(len(cv), k + 49)):
            if cv[j] >= cv[k] * 1.04: return j
        return min(len(cv) - 1, k + 48)
    ops, eq = por_operaciones(señal, salida_rebote, coste, h); resumen("Rebote tras desplome", ops, eq)
    # 3) Caída en 4 h con tendencia diaria al alza: diario sobre media 200 y RSI 4 h < 30 → compra; sale con RSI 4 h > 60 o a los 10 días
    q = h.resample("4h").agg({"o": "first", "h": "max", "l": "min", "c": "last"}).dropna()
    dd_ = q.c.resample("D").last().rolling(200).mean().reindex(q.index, method="ffill").shift(6)
    r4 = rsi(q.c, 14)
    señal = np.where((q.c > dd_) & (r4 < 30))[0]; r4v = r4.values
    def salida_mtf(k):
        for j in range(k + 1, min(len(r4v), k + 61)):
            if r4v[j] > 60: return j
        return min(len(r4v) - 1, k + 60)
    ops, eq = por_operaciones(señal, salida_mtf, coste, q); resumen("Caída 4 h con tendencia diaria", ops, eq)
    # 4) Rejilla (grid): 10 tramos, compra cada −1,5 % y vende cada tramo a +1,5 %; si el precio sube por encima, la rejilla sube
    paso = 0.015; n = 10
    cash = 1.0; lotes = []; centro = h.c.iloc[0]; vals = []; ops = []
    for t, (hi, lo, cl) in zip(h.index, h[["h", "l", "c"]].values):
        if cl > centro * (1 + paso) and not lotes: centro = cl
        for k in range(1, n + 1):
            precio = centro * (1 - paso) ** k
            if lo <= precio and all(abs(p - precio) > 1e-9 for p, _ in lotes) and cash > 1e-9:
                gasto = min(cash, 1.0 / n * (cash + sum(q * cl for _, q in lotes)) / 1.0)
                lotes.append((precio, gasto * (1 - coste) / precio)); cash -= gasto
        nuevos = []
        for p, q in lotes:
            if hi >= p * (1 + paso):
                cash += q * p * (1 + paso) * (1 - coste); ops.append((t, (1 + paso) * (1 - coste) ** 2 - 1))
            else: nuevos.append((p, q))
        lotes = nuevos
        vals.append(cash + sum(q * cl for _, q in lotes))
    resumen("Rejilla 1,5 % × 10", ops, pd.Series(vals, index=h.index))
