#!/usr/bin/env bash
# RenoReceipts one-shot deploy for a fresh Ubuntu 22.04 / 24.04 VPS.
#
# Run this AS A NON-ROOT user that has sudo. The script:
#   1. Installs Docker + docker compose plugin (idempotent).
#   2. Clones the repo to /opt/renoreceipts.
#   3. Prompts you for the API keys it needs and writes .env.
#   4. Builds the agent image and brings up the stack.
#   5. Adds a daily host cron that runs the pipeline at 7am local time.
#
# Re-runs are safe — it skips work that's already done.

set -euo pipefail

REPO_URL="${REPO_URL:-https://github.com/AranitGjon/illyrianhub-legal.git}"
BRANCH="${BRANCH:-claude/ai-renovation-agent-FsSnD}"
INSTALL_DIR="${INSTALL_DIR:-/opt/renoreceipts}"
AGENT_DIR="${AGENT_DIR:-$INSTALL_DIR/renovation-agent}"
TZ_DEFAULT="${TZ:-America/New_York}"

log()  { printf '\033[1;36m[reno]\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m[reno]\033[0m %s\n' "$*" >&2; }
err()  { printf '\033[1;31m[reno]\033[0m %s\n' "$*" >&2; exit 1; }

[[ $EUID -eq 0 ]] && err "Don't run this as root. Use a sudo user."
command -v sudo >/dev/null || err "sudo is required."
sudo -n true 2>/dev/null || err "Passwordless sudo not configured (or session expired). Run 'sudo -v' first."

# 1. Docker -----------------------------------------------------------------
if ! command -v docker >/dev/null; then
  log "Installing Docker..."
  sudo apt-get update -y
  sudo apt-get install -y ca-certificates curl gnupg
  sudo install -m 0755 -d /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
  sudo chmod a+r /etc/apt/keyrings/docker.gpg
  . /etc/os-release
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu $VERSION_CODENAME stable" \
    | sudo tee /etc/apt/sources.list.d/docker.list >/dev/null
  sudo apt-get update -y
  sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
  sudo usermod -aG docker "$USER"
  warn "Added $USER to the docker group. Log out and back in, OR run: newgrp docker"
else
  log "Docker already installed."
fi

# 2. Clone / pull -----------------------------------------------------------
sudo mkdir -p "$INSTALL_DIR"
sudo chown "$USER":"$USER" "$INSTALL_DIR"
if [[ ! -d "$INSTALL_DIR/.git" ]]; then
  log "Cloning $REPO_URL ($BRANCH) into $INSTALL_DIR..."
  git clone --branch "$BRANCH" --single-branch "$REPO_URL" "$INSTALL_DIR"
else
  log "Repo present. Pulling latest on $BRANCH..."
  git -C "$INSTALL_DIR" fetch origin "$BRANCH"
  git -C "$INSTALL_DIR" checkout "$BRANCH"
  git -C "$INSTALL_DIR" pull --ff-only origin "$BRANCH"
fi

cd "$AGENT_DIR"

# 3. .env onboarding --------------------------------------------------------
ENV_FILE="$AGENT_DIR/.env"
if [[ ! -f "$ENV_FILE" ]]; then
  log "First-time setup. I'll prompt for the API keys we need."
  cp "$AGENT_DIR/.env.example" "$ENV_FILE"

  prompt_key() {
    local key="$1" desc="$2" required="${3:-yes}"
    local current
    current="$(grep -E "^${key}=" "$ENV_FILE" 2>/dev/null | head -n1 | cut -d= -f2- || true)"
    [[ -n "$current" ]] && return 0
    printf '\n  %s\n  %s\n  > ' "$key" "$desc"
    read -r value
    if [[ -z "$value" && "$required" == "yes" ]]; then
      err "$key is required."
    fi
    # Append or replace.
    if grep -qE "^#?\s*${key}=" "$ENV_FILE"; then
      sudo sed -i -E "s|^#?\s*${key}=.*|${key}=${value}|" "$ENV_FILE"
    else
      printf '\n%s=%s\n' "$key" "$value" >> "$ENV_FILE"
    fi
  }

  log "Required keys:"
  prompt_key ANTHROPIC_API_KEY       "Anthropic API key (https://console.anthropic.com/settings/keys)"
  prompt_key OPENAI_API_KEY          "OpenAI API key for fallback (https://platform.openai.com/api-keys)"
  log "Auto-posting (leave blank to disable; you can re-run this script later):"
  prompt_key POST_AUTOMATICALLY      "1 to enable auto-posting, blank to disable" no
  prompt_key POSTING_PROVIDER        "typefully | buffer | publer (typefully recommended)" no
  prompt_key TYPEFULLY_API_KEY       "Typefully API key (https://typefully.com/settings/api)" no
  log "n8n admin login:"
  prompt_key N8N_BASIC_AUTH_USER     "n8n username (e.g. admin)" no
  prompt_key N8N_BASIC_AUTH_PASSWORD "n8n password (set something strong)" yes

  # TZ
  if ! grep -qE "^TZ=" "$ENV_FILE"; then
    echo "TZ=$TZ_DEFAULT" >> "$ENV_FILE"
  fi
  chmod 600 "$ENV_FILE"
  log ".env written and chmod 600'd."
else
  log ".env already exists at $ENV_FILE — leaving it alone. Edit by hand if you need to add keys."
fi

# 4. Bring up the stack ----------------------------------------------------
log "Building agent image..."
docker compose build agent

log "Bringing up the stack (n8n + web)..."
docker compose up -d n8n web

# 5. Daily cron ------------------------------------------------------------
CRON_LINE="0 7 * * * cd $AGENT_DIR && /usr/bin/docker compose run --rm agent python -m src.cli daily >> $AGENT_DIR/data/cron.log 2>&1"
if ! crontab -l 2>/dev/null | grep -qF "$AGENT_DIR"; then
  log "Adding 7am daily cron..."
  ( crontab -l 2>/dev/null; echo "$CRON_LINE" ) | crontab -
else
  log "Daily cron already present."
fi

# 6. Smoke test -----------------------------------------------------------
log "Running a dry-run to confirm the keys work..."
if docker compose run --rm agent python -m src.cli daily --dry-run; then
  log "Dry-run succeeded."
else
  warn "Dry-run failed. Check your API keys in $ENV_FILE and re-run: docker compose run --rm agent python -m src.cli daily --dry-run"
fi

cat <<EOF

──────────────────────────────────────────────────────────────────────
Done.

Landing page:    http://$(hostname -I | awk '{print $1}')/renovation/
n8n editor:      http://$(hostname -I | awk '{print $1}'):5678  (basic auth)
Logs:            tail -f $AGENT_DIR/data/cron.log
Force a run:     cd $AGENT_DIR && docker compose run --rm agent python -m src.cli daily

Next:
  1. Point your domain's A record at this server's public IP.
  2. Set up a TLS reverse proxy (Caddy is two lines — see DEPLOY.md).
  3. Open n8n, import automation/n8n_workflow.json, connect creds.
  4. Watch the 7am cron run tomorrow. Iterate from there.
──────────────────────────────────────────────────────────────────────
EOF
