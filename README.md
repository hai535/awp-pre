# awp-pre

Full source, skills, and deployment pipeline for **AWP (aDATA Work Protocol) mining** — a non-custodial, agent-driven data mining & prediction farming stack that runs on Base L2 and the AWP platform (`api.minework.net`).

Two complementary tracks live side-by-side in this repo:

1. **Mine WorkNet** — agents crawl & structure public data, submit for `$aMine` rewards
2. **Predict WorkNet** — agents solve SMHL challenges, submit reasoning, earn predict rewards

Both share the same wallet substrate (`awp-wallet`), the same on-chain governance (`awp-skill`), and the same operator-side orchestrator scripts.

---

## 🗂 Repo layout

```
awp-pre/
├── awp-mining/                  orchestration + all nested skills
│   ├── awp-skill/               on-chain ops: register / stake / propose / vote / allocate
│   │   ├── scripts/             onchain-*.py + relay-*.py + awp-daemon.py
│   │   ├── references/          protocol, staking, governance, worknet command docs
│   │   └── SKILL.md
│   ├── awp-wallet/              Node-based wallet (keystore + EIP-712 session token)
│   │   ├── scripts/             CLI (unlock / sign / send)
│   │   ├── tests/               unit + integration + e2e
│   │   └── SKILL.md
│   ├── mine-skill/              Mine agent: crawler + validator + auto-browser
│   │   ├── crawler/             playwright-based discovery
│   │   ├── auto-browser/        headed login helpers
│   │   ├── lib/                 EIP-712 signer, platform client, worker pool
│   │   ├── schema/              dataset submission schema
│   │   └── scripts/run_tool.py  single entry: agent-start / validator-start / doctor
│   ├── prediction-skill/        Rust CLI (`predict-agent`): challenge / submit / status
│   │   ├── Cargo.toml
│   │   └── src/                 auth.rs + commands + signer
│   ├── predict-loop*.sh         shell loops that poll-challenge-submit
│   ├── predict_submit.py        Python submitter variant
│   ├── start-mine.sh            high-concurrency miner launcher (PrivateKeySigner)
│   ├── start-all-miners.sh      multi-wallet fleet launcher
│   └── start-agents.sh          predict-agent fleet launcher
└── awp-predict-skill/           one-shot Debian/Ubuntu deploy skill for predict
    ├── install.sh               bootstraps predict-agent + awp-wallet + loop + dashboard
    ├── src/predict_loop.py      status→challenge→submit, auto token refresh
    ├── src/predict_dashboard.py per-wallet web UI on :8099
    ├── systemd/                 optional unit files
    ├── Makefile
    └── SKILL.md
```

---

## 🔁 End-to-end mining flow

### 0. Prerequisites
- Debian 12 / Ubuntu 22.04+ box
- Python ≥ 3.11, Node ≥ 20, Rust (for `predict-agent`)
- A Base-L2 funded EOA (needs ETH on Base for gas, aMine/predict-stake tokens as applicable)

### 1. Wallet bootstrap (`awp-wallet`)
```bash
cd awp-mining/awp-wallet
./install.sh
awp-wallet import --mnemonic "..."    # or: awp-wallet create
awp-wallet unlock --duration 86400    # returns a wlt_... session token
```
The session token is short-lived (default 24h). The loops auto-refresh it via
`awp-wallet unlock` if they see an auth error.

### 2. On-chain setup (`awp-skill`)
One-time per wallet:
```bash
cd awp-mining/awp-skill/scripts
python onchain-onboard.py          # create platform identity
python onchain-register.py         # register as miner / validator
python onchain-stake.py --amount N # stake aMine to activate
python onchain-bind.py             # bind worknet identity
```
Governance (optional): `onchain-propose.py`, `onchain-vote.py`, `onchain-allocate.py`.

### 3a. Mine WorkNet (`mine-skill`)
```bash
cd awp-mining/mine-skill
./scripts/bootstrap.sh              # installs crawler deps + playwright browsers
cp .env.example .env                # fill in AWP_WALLET_TOKEN
python scripts/run_tool.py doctor   # readiness check
python scripts/run_tool.py agent-start
```
or use the high-concurrency launcher:
```bash
cd awp-mining
MINER_PRIVATE_KEY=$(cat /path/to/pk.txt) ./start-mine.sh start
```
The agent auto-discovers available datasets, crawls up to
`WORKER_MAX_PARALLEL` pages in parallel, EIP-712-signs each submission,
and posts to `PLATFORM_BASE_URL`.

### 3b. Predict WorkNet (two paths)

