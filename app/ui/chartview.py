# -*- coding: utf-8 -*-
"""Рабочий график в раскладке TradingView/MT5-разбора.

Шапка (тикер, цена, таймфреймы, индикаторы, алерт, скриншот, реплей), слева инструменты,
центр — свечи с SMA/EMA и уровнями, справа watchlist со спарклайнами и стакан, снизу
вкладки, в самом низу статус-бар. Данные: MOEX ISS и OKX, стакан — Kraken.
"""
from __future__ import annotations
import html
import json
from datetime import datetime, timezone

from app.core import ui_state
from app.data import okx, tape

TF_STOCK = {"1": "1", "5": "10", "15": "10", "60": "60", "1D": "24"}
TF_CRYPTO = {"1": "1m", "5": "5m", "15": "15m", "60": "1H", "1D": "1D"}
TFS = [("1", "1м"), ("5", "5м"), ("15", "15м"), ("60", "1ч"), ("1D", "1Д")]


MARKET_ROUTE = {
    "stock": ("stock", "shares", "TQBR"),
    "currency": ("currency", "selt", "CETS"),
    "index": ("stock", "index", "SNDX"),
    "futures": ("futures", "forts", "RFUD"),
}


def normalize(symbol: str) -> str:
    """BTCUSDT (так зовёт Binance) -> BTC-USDT (так зовёт OKX и наш API)."""
    sym = (symbol or "").upper()
    for quote in ("USDT", "USDC", "BUSD"):
        if sym.endswith(quote) and "-" not in sym and len(sym) > len(quote):
            return f"{sym[:-len(quote)]}-{quote}"
    return sym


def bars(symbol: str, tf: str = "1", limit: int = 300) -> list[dict]:
    """Свечи по инструменту: крипта — OKX, остальное — ISS с правильной площадкой."""
    symbol = normalize(symbol)
    if "-" in symbol:
        return okx.candles(symbol, TF_CRYPTO.get(tf, "1m"), min(limit, 300))
    from app.data import moex_catalog
    from app.ui.server import CONFIG
    item = moex_catalog.find(symbol) or {}
    market = item.get("market")
    if not market:                       # не в каталоге — считаем акцией
        futures = {s.upper() for s in ((CONFIG.get("terminal") or {}).get("futures") or [])}
        market = "futures" if symbol.upper() in futures else "stock"
    engine, mk, board = MARKET_ROUTE[market]
    rows = tape.iss_candles(symbol, engine, mk, board, TF_STOCK.get(tf, "1"), limit)
    if not rows and market == "currency":        # EUR/RUB на MOEX не торгуется — берём курс ЦБ
        from app.data import cbr
        rows = cbr.for_symbol(symbol, 500)[-limit:]
    return rows


def spark_svg(rows: list[dict], w: int = 70, h: int = 20) -> str:
    closes = [b["close"] for b in rows[-40:]]
    if len(closes) < 2:
        return ""
    lo, hi = min(closes), max(closes)
    span = (hi - lo) or 1.0
    step = w / (len(closes) - 1)
    pts = " ".join(f"{i * step:.1f},{h - (v - lo) / span * h:.1f}" for i, v in enumerate(closes))
    color = "oklch(75% .12 150)" if closes[-1] >= closes[0] else "oklch(70% .15 25)"
    return (f"<svg width='{w}' height='{h}' viewBox='0 0 {w} {h}' aria-hidden='true'>"
            f"<polyline points='{pts}' fill='none' stroke='{color}' stroke-width='1.4'/></svg>")


def watch_rows(items: list[dict]) -> list[dict]:
    from concurrent.futures import ThreadPoolExecutor

    def one(item: dict):
        try:
            return item, bars(item["sym"], "1", 120)
        except Exception:
            return item, []

    with ThreadPoolExecutor(max_workers=min(6, max(1, len(items)))) as pool:
        loaded = list(pool.map(one, items))
    out = []
    for item, rows in loaded:
        if not rows:
            out.append({"sym": item["sym"], "market": item.get("market", ""),
                        "price": "нет данных", "change": "", "cls": "", "spark": ""})
            continue
        first, last = rows[0]["open"], rows[-1]["close"]
        change = (last - first) / first * 100 if first else 0.0
        out.append({"sym": item["sym"], "market": item.get("market", ""),
                    "price": f"{last:.2f}", "change": f"{change:+.2f}%",
                    "cls": "up" if change >= 0 else "down", "spark": spark_svg(rows)})
    return out


