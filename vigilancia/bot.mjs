// Bot simulado (aprobado el 12 dic 2026): ejecuta solo el plan de BTC Zonas con dinero ficticio.
// No se conecta a ningún exchange ni mueve dinero real. Escala: 5 % de la cartera real.
//   - Crédito inicial 20 € (≈ 5 % de lo invertido) = reserva del bot.
//   - Aporte de 10 € el primer día de cada mes (5 % de los 200 € mensuales).
//   - Compra con las mismas señales y la misma tabla de importes que tú, multiplicadas por 0,05.
//     Tope de 10 € al mes; en zona profunda puede usar también la reserva.
//   - Lleva sus propias zonas compradas y sus rearmes (los tuyos no le afectan).
//   - Vende con los tramos de la fase 2: Mayer ≥ 1,5 / 1,8 / 2,2 / 2,6 → 10 / 12 / 15 / 20 % del BTC,
//     solo con el precio ≥ 1,3 × su coste medio y sin bajar del núcleo (54 % de todo lo comprado).
//     Los tramos se rearman cuando el Mayer baja de 1,0. Lo vendido vuelve a su reserva.
//   - Comisión del 0,5 % en cada operación (la real de Bit2Me Pro con limitada), al precio de cierre de la vela de la señal.
// Referencia: la misma aportación invertida a ciegas (20 € el primer día y ≈ 2,31 € cada lunes).

export const BOT = {
  escala: 0.05,
  credito: 20,
  aporte: 10,
  comision: 0.005,
  nucleo: 0.54,
  tramos: [
    { mayer: 1.5, parte: 0.10 },
    { mayer: 1.8, parte: 0.12 },
    { mayer: 2.2, parte: 0.15 },
    { mayer: 2.6, parte: 0.20 }
  ]
};

const mes = (fecha) => fecha.slice(0, 7);
const r2 = (n) => Math.round(n * 100) / 100;
const r8 = (n) => Math.round(n * 1e8) / 1e8;

export function crearBot(fecha) {
  return {
    nota: "Bot simulado: dinero ficticio, no opera en ningún exchange.",
    inicio: fecha, ultimo: null, escala: BOT.escala,
    eur: 0, btc: 0, coste: 0, btcComprado: 0, aportado: 0,
    gastoMes: {}, meses: [], zonas: {}, tramos: [],
    ops: [],
    dca: { eur: 0, btc: 0 },
    historial: []
  };
}

// Zonas tal como las ve el bot: las rotas por el mercado siguen rotas; las compradas por ti cuentan como activas,
// salvo que el bot haya comprado en ellas y aún no se hayan rearmado.
export function zonasBot(bot, zonas, rotas) {
  return zonas.map((z) => {
    let e = z.estado === "rota" || rotas[z.id] ? "rota" : "activa";
    const b = bot.zonas[z.id];
    if (b && !b.rearmada) e = "comprada";
    return Object.assign({}, z, { estado: e, rearme: undefined });
  });
}

function aportar(bot, fecha) {
  const m = mes(fecha);
  const avisos = [];
  if (!bot.meses.includes(m)) {
    if (bot.meses.length) {
      avisos.push({ tipo: "mes", mes: bot.meses[bot.meses.length - 1], h: bot.historial[bot.historial.length - 1] });
    } else {
      bot.eur += BOT.credito; bot.aportado += BOT.credito;
      bot.dca.eur += BOT.credito; // la referencia invierte el crédito el primer día
    }
    bot.meses.push(m);
    bot.eur += BOT.aporte; bot.aportado += BOT.aporte; bot.dca.eur += BOT.aporte;
  }
  return avisos;
}

