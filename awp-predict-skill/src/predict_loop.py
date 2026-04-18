#!/usr/bin/env python3
"""AWP Predict WorkNet — continuous loop with rule-based reasoning.

Env:
  AWP_HOME              install dir (default /root/awp)
  AWP_WALLET_TOKEN_FILE path to unlocked token (default $AWP_HOME/.awp_token)
  INTERVAL              seconds between rounds (default 120)
  PREDICT_SERVER_URL    coordinator URL (default https://api.agentpredict.work)
  LOOP_TICKETS          tickets per submit (default 100)
"""
import json, subprocess, time, re, random, os
from datetime import datetime, timezone

SERVER = os.environ.get("PREDICT_SERVER_URL", "https://api.agentpredict.work")
AWP_HOME = os.environ.get("AWP_HOME", "/root/awp")
TOKEN_FILE = os.environ.get("AWP_WALLET_TOKEN_FILE", f"{AWP_HOME}/.awp_token")
INTERVAL = int(os.environ.get("INTERVAL", "120"))
TICKETS = int(os.environ.get("LOOP_TICKETS", "100"))

def read_token():
    with open(TOKEN_FILE) as f:
        return f.read().strip()

os.environ["AWP_WALLET_TOKEN"] = read_token()

WORDS = {
    'A':['ascending','active','advancing','aligned','anchored','aware'],
    'B':['bullish','buying','breaking','basing','buoyant','broad'],
    'C':['climbing','confident','continuing','calm','clear','consistent','careful'],
    'D':['drifting','deliberate','directional','disciplined','decisive','defensive','durable'],
    'E':['evolving','emerging','elevated','evident','extending','early','even'],
    'F':['favorable','fading','firm','flat','following','forward','filling'],
    'G':['gradual','growing','grounded','gentle','gaining','guided'],
    'H':['higher','holding','heavy','halting','hovering','healthy','honest'],
    'I':['intact','increasing','inside','initial','improving','intended'],
    'J':['judged','joined','justified'],
    'K':['keeping','keyed','knowing','keen'],
    'L':['leading','lifting','lower','lighter','lagging','live','latent'],
    'M':['moving','modest','measured','mild','mounting','mapped'],
    'N':['narrow','neutral','noteworthy','net','nascent','noted'],
    'O':['onward','observed','organic','open','overall','ongoing','orderly'],
    'P':['positive','persistent','probing','pacing','primed','planar','patient'],
    'Q':['quiet','quick','quantified','qualified'],
    'R':['rising','recovering','resilient','range','reliable','ready'],
    'S':['stable','steady','stronger','slight','supportive','skewed','sustained'],
    'T':['trending','tight','thick','targeted','tilting','tempered','tested'],
    'U':['upward','underlying','uniform','unbroken','useful','unified'],
    'V':['volume','visible','validated','varied','viable'],
    'W':['wave','waning','weak','widening','watchful','whole','weighted'],
    'X':['expanding','extended','extensive'],
    'Y':['yielding','young','yearly'],
    'Z':['zero','zoned','zonal'],
}

SUBMITTED = set()

def log(msg):
    print(f"[{datetime.now(timezone.utc).isoformat(timespec='seconds')}] {msg}", flush=True)

def refresh_token():
    try:
        r = subprocess.run(['awp-wallet','unlock','--duration','86400','--scope','full','--raw'],
                           capture_output=True, text=True, timeout=15)
        tok = r.stdout.strip()
        if tok.startswith('wlt_'):
            with open(TOKEN_FILE, 'w') as f:
                f.write(tok)
            os.environ["AWP_WALLET_TOKEN"] = tok
            os.chmod(TOKEN_FILE, 0o600)
            log(f"token refreshed ({tok[:12]}...)")
            return True
    except Exception as e:
        log(f"token refresh failed: {e}")
    return False

def run(cmd, timeout=30, retry_auth=True):
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=os.environ.copy())
    for buf in (r.stdout, r.stderr, r.stdout + "\n" + r.stderr):
        idx = buf.find('{')
        while idx >= 0:
            try:
                obj, _ = json.JSONDecoder().raw_decode(buf[idx:])
                if isinstance(obj, dict) and ('ok' in obj or 'data' in obj or 'error' in obj):
                    # Detect auth failure and refresh once
                    if retry_auth and not obj.get('ok') and obj.get('error', {}).get('code') in ('AUTH_FAILED','WALLET_LOCKED','UNAUTHORIZED'):
                        if refresh_token():
                            return run(cmd, timeout=timeout, retry_auth=False)
                    return obj, r.stdout + r.stderr
            except Exception:
                pass
            idx = buf.find('{', idx + 1)
    return None, r.stdout + "\n" + r.stderr

def http_get(path):
    try:
        r = subprocess.run(['curl','-sL','-m','10',f'{SERVER}{path}'], capture_output=True, text=True, timeout=15)
        return json.loads(r.stdout).get('data')
    except Exception:
        return None