def marker_times(journal: list[dict], rows: list[dict]) -> list[dict]:
    if not rows:
        return []
    stamps = [b["time"] for b in rows]
    out = []
    for entry in journal[-40:]:
        try:
            ts = datetime.fromisoformat(str(entry.get("ts", "")).replace("Z", "+00:00"))
        except ValueError:
            continue
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        epoch = int(ts.timestamp())
        nearest = min(stamps, key=lambda s: abs(s - epoch))
        out.append({"time": nearest, "side": "buy" if entry.get("outcome") == 1 else "sell",
                    "text": str(entry.get("ticker", ""))})
    return out


STYLE = """<style>
.chartwrap{display:grid;grid-template-columns:52px 1fr 300px;gap:12px;align-items:start}
.top{display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin-bottom:12px}
.bigpx{font-size:30px;font-weight:700}.bigpx.up{color:oklch(75% .13 150)}
.bigpx.down{color:oklch(70% .15 25)}
.tf,.chip{padding:6px 10px;border:1px solid oklch(32% .01 250);border-radius:8px;
color:inherit;text-decoration:none;font-size:13px;background:none;cursor:pointer}
.tf.on{background:oklch(30% .02 250);border-color:oklch(55% .02 250)}
.chk{font-size:12px;color:oklch(70% .01 250);display:flex;gap:4px;align-items:center}
.toolbar{display:flex;flex-direction:column;gap:6px}
.tool{padding:8px 4px;font-size:11px;border:1px solid oklch(32% .01 250);background:none;
color:inherit;border-radius:8px;cursor:pointer}
.tool.on{background:oklch(70% .12 200);color:oklch(15% .01 250)}
.tool.off{opacity:.35;cursor:not-allowed}
.wrow{display:flex;align-items:center;gap:6px;padding:6px 4px;color:inherit;
text-decoration:none;border-bottom:1px solid oklch(30% .01 250)}
.wrow.on{background:oklch(27% .02 250)}
.wsym{flex:1;font-size:13px}.wmk{display:block;font-size:9px;color:oklch(58% .01 250)}
.wspark{width:70px;height:20px}.wpx{font-size:13px;text-align:right}
.wchg{display:block;font-size:10px;color:oklch(65% .01 250)}
.wpx.up{color:oklch(75% .13 150)}.wpx.down{color:oklch(70% .15 25)}
.lv{display:flex;justify-content:space-between;font-size:13px;padding:3px 0}
.lv button{background:none;border:none;color:oklch(70% .15 25);cursor:pointer}
.domrow{display:flex;justify-content:space-between;font-size:12px;padding:3px 6px;
cursor:pointer;border-radius:4px}
.domrow:hover{background:oklch(30% .02 250)}
.domrow.ask{color:oklch(72% .14 25)}.domrow.bid{color:oklch(75% .12 150)}
.tabs{display:flex;gap:8px;margin-top:14px}
.tab{padding:6px 12px;border:1px solid oklch(32% .01 250);border-radius:8px;
background:none;color:inherit;cursor:pointer}
.tab.on{background:oklch(27% .02 250)}
.pane{display:none}.pane.on{display:block}
.ticket{position:fixed;inset:0;background:oklch(12% .01 250 / .72);display:none;
align-items:center;justify-content:center;z-index:40}
.ticket.on{display:flex}
.ticket .box{background:oklch(23% .01 250);border-radius:14px;padding:20px;width:340px}
.ticket input,.ticket select{width:100%;padding:8px;margin:4px 0;background:oklch(18% .01 250);
color:inherit;border:1px solid oklch(32% .01 250);border-radius:8px}
.ticket .send{background:oklch(70% .12 200);color:oklch(15% .01 250);font-weight:700}
.statusbar{margin-top:14px;font-size:12px;color:oklch(62% .01 250);display:flex;
gap:14px;flex-wrap:wrap}
.quick{display:flex;gap:6px;flex-wrap:wrap;margin:8px 0}
.quick button{padding:8px 12px;border-radius:8px;border:1px solid oklch(32% .01 250);
background:none;color:inherit;cursor:pointer}
body.full .chartwrap{grid-template-columns:0 1fr 0}
body.full .top,body.full .statusbar,body.full .quick,body.full .tabs{display:none}
</style>"""

