# ESPColour AI skills

AI skills for sending print jobs to [ESPColour](https://www.espcolour.co.uk) through the ESP partner API, from
[ESP API Hub](https://partner-api.printesp.co.uk/portal).

## Set up in one step (recommended)

Open your AI assistant (Claude Code, Codex, Cursor or another that can run commands) and paste this. It installs
the skill, keeps it up to date and signs you in: you only click **Authorise** in the browser. Already using the
downloaded .zip? Paste it too, to get updates automatically.

```text
Set up ESPColour's print-jobs skill for me from https://github.com/espcolour/esp-api-skills

1. Install it:
   - If you are Claude Code, run in a terminal: claude plugin marketplace add espcolour/esp-api-skills; claude plugin install esp-print-jobs@espcolour
     Then tell me to restart Claude Code (or type /reload-plugins). If you can't run that, ask me to type: /plugin marketplace add espcolour/esp-api-skills and /plugin install esp-print-jobs@espcolour
   - Otherwise, clone https://github.com/espcolour/esp-api-skills and add plugins/esp-print-jobs/skills/esp-print-jobs (SKILL.md and scripts/) to your skills or project instructions, and follow that SKILL.md from now on.
   - If there's an older copy in ~/.claude/skills/esp-print-jobs, tell me and offer to remove it so only one version is loaded.
2. Sign me in: run python scripts/esp_api.py login from the skill folder. My browser opens ESP API Hub; I'll check the code matches and click Authorise. Never ask me to paste a key or secret.
3. Check it works: run whoami and get the catalog, then tell me in a few lines what I can order. Use the sandbox until I say otherwise.
```

Your assistant can only do what your ESP login allows. It never sees a secret, and it sends nothing live unless you
clearly ask.

## Claude Code by hand (updates itself)

Type these in Claude Code:

```
/plugin marketplace add espcolour/esp-api-skills
/plugin install esp-print-jobs@espcolour
```

Or in a terminal:

```
claude plugin marketplace add espcolour/esp-api-skills; claude plugin install esp-print-jobs@espcolour
```

New versions arrive automatically when Claude Code refreshes the marketplace (or run
`/plugin marketplace update espcolour`). If you have an older downloaded copy in `~/.claude/skills/esp-print-jobs`,
delete it so Claude doesn't load two versions.

### For your whole team

Add this to your project's `.claude/settings.json` and commit it. Everyone who opens the project in Claude Code is
asked to install the skill, and it stays up to date for all of them:

```json
{
  "extraKnownMarketplaces": {
    "espcolour": {
      "source": { "source": "github", "repo": "espcolour/esp-api-skills" }
    }
  },
  "enabledPlugins": {
    "esp-print-jobs@espcolour": true
  }
}
```

## Claude app (claude.ai, Desktop)

Download [`esp-print-jobs.zip`](https://partner-api.printesp.co.uk/portal/esp-print-jobs.zip) and upload it under
Settings → Capabilities → Skills. The skill's helper script tells you when a newer version is available.

## Other assistants (ChatGPT, Cursor, Copilot…)

Add [`SKILL.md`](plugins/esp-print-jobs/skills/esp-print-jobs/SKILL.md) to your project or instructions.

## Signing in

Run `python scripts/esp_api.py login`: your browser opens ESP API Hub; check the code and click **Authorise**.
Nothing secret is typed, pasted or kept in this repository. Start with a sandbox key: sandbox jobs are never printed.

---

This repository is published automatically from ESPColour's source; changes made here are overwritten.
Questions: use Contact in ESP API Hub.
