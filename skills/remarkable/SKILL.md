---
name: remarkable
description: |
  Zugriff auf Bens reMarkable Paper Pro vom Strato-Server. Verwende diesen Skill immer wenn:
  - der User auf eine Skizze, Notiz, Zeichnung oder Dokument auf dem reMarkable verweist ("auf dem Remarkable", "hab da eine Skizze", "schau dir die Notiz an", "das Notizbuch")
  - der User eine PDF-Datei auf das reMarkable hochladen möchte ("schick das aufs reMarkable", "lade die PDF hoch", "zum reMarkable senden")
  - der User nach Dateien auf dem reMarkable sucht oder fragt was dort gespeichert ist
  Auch bei vagen Andeutungen wie "hab das aufgeschrieben" oder "liegt auf dem Tablet" — Skill verwenden.
---

# reMarkable Paper Pro — Zugriff vom Strato-Server

**Binary**: `/usr/local/bin/rmapi` (v0.0.32, eingeloggt als bbbee)
**Config**: `~/.config/rmapi/rmapi.conf` (devicetoken + usertoken, Region eu)

## Ordnerstruktur (Root)

```
/Go further      [f] Notebook
/KI              [d] Ordner
/Learn the basics[f] Notebook
/Notizbuch 4-8   [f] Notebooks
/Projekte        [d] Ordner
/To Do           [f] Notebook
```

`[d]` = Ordner, `[f]` = Datei/Notebook

---

## Dateien lesen / ansehen

### 1. Datei lokalisieren

```bash
# Verzeichnis listen
rmapi ls /
rmapi ls /KI

# Rekursiv suchen (regexp)
rmapi find / <stichwort>
rmapi find /Projekte "bridge"
```

### 2. Datei herunterladen

```bash
# Notebook oder PDF herunterladen (.rmdoc ZIP)
rmapi get /Pfad/zur/Datei

# PDF mit Annotationen als PDF herunterladen (besser für annotierte PDFs)
rmapi geta /Pfad/zur/Datei
```

Die Datei landet im aktuellen Verzeichnis als `.rmdoc` (ZIP-Archiv).

### 3. Notebook-Skizzen lesen (.rmdoc → SVG)

reMarkable-Notebooks enthalten `.rm`-Dateien (proprietäres Vektorformat).

```bash
# .rmdoc entpacken
unzip Dateiname.rmdoc -d /tmp/rm_extracted/

# Alle .rm-Seiten zu SVG konvertieren
for f in /tmp/rm_extracted/**/*.rm; do
    python3 -m rmc.cli "$f" -o "${f%.rm}.svg" 2>/dev/null
done

# Dann die SVGs mit dem Read-Tool ansehen
```

**Installierte Versionen** (unter `~/.local/lib/python3.12/site-packages`):
- `rmc` 0.3.1.dev0 (GitHub-Version — PyPI-Version 0.3.0 unterstützt Paper Pro nicht)
- `rmscene` 0.8.0

**Hinweis**: PDF-Konvertierung via rmc funktioniert nicht (Inkscape fehlt). Nur SVG und Markdown verwenden.

Alternativ Text/Highlights als Markdown ausgeben:
```bash
python3 -m rmc.cli seite.rm -t markdown
```

### 4. PDFs direkt lesen

Heruntergeladene PDFs (via `rmapi get` oder `rmapi geta`) können direkt mit dem Read-Tool gelesen werden.

---

## PDF hochladen

```bash
# PDF in Root hochladen
rmapi put /lokaler/pfad/datei.pdf

# PDF in einen Ordner hochladen
rmapi put /lokaler/pfad/datei.pdf /Projekte/

# Ordner erstellen (falls nötig)
rmapi mkdir /Projekte/Neuer-Ordner
```

Das reMarkable synchronisiert automatisch über die Cloud — die Datei erscheint innerhalb von Sekunden bis Minuten auf dem Gerät.

---

## Weitere nützliche Befehle

```bash
# Metadaten einer Datei anzeigen
rmapi stat /Pfad/zur/Datei

# Datei verschieben / umbenennen
rmapi mv /alter/Pfad /neuer/Pfad

# Datei löschen
rmapi rm /Pfad/zur/Datei

# Mehrere lokale Dateien in einen Remote-Ordner hochladen
rmapi mput /lokaler/ordner/ /Remote-Ordner/

# Cache aktualisieren (nach externen Änderungen)
rmapi refresh
```

---

## Auth-Hinweis

Der `usertoken` ist kurzlebig (~3h), `rmapi` refresht ihn automatisch via `devicetoken`. Bei Auth-Fehlern muss Ben neu pairen — das kann er nicht remote machen.

---

## Workflow-Beispiel: Skizze ansehen

```bash
# 1. Suchen
rmapi find / "bridge"

# 2. Herunterladen (landet im CWD als .rmdoc)
rmapi get "/KI/Bridge-Skizze"

# 3. Entpacken
unzip "Bridge-Skizze.rmdoc" -d /tmp/rm_bridge/

# 4. .rm-Seiten zu SVG konvertieren
for f in /tmp/rm_bridge/**/*.rm; do
    python3 -m rmc.cli "$f" -o "${f%.rm}.svg" 2>/dev/null
done

# 5. SVG mit Read-Tool lesen (Claude kann SVG visuell interpretieren)
```

## Workflow-Beispiel: PDF hochladen

```bash
# Lokale PDF zum reMarkable senden
rmapi put /home/bbbee/dokument.pdf /Projekte/

# Bestätigung: danach in der App sichtbar
```
