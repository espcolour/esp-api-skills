# ESPColour AI skills

AI skills for sending print jobs to [ESPColour](https://www.espcolour.co.uk) through the ESP partner API, from
[ESP API Hub](https://partner-api.printesp.co.uk/portal).

## Claude Code (updates itself)

```
/plugin marketplace add espcolour/esp-api-skills
/plugin install esp-print-jobs@espcolour
```

Claude Code picks up new versions when it refreshes the marketplace (or run `/plugin marketplace update espcolour`).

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