JS = r"""<script src='/static/lightweight-charts.js'></script>
<script>
const SYM = __SYM__, TF = __TF__, PREFS = __PREFS__;
const chart = LightweightCharts.createChart(document.getElementById('chart'),
  {layout:{background:{color:'oklch(23% .01 250)'},textColor:'oklch(94% .01 250)'},
   grid:{vertLines:{color:'oklch(30% .01 250)'},horzLines:{color:'oklch(30% .01 250)'}},
   rightPriceScale:{borderColor:'oklch(30% .01 250)'},
   timeScale:{borderColor:'oklch(30% .01 250)'}});
const candles = chart.addCandlestickSeries({upColor:'oklch(72% .13 150)',
  downColor:'oklch(68% .15 25)',borderUpColor:'oklch(72% .13 150)',
  borderDownColor:'oklch(68% .15 25)'});
const series = {};
let DATA = [], replayTimer = null, hline = false, side = 'buy';
const t0 = performance.now();
fetch('/api/bars?symbol=' + encodeURIComponent(SYM) + '&tf=' + encodeURIComponent(TF))
 .then(r => r.json()).then(rows => {
   DATA = rows;
   document.getElementById('lat').textContent = Math.round(performance.now() - t0) + ' мс';
   if (!rows.length) {
     document.getElementById('chart-note').textContent = 'Свечей нет: рынок закрыт или источник не ответил.';
     return;
   }
   candles.setData(rows); chart.timeScale().fitContent();
   drawInd(); drawLevels(); drawMarks();
   document.getElementById('chart-note').textContent = 'свечей: ' + rows.length + ' · ' + SYM + ' ' + TF;
 }).catch(() => { document.getElementById('chart-note').textContent = 'Данные не загрузились.'; });

function calc(period, isEma) {
  const out = []; let w = [], v = null, k = 2 / (period + 1);
  for (const b of DATA) {
    if (isEma) { v = v === null ? b.close : b.close * k + v * (1 - k);
      out.push({time: b.time, value: +v.toFixed(4)}); }
    else { w.push(b.close); if (w.length > period) w.shift();
      if (w.length === period) out.push({time: b.time,
        value: +(w.reduce((a, c) => a + c, 0) / period).toFixed(4)}); }
  }
  return out;
}
function drawInd() {
  const on = [...document.querySelectorAll('[data-ind]')].filter(c => c.checked).map(c => c.dataset.ind);
  for (const key of Object.keys(series)) {
    if (!on.includes(key)) { chart.removeSeries(series[key]); delete series[key]; }
  }
  const map = {sma20: [20, false, 'oklch(75% .12 200)'], sma50: [50, false, 'oklch(70% .12 60)'],
               ema200: [200, true, 'oklch(70% .10 320)']};
  for (const key of on) {
    if (!map[key] || !DATA.length) continue;
    if (!series[key]) series[key] = chart.addLineSeries({color: map[key][2],
      lineWidth: 1, priceLineVisible: false});
    series[key].setData(calc(map[key][0], map[key][1]));
  }
}
function drawLevels() {
  (PREFS.lines || []).filter(l => l.symbol === SYM).forEach(l => {
    candles.createPriceLine({price: l.price, color: 'oklch(70% .12 60)', lineWidth: 1,
      lineStyle: 2, axisLabelVisible: true, title: 'уровень'});
  });
}
function drawMarks() {
  fetch('/api/marks?symbol=' + encodeURIComponent(SYM)).then(r => r.json()).then(list => {
    if (!list.length) return;
    candles.setMarkers(list.map(m => ({time: m.time,
      position: m.side === 'buy' ? 'belowBar' : 'aboveBar',
      color: m.side === 'buy' ? 'oklch(75% .12 150)' : 'oklch(70% .15 25)',
      shape: 'circle', text: m.text || ''})));
  }).catch(() => {});
}
document.querySelectorAll('[data-ind]').forEach(c => c.onchange = () => {
  drawInd();
  const ind = Object.fromEntries([...document.querySelectorAll('[data-ind]')]
    .map(x => [x.dataset.ind, x.checked]));
  fetch('/api/prefs', {method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({ind: ind})});
});
chart.subscribeClick(p => {
  if (!hline || !p.point || !p.time) return;
  const price = candles.coordinateToPrice(p.point.y);
  fetch('/api/line', {method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({symbol: SYM, price: +price.toFixed(4)})}).then(() => location.reload());
});
const hb = document.querySelector("[data-tool='hline']");
hb.onclick = () => { hline = !hline; hb.classList.toggle('on');
  document.getElementById('chart-note').textContent =
    hline ? 'клик по графику — поставить уровень' : ''; };
document.querySelector("[data-tool='clear']").onclick = () => {
  fetch('/api/line/clear', {method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({symbol: SYM})}).then(() => location.reload());
};
document.getElementById('btn-alert').onclick = () => {
  const base = DATA.length ? DATA[DATA.length - 1].close : 0;
  const raw = prompt('Уровень цены для алерта', base);
  if (!raw) return;
  const above = confirm('ОК — сработать выше уровня, Отмена — ниже');
  fetch('/api/alert', {method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({symbol: SYM, price: +raw, dir: above ? 'above' : 'below'})})
    .then(() => location.reload());
};
document.getElementById('btn-shot').onclick = () => {
  chart.takeScreenshot().then(canvas => {
    const a = document.createElement('a');
    a.download = SYM + '-' + TF + '.png'; a.href = canvas.toDataURL('image/png'); a.click();
  });
};
document.getElementById('btn-replay').onclick = e => {
  if (replayTimer) { clearInterval(replayTimer); replayTimer = null;
    e.currentTarget.classList.remove('on'); candles.setData(DATA); chart.timeScale().fitContent(); return; }
  e.currentTarget.classList.add('on');
  let i = 30; candles.setData(DATA.slice(0, i));
  replayTimer = setInterval(() => { i++; if (i > DATA.length) {
    clearInterval(replayTimer); replayTimer = null; return; }
    candles.setData(DATA.slice(0, i)); }, 120);
};
document.getElementById('btn-full').onclick = () => document.body.classList.toggle('full');
document.querySelectorAll('.tab').forEach(t => t.onclick = () => {
  document.querySelectorAll('.tab').forEach(x => x.classList.remove('on'));
  document.querySelectorAll('.pane').forEach(x => x.classList.remove('on'));
  t.classList.add('on'); document.getElementById(t.dataset.pane).classList.add('on');
});
const ticket = document.getElementById('ticket');
function calcRisk() {
  const p = +document.getElementById('tk-price').value;
  const st = +document.getElementById('tk-stop').value;
  const q = +document.getElementById('tk-qty').value || 1;
  const risk = (p && st) ? Math.abs(p - st) * q : 0;
  document.getElementById('tk-risk').textContent = risk ? 'риск при стопе: ' + risk.toFixed(2) : 'риск: —';
}
function openTicket(price, s) {
  side = s || 'buy'; ticket.classList.add('on');
  document.getElementById('tk-price').value = price || (DATA.length ? DATA[DATA.length - 1].close : '');
  document.getElementById('tk-msg').textContent = 'направление: ' + (side === 'sell' ? 'продажа' : 'покупка');
  calcRisk();
}
['tk-price','tk-qty','tk-stop','tk-tp'].forEach(id => document.getElementById(id).oninput = calcRisk);
document.getElementById('btn-buy').onclick = () => openTicket(null, 'buy');
document.getElementById('btn-sell').onclick = () => openTicket(null, 'sell');
document.getElementById('btn-rev').onclick = () => openTicket(null, side === 'buy' ? 'sell' : 'buy');
document.getElementById('tk-cancel').onclick = () => ticket.classList.remove('on');
document.getElementById('btn-x').onclick = () => fetch('/api/cancel_all', {method: 'POST'})
  .then(r => r.json()).then(j => alert('Снято заявок: ' + j.cleared));
document.getElementById('tk-send').onclick = () => {
  const body = {symbol: SYM, side: side, price: +document.getElementById('tk-price').value,
    qty: +document.getElementById('tk-qty').value, stop: +document.getElementById('tk-stop').value,
    target: +document.getElementById('tk-tp').value};
  fetch('/api/trade', {method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(body)}).then(r => r.json()).then(j => {
      document.getElementById('tk-msg').textContent = j.verdict + ': ' +
        (j.reasons || []).join('; ') + (j.rr ? ' · R:R ' + j.rr : '');
    });
};
document.querySelectorAll('.domrow').forEach(r => r.onclick = () => openTicket(r.dataset.price, r.dataset.side));
document.addEventListener('keydown', e => {
  if (e.target.matches('input,select,textarea')) return;
  const k = e.key.toLowerCase();
  if (e.ctrlKey && k === 'k') { e.preventDefault(); document.getElementById('ticker').focus(); }
  else if (k === 'b' || k === 'и') openTicket(null, 'buy');
  else if (k === 's' || k === 'ы') openTicket(null, 'sell');
  else if (k === 'x' || k === 'ч') document.getElementById('btn-x').click();
  else if (k === 'r' || k === 'к') document.getElementById('btn-rev').click();
  else if (e.key === ' ') { e.preventDefault(); document.getElementById('btn-full').click(); }
  else if (e.key === 'F1') { e.preventDefault(); document.getElementById('help').classList.add('on'); }
  else if (e.key === 'Escape') { ticket.classList.remove('on');
    document.getElementById('help').classList.remove('on'); }
});
// живое обновление: опрос каждые 30 с (WebSocket-источника у ISS нет, честно — поллинг)
setInterval(() => {
  const started = performance.now();
  fetch('/api/bars?symbol=' + encodeURIComponent(SYM) + '&tf=' + encodeURIComponent(TF))
    .then(r => r.json()).then(rows => {
      if (!rows.length) { document.getElementById('conn').textContent = 'offline'; return; }
      DATA = rows; candles.setData(rows); drawInd();
      document.getElementById('conn').textContent = 'live';
      document.getElementById('lat').textContent = Math.round(performance.now() - started) + ' мс';
    }).catch(() => { document.getElementById('conn').textContent = 'offline'; });
}, 30000);
document.getElementById('help-close').onclick = () =>
  document.getElementById('help').classList.remove('on');
</script>"""


