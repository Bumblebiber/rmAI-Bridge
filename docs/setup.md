# Strato / Ubuntu setup

Tested target: Ubuntu Server 22.04 / 24.04 on a Strato V-Server.

## 1. System packages

```bash
sudo apt update
sudo apt install -y python3-venv python3-pip poppler-utils git
```

`poppler-utils` provides `pdftoppm`, used to rasterize the reMarkable PDF
exports into PNGs for the Claude vision API.

## 2. Create the service user

```bash
sudo useradd --system --create-home --home-dir /home/rmai --shell /usr/sbin/nologin rmai
```

## 3. Install rmapi

`rmapi` is a single Go binary. Grab the latest release:

```bash
cd /tmp
curl -L -o rmapi.tar.gz https://github.com/ddvk/rmapi/releases/latest/download/rmapi-linuxx86-64.tar.gz
tar xzf rmapi.tar.gz
sudo install -m 0755 rmapi /usr/local/bin/rmapi
```

Verify: `rmapi version`.

## 4. Authenticate rmapi (one-time, interactive)

Get a one-time code from <https://my.remarkable.com/device/desktop/connect>.

```bash
sudo -u rmai HOME=/home/rmai rmapi
# paste the code when prompted
```

The refresh token is stored in `/home/rmai/.config/rmapi/rmapi.conf` and
survives reboots.

## 5. Install rmAI-Bridge

```bash
sudo git clone https://github.com/Bumblebiber/rmAI-Bridge /opt/rmai-bridge
cd /opt/rmai-bridge
sudo python3 -m venv venv
sudo ./venv/bin/pip install -r requirements.txt
sudo chown -R rmai:rmai /opt/rmai-bridge
sudo install -d -o rmai -g rmai -m 0750 /var/lib/rmai-bridge
```

## 6. Configuration and secrets

```bash
sudo install -d -m 0750 -o root -g rmai /etc/rmai-bridge
sudo cp /opt/rmai-bridge/presets.yaml /etc/rmai-bridge/presets.yaml
sudo tee /etc/rmai-bridge/env >/dev/null <<'EOF'
ANTHROPIC_API_KEY=sk-ant-...
RMAI_CONFIG=/etc/rmai-bridge/presets.yaml
RMAI_STATE=/var/lib/rmai-bridge/state.db
RMAI_LOG_LEVEL=INFO
EOF
sudo chmod 0640 /etc/rmai-bridge/env
sudo chown root:rmai /etc/rmai-bridge/env
```

## 7. Install and enable the systemd units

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

On the tablet, create the folders `KI/Inbox/Skizze` and `KI/Outbox`. Drop a
sketch into `KI/Inbox/Skizze`, sync, and within ~1 minute the response PDF
will appear in `KI/Outbox`.

## Troubleshooting

- **`rmapi geta` fails on a notebook**: the doc may still be syncing — wait a
  moment and the next polling tick will retry.
- **No PNGs rendered**: check that `pdftoppm` is installed and the PDF actually
  contains pages (some empty notebooks export as 0-page PDFs).
- **Vision API rejects the image**: the rasterization at 150 DPI is usually
  fine; lower to 100 DPI in `worker.py` if you hit the per-image size limit.
