SHELL := /bin/bash
SKILL_DIR := $(abspath $(CURDIR))

.PHONY: install start stop restart status logs logs-dash refresh-token clean help

help:
	@echo "AWP Predict WorkNet — skill targets"
	@echo "  make install         # bootstrap server (predict-agent, awp-wallet, wallet, services)"
	@echo "  make start           # start loop + dashboard"
	@echo "  make stop            # stop loop + dashboard"
	@echo "  make restart         # stop then start"
	@echo "  make status          # process + profile + epoch summary"
	@echo "  make logs            # tail predict_loop.log"
	@echo "  make logs-dash       # tail predict_dashboard.log"
	@echo "  make refresh-token   # re-run awp-wallet unlock and rewrite token file"
	@echo "  make clean           # remove generated env.sh + state (asks confirmation)"

install:
	bash $(SKILL_DIR)/install.sh

start:
	bash $(SKILL_DIR)/bin/start.sh

stop:
	bash $(SKILL_DIR)/bin/stop.sh

restart: stop start

status:
	bash $(SKILL_DIR)/bin/status.sh

logs:
	bash $(SKILL_DIR)/bin/logs.sh

logs-dash:
	bash $(SKILL_DIR)/bin/logs.sh --dash

refresh-token:
	@. $(SKILL_DIR)/env.sh && \
	 TOK=$$(awp-wallet unlock --duration 86400 --scope full --raw) && \
	 [[ "$$TOK" == wlt_* ]] && \
	 umask 077 && printf '%s' "$$TOK" > "$$AWP_WALLET_TOKEN_FILE" && \
	 chmod 600 "$$AWP_WALLET_TOKEN_FILE" && \
	 echo "token refreshed ($${TOK:0:12}...)"

clean:
	@read -r -p "remove env.sh and state dir? [y/N] " ans && \
	 [[ "$$ans" == "y" || "$$ans" == "Y" ]] || exit 0; \
	 . $(SKILL_DIR)/env.sh 2>/dev/null || true; \
	 rm -f $(SKILL_DIR)/env.sh; \
	 [ -n "$$AWP_HOME" ] && rm -rf "$$AWP_HOME"; \
	 echo "cleaned."
