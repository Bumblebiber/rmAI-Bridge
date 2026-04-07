# rmAI-Bridge

Bidirectional bridge between **reMarkable Paper Pro** and the **Claude API** via the
reMarkable cloud. Drop a sketch into a folder on your tablet, get an answer back
as a PDF in another folder a minute later — without opening any inbound port on
your server.

## Why

When working with Claude Code, words sometimes aren't enough. A quick hand-drawn
diagram, UI mockup, or architecture sketch on the reMarkable is often the
fastest way to convey context. rmAI-Bridge makes that sketch reachable by
Claude in seconds.

## How it works

```
reMarkable Paper Pro
       ↕  cloud sync
reMarkable Cloud
       ↕  rmapi (HTTPS, outbound only)
  Strato server
       ↓
   Claude API
```

A `systemd` timer polls the reMarkable cloud every 60 seconds. New documents in
`/KI/Inbox/<preset>/` are downloaded, converted to PNG, sent to the Claude API
with a preset-specific prompt, and the response is rendered to PDF and uploaded
back to `/KI/Outbox/`.

No inbound ports needed — the cloud mediates both directions.

## Components

- `worker.py` — polling loop, dispatch, state tracking (SQLite)
- `presets.yaml` — folder → prompt + model mapping
- `render_pdf.py` — Claude response → PDF
- `systemd/rmai-bridge.service` + `rmai-bridge.timer` — scheduling

## Setup (Strato / Ubuntu)

See [docs/setup.md](docs/setup.md).

## Status

Planning. Scaffold in progress.

## License

MIT
