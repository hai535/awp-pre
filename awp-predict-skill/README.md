# awp-predict-skill

Portable deployment bundle for running an AWP Predict WorkNet farming agent on a fresh Linux box.

```bash
# On a fresh Debian/Ubuntu server:
scp -r awp-predict-skill root@HOST:/root/
ssh root@HOST 'cd /root/awp-predict-skill && ./install.sh'
```

Then browse to `http://HOST:8099/?addr=<wallet>` — dashboard queries any address;
local loop status appears when the URL's `addr` matches `LOCAL_WALLET` in `env.sh`.

See **SKILL.md** for the full reference. `make help` lists every runnable target.

## Layout

```
awp-predict-skill/
├── install.sh              # one-shot bootstrap
├── env.sh                  # generated runtime config
├── Makefile                # start / stop / status / logs / refresh-token
├── SKILL.md                # skill front-matter + usage reference
├── bin/
│   ├── start.sh            # setsid launch of loop + dashboard
│   ├── stop.sh             # pkill by script path
│   ├── status.sh           # env.sh → src/predict_status.sh
│   └── logs.sh             # tail -f loop/dashboard log
├── src/
│   ├── predict_loop.py     # main loop (token auto-refresh, SMHL challenge parser)
│   ├── predict_dashboard.py# address-queryable web UI
│   └── predict_status.sh   # one-shot status snapshot
└── systemd/
    ├── predict-loop.service
    └── predict-dashboard.service
```
