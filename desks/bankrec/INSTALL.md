# Install Bank Rec Desk (offline)

Not Boyd-signed. This folder is a complete install: the desk, a launcher, and Python wheels. After you have this folder, you do not need the internet, a model, or a cloud account.

## What you need

- Python 3.11 or newer on this computer (`python3 --version`).
- Optional: `pdftotext` for text-layer PDFs, from your operating system (for example the `poppler-utils` package). This bundle does not include it.

## Install once (no internet)

From this folder:

```
./install.sh
```

That creates a local `.venv` from the wheels in `wheels/` (`pip install --no-index`). It does not fetch anything from the network.

Then, from the same folder:

```
./br help
```

A first-day checklist is in `FIRST-DAY.md`.

## If `install.sh` cannot run

```
python3 -m venv .venv
.venv/bin/pip install --no-index --find-links wheels openpyxl reportlab
./br help
```

## What this is not

It is not tax, accounting, or legal advice. It does not file, post to a live ledger, or send anything to a bank. It binds only to 127.0.0.1. It does not include a language model.
