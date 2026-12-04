# -*- coding: utf-8 -*-
"""Страница быстрой paper-торговли: срок, сумма, две кнопки, таймер, история."""
from __future__ import annotations

import html


def render(symbol: str, price: float | None, stats: dict, equity: float | None) -> str:
    sym = html.escape(symbol)
    price_txt = f"{price:.2f}" if price else "—"
    payout = int((stats.get("payout") or 0.85) * 100)
    eq = f"{equity:.0f}" if equity else "—"
    return f"""
<div style="display:flex;gap:10px;flex-wrap:wrap;align-items:end;margin-bottom:10px">
  <label class="sub">инструмент<br>
    <input id="bsym" list="bsymlist" value="{sym}" style="padding:8px;width:160px">
    <datalist id="bsymlist">
      <option value="SBER">      <option value="GAZP">      <option value="LKOH">
      <option value="MTSS">      <option value="MGNT">      <option value="IMOEX">
      <option value="BTCUSDT">   <option value="ETHUSDT">   <option value="SOLUSDT">
    </datalist>
  </label>
  <button id="bsymgo" style="padding:9px 14px">Сменить</button>
</div>
<div class="sub">инструмент <b>{sym}</b> · цена <b id="tp">{price_txt}</b>
 · <span class="pill">paper: реальные деньги не участвуют, 18+</span></div>
<div style="display:flex;gap:10px;flex-wrap:wrap;margin-bottom:12px">
  <label class="sub">срок
    <select id="bsecs" style="padding:6px">
      <option value="5">5 сек</option><option value="15">15 сек</option>
      <option value="30">30 сек</option><option value="60" selected>1 мин</option>
      <option value="300">5 мин</option>
    </select></label>
  <label class="sub">сумма, ₽
    <input id="bamt" type="number" value="1000" step="100" style="padding:6px;width:120px"></label>
  <span class="sub">депозит {eq} ₽</span>
</div>
<button id="bup" style="width:100%;padding:26px;font-size:20px;font-weight:700;border:0;border-radius:14px;
  background:var(--green);color:#08120c;margin-bottom:10px">▲ ВВЕРХ (купить)</button>
<button id="bdn" style="width:100%;padding:26px;font-size:20px;font-weight:700;border:0;border-radius:14px;
  background:var(--red);color:#1a0500">▼ ВНИЗ (продать)</button>
<div class="sub" style="margin-top:8px">выплата при выигрыше: {payout} % (условная, симуляция);
 при проигрыше — минус сумма</div>
<div id="bactive" class="card" style="margin-top:14px;display:none">
  <div class="k">сделка идёт</div>
  <div style="font-size:22px;font-weight:700" id="bcount">—</div>
  <div class="sub" id="binfo"></div>
</div>
<div class="card" style="margin-top:14px"><div class="k">Последние сделки</div>
  <div class="sub">всего {stats.get('n', 0)} · прибыльных {stats.get('wins', 0)} ·
    P&amp;L {stats.get('pnl', 0)} ₽</div>
  <table style="width:100%;border-collapse:collapse"><thead><tr>
    <th align="left">время</th><th align="left">инстр.</th><th>сторона</th><th>вход</th>
    <th>выход</th><th>итог</th></tr></thead><tbody id="brows"></tbody></table>
</div>
<script>
(function(){{
  var sym={symbol!r};
  function fmt(v){{return v==null?'—':Number(v).toFixed(2);}}
  async function list(){{
    try{{
      var r=await (await fetch('/api/binary/list')).json();
      document.getElementById('tp').textContent=fmt(r.price);
      var rows=(r.trades||[]).map(function(t){{
        var color=t.status==='open'?'var(--muted)':(t.win?'var(--green)':'var(--red)');
        return '<tr><td>'+new Date((t.opened||0)*1000).toLocaleTimeString()+'</td><td>'+t.symbol+
          '</td><td style="text-align:center">'+(t.side==='up'?'▲':'▼')+'</td><td style="text-align:center">'+fmt(t.entry)+
          '</td><td style="text-align:center">'+(t.status==='open'?'—':fmt(t.exit))+
          '</td><td style="text-align:center;color:'+color+'">'+
          (t.status==='open'?'идёт':(t.win?'+':'')+fmt(t.pnl))+'</td></tr>';}}).join('');
      document.getElementById('brows').innerHTML=rows||'<tr><td colspan=6 class="sub">пока пусто</td></tr>';
      var open=(r.trades||[]).filter(function(t){{return t.status==='open';}})[0];
      var box=document.getElementById('bactive');
      if(open){{
        box.style.display='block';
        var left=Math.max(0,Math.round(open.expires-Date.now()/1000));
        document.getElementById('bcount').textContent=left+' сек';
        document.getElementById('binfo').textContent=open.side==='up'?'▲ вверх':'▼ вниз';
      }} else box.style.display='none';
    }}catch(e){{}}
    setTimeout(list, 1000);
  }}
  async function open(side){{
    var amount=+document.getElementById('bamt').value||0;
    var secs=+document.getElementById('bsecs').value||60;
    var r=await (await fetch('/api/binary/open',{{method:'POST',headers:{{'Content-Type':'application/json'}},
      body:JSON.stringify({{symbol:sym,side:side,amount:amount,secs:secs}})}})).json();
    if(!r.ok) alert(r.reason||'не удалось открыть');
  }}
  document.getElementById('bup').onclick=function(){{open('up');}};
  document.getElementById('bdn').onclick=function(){{open('down');}};
  (function(){{
    var inp=document.getElementById('bsym'), go=document.getElementById('bsymgo');
    if(localStorage.getItem('tp_trade_sym')) inp.value=sym;
    function apply(){{
      var v=(inp.value||'').trim().toUpperCase();
      if(!v) return;
      localStorage.setItem('tp_trade_sym', v);
      location.href='/trade?symbol='+encodeURIComponent(v);
    }}
    go.onclick=apply;
    inp.addEventListener('keydown', function(e){{ if(e.key==='Enter') apply(); }});
  }})();
  list();
}})();
</script>"""