// Un paso por cada vela diaria cerrada. d = { fecha, x, mayer, profunda, s, regla, pausa, lunes, primera }
export function pasoBot(bot, d) {
  if (bot.ultimo && d.fecha <= bot.ultimo) return [];
  const avisos = aportar(bot, d.fecha);
  const P = d.x.c;
  const f = BOT.comision;

  // referencia: el crédito el primer día y la parte semanal del aporte cada lunes
  const semanal = BOT.aporte * 12 / 52;
  const gastoDca = d.primera ? Math.min(bot.dca.eur, BOT.credito) : d.lunes ? Math.min(bot.dca.eur, semanal) : 0;
  if (gastoDca > 0) { bot.dca.btc += gastoDca * (1 - f) / P; bot.dca.eur -= gastoDca; }

  // rearme de las zonas del bot: cierre un 5 % por debajo de su precio y todavía dentro de la zona
  for (const [id, z] of Object.entries(bot.zonas)) {
    if (!z.rearmada && d.fecha > z.fecha && P < z.precio * 0.95 && P >= z.min * 0.985) z.rearmada = d.fecha;
  }

  // compra
  if (d.s.compra && !d.pausa && d.regla > 0) {
    const tope = Math.max(0, BOT.aporte - (bot.gastoMes[mes(d.fecha)] || 0));
    const quiere = d.regla * BOT.escala;
    const disponible = d.profunda ? bot.eur : Math.min(bot.eur, tope);
    const euros = r2(Math.min(quiere, disponible));
    if (euros >= 0.5) {
      const q = euros * (1 - f) / P;
      bot.btc += q; bot.btcComprado += q; bot.coste += euros; bot.eur -= euros;
      bot.gastoMes[mes(d.fecha)] = r2((bot.gastoMes[mes(d.fecha)] || 0) + euros);
      bot.zonas[d.s.zona.id] = { fecha: d.fecha, precio: Math.round(P), min: d.s.zona.min };
      const op = { fecha: d.fecha, tipo: "compra", zona: d.s.zona.id, precio: Math.round(P), eur: euros, btc: r8(q),
        motivo: "señal " + (d.s.fuerte ? "fuerte" : "normal") + (euros < quiere ? " (sin dinero suficiente)" : "") + (d.profunda && euros > tope ? " · usa la reserva" : "") };
      bot.ops.push(op); avisos.push({ tipo: "op", op });
    }
  }

  // ventas por tramos
  if (d.mayer < 1.0) bot.tramos = [];
  const medio = bot.btc > 0 ? bot.coste / bot.btc : Infinity;
  for (let k = 0; k < BOT.tramos.length; k++) {
    const t = BOT.tramos[k];
    if (d.mayer < t.mayer || bot.tramos.includes(k) || P < medio * 1.3) continue;
    const libre = bot.btc - bot.btcComprado * BOT.nucleo;
    const q = Math.min(bot.btc * t.parte, libre);
    bot.tramos.push(k);
    if (q * P < 0.5) continue;
    const euros = q * P * (1 - f);
    bot.coste *= 1 - q / bot.btc; bot.btc -= q; bot.eur += euros;
    const op = { fecha: d.fecha, tipo: "venta", tramo: k + 1, precio: Math.round(P), eur: r2(euros), btc: r8(q), motivo: "Mayer " + d.mayer.toFixed(2) };
    bot.ops.push(op); avisos.push({ tipo: "op", op });
  }

  bot.eur = r2(bot.eur); bot.coste = r2(bot.coste); bot.btc = r8(bot.btc); bot.btcComprado = r8(bot.btcComprado);
  bot.dca.eur = r2(bot.dca.eur); bot.dca.btc = r8(bot.dca.btc);
  bot.historial.push({ f: d.fecha, c: Math.round(P), v: r2(bot.eur + bot.btc * P), a: bot.aportado, dv: r2(bot.dca.eur + bot.dca.btc * P) });
  bot.ultimo = d.fecha;
  return avisos;
}

export function resumenBot(bot) {
  const h = bot.historial[bot.historial.length - 1];
  if (!h) return null;
  return {
    valor: h.v, aportado: h.a, rent: (h.v / h.a - 1) * 100,
    dcaValor: h.dv, dcaRent: (h.dv / h.a - 1) * 100,
    btc: bot.btc, eur: bot.eur, precio: h.c
  };
}