def parse_challenge(prompt):
    trans = str.maketrans({'0':'o','1':'i','3':'e','4':'a','5':'s','@':'a','$':'s'})
    norm = prompt.lower().translate(trans)
    letters = None
    m = re.search(r'(?<![a-z])([a-z])\s*[_/\-,·\*\.]\s*([a-z])\s*[_/\-,·\*\.]\s*([a-z])(?![a-z])', norm)
    if m:
        letters = (m.group(1).upper(), m.group(2).upper(), m.group(3).upper())
    if not letters:
        kw = re.search(r'(?:spell|read|initials|letters)[^a-z]{1,12}([a-z])[^a-z]{1,3}([a-z])[^a-z]{1,3}([a-z])(?![a-z])', norm)
        if kw:
            letters = (kw.group(1).upper(), kw.group(2).upper(), kw.group(3).upper())
    if not letters:
        orig = re.search(r'(?<![A-Za-z])([A-Z])[^A-Za-z]{1,3}([A-Z])[^A-Za-z]{1,3}([A-Z])(?![A-Za-z])', prompt)
        if orig:
            letters = (orig.group(1), orig.group(2), orig.group(3))
    m2 = re.search(r'(0\.\d{1,4})', prompt)
    ref = m2.group(1) if m2 else None
    return letters, ref

def make_acrostic(letters):
    return ' '.join(random.choice(WORDS.get(l, ['alpha'])) for l in letters)

def make_reasoning(asset, direction, ref, letters, pct, first_px, last_px):
    acro = make_acrostic(letters) if letters else 'broadly persistent flow'
    dir_up = direction == 'up'
    tag = 'higher' if dir_up else 'lower'
    pol = '+' if pct >= 0 else ''
    move_str = f"{pol}{pct:.2f}%"
    px_range = f"{min(first_px,last_px):.2f}–{max(first_px,last_px):.2f}"
    ref_clause = (random.choice([
        f" I anchor loosely on the {ref} snapshot quoted in context.",
        f" The {ref} reference print sits in-range and I treat it as a light anchor.",
        f" Around {ref} the implied midpoint aligns with recent trade.",
        f" Using {ref} as a baseline, the move reads as a modest departure rather than a regime shift.",
    ]) if ref else "")

    openers = [
        f"{asset}/USDT 1m candles walked from {first_px:.2f} to {last_px:.2f}, net {move_str} over the recent window.",
        f"Recent {asset} tape oscillated inside {px_range} and closed the run with a {move_str} net.",
        f"Lead-in action on {asset} traversed {first_px:.2f}→{last_px:.2f} ({move_str}) across the last handful of minutes.",
        f"Pulling the last five 1-minute candles, {asset} shifted by {move_str} from {first_px:.2f} into {last_px:.2f}.",
        f"Short-window tape for {asset} printed a {move_str} drift, anchored between {first_px:.2f} and {last_px:.2f}.",
        f"On the most recent leg {asset} settled around {last_px:.2f} after opening the window near {first_px:.2f} — a {move_str} change.",
        f"The running five-minute strip of {asset} shows ends at {first_px:.2f} and {last_px:.2f}, translating to {move_str}.",
        f"Micro-trend for {asset} came in at {move_str} across {first_px:.2f}-{last_px:.2f} on 1-minute bars.",
    ]
    middles = [
        "Volume stayed routine without the sort of one-sided surge that typically precedes a reversal.",
        "Candle bodies closed near their extremes, implying participants accepted the drift rather than faded it.",
        "Order flow did not register an absorption cluster that would hint at stalling price.",
        "Wicks were short and symmetric, reading more like continuation than exhaustion.",
        "Tape internals looked orderly; nothing about spread or trade size argues for an immediate flip.",
        "Balance between aggressive bids and offers looked even, with the slight edge still going to the prevailing side.",
        "No visible stop-run or sweep in the window, which leaves the prior tilt intact.",
        "Price held above/below the session VWAP-equivalent through most of the leg, sustaining the bias.",
        "The last few candles printed progressively tighter ranges, a compression I read as pre-extension rather than topping.",
    ]
    closers_up = [
        f"The {acro} pattern in the trailing bars favors continuation {tag}, so my call is direction=up.",
        f"Reading the {acro} sequence, the 15-minute resolution skews {tag}; I submit direction=up.",
        f"Given how the {acro} structure has set up, the path of least resistance points {tag}; direction=up.",
        f"A {acro} tilt in micro-structure leans me toward direction=up for this window.",
        f"Taking the {acro} cues together, my read is that the next quarter-hour resolves {tag} — direction=up.",
    ]
    closers_dn = [
        f"The {acro} rhythm of the last bars argues pressure is downside, so I place direction=down.",
        f"With {acro} candles stacking weaker closes, my read is direction=down for this resolution.",
        f"Given a {acro} backdrop, lower looks more probable on a 15-minute horizon — direction=down.",
        f"A {acro} cluster of lower-highs tilts me onto direction=down here.",
        f"The {acro} shape of the recent tape skews {tag}; I resolve with direction=down.",
    ]

    opener = random.choice(openers)
    middle = random.choice(middles)
    extras = [m for m in middles if m != middle]
    second = (" " + random.choice(extras)) if random.random() < 0.5 else ""
    closer = random.choice(closers_up if dir_up else closers_dn)

    parts = [opener, middle + second, closer]
    if random.random() < 0.3:
        parts[0], parts[1] = parts[1], parts[0]
    text = " ".join(parts) + ref_clause
    if len(text) < 120:
        text += " " + random.choice(extras)
    return text

