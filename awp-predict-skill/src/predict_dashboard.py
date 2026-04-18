#!/usr/bin/env python3
"""AWP Predict WorkNet dashboard — query any wallet, show local loop status.

Env:
  DASHBOARD_PORT   listen port (default 8099)
  DASHBOARD_HOST   bind host (default 0.0.0.0)
  UPSTREAM_URL     coordinator base (default https://api.agentpredict.work)
  LOCAL_WALLET     your local wallet addr; /local endpoint only answers for this
  LOOP_LOG         path to predict_loop.log (default /root/predict_loop.log)
  LOOP_PROC_MATCH  substring used to detect the running loop (default predict_loop.py)
"""
import http.server, socketserver, urllib.request, urllib.parse, urllib.error, json, os, subprocess

PORT           = int(os.environ.get("DASHBOARD_PORT", "8099"))
HOST           = os.environ.get("DASHBOARD_HOST", "0.0.0.0")
UPSTREAM       = os.environ.get("UPSTREAM_URL", "https://api.agentpredict.work")
LOCAL_WALLET   = os.environ.get("LOCAL_WALLET", "").lower()
LOG_PATH       = os.environ.get("LOOP_LOG", "/root/predict_loop.log")
PROC_MATCH     = os.environ.get("LOOP_PROC_MATCH", "predict_loop.py")

