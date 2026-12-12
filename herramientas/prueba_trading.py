# Prueba de estrategias de trading en marcos cortos (1 h y 4 h) con BTC/EUR de Bitstamp.
# Se ejecuta a mano en GitHub Actions (workflow «Prueba de trading»). Solo imprime resultados.
import json, time, urllib.request
import pandas as pd, numpy as np

def bajar(paso, desde):
    filas, t = [], int(pd.Timestamp(desde).timestamp())
    fin = int(time.time())
    while t < fin:
        url = f"https://www.bitstamp.net/api/v2/ohlc/btceur/?step={paso}&limit=1000&start={t}"
        for intento in range(5):
            try:
                j = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "btc-zonas"}), timeout=30)); break
            except Exception as e:
                time.sleep(3)
        d = j["data"]["ohlc"]
        if not d: break
        filas += d
        nuevo = int(d[-1]["timestamp"]) + paso
        if nuevo <= t: break
        t = nuevo
        time.sleep(0.25)
    df = pd.DataFrame(filas).drop_duplicates("timestamp")
    df.index = pd.to_datetime(df.timestamp.astype(int), unit="s")
    return df[["open", "high", "low", "close"]].astype(float).rename(columns=lambda c: c[0])

def supertrend(df, n=10, m=3):
    h, l, c = df.h.values, df.l.values, df.c.values
    pc = np.r_[c[0], c[:-1]]
    tr = np.maximum(h - l, np.maximum(abs(h - pc), abs(l - pc)))
    atr = pd.Series(tr).ewm(alpha=1/n, adjust=False).mean().values
    hl2 = (h + l) / 2; up = hl2 - m*atr; dn = hl2 + m*atr
    fu, fd, t = up.copy(), dn.copy(), np.ones(len(c))
    for i in range(1, len(c)):
        fu[i] = max(up[i], fu[i-1]) if c[i-1] > fu[i-1] else up[i]
        fd[i] = min(dn[i], fd[i-1]) if c[i-1] < fd[i-1] else dn[i]
        t[i] = 1 if (t[i-1] == -1 and c[i] > fd[i-1]) else (-1 if (t[i-1] == 1 and c[i] < fu[i-1]) else t[i-1])
    return pd.Series(t == 1, index=df.index)

def rsi(c, n):
    d = c.diff(); g = d.clip(lower=0).ewm(alpha=1/n, adjust=False).mean(); p = (-d.clip(upper=0)).ewm(alpha=1/n, adjust=False).mean()
    return 100 - 100/(1 + g/p)

def estado(entra, sale):
    pos, en = [], False
    for a, b in zip(entra.values, sale.values):
        if not en and a: en = True
        elif en and b: en = False
        pos.append(en)
    return pd.Series(pos, index=entra.index)

def estrategias(df):
    c = df.c; e = lambda n: c.ewm(span=n, adjust=False).mean()
    s = {}
    s["Supertrend (10,3)"] = supertrend(df)
    s["Cruce EMA 20/50"] = e(20) > e(50)
    s["Ruptura Donchian 20/10"] = estado(c > df.h.rolling(20).max().shift(1), c < df.l.rolling(10).min().shift(1))
    s["Rebote RSI2 con tendencia"] = estado((rsi(c, 2) < 10) & (c > e(200)), c > e(5))
    mb = c.rolling(20).mean(); sd = c.rolling(20).std()
    s["Rebote Bollinger"] = estado(c < mb - 2*sd, c > mb)
    s["Supertrend + EMA200"] = supertrend(df) & (c > e(200))
    return s

def evaluar(pos, c, coste, desde):
    p = pos.astype(float).shift(1).fillna(0)[desde:]; r = c.pct_change().fillna(0)[desde:]
    cambios = p.diff().abs().fillna(p.iloc[0])
    eq = (1 + p*r - cambios*coste).cumprod()
    ops = int(cambios.sum()/2 + 0.5)
    return eq.iloc[-1], (eq/eq.cummax() - 1).min()*100, ops, p.mean()*100

for nombre, paso in [("1 hora", 3600), ("4 horas", 14400)]:
    df = bajar(paso, "2019-01-01")
    print(f"\n######## {nombre}: {len(df)} velas, {df.index[0].date()} → {df.index[-1].date()}")
    s = estrategias(df)
    for desde in ["2020-01-01", "2022-01-01", "2024-01-01", "2025-06-01"]:
        bh = (1 + df.c.pct_change().fillna(0)[desde:]).cumprod()
        print(f"\n== desde {desde}  mantener x{bh.iloc[-1]:.2f}  caída máx {(bh/bh.cummax()-1).min()*100:.0f} %")
        for n, pos in s.items():
            linea = f"  {n:28}"
            for coste in (0.001, 0.003):
                m, dd, ops, dentro = evaluar(pos, df.c, coste, desde)
                linea += f" | coste {coste*100:.1f} %: x{m:6.2f} caída {dd:4.0f} %"
            linea += f" | ops {ops:4} dentro {dentro:3.0f} %"
            print(linea)
