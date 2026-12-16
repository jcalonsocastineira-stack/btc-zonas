# Trading «swing» solo al alza para Bit2Me Pro (16 dic 2026): velas de 4 h con filtro diario, stop por ATR, objetivo en R.
# Comisión 0,5 % por lado (maker de Bit2Me Pro) + 0,2 % de deslizamiento en el stop. Si en la misma vela se tocan stop y
# objetivo, se supone el stop. Diseño 2019–2022, examen 2023–hoy. Capital entero en cada operación, sin apalancamiento.
import json, time, urllib.request
import pandas as pd, numpy as np
exec(open("herramientas/prueba_trading.py").read().split("def estrategias")[0].split("import pandas as pd, numpy as np")[1])
h = bajar(3600, "2018-06-01")
q = h.resample("4h").agg({"o": "first", "h": "max", "l": "min", "c": "last"}).dropna()
d = h.resample("D").agg({"o": "first", "h": "max", "l": "min", "c": "last"}).dropna()
print("velas 4 h:", len(q), q.index[0], "→", q.index[-1])
# filtro diario (con la vela diaria ya cerrada)
fd = pd.DataFrame({"st": supertrend(d), "ema": d.c > d.c.ewm(span=50, adjust=False).mean()}, index=d.index)
fd = (fd.st & fd.ema).shift(1).reindex(q.index, method="ffill").fillna(False)
c = q.c; tr = pd.concat([q.h - q.l, (q.h - c.shift()).abs(), (q.l - c.shift()).abs()], axis=1).max(axis=1)
atr = tr.ewm(alpha=1/14, adjust=False).mean()
e20 = c.ewm(span=20, adjust=False).mean(); r4 = rsi(c, 14); st4 = supertrend(q)
setups = {
    "Retroceso en tendencia": fd & (r4.rolling(6).min() < 40) & (c > e20) & (c.shift() <= e20.shift()),
    "Ruptura de 20 velas": fd & (c > q.h.rolling(20).max().shift(1)),
    "Giro del Supertrend": fd & st4 & ~st4.shift(1).fillna(False),
}
FEE, SLIP = 0.005, 0.002
def sim(senal, k_atr, R, ini, fin):
    s = (q.index >= pd.Timestamp(ini)) & (q.index < pd.Timestamp(fin) + pd.Timedelta(days=1)); O, H, L, C, A, S = q.o[s].values, q.h[s].values, q.l[s].values, q.c[s].values, atr[s].values, senal[s].values.astype(bool)
    idx = q.index[s]; cap = 1.0; eq = []; ops = []; pos = None; dentro = 0
    for i in range(len(C)):
        if pos:
            dentro += 1
            e, st, tp = pos
            if L[i] <= st:
                px = min(O[i], st) * (1 - SLIP); r = px / e * (1 - FEE) / (1 + FEE) - 1; cap *= 1 + r; ops.append(r); pos = None
            elif H[i] >= tp:
                r = tp / e * (1 - FEE) / (1 + FEE) - 1; cap *= 1 + r; ops.append(r); pos = None
        if not pos and S[i] and i + 1 < len(C):
            e = C[i]; pos = (e, e - k_atr * A[i], e + R * k_atr * A[i])
        eq.append(cap * (C[i] / pos[0] * (1 - FEE) if pos else 1))
    eq = pd.Series(eq, index=idx); años = (idx[-1] - idx[0]).days / 365.25
    o = np.array(ops); g = o[o > 0]; p = o[o <= 0]
    racha = mx = 0
    for x in o: racha = racha + 1 if x <= 0 else 0; mx = max(mx, racha)
    return dict(anual=(eq.iloc[-1] ** (1 / años) - 1) * 100, caida=(eq / eq.cummax() - 1).min() * 100, ops=len(o),
                aciertos=(o > 0).mean() * 100 if len(o) else 0, gana=g.mean() * 100 if len(g) else 0, pierde=p.mean() * 100 if len(p) else 0,
                media=o.mean() * 100 if len(o) else 0, racha=mx, dentro=dentro / len(C) * 100)
fmt = lambda r: f"{r['anual']:6.1f} %/año  caída {r['caida']:4.0f} %  ops {r['ops']:3}  aciertos {r['aciertos']:3.0f} %  ganadora {r['gana']:+5.1f} %  perdedora {r['pierde']:+5.1f} %  media {r['media']:+5.2f} %  racha mala {r['racha']}  dentro {r['dentro']:3.0f} %"
res = []
for nombre, sen in setups.items():
    for k in (1.5, 2.0, 3.0):
        for R in (1.5, 2.0, 3.0):
            res.append((nombre, k, R, sim(sen, k, R, "2019-01-01", "2022-12-31"), sim(sen, k, R, "2023-01-01", "2030-01-01")))
print("\n=== Las 27 combinaciones (diseño | examen) ===")
for n, k, R, a, b in res: print(f"{n:24} stop {k} ATR  objetivo {R}R | diseño {a['anual']:6.1f} %/año caída {a['caida']:4.0f} % | examen {b['anual']:6.1f} %/año caída {b['caida']:4.0f} %")
print("\n=== Mejor de cada estrategia según el DISEÑO, y su EXAMEN ===")
for nombre in setups:
    n, k, R, a, b = max([x for x in res if x[0] == nombre], key=lambda x: x[3]["anual"])
    print(f"{n} · stop {k} ATR · objetivo {R}R\n   diseño  {fmt(a)}\n   examen  {fmt(b)}")
bh = lambda a, b: (d.c[a:b].iloc[-1] / d.c[a:b].iloc[0]) ** (365.25 / (d.c[a:b].index[-1] - d.c[a:b].index[0]).days) * 100 - 100
print(f"\n(Referencia, precio de BTC: diseño {bh('2019-01-01','2022-12-31'):.1f} %/año · examen {bh('2023-01-01','2030-01-01'):.1f} %/año)")