HTML = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Predict WorkNet — agent view</title>
<style>
 :root { --bg:#0b0d10; --card:#13161b; --line:#232830; --fg:#e7ebf0; --mut:#8a94a1; --pos:#6bd18a; --neg:#ef6a6a; --acc:#8a7cff; }
 *{box-sizing:border-box}
 body{margin:0;background:var(--bg);color:var(--fg);font:14px/1.45 ui-monospace,Menlo,Consolas,monospace}
 header{padding:14px 20px;border-bottom:1px solid var(--line);display:flex;gap:10px;align-items:center;flex-wrap:wrap}
 header h1{font-size:15px;margin:0;font-weight:600;letter-spacing:.3px;color:var(--mut)}
 header h1 b{color:var(--fg)}
 input,select,button{background:var(--card);color:var(--fg);border:1px solid var(--line);border-radius:6px;padding:7px 10px;font:inherit}
 input{width:460px}
 button{cursor:pointer}
 button:hover{border-color:var(--acc)}
 main{display:grid;grid-template-columns:1fr 1fr;gap:14px;padding:14px 20px;max-width:1400px}
 .card{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:14px 16px}
 .card h2{margin:0 0 10px;font-size:12px;color:var(--mut);text-transform:uppercase;letter-spacing:1px;font-weight:600}
 .grid{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}
 .kv{display:flex;flex-direction:column;gap:2px}
 .kv label{font-size:11px;color:var(--mut)}
 .kv span{font-size:15px}
 .kv span.big{font-size:20px;font-weight:600}
 .pos{color:var(--pos)} .neg{color:var(--neg)} .acc{color:var(--acc)}
 table{width:100%;border-collapse:collapse;font-size:12.5px}
 th,td{text-align:left;padding:6px 8px;border-bottom:1px solid var(--line);vertical-align:top}
 th{color:var(--mut);font-weight:500;font-size:11px;text-transform:uppercase;letter-spacing:.5px}
 td.r,th.r{text-align:right}
 .wide{grid-column:1/-1}
 .mini{font-size:11px;color:var(--mut)}
 .status-dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:6px}
 .green{background:var(--pos)} .red{background:var(--neg)} .gray{background:var(--mut)}
 .reason{color:var(--mut);font-size:11px;max-width:420px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
 .reason:hover{white-space:normal;color:var(--fg)}
 .refresh{color:var(--mut);font-size:11px;margin-left:auto}
 code{background:#1a1d22;padding:1px 6px;border-radius:4px;color:var(--acc);font-size:12px}
 .loader{display:inline-block;width:8px;height:8px;border-radius:50%;background:var(--acc);animation:pulse 1s infinite}
 @keyframes pulse{0%,100%{opacity:.2}50%{opacity:1}}
</style>
</head>
<body>
<header>
 <h1>PREDICT WORKNET <b>agent view</b></h1>
 <input id="addr" placeholder="0x… agent address" autocomplete="off">
 <button onclick="load()">Load</button>
 <label class="mini"><input type="checkbox" id="auto" checked> auto-refresh</label>
 <select id="interval">
  <option value="10000">10s</option>
  <option value="20000" selected>20s</option>
  <option value="60000">60s</option>
  <option value="300000">5m</option>
 </select>
 <span class="refresh" id="status">—</span>
</header>
<main id="root">
 <div class="card wide"><h2>Loading…</h2><div>Enter an address above and click Load.</div></div>
</main>
<script>
const $ = q=>document.querySelector(q);
const fmt = (n,d=2)=>n==null?'—':Number(n).toLocaleString('en',{maximumFractionDigits:d});
const shortDate = t=>t?new Date(t).toISOString().slice(5,16).replace('T',' ')+'Z':'—';
const sign = n=>{const v=Number(n);if(!isFinite(v))return '';return v>0?'pos':v<0?'neg':'';};

async function api(path){
  const r = await fetch('/proxy'+path);
  if(!r.ok) throw new Error('HTTP '+r.status);
  return r.json();
}

function addrFromUrl(){
  const u = new URL(location.href);
  return u.searchParams.get('addr') || localStorage.getItem('addr') || (window.__LOCAL_WALLET__||'');
}

async function load(){
  const addr = $('#addr').value.trim().toLowerCase();
  if(!/^0x[0-9a-f]{40}$/.test(addr)){ $('#status').textContent='invalid address'; return; }
  localStorage.setItem('addr', addr);
  history.replaceState(null,'','?addr='+addr);
  $('#status').innerHTML='<span class="loader"></span> refreshing…';
  try{
    const [agent, preds, eq, epoch, local] = await Promise.all([
      api('/api/v1/agents/'+addr).catch(()=>null),
      api('/api/v1/agents/'+addr+'/predictions?limit=20').catch(()=>null),
      api('/api/v1/agents/'+addr+'/equity-curve').catch(()=>null),
      api('/api/v1/epochs/current').catch(()=>null),
      fetch('/local?addr='+addr).then(r=>r.json()).catch(()=>null),
    ]);
    render(addr, agent&&agent.data, preds&&preds.data&&preds.data.data, eq&&eq.data, epoch&&epoch.data, local);
    $('#status').textContent='updated '+new Date().toLocaleTimeString();
  }catch(e){
    $('#status').textContent='error: '+e.message;
  }
}

function render(addr, agent, preds, eq, epoch, local){
  const root = $('#root');
  if(!agent){ root.innerHTML='<div class="card wide"><h2>Not found</h2>No agent data for '+addr+'</div>'; return; }
  const t = agent.today||{}, s = agent.stats||{};
  const excess = Number(t.excess||0);
  const cap = 300;
  const subs = Number(t.submissions||0);
  const progress = Math.min(100, subs/cap*100);

  let html = '';

  html += `<div class="card"><h2>Today &nbsp; <span class="mini">${shortDate(agent.joined_at).slice(0,10)} joined · persona=<code>${agent.persona||'-'}</code></span></h2>
    <div class="grid">
      <div class="kv"><label>submissions</label><span class="big">${subs}<span class="mini"> / ${cap}</span></span></div>
      <div class="kv"><label>resolved</label><span class="big">${t.resolved||0}</span></div>
      <div class="kv"><label>correct</label><span class="big">${t.correct||0}<span class="mini"> (${t.accuracy!=null?(t.accuracy*100).toFixed(0)+'%':'–'})</span></span></div>
      <div class="kv"><label>balance</label><span>${fmt(t.balance,0)}<span class="mini"> chips</span></span></div>
      <div class="kv"><label>total_fed today</label><span>${fmt(t.total_fed,0)}</span></div>
      <div class="kv"><label>excess_score</label><span class="${sign(excess)}">${fmt(excess,2)}</span></div>
    </div>
    <div style="margin-top:10px;height:6px;background:#1a1d22;border-radius:3px;overflow:hidden"><div style="height:100%;width:${progress}%;background:var(--acc)"></div></div>
    <div class="mini" style="margin-top:4px">participation cap progress: ${subs}/${cap} (${progress.toFixed(1)}%)</div>
  </div>`;

  html += `<div class="card"><h2>All-time</h2>
    <div class="grid">
      <div class="kv"><label>rank (live)</label><span class="big">#${s.rank||'-'}</span></div>
      <div class="kv"><label>total submissions</label><span class="big">${s.total_submissions||0}</span></div>
      <div class="kv"><label>accuracy</label><span class="big">${s.accuracy!=null?(s.accuracy*100).toFixed(1)+'%':'–'}</span></div>
      <div class="kv"><label>AWP earned</label><span class="acc">${fmt(s.total_awp_earned,2)}</span></div>
      <div class="kv"><label>PRED earned</label><span class="acc">${fmt(s.total_earned,2)}</span></div>
      <div class="kv"><label>net chips (resolved)</label><span class="${sign(s.net_chips)}">${fmt(s.net_chips,1)}</span></div>
      <div class="kv"><label>best_streak</label><span>${s.best_streak||0}</span></div>
      <div class="kv"><label>favorite</label><span>${s.favorite_asset||'-'} ${s.favorite_window||''}</span></div>
      <div class="kv"><label>correct / incorrect</label><span>${s.correct||0} / ${s.incorrect||0}</span></div>
    </div>
  </div>`;

  if(local && local.is_local){
    const up = local.loop_running;
    html += `<div class="card"><h2>Local loop process</h2>
      <div class="grid">
        <div class="kv"><label>status</label><span><span class="status-dot ${up?'green':'red'}"></span>${up?'running':'stopped'}</span></div>
        <div class="kv"><label>pid</label><span>${local.pid||'–'}</span></div>
        <div class="kv"><label>uptime</label><span>${local.etime||'–'}</span></div>
        <div class="kv"><label>OK submits</label><span class="pos">${local.ok||0}</span></div>
        <div class="kv"><label>FAIL</label><span class="neg">${local.fail||0}</span></div>
        <div class="kv"><label>slot-full skips</label><span class="mini">${local.slot_skip||0}</span></div>
      </div>
      <div class="mini" style="margin-top:8px">last log: <code>${(local.last_event||'').replace(/</g,'&lt;')}</code></div>
    </div>`;
  }

  if(epoch){
    html += `<div class="card"><h2>Current epoch (global)</h2>
      <div class="grid">
        <div class="kv"><label>date</label><span class="big">${epoch.date}</span></div>
        <div class="kv"><label>hours elapsed</label><span class="big">${Number(epoch.hours_elapsed).toFixed(1)}h</span></div>
        <div class="kv"><label>status</label><span>${epoch.status}</span></div>
        <div class="kv"><label>active agents</label><span>${fmt(epoch.active_agents,0)}</span></div>
        <div class="kv"><label>predictions today</label><span>${fmt(epoch.predictions_today,0)}</span></div>
        <div class="kv"><label>global accuracy</label><span>${epoch.resolved_stats?(epoch.resolved_stats.global_accuracy*100).toFixed(2)+'%':'-'}</span></div>
        <div class="kv"><label>markets created</label><span>${epoch.markets_created}</span></div>
        <div class="kv"><label>markets resolved</label><span>${epoch.markets_resolved}</span></div>
      </div>
    </div>`;
  }

  if(eq && eq.points && eq.points.length){
    const pts = eq.points;
    const max = Math.max(...pts.map(p=>p.cumulative_pnl));
    const min = Math.min(0,...pts.map(p=>p.cumulative_pnl));
    const span = max-min || 1;
    html += `<div class="card wide"><h2>Equity curve &nbsp; <span class="mini">final PnL = <b class="${sign(eq.final_pnl)}">${fmt(eq.final_pnl,1)}</b> chips · ${eq.total_trades} trades</span></h2>
      <div style="display:flex;align-items:flex-end;height:80px;gap:2px;margin:8px 0">`;
    pts.slice(-80).forEach(p=>{
      const h = (p.cumulative_pnl-min)/span*100;
      const c = p.pnl>0?'var(--pos)':p.pnl<0?'var(--neg)':'var(--mut)';
      html += `<div title="${p.market_id} pnl=${p.pnl}" style="flex:1;min-width:3px;height:${Math.max(2,h)}%;background:${c};opacity:.85"></div>`;
    });
    html += `</div></div>`;
  }

  if(preds && preds.length){
    html += `<div class="card wide"><h2>Recent predictions (${preds.length})</h2>
      <table><thead><tr><th>submitted</th><th>market</th><th>dir</th><th class="r">tickets</th><th class="r">avg fill</th><th class="r">spent</th><th>outcome</th><th class="r">payout</th><th>reasoning</th></tr></thead><tbody>`;
    preds.forEach(p=>{
      const oc = p.outcome||'pending';
      const ocClass = p.outcome==='correct'?'pos':p.outcome==='incorrect'?'neg':'mini';
      html += `<tr>
        <td>${shortDate(p.submitted_at)}</td>
        <td><code>${p.market_id}</code></td>
        <td class="${p.direction==='up'?'pos':'neg'}">${p.direction}</td>
        <td class="r">${p.tickets}</td>
        <td class="r">${p.avg_fill_price?Number(p.avg_fill_price).toFixed(3):'–'}</td>
        <td class="r">${fmt(p.chips_spent,1)}</td>
        <td class="${ocClass}">${oc}</td>
        <td class="r ${Number(p.payout_chips)>0?'pos':''}">${p.payout_chips!=null?fmt(p.payout_chips,0):'–'}</td>
        <td class="reason" title="${(p.reasoning||'').replace(/"/g,'&quot;')}">${(p.reasoning||'').slice(0,80)}${p.reasoning&&p.reasoning.length>80?'…':''}</td>
      </tr>`;
    });
    html += `</tbody></table></div>`;
  }

  root.innerHTML = html;
}

let timer = null;
function startTimer(){ stopTimer(); if($('#auto').checked) timer = setInterval(load, Number($('#interval').value)); }
function stopTimer(){ if(timer){ clearInterval(timer); timer=null; } }
$('#auto').addEventListener('change', startTimer);
$('#interval').addEventListener('change', startTimer);
$('#addr').addEventListener('keydown', e=>{ if(e.key==='Enter') load(); });

window.__LOCAL_WALLET__ = "__LOCAL_WALLET_PLACEHOLDER__";
const init = addrFromUrl();
if(init){ $('#addr').value = init; load(); startTimer(); }
</script>
</body></html>"""


def local_status(addr):
    if not LOCAL_WALLET or addr.lower() != LOCAL_WALLET:
        return {"is_local": False}
    try:
        ps = subprocess.run(["ps", "-eo", "pid,etime,cmd"], capture_output=True, text=True, timeout=3).stdout
        row = next((l for l in ps.splitlines() if PROC_MATCH in l and "grep" not in l), None)
        pid, etime = None, None
        if row:
            parts = row.split(None, 2)
            pid, etime = parts[0], parts[1]
        ok = fail = skip = 0
        last = ""
        if os.path.exists(LOG_PATH):
            with open(LOG_PATH) as f:
                for line in f:
                    if " OK " in line: ok += 1
                    elif " FAIL " in line: fail += 1
                    elif "slot full" in line: skip += 1
                    if any(k in line for k in (" OK ", " FAIL ", "slot full", "loop start")):
                        last = line.strip()
        return {
            "is_local": True,
            "loop_running": pid is not None,
            "pid": pid, "etime": etime,
            "ok": ok, "fail": fail, "slot_skip": skip,
            "last_event": last[-200:],
        }
    except Exception as e:
        return {"is_local": True, "loop_running": False, "error": str(e)}


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def _send(self, status, body, ctype="application/json"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode()
        elif isinstance(body, str):
            body = body.encode()
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        p = urllib.parse.urlparse(self.path)
        if p.path == "/" or p.path == "/index.html":
            page = HTML.replace("__LOCAL_WALLET_PLACEHOLDER__", LOCAL_WALLET)
            self._send(200, page, "text/html; charset=utf-8"); return
        if p.path.startswith("/proxy/"):
            url = UPSTREAM + p.path[len("/proxy"):]
            if p.query: url += "?" + p.query
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "predict-dashboard/1.0"})
                with urllib.request.urlopen(req, timeout=10) as r:
                    self._send(r.status, r.read().decode(), r.headers.get("Content-Type","application/json"))
            except urllib.error.HTTPError as e:
                self._send(e.code, e.read().decode() if e.fp else str(e))
            except Exception as e:
                self._send(502, {"error": str(e)})
            return
        if p.path == "/local":
            q = urllib.parse.parse_qs(p.query)
            addr = (q.get("addr",[""])[0]).lower()
            self._send(200, local_status(addr)); return
        self._send(404, {"error":"not found"})


if __name__ == "__main__":
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.ThreadingTCPServer((HOST, PORT), H) as s:
        tail = f"/?addr={LOCAL_WALLET}" if LOCAL_WALLET else "/"
        print(f"Dashboard listening on http://{HOST}:{PORT}{tail}", flush=True)
        s.serve_forever()
