#!/usr/bin/env python3
"""
rmAI-Bridge worker — single polling pass.

Run by systemd timer. Each invocation:
  1. Lists all configured Inbox/<preset> folders via rmapi.
  2. Skips documents already recorded in the SQLite state DB.
  3. Downloads new documents, converts to PNG, sends to Claude.
  4. Renders the response to PDF and uploads to Outbox.
  5. Records the document hash in state so it isn't reprocessed.

Designed to be idempotent and safe to run on a systemd OnUnitInactiveSec
schedule (no overlap, see rmai-bridge.timer).
"""
from __future__ import annotations

import base64
import hashlib
import logging
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

import yaml
from anthropic import Anthropic

from render_pdf import render_response_pdf

LOG = logging.getLogger("rmai-bridge")
logging.basicConfig(
    level=os.environ.get("RMAI_LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(message)s",
)

CONFIG_PATH = Path(os.environ.get("RMAI_CONFIG", "/etc/rmai-bridge/presets.yaml"))
STATE_PATH = Path(os.environ.get("RMAI_STATE", "/var/lib/rmai-bridge/state.db"))


@dataclass
class Preset:
    name: str
    model: str
    prompt: str
    max_tokens: int = 4096


def rmapi(*args: str) -> str:
    """Run rmapi and return stdout. Raises on non-zero exit."""
    result = subprocess.run(
        ["rmapi", *args], capture_output=True, text=True, check=True
    )
    return result.stdout


def init_state(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.execute(
        """CREATE TABLE IF NOT EXISTS processed (
            doc_hash TEXT PRIMARY KEY,
            preset TEXT NOT NULL,
            source TEXT NOT NULL,
            processed_at TEXT NOT NULL DEFAULT (datetime('now'))
        )"""
    )
    return conn


def already_processed(conn: sqlite3.Connection, doc_hash: str) -> bool:
    return conn.execute(
        "SELECT 1 FROM processed WHERE doc_hash = ?", (doc_hash,)
    ).fetchone() is not None


def mark_processed(conn: sqlite3.Connection, doc_hash: str, preset: str, source: str) -> None:
    conn.execute(
        "INSERT OR IGNORE INTO processed (doc_hash, preset, source) VALUES (?, ?, ?)",
        (doc_hash, preset, source),
    )
    conn.commit()


def list_inbox(folder: str) -> list[str]:
    """Return document names in a remote rmapi folder."""
    try:
        out = rmapi("ls", folder)
    except subprocess.CalledProcessError:
        LOG.warning("rmapi ls failed for %s (folder may not exist yet)", folder)
        return []
    docs = []
    for line in out.splitlines():
        # rmapi ls output: "[d]\tName" for dirs, "[f]\tName" for docs
        if line.startswith("[f]"):
            docs.append(line.split("\t", 1)[1].strip())
    return docs


def download_doc(remote: str, dest_dir: Path) -> Path:
    """Download a document via rmapi geta (annotated PDF export)."""
    # `geta` exports notebooks as PDF — works for v6/Color (Paper Pro).
    # Saves into current working dir, so we cd to dest_dir.
    cwd = os.getcwd()
    os.chdir(dest_dir)
    try:
        rmapi("geta", remote)
    finally:
        os.chdir(cwd)
    pdfs = list(dest_dir.glob("*.pdf"))
    if not pdfs:
        raise RuntimeError(f"rmapi geta produced no PDF for {remote}")
    return pdfs[0]


def pdf_to_pngs(pdf: Path, dest_dir: Path) -> list[Path]:
    """Rasterize each page to PNG via pdftoppm (poppler-utils)."""
    out_prefix = dest_dir / "page"
    subprocess.run(
        ["pdftoppm", "-png", "-r", "150", str(pdf), str(out_prefix)],
        check=True,
    )
    return sorted(dest_dir.glob("page-*.png"))


def file_hash(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def call_claude(client: Anthropic, preset: Preset, pngs: list[Path]) -> str:
    content: list[dict] = []
    for png in pngs:
        data = base64.standard_b64encode(png.read_bytes()).decode()
        content.append({
            "type": "image",
            "source": {"type": "base64", "media_type": "image/png", "data": data},
        })
    content.append({"type": "text", "text": preset.prompt})

    msg = client.messages.create(
        model=preset.model,
        max_tokens=preset.max_tokens,
        messages=[{"role": "user", "content": content}],
    )
    return "".join(block.text for block in msg.content if block.type == "text")


def upload_pdf(pdf: Path, remote_folder: str) -> None:
    rmapi("put", str(pdf), remote_folder)


def process_document(
    client: Anthropic,
    conn: sqlite3.Connection,
    preset: Preset,
    inbox_path: str,
    doc_name: str,
    outbox: str,
    archive: str | None,
) -> None:
    remote = f"{inbox_path}/{doc_name}"
    LOG.info("processing %s (preset=%s)", remote, preset.name)

    with tempfile.TemporaryDirectory(prefix="rmai-") as tmp:
        tmpdir = Path(tmp)
        pdf = download_doc(remote, tmpdir)
        doc_hash = file_hash(pdf)

        if already_processed(conn, doc_hash):
            LOG.info("already processed (hash=%s), skipping", doc_hash[:12])
            return

        pngs = pdf_to_pngs(pdf, tmpdir)
        if not pngs:
            LOG.error("no PNGs rendered from %s", pdf)
            return

        response_text = call_claude(client, preset, pngs)
        LOG.info("Claude response: %d chars", len(response_text))

        out_pdf = tmpdir / f"{doc_name}__antwort.pdf"
        render_response_pdf(
            title=f"{doc_name} — {preset.name}",
            body=response_text,
            output=out_pdf,
        )
        upload_pdf(out_pdf, outbox)

        if archive:
            try:
                rmapi("mv", remote, archive)
            except subprocess.CalledProcessError as exc:
                LOG.warning("archive move failed: %s", exc)

        mark_processed(conn, doc_hash, preset.name, remote)
        LOG.info("done: %s", doc_name)


def main() -> int:
    if not CONFIG_PATH.exists():
        LOG.error("config not found: %s", CONFIG_PATH)
        return 2

    cfg = yaml.safe_load(CONFIG_PATH.read_text())
    inbox_root = cfg["inbox_root"].rstrip("/")
    outbox = cfg["outbox"]
    archive = cfg.get("archive")

    presets = {
        name: Preset(
            name=name,
            model=p["model"],
            prompt=p["prompt"],
            max_tokens=p.get("max_tokens", 4096),
        )
        for name, p in cfg["presets"].items()
    }

    if not shutil.which("rmapi"):
        LOG.error("rmapi binary not found in PATH")
        return 2
    if not shutil.which("pdftoppm"):
        LOG.error("pdftoppm not found (install poppler-utils)")
        return 2

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        LOG.error("ANTHROPIC_API_KEY not set")
        return 2

    client = Anthropic(api_key=api_key)
    conn = init_state(STATE_PATH)

    for preset_name, preset in presets.items():
        inbox_path = f"{inbox_root}/{preset_name}"
        for doc_name in list_inbox(inbox_path):
            try:
                process_document(
                    client, conn, preset, inbox_path, doc_name, outbox, archive
                )
            except Exception as exc:  # noqa: BLE001
                LOG.exception("failed to process %s: %s", doc_name, exc)

    return 0


if __name__ == "__main__":
    sys.exit(main())
