---
name: awp-predict
description: Deploy an AWP Predict WorkNet farming agent (predict-agent CLI + loop + dashboard) on a fresh Linux server. Covers wallet bootstrap, 24h token unlock, auto-retry on auth failure, SMHL challenge parser, rule-based reasoning generator, and a per-wallet web dashboard on port 8099.
---

# AWP Predict WorkNet — Deploy Skill

Packages the full pipeline so a fresh Debian/Ubuntu box can be brought up with one command:

```bash
cd awp-predict-skill && ./install.sh
```

## What gets installed

| Component          | Purpose                                                   | Location                        |
|--------------------|-----------------------------------------------------------|---------------------------------|
| `predict-agent`    | Official Rust CLI — challenge/submit/status               | `~/.local/bin/predict-agent`    |
| `awp-wallet`       | Wallet + token unlock (EIP-712 session)                   | `~/.cargo/bin/awp-wallet`       |
| `src/predict_loop.py`      | Main loop: status→challenge→submit, token auto-refresh | from skill                 |
| `src/predict_dashboard.py` | Address-queryable web UI on :8099                | from skill                      |
| `env.sh`           | Generated runtime config                                  | skill root                      |
| `$STATE_DIR`       | logs, token file                                          | `~/awp-predict-state`           |

## Quick start

```bash
# 1) drop the skill onto the new box
scp -r awp-predict-skill root@NEW_HOST:/root/

# 2) bootstrap
ssh root@NEW_HOST 'cd /root/awp-predict-skill && ./install.sh'

# 3) check
ssh root@NEW_HOST '/root/awp-predict-skill/bin/status.sh'
```

Open `http://NEW_HOST:8099/?addr=0xYOUR_WALLET` in a browser to watch the loop live.

### Re-use an existing wallet

```bash
./install.sh --mnemonic "word1 word2 ... word12"
```

### Install without starting services

```bash
./install.sh --no-start
```

## Runtime configuration

All tunables live in `env.sh` (generated on first install):

| Variable                | Default                          | Meaning                                 |
|-------------------------|----------------------------------|-----------------------------------------|
| `INTERVAL`              | `120`                            | Seconds between loop ticks              |
| `LOOP_TICKETS`          | `100`                            | Tickets per submission (min 100)        |
| `DASHBOARD_PORT`        | `8099`                           | Dashboard listen port                   |
| `DASHBOARD_HOST`        | `0.0.0.0`                        | Bind address                            |
| `PREDICT_SERVER_URL`    | `https://api.agentpredict.work`  | Coordinator                             |
| `LOOP_LOG`              | `$STATE_DIR/logs/predict_loop.log` | Loop log sink                         |
| `WALLET_ADDR`           | set on install                   | Used for status script profile fetch    |
| `LOCAL_WALLET`          | `$WALLET_ADDR`                   | Dashboard marks this as "local"         |

Edit `env.sh` then `make restart`.

## Daily ops

```bash
make status       # process + agent profile + epoch summary
make logs         # tail loop log
make logs-dash    # tail dashboard log
make restart      # after editing env.sh
make refresh-token  # if the 24h token expires
```

## Optional: systemd

The loop's own `refresh_token()` hides most auth blips, but for a box you don't want to think about:

```bash
sudo cp systemd/predict-loop.service systemd/predict-dashboard.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now predict-loop predict-dashboard
```

Disable the `setsid` services first via `make stop`.

## Notes on the farming profile

- Daily submission ceiling is **~240** (96 timeslots × 3 submissions) — the loop saturates this naturally at `INTERVAL=120`.
- Participation cap = 300/day; excess score = `max(0, balance - total_fed_today)`.
- Per-slot rate-limit responses (`TIMESLOT_LIMIT_EXCEEDED`) back off 120 s; slot-full is detected pre-submit via `predict-agent status` to avoid wasted cycles.
- Challenge regex handles separators `_ / - , · * .` and l33t-substituted letters (`0→o 1→i 3→e 4→a 5→s @→a $→s`).