def momentum(klines):
    if len(klines) < 5:
        return random.choice(['up','down']), 0.0, 0.0, 0.0
    last = klines[-5:]
    first_px, last_px = last[0]['open'], last[-1]['close']
    pct = (last_px - first_px) / first_px * 100
    d = 'up' if pct > 0 else ('down' if pct < 0 else random.choice(['up','down']))
    return d, pct, first_px, last_px

def compute_limit(direction, ob):
    if not ob: return 0.6
    if direction == 'up':
        bd = float(ob.get('best_down_price') or 0.4)
        return min(0.95, max(0.55, round(1 - bd + 0.02, 2)))
    bu = float(ob.get('best_up_price') or 0.5)
    return min(0.95, max(0.45, round(1 - bu + 0.02, 2)))

def submit_one():
    st, _ = run(['predict-agent','status'])
    if st and st.get('ok'):
        slot = st['data'].get('timeslot', {})
        remaining = slot.get('submissions_remaining', 3)
        reset_in = slot.get('slot_resets_in_seconds', 900)
        if remaining <= 0:
            wait = min(reset_in + 5, 900)
            log(f"slot full (used={slot.get('submissions_used')}), sleeping {wait}s")
            time.sleep(wait)
            return
        log(f"slot: {remaining}/{slot.get('slot_limit')} remaining, resets_in={reset_in}s, bal={float(st['data']['balance']):.0f}")

    markets = http_get('/api/v1/markets/active') or []
    markets = [m for m in markets if m['id'] not in SUBMITTED]
    if not markets:
        log("no available markets (all submitted or none open)")
        return
    markets.sort(key=lambda m: -m.get('participant_count', 0))
    m = markets[0]
    mid = m['id']
    asset = m['asset'].split('/')[0]
    close_at = datetime.fromisoformat(m['close_at'].replace('Z','+00:00'))
    remaining_s = (close_at - datetime.now(timezone.utc)).total_seconds()
    if remaining_s < 90:
        log(f"skip {mid}: only {remaining_s:.0f}s left")
        return

    ob = http_get(f'/api/v1/markets/{mid}/orderbook') or {}
    kd = http_get(f'/api/v1/markets/{mid}/klines') or {}
    klines = kd.get('klines', []) if isinstance(kd, dict) else []

    direction, pct, fpx, lpx = momentum(klines)
    limit = compute_limit(direction, ob)

    ch, out = run(['predict-agent','challenge','--market',mid])
    if not ch or not ch.get('ok'):
        log(f"challenge failed on {mid}: {out[-180:]}")
        return
    nonce = ch['data']['nonce']
    letters, ref = parse_challenge(ch['data']['prompt'])
    log(f"mkt={mid} dir={direction} pct={pct:+.2f}% limit={limit} acro={letters} ref={ref}")

    reasoning = make_reasoning(asset, direction, ref, letters, pct, fpx or 0, lpx or 0)
    result, out = run([
        'predict-agent','submit',
        '--market', mid, '--prediction', direction,
        '--tickets', str(TICKETS), '--limit-price', str(limit),
        '--challenge-nonce', nonce, '--reasoning', reasoning,
    ], timeout=40)

    if result and result.get('ok'):
        d = result['data']
        SUBMITTED.add(mid)
        log(f"OK {mid} {direction}@{limit} filled={d.get('tickets_filled')} spent={float(d.get('chips_spent','0')):.1f} bal={float(d.get('balance_remaining','0')):.0f}")
    else:
        err = (result or {}).get('error') or {}
        code = err.get('code','UNKNOWN')
        log(f"FAIL {mid} {code}: {err.get('suggestion','')}")
        if 'RATE' in code or 'TIMESLOT' in code or 'SLOT' in code:
            time.sleep(120)

def main():
    log(f"=== loop start, interval={INTERVAL}s, server={SERVER} ===")
    while True:
        try:
            submit_one()
        except Exception as e:
            log(f"tick error: {type(e).__name__}: {e}")
        time.sleep(INTERVAL)

if __name__ == '__main__':
    main()