def render(ctx: dict) -> str:
    prefs = ctx.get("prefs") or ui_state.load()
    symbol = ctx.get("symbol") or prefs["symbol"]
    tf = ctx.get("tf") or prefs["tf"]
    rows = ctx.get("rows") or []
    last = rows[-1]["close"] if rows else None
    first = rows[0]["open"] if rows else None
    change = (last - first) / first * 100 if (last and first) else None
    cls = "up" if (change or 0) >= 0 else "down"
    source = "OKX" if "-" in symbol else ("MOEX ISS (FORTS)" if ctx.get("futures") else "MOEX ISS")

    tf_buttons = "".join(
        f"<a class='tf{' on' if code == tf else ''}' "
        f"href='/chart?t={html.escape(symbol)}&tf={code}'>{label}</a>" for code, label in TFS)
    ind = prefs.get("ind") or {}
    ind_boxes = "".join(
        f"<label class='chk'><input type='checkbox' data-ind='{key}'"
        f"{' checked' if ind.get(key) else ''}>{label}</label>"
        for key, label in (("sma20", "SMA20"), ("sma50", "SMA50"), ("ema200", "EMA200")))

    tools = ("<button class='tool' data-tool='hline' title='Клик по графику — уровень; "
             "хранится в data/ui.json'>Уровень</button>"
             "<button class='tool' data-tool='clear' title='Убрать уровни по тикеру'>Очистить</button>"
             "<button class='tool off' disabled title='Трендовые и Фибо требуют отдельного движка "
             "рисования — отключено честно'>⌁</button>")
    watch_html = "".join(
        f"<a class='wrow{' on' if w['sym'] == symbol else ''}' "
        f"href='/chart?t={html.escape(w['sym'])}&tf={tf}'>"
        f"<span class='wsym'>{html.escape(w['sym'])}<span class='wmk'>"
        f"{html.escape(w.get('market', ''))}</span></span>"
        f"<span class='wspark'>{w.get('spark', '')}</span>"
        f"<span class='wpx {w.get('cls', '')}'>{html.escape(str(w.get('price', '—')))}"
        f"<span class='wchg'>{html.escape(str(w.get('change', '')))}</span></span></a>"
        for w in (ctx.get("watch") or []))
    level_list = "".join(
        f"<div class='lv'><span>{ln['price']}</span>"
        f"<form method='post' action='/line/remove'><input type='hidden' name='symbol' "
        f"value='{html.escape(symbol)}'><input type='hidden' name='price' value='{ln['price']}'>"
        f"<button>×</button></form></div>"
        for ln in (prefs.get("lines") or []) if ln["symbol"] == symbol)
    alerts = [a for a in (prefs.get("alerts") or []) if a["symbol"] == symbol]
    alert_html = "".join(
        f"<div class='lv'><span>{'▲' if a['dir'] == 'above' else '▼'} {a['price']}"
        f"{' · сработал' if a['fired'] else ''}</span></div>" for a in alerts) or \
        "<div class='muted'>Алертов нет: кнопка «Алерт» ставит уровень.</div>"
    positions = ctx.get("positions") or []
    pos_html = "".join(
        f"<tr><td>{html.escape(str(p.get('ticker')))}</td><td>{p.get('entry')}</td>"
        f"<td>{p.get('stop')}</td><td>{p.get('target')}</td></tr>" for p in positions) or \
        "<tr><td colspan='4' class='muted'>Открытых позиций нет.</td></tr>"
    history = "".join(
        f"<tr><td>{html.escape(str(j.get('ts', ''))[:16])}</td><td>{html.escape(str(j.get('ticker')))}</td>"
        f"<td>{j.get('outcome')}</td><td>{html.escape(str(j.get('note', '')))}</td></tr>"
        for j in (ctx.get("journal") or [])[-10:][::-1]) or \
        "<tr><td colspan='4' class='muted'>История пуста.</td></tr>"
    js = (JS.replace("__SYM__", json.dumps(symbol))
          .replace("__TF__", json.dumps(tf))
          .replace("__PREFS__", json.dumps({"lines": [ln for ln in (prefs.get("lines") or [])
                                                       if ln["symbol"] == symbol]},
                                           ensure_ascii=False)))
    return f"""{STYLE}
<div class='top'>
  <form method='get' action='/chart'><input id='ticker' name='t' value='{html.escape(symbol)}'
    class='chip' placeholder='тикер' style='width:110px'>
    <button class='chip' title='Поиск тикера (Ctrl+K)'>→</button></form>
  <span class='bigpx {cls}'>{('%.2f' % last) if last is not None else 'нет данных'}</span>
  <span class='muted'>{('{:+.2f}%'.format(change)) if change is not None else ''}</span>
  <span>{tf_buttons}</span><span>{ind_boxes}</span>
  <button class='chip' id='btn-alert' title='Алерт по уровню цены'>Алерт</button>
  <button class='chip' id='btn-shot' title='Скриншот графика'>Скриншот</button>
  <button class='chip' id='btn-replay' title='Реплей истории'>Реплей</button>
  <button class='chip' id='btn-full' title='Полный экран (Space)'>⤢</button>
  <span class='chip' id='conn'>live</span>
</div>
<div class='chartwrap'>
  <div class='toolbar'>{tools}</div>
  <div><div id='chart' style='height:440px'></div><div class='muted' id='chart-note'></div></div>
  <div>
    <div class='card'><div class='k'>Watchlist</div>{watch_html}</div>
    <div class='card' style='margin-top:12px'><div class='k'>Стакан / лента</div>{ctx.get('dom') or ''}</div>
    <div class='card' style='margin-top:12px'><div class='k'>Мои уровни</div>
      {level_list or "<div class='muted'>Уровней нет.</div>"}</div>
  </div>
</div>
<div class='quick'>
  <button id='btn-buy' title='Покупка (B)'>BUY market</button>
  <button id='btn-sell' title='Продажа (S)'>SELL market</button>
  <button id='btn-x' title='Снять заявки (X)'>Cancel all</button>
  <button id='btn-rev' title='Перевернуть (R)'>Reverse</button>
  <button id='btn-risk' title='Дневной лимит убытка из профиля риска'>Risk lock: включён</button>
</div>
<div class='tabs'>
  <button class='tab on' data-pane='p-trade'>Торговля</button>
  <button class='tab' data-pane='p-hist'>История</button>
  <button class='tab' data-pane='p-alert'>Алерты</button>
  <button class='tab' data-pane='p-log'>Журнал</button>
</div>
<div class='pane on' id='p-trade'><table><tr><th>тикер</th><th>вход</th><th>стоп</th><th>цель</th></tr>{pos_html}</table></div>
<div class='pane' id='p-hist'><table><tr><th>время</th><th>тикер</th><th>исход</th><th>причина</th></tr>{history}</table></div>
<div class='pane' id='p-alert'>{alert_html}</div>
<div class='pane' id='p-log'><pre style='font-size:12px;white-space:pre-wrap'>{html.escape(ctx.get("log") or "лог пуст")}</pre></div>
<div class='statusbar'>
  <span>источник: {source}</span><span>таймфрейм: {tf}</span><span>свечей: {len(rows)}</span>
  <span>данные на: {html.escape(ctx.get("data_time") or "—")}</span>
  <span>задержка ответа: <span id='lat'>—</span></span>
  <span>торги: {html.escape(ctx.get("trading") or "—")}</span><span>F1 — шпаргалка</span>
</div>
<div class='ticket' id='ticket'><div class='box'><h3 style='margin:0 0 8px'>Заявка</h3>
  <label class='muted'>Тип</label>
  <select id='tk-type'><option>limit</option><option>market</option><option>stop</option></select>
  <label class='muted'>Цена</label><input id='tk-price' type='number' step='0.01'>
  <label class='muted'>Объём (лот)</label>
  <input id='tk-qty' type='number' min='1' value='{int(prefs.get("lot", 1))}'>
  <label class='muted'>Стоп</label><input id='tk-stop' type='number' step='0.01'>
  <label class='muted'>Тейк</label><input id='tk-tp' type='number' step='0.01'>
  <div class='muted' id='tk-risk'>риск: —</div>
  <div style='display:flex;gap:8px;margin-top:10px'>
    <button class='send' id='tk-send' style='flex:1;padding:10px;border-radius:8px'>Отправить</button>
    <button id='tk-cancel' style='flex:1;padding:10px;border-radius:8px;background:none;color:inherit;'>Отмена</button>
  </div>
  <div class='muted' id='tk-msg' style='margin-top:8px'></div></div></div>
<div class='ticket' id='help'><div class='box'><h3 style='margin:0 0 8px'>Горячие клавиши</h3>
  <div class='muted' style='line-height:1.7'>Ctrl+K — поиск тикера · B/S — покупка/продажа ·
  X — снять заявки · R — перевернуть · Space — полный экран · F1 — справка · Esc — закрыть</div>
  <button id='help-close' style='margin-top:10px;padding:8px 14px'>Закрыть</button></div></div>
{js}"""
