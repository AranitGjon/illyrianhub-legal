# Deploy — RenoReceipts on Your VPS

This is the one-command path from "fresh Ubuntu VPS" to "RenoReceipts
running, posting daily, landing page live."

## Before you start (5 minutes, only you can do this)

Open these tabs and get the keys ready to paste. The deploy script
will prompt for each one.

| Need | Where to get it |
| --- | --- |
| Anthropic API key | https://console.anthropic.com/settings/keys |
| OpenAI API key (fallback) | https://platform.openai.com/api-keys |
| Typefully API key | https://typefully.com/settings/api (after connecting your `@RenoReceipts` X account) |
| Pick an n8n admin password | Just generate one — `openssl rand -base64 18` |

You can run the deploy without the Typefully key and add it later. The
agent will still write drafts to `data/<date>/` even without
auto-posting; you flip it on by setting `POST_AUTOMATICALLY=1`.

## One-command deploy

SSH into your VPS as a non-root user with sudo. Then:

```bash
curl -fsSL https://raw.githubusercontent.com/AranitGjon/illyrianhub-legal/claude/ai-renovation-agent-FsSnD/renovation-agent/deploy/deploy.sh -o reno-deploy.sh \
  && bash reno-deploy.sh
```

(If `curl` isn't installed: `sudo apt-get install -y curl` first.)

The script:

1. Installs Docker + Compose if missing.
2. Clones the repo to `/opt/renoreceipts`.
3. Prompts you for the API keys above, writes `.env` (chmod 600).
4. Builds the agent container.
5. Brings up the stack — agent + n8n + nginx.
6. Adds a 7am daily cron that runs the pipeline.
7. Runs a dry-run to confirm your keys work.

Total time on a clean VPS: ~5 minutes.

## What's running after deploy

| Service | Where | Why |
| --- | --- | --- |
| `reno-agent` | one-shot per cron / sweep | The pipeline. Exits after each run. |
| `reno-n8n` | `http://VPS_IP:5678` (basic auth) | Scheduler — daily content, bid-review sweep, replies sweep. |
| `reno-web` | `http://VPS_IP/renovation/` | The landing page. |

A daily host cron at 7am local also runs the pipeline directly, in
case you don't want to rely on n8n.

## Day 2: TLS + custom domain (10 minutes)

The deploy serves HTTP on port 80. For HTTPS (which Beehiiv / X bio
links need), drop in Caddy. SSH to the VPS and:

```bash
sudo apt-get install -y caddy
sudoedit /etc/caddy/Caddyfile
```

Paste (replace the domain):

```
renoreceipts.com, www.renoreceipts.com {
    reverse_proxy localhost:80
}

n8n.renoreceipts.com {
    reverse_proxy localhost:5678
}
```

Then `sudo systemctl reload caddy`. Caddy auto-renews Let's Encrypt
certs. Point both A records at the VPS IP first.

(If you want to keep using a subpath like `illyrianhub.com/renovation`
instead of a standalone domain, skip Caddy and have your existing CDN
proxy `/renovation/*` to this VPS's port 80.)

## Re-deploy after code changes

```bash
cd /opt/renoreceipts
git pull
cd renovation-agent
docker compose build agent
# n8n + web keep running; agent rebuilds for the next cron tick
```

## Common operations

```bash
# Force a daily run right now
cd /opt/renoreceipts/renovation-agent
docker compose run --rm agent python -m src.cli daily

# Dry run (no DB writes, no posting)
docker compose run --rm agent python -m src.cli daily --dry-run

# Generate or regenerate a funnel asset
docker compose run --rm agent python -m src.cli funnel --target email_4

# Tail the cron log
tail -f /opt/renoreceipts/renovation-agent/data/cron.log

# See today's output
ls -la /opt/renoreceipts/renovation-agent/data/$(date +%F)/
```

## Turning auto-posting on

Auto-posting is **off by default** so you can watch a few daily runs
and read the drafts before they go live. To turn it on:

```bash
sudoedit /opt/renoreceipts/renovation-agent/.env
# set POST_AUTOMATICALLY=1
# set POSTING_PROVIDER=typefully (or buffer/publer)
# set TYPEFULLY_API_KEY=...
```

Next 7am cron tick will start auto-posting. To dial confidence harder
(fewer skips, more posts shipped), lower `POST_CONFIDENCE_THRESHOLD`.
Default is 0.85.

## When something breaks

- **Pipeline errors with "ANTHROPIC_API_KEY not set":** the `.env` is
  missing or unreadable inside the container. `docker compose run
  --rm agent env | grep ANTHROPIC` should show it. If not, check
  permissions and the `env_file` reference in `docker-compose.yml`.
- **n8n won't open in the browser:** check the firewall — `sudo ufw
  status`. Open 80 and 5678 (or proxy 5678 behind Caddy with auth).
- **Daily run skipped every slot:** the self-check is too strict.
  Lower `POST_CONFIDENCE_THRESHOLD` in `.env` from 0.85 → 0.80 and
  re-run. If it still skips, the prompts need tuning for your niche.
- **Posted draft looks bad:** raise `POST_CONFIDENCE_THRESHOLD` to
  0.90, and add an example of the bad output to
  `config/brand_voice.md`'s "Don't" section. Redeploy the agent
  image.

## What this deploy does NOT do

These steps are on you because they involve your accounts / your card:

1. Create `@RenoReceipts` on X, TikTok, IG, YouTube.
2. Connect those accounts to Typefully (or Buffer / Publer).
3. Sign up for Beehiiv (or ConvertKit) and paste the form endpoint
   into `/renovation/index.html` (or uncomment the nginx proxy block
   in `deploy/nginx.conf` and put the API key there).
4. Sign up for Stripe, create the two Payment Links (single bid
   review $149, comparison $299), drop the URLs into
   `funnel/bid_review_intake.md`.
5. Point a domain at the VPS IP.

Each of those is ~5 minutes once you sit down with the tab open.
