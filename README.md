# MXAPI AI skills

AI skills for pricing and sending print jobs to PrintMX through [MXAPI](https://mxapi.ai), and following them to
despatch. Keys, colleagues and webhooks are managed in the [MXAPI portal](https://mxapi.ai/portal); the full API
reference is at [mxapi.ai/docs](https://mxapi.ai/docs).

## Set up in one step (recommended)

Open your AI assistant (Claude Code, Cursor / Grok Build, Codex or another that can run commands) and paste this. It
installs the skill and signs you in: you only click **Authorise** in the browser. In Claude Code it also switches on
automatic updates; in other assistants, paste it again to get the latest version.

```text
Set up the MXAPI print-jobs skill for me from https://github.com/espcolour/esp-api-skills

1. Install it:
   - If you are Claude Code, run in a terminal: claude plugin marketplace add espcolour/esp-api-skills; claude plugin install esp-print-jobs@espcolour
     Then turn on auto-update so new versions arrive by themselves: type /plugin, open Marketplaces, choose espcolour and enable auto-update (or, if you can edit my settings, add "autoUpdate": true to the espcolour entry under extraKnownMarketplaces in ~/.claude/settings.json).
     Then tell me to restart Claude Code (or type /reload-plugins). If you can't run that, ask me to type: /plugin marketplace add espcolour/esp-api-skills and /plugin install esp-print-jobs@espcolour
   - If you are Cursor (now called Grok Build), clone https://github.com/espcolour/esp-api-skills into a temporary folder and copy plugins/esp-print-jobs/skills/esp-print-jobs (SKILL.md and scripts/) to ~/.cursor/skills/esp-print-jobs, replacing any copy already there. Then follow that SKILL.md. Tell me that this copy doesn't update itself: pasting this prompt again gets the latest version.
   - Otherwise, clone https://github.com/espcolour/esp-api-skills and add plugins/esp-print-jobs/skills/esp-print-jobs (SKILL.md and scripts/) to your skills or project instructions, and follow that SKILL.md from now on.
   - If there's an older copy in ~/.claude/skills/esp-print-jobs, tell me and offer to remove it so only one version is loaded.
2. Sign me in: run python scripts/esp_api.py login from the skill folder. My browser opens the MXAPI portal; I'll check the code matches and click Authorise. Never ask me to paste a key or secret.
3. Check it works: run whoami and get the catalog, then tell me in a few lines what I can order. Use the sandbox until I say otherwise.
```

Your assistant can only do what your MXAPI login allows. It never sees a secret, and it sends nothing live unless
you clearly ask.

## What you can ask

- **"What would 500 A5 flyers on 170gsm silk cost?"** The assistant sends a price request and shows the saver,
  standard and express prices (print only, excluding VAT and delivery) with a `priceRequestId` such as
  `PR-1A2B3C4D`. A price request is kept for 7 days and is never sent to production.
- **"Order that."** It sends the order with that `priceRequestId`, so you are charged exactly what you were quoted.
- **"Order 250 business cards."** Without a prior price, the order is priced when it arrives; the assistant tells
  you the price request it was charged from.

Every call goes to `https://mxapi.ai`, for example:

| Call | Purpose |
|---|---|
| `POST https://mxapi.ai/api/external/auth/token` | Get an access token (form: `grant_type=client_credentials`, `client_id`, `client_secret`). |
| `GET https://mxapi.ai/api/external/v1/catalog` | Your products, papers and shipping options. |
| `POST https://mxapi.ai/api/external/v1/files` | Upload artwork. |
| `POST https://mxapi.ai/api/external/v1/jobs` with `{"type": "PriceRequest", "order": {…}}` | Get prices; nothing goes to production. |
| `GET https://mxapi.ai/api/external/v1/price-requests/{priceRequestId}` | Read a price request again. |
| `POST https://mxapi.ai/api/external/v1/jobs` with `{"type": "Order", "order": {…}}` | Place an order (add `"priceRequestId"` to the order to use a price request's prices). |
| `GET https://mxapi.ai/api/external/v1/jobs/{orderReference}` | Status, tracking and files. |
| `PUT https://mxapi.ai/api/external/v1/jobs/{orderReference}` | Change an order before production starts. |
| `POST https://mxapi.ai/api/external/v1/jobs/{orderReference}/cancel` | Cancel an order before production starts. |
| `POST https://mxapi.ai/api/external/v1/webhooks` | Get signed events as jobs move. |

The [SKILL.md](plugins/esp-print-jobs/skills/esp-print-jobs/SKILL.md) lists every endpoint.

## Claude Code by hand

Type these in Claude Code:

```
/plugin marketplace add espcolour/esp-api-skills
/plugin install esp-print-jobs@espcolour
```

Or in a terminal:

```
claude plugin marketplace add espcolour/esp-api-skills; claude plugin install esp-print-jobs@espcolour
```

**Then switch on auto-update, once.** Claude Code only auto-updates Anthropic's own marketplaces by default, so
type `/plugin`, open **Marketplaces**, choose **espcolour** and enable auto-update. (Or add `"autoUpdate": true` to
the `espcolour` entry under `extraKnownMarketplaces` in `~/.claude/settings.json`.) New versions then arrive when
Claude Code starts and apply after a restart. Without it you stay on the version you installed until you run
`/plugin marketplace update espcolour` and `/plugin update esp-print-jobs@espcolour`. If you have an older downloaded copy in `~/.claude/skills/esp-print-jobs`,
delete it so Claude doesn't load two versions.

### For your whole team

Add this to your project's `.claude/settings.json` and commit it. Everyone who opens the project in Claude Code is
asked to install the skill, and it stays up to date for all of them:

```json
{
  "extraKnownMarketplaces": {
    "espcolour": {
      "source": { "source": "github", "repo": "espcolour/esp-api-skills" },
      "autoUpdate": true
    }
  },
  "enabledPlugins": {
    "esp-print-jobs@espcolour": true
  }
}
```

## Claude app (claude.ai, Desktop)

Download [`esp-print-jobs.zip`](https://mxapi.ai/portal/esp-print-jobs.zip) and upload it under
Settings → Capabilities → Skills. The skill's helper script tells you when a newer version is available.

## Cursor / Grok Build

Cursor was renamed Grok Build in late 2026; the steps are the same under either name. The setup prompt above is the
quickest way. To install it from the app instead:

1. Open **Customize** and choose to import a marketplace from a GitHub repository.
2. Paste `https://github.com/espcolour/esp-api-skills`.
3. Find **esp-print-jobs** and select **Install**.

Then ask the agent: *"Sign me in to MXAPI."* To use the skill by name, type `/esp-print-jobs` in the chat.

**Updates:** don't count on automatic ones. A copy made by the setup prompt stays as it is until you paste the prompt
again; a marketplace install is refreshed from the app. The skill's helper script tells you when a newer version is out.

## Other assistants (ChatGPT, Copilot…)

Add [`SKILL.md`](plugins/esp-print-jobs/skills/esp-print-jobs/SKILL.md) to your project or instructions.

## Signing in

Run `python scripts/esp_api.py login`: your browser opens the MXAPI portal; check the code and click **Authorise**.
Nothing secret is typed, pasted or kept in this repository. For CI, set `MXAPI_CLIENT_ID` and `MXAPI_CLIENT_SECRET`
instead. Start with a sandbox key: sandbox orders are held and never printed, and price requests never reach
production with any key.

---

This repository is published automatically from PrintMX's source; changes made here are overwritten.
Questions: use Contact in the [MXAPI portal](https://mxapi.ai/portal).