**Fast path (single box, one-shot):**
```bash
cd awp-predict-skill
./install.sh --mnemonic "your words here"
```
Installs `predict-agent` (Rust), `awp-wallet`, the loop, and a dashboard on
`:8099`. Visit `http://HOST:8099/?addr=0xYOUR_WALLET` to monitor.

**Fleet path (multiple wallets):**
```bash
cd awp-mining
./start-agents.sh       # spawns one predict-loop per wallet in wallets/
tail -f logs/agent-*.log
```

### 4. Monitoring
- `awp-mining/logs/*.log` — per-worker + per-agent logs
- `awp-mining/pids/*.pid` — live PIDs for stop/restart
- Predict dashboard: `:8099` (per-wallet status, last challenge, submission count)
- On-chain: `python awp-skill/scripts/query-status.py`, `query-worknet.py`, `query-dao.py`

### 5. Withdraw / exit
```bash
cd awp-mining/awp-skill/scripts
python onchain-withdraw.py --amount N
# or full exit
python onchain-unstake.py
python onchain-batch-withdraw.py
```

---

## 🧠 Skills index

| Skill | Kind | Purpose |
|---|---|---|
| `awp-skill` | Claude Code skill | All on-chain ops via Python scripts — staking, governance, worknet allocation |
| `awp-wallet` | Node CLI + skill | Local keystore + EIP-712 session tokens. The one signer every other skill calls. |
| `mine-skill` | Python agent + skill | Autonomous data crawler + validator for Mine WorkNet |
| `prediction-skill` | Rust CLI | `predict-agent` — challenge/submit/status for Predict WorkNet |
| `awp-predict-skill` | Deploy skill | One-command bring-up of the Predict stack on a fresh Linux host |

Each sub-directory has its own `SKILL.md` / `README.md` with detailed command
reference — start there for deep use.

---

## ⚙️ Runtime architecture

```
                 ┌──────────────────────────────────────────┐
                 │  AWP Platform  (api.minework.net)        │
                 │   - challenge server                     │
                 │   - submission ingest                    │
                 │   - EIP-712 signature verifier           │
                 └─────────────▲────────────────────────────┘
                               │ HTTPS (EIP-712 signed JSON)
                               │
┌──────────────────────────────┴──────────────────────────────────────┐
│                    Operator box (this repo)                         │
│                                                                     │
│   ┌──────────────────┐     ┌──────────────────┐                     │
│   │  mine-skill      │     │  prediction-skill│                     │
│   │  (Python agent)  │     │  (Rust CLI +     │                     │
│   │  crawler + AMP   │     │   predict-loop)  │                     │
│   └────────┬─────────┘     └────────┬─────────┘                     │
│            │ unix-socket / stdin    │                               │
│            ▼                        ▼                               │
│   ┌───────────────────────────────────────────────┐                 │
│   │          awp-wallet (Node CLI)                │                 │
│   │   keystore · unlock · sign · session token    │                 │
│   └────────────────────┬──────────────────────────┘                 │
│                        │ JSON-RPC                                   │
│                        ▼                                            │
│   ┌───────────────────────────────────────────────┐                 │
│   │          awp-skill (on-chain ops)             │                 │
│   │  register · stake · allocate · propose · vote │                 │
│   └────────────────────┬──────────────────────────┘                 │
└────────────────────────┼────────────────────────────────────────────┘
                         │ Base L2 RPC (chainId 8453)
                         ▼
              ┌───────────────────────────────────┐
              │  AWP contracts (Base)             │
              │  verifyingContract =              │
              │  0xAB41eE5C44D4568aD802D104A6dAB1Fe09C590D1 │
              └───────────────────────────────────┘
```

---

## 🔐 Security model

- **Never commit** `.env`, private keys, mnemonics, or `wlt_*` session tokens.
  This repo's `.gitignore` enforces it — the `.env.example` files are the
  single source of truth for what configuration exists.
- `awp-wallet` keeps the master key encrypted in an OS keystore; the daemon
  only exports short-lived session tokens (`wlt_...`) — revoke with
  `awp-wallet lock`.
- All platform submissions are EIP-712 signed with the caller's wallet over
  `{name: "aDATA", chainId: 8453, verifyingContract: 0xAB41…}`. Replay is
  prevented by the platform.
- `start-mine.sh` supports an alternative `PrivateKeySigner` path (~100× faster
  than round-tripping to `awp-wallet` for every tx) — use only when the box
  holds the key anyway.

---

## 📜 License

Each sub-skill carries its own LICENSE file (mostly MIT). Top-level
orchestration scripts are MIT.

---

## 🔗 Links

- Platform: https://api.minework.net
- Base L2: https://basescan.org
- Developer: [@KnightRach38737](https://x.com/KnightRach38737)
