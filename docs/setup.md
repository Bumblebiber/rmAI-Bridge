# Strato / Ubuntu setup

Tested target: Ubuntu Server 24.04 on a Strato V-Server with Claude Code
already installed and authenticated under your user.

## Prerequisites

- Claude Code installed at `/usr/local/bin/claude` and authenticated
  (`~/.claude/.credentials.json` exists for the user that will run the
  service — typically your normal login user, e.g. `bbbee`).
- Outbound HTTPS to `my.remarkable.com` and the Anthropic endpoints.

## 1. System packages

```bash
sudo apt update
sudo apt install -y python3-venv python3-pip poppler-utils git
```

`poppler-utils` provides `pdftoppm`, used to rasterize the reMarkable PDF
exports into PNGs.

## 2. Install rmapi

`rmapi` is a single Go binary:

```bash
cd /tmp
curl -L -o rmapi.tar.gz https://github.com/ddvk/rmapi/releases/latest/download/rmapi-linux-amd64.tar.gz
tar xzf rmapi.tar.gz
sudo install -m 0755 rmapi /usr/local/bin/rmapi
```

## 3. Authenticate rmapi (one-time, interactive)

Get a one-time code from <https://my.remarkable.com/device/desktop/connect>.

```bash
rmapi
# paste the code when prompted
```

The refresh token is stored in `~/.config/rmapi/rmapi.conf` and survives
reboots. Run this as the **same user** that the systemd service will run as
(`bbbee` in the default unit).

## 4. Install rmAI-Bridge

```bash
sudo git clone https://github.com/Bumblebiber/rmAI-Bridge /opt/rmai-bridge
sudo chown -R $USER:$USER /opt/rmai-bridge
cd /opt/rmai-bridge
python3 -m venv venv
./venv/bin/pip install -r requirements.txt
mkdir -p ~/.local/share/rmai-bridge
```

## 5. Configuration

```bash
sudo install -d -m 0755 /etc/rmai-bridge
sudo cp /opt/rmai-bridge/presets.yaml /etc/rmai-bridge/presets.yaml
```

No secrets file needed — Claude Code uses its own credentials in
`~/.claude/.credentials.json`.

## 6. Tablet folders

On the reMarkable, create:

- `KI/Inbox/Skizze`
- `KI/Outbox`
- `KI/Archiv` (optional — processed originals get moved here)

## 7. systemd units

The service runs as `bbbee` by default. If your username is different, edit
`User=` and `Group=` in `systemd/rmai-bridge.service` first.

```bash
sudo install -m 0644 /opt/rmai-bridge/systemd/rmai-bridge.service /etc/systemd/system/
sudo install -m 0644 /opt/rmai-bridge/systemd/rmai-bridge.timer   /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now rmai-bridge.timer
```

## 8. Verify

```bash
systemctl list-timers rmai-bridge.timer
journalctl -u rmai-bridge.service -f
```

Drop a sketch into `KI/Inbox/Skizze` on the tablet, sync, and within ~1 minute
the response PDF will appear in `KI/Outbox`.

## Troubleshooting

- **`rmapi geta` fails**: the doc may still be syncing — the next polling tick will retry.
- **No PNGs rendered**: empty notebook → 0-page PDF. Add a stroke and re-sync.
- **`claude` exits non-zero**: check `journalctl -u rmai-bridge.service` — Claude Code
  prints permission/credential errors to stderr.
- **First call is slow**: Claude Code spins up; subsequent calls are faster.
- **`rmapi put` returns HTTP 400 ("Unable to sync")**: the reMarkable sync:fox v3
  upload API changed in 2025. `rmapi put` and `rmapi mput` are broken for uploads.
  Direct API workaround: upload blobs via `PUT https://internal.cloud.remarkable.com/sync/v3/files/{sha256}`
  with headers `rm-filename: {uuid}.{ext}` and `x-goog-hash: crc32c={base64_crc32c}`.
  Document and root index files use `rm-filename: {uuid}.docSchema` / `rm-filename: root.docSchema`
  with `Content-Type: text/plain; charset=UTF-8`. See `worker.py` for implementation.
