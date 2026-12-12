// Bot de trading SIMULADO (aprobado el 12 dic 2026). Dinero ficticio: no toca ningún exchange.
// Regla fijada antes de empezar (no se retoca durante la prueba):
//   velas de 4 horas de Kraken BTC/EUR · DENTRO cuando el Supertrend (10, 3) está verde Y el cierre está
//   por encima de la EMA de 200 velas · FUERA en cualquier otro caso. Entra o sale con todo.
// Por qué esta: fue la que mejor controló las caídas en la prueba 2019–2026 (1 h y 4 h, seis estrategias).
// En 1 hora todas las estrategias se arruinaban por las comisiones. Coste simulado: 0,5 % por operación (tu comisión real en Bit2Me Pro; corregido el 12 dic desde 0,3 %)
// (comisión maker de Bit2Me Pro por debajo de 2.000 € al mes).
// Dinero: el mismo que el bot del plan (20 € de crédito + 10 € el día 1 de cada mes), para poder comparar.

export const TRADING = { coste: 0.005, credito: 20, aporte: 10, st: [10, 3], ema: 200, vela: 14400 };

const r2 = (n) => Math.round(n * 100) / 100;
const r8 = (n) => Math.round(n * 1e8) / 1e8;
const dia = (t) => new Date(t * 1000).toISOString().slice(0, 10);

// Variante corta (12 dic 2026, a petición del usuario, prueba de una semana): velas de 1 h, DENTRO cuando la
// EMA 20 está por encima de la EMA 50. Fue la «menos mala» en 1 h, pero perdió frente a mantener en todos los periodos.
export const REGLAS = {
  "4h": { vela: 14400, texto: "Supertrend (10,3) verde y cierre sobre la EMA 200 en velas de 4 h" },
  "1h": { vela: 3600, texto: "EMA 20 por encima de la EMA 50 en velas de 1 h" }
};

export function crearTrading(desdeT, tipo = "4h") {
  return { nota: "Bot de trading simulado: dinero ficticio.", tipo, vela: REGLAS[tipo].vela, regla: REGLAS[tipo].texto,
    inicioT: desdeT, inicio: dia(desdeT), ultimoT: null, eur: 0, btc: 0, aportado: 0, meses: [], dentro: false, ops: [], historial: [] };
}

function emaSerie(v, n) {
  const k = 2 / (n + 1); const o = [v[0]];
  for (let i = 1; i < v.length; i++) o.push(v[i] * k + o[i - 1] * (1 - k));
  return o;
}

function supertrend(h, l, c, n, m) {
  const tr = c.map((_, i) => i === 0 ? h[0] - l[0] : Math.max(h[i] - l[i], Math.abs(h[i] - c[i - 1]), Math.abs(l[i] - c[i - 1])));
  const atr = [tr[0]];
  for (let i = 1; i < tr.length; i++) atr.push(atr[i - 1] + (tr[i] - atr[i - 1]) / n);
  const dir = [1]; let fu = (h[0] + l[0]) / 2 - m * atr[0], fd = (h[0] + l[0]) / 2 + m * atr[0];
  for (let i = 1; i < c.length; i++) {
    const hl2 = (h[i] + l[i]) / 2, up = hl2 - m * atr[i], dn = hl2 + m * atr[i];
    const nfu = c[i - 1] > fu ? Math.max(up, fu) : up;
    const nfd = c[i - 1] < fd ? Math.min(dn, fd) : dn;
    const d = dir[i - 1] === -1 && c[i] > fd ? 1 : dir[i - 1] === 1 && c[i] < fu ? -1 : dir[i - 1];
    dir.push(d); fu = nfu; fd = nfd;
  }
  return dir;
}

// velas: 4 h de Kraken (las 720 últimas). ahora: segundos. Devuelve avisos.
export function pasoTrading(bot, velas, ahora) {
  const vela = bot.vela || TRADING.vela;
  const corto = bot.tipo === "1h";
  const cerradas = velas.filter((v) => v.t + vela <= ahora);
  if (cerradas.length < (corto ? 100 : 250)) return [];
  const c = cerradas.map((v) => v.c);
  const dir = corto ? null : supertrend(cerradas.map((v) => v.h), cerradas.map((v) => v.l), c, TRADING.st[0], TRADING.st[1]);
  const ema = corto ? null : emaSerie(c, TRADING.ema);
  const e20 = corto ? emaSerie(c, 20) : null, e50 = corto ? emaSerie(c, 50) : null;
  const avisos = [];
  for (let i = 0; i < cerradas.length; i++) {
    const v = cerradas[i];
    if (v.t < bot.inicioT || (bot.ultimoT !== null && v.t <= bot.ultimoT)) continue;
    const fin = v.t + vela;
    const mes = dia(fin - 1).slice(0, 7);
    if (!bot.meses.includes(mes)) {
      if (bot.meses.length) avisos.push({ tipo: "mes", mes: bot.meses[bot.meses.length - 1], h: bot.historial[bot.historial.length - 1] });
      else { bot.eur += TRADING.credito; bot.aportado += TRADING.credito; }
      bot.meses.push(mes); bot.eur += TRADING.aporte; bot.aportado += TRADING.aporte;
    }
    const quiere = corto ? e20[i] > e50[i] : dir[i] === 1 && v.c > ema[i];
    const P = v.c;
    if (quiere && bot.eur >= 0.5) {
      const euros = bot.eur; const q = euros * (1 - TRADING.coste) / P;
      bot.btc += q; bot.eur = 0;
      if (!bot.dentro) { const op = { t: fin, fecha: dia(fin), tipo: "compra", precio: Math.round(P), eur: r2(euros) }; bot.ops.push(op); avisos.push({ tipo: "op", op }); }
      bot.dentro = true;
    } else if (!quiere && bot.dentro) {
      const euros = bot.btc * P * (1 - TRADING.coste);
      const compra = [...bot.ops].reverse().find((o) => o.tipo === "compra");
      const op = { t: fin, fecha: dia(fin), tipo: "venta", precio: Math.round(P), eur: r2(euros), resultado: compra ? Math.round((P / compra.precio - 1) * 1000) / 10 : null };
      bot.eur += euros; bot.btc = 0; bot.dentro = false;
      bot.ops.push(op); avisos.push({ tipo: "op", op });
    }
    bot.eur = r2(bot.eur); bot.btc = r8(bot.btc);
    bot.ultimoT = v.t;
    const fila = { f: dia(fin - 1), c: Math.round(P), v: r2(bot.eur + bot.btc * P), a: bot.aportado };
    const ult = bot.historial[bot.historial.length - 1];
    if (ult && ult.f === fila.f) bot.historial[bot.historial.length - 1] = fila; else bot.historial.push(fila);
  }
  if (bot.ops.length > 300) bot.ops = bot.ops.slice(-300);
  return avisos;
}
