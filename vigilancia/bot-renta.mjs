// Bot de renta SIMULADO (aprobado el 12 dic 2026). Dinero ficticio: 100 € sin aportaciones; todo lo que gana se reinvierte.
// Objetivo: que una parte pequeña del capital crezca sola con pocas caídas (no se compara con mantener BTC).
// Reglas fijadas tras la prueba a ciegas (diseño 2016–2022, examen 2023–nov 2026):
//   70 % CARRY: BTC comprado + la misma cantidad vendida en el perpetuo PF_XBTUSD de Kraken. El precio se anula y se
//               cobra (o paga) la financiación cada hora. Coste de montar o ajustar: 0,4 % (0,3 contado + 0,1 perpetuo).
//   30 % TENDENCIA: parte en BTC según cuántas de tres señales están en positivo (precio sobre el de hace 20, 60 y 120
//               días), recortada si la volatilidad de 30 días supera el 40 % anual; pasos del 10 %. Coste 0,3 %.
//   Reequilibrio a 70/30 el primer día de cada mes.
// Examen 2023–nov 2026: ≈ +12 % al año, peor caída −8 %. La financiación ha bajado mucho (≈ 3,5 % anual en 2026).

export const RENTA = { capital: 100, carry: 0.7, costeCarry: 0.004, costeSpot: 0.003, volObjetivo: 0.4 };

const r2 = (n) => Math.round(n * 100) / 100;
const dia = (t) => new Date(t * 1000).toISOString().slice(0, 10);

export function crearRenta(fecha) {
  return { nota: "Bot de renta simulado: dinero ficticio.", inicio: fecha, ultimo: null, carry: 0, tend: 0, expo: 0,
    cobrado: 0, sinDatos: 0, mes: null, ops: [], historial: [] };
}

function exposicion(cierres, i) {
  if (i < 121) return 0;
  const c = cierres[i];
  const señales = [20, 60, 120].filter((n) => c > cierres[i - n]).length / 3;
  const rets = [];
  for (let k = i - 29; k <= i; k++) rets.push(cierres[k] / cierres[k - 1] - 1);
  const m = rets.reduce((a, x) => a + x, 0) / rets.length;
  const vol = Math.sqrt(rets.reduce((a, x) => a + (x - m) ** 2, 0) / (rets.length - 1)) * Math.sqrt(365);
  return Math.round(señales * Math.min(1, RENTA.volObjetivo / vol) * 10) / 10;
}

// dias: velas diarias de Kraken; financiacion: Map fecha -> suma de la financiación relativa del día (PF_XBTUSD)
export function pasoRenta(bot, dias, ahora, financiacion) {
  const cerradas = dias.filter((v) => v.t + 86400 <= ahora);
  const cierres = cerradas.map((v) => v.c);
  const avisos = [];
  for (let i = 1; i < cerradas.length; i++) {
    const f = dia(cerradas[i].t);
    if (f < bot.inicio || (bot.ultimo && f <= bot.ultimo)) continue;
    const mes = f.slice(0, 7);
    if (!bot.ultimo) {
      bot.carry = RENTA.capital * RENTA.carry * (1 - RENTA.costeCarry);
      bot.tend = RENTA.capital * (1 - RENTA.carry);
      bot.expo = 0; bot.mes = mes;
    } else {
      // 1) resultado del día con lo decidido ayer
      const fin = financiacion.get(f);
      if (fin === undefined) bot.sinDatos++;
      const ganado = bot.carry * (fin || 0);
      bot.carry += ganado; bot.cobrado += ganado;
      bot.tend *= 1 + bot.expo * (cierres[i] / cierres[i - 1] - 1);
      // 2) reequilibrio mensual
      if (mes !== bot.mes) {
        const total = bot.carry + bot.tend;
        avisos.push({ tipo: "mes", mes: bot.mes, h: bot.historial[bot.historial.length - 1] });
        const objetivo = total * RENTA.carry;
        const mover = objetivo - bot.carry;
        bot.carry += mover - Math.abs(mover) * RENTA.costeCarry; bot.tend -= mover;
        bot.mes = mes;
      }
    }
    // 3) nueva exposición de la parte de tendencia con el cierre de hoy
    const e = exposicion(cierres, i);
    if (e !== bot.expo) {
      bot.tend -= bot.tend * Math.abs(e - bot.expo) * RENTA.costeSpot;
      const op = { fecha: f, precio: Math.round(cierres[i]), de: bot.expo, a: e };
      bot.ops.push(op);
      if (bot.ultimo) avisos.push({ tipo: "op", op });
      bot.expo = e;
    }
    bot.carry = Math.round(bot.carry * 1e4) / 1e4; bot.tend = Math.round(bot.tend * 1e4) / 1e4;
    bot.historial.push({ f, c: Math.round(cierres[i]), v: r2(bot.carry + bot.tend), k: r2(bot.carry), t: r2(bot.tend), e: bot.expo });
    bot.ultimo = f;
  }
  if (bot.ops.length > 300) bot.ops = bot.ops.slice(-300);
  return avisos;
}
