# Third-party licenses

Bank Rec Desk is released under the MIT license (see LICENSE). Everything it uses is permissive, and it never calls the internet. It doesn't link or ship any GPL code.

The desk's coding is driven by rules and payee memory. A small local model wrote the pass 2 held test wording once (`synth/make_held2.py`). The desk can also ask that model for a new-payee suggestion, but only when `BANKREC_MODEL=1` is set; it is off by default, never posts anything on its own, and on dev data it was right on only 5 of 75 suggestions.

| Component | Use | License |
|---|---|---|
| Python 3.11+ standard library | everything in `bankrec/` except the two libraries below | PSF |
| openpyxl | reads XLSX statements and writes the `_Rec.xlsx` workbook | MIT |
| ReportLab | writes the `_Rec-Summary.pdf` summary and the test PDF statements | BSD-3-Clause |
| Poppler `pdftotext` | reads PDF statements' text layer | GPL-2.0; run as a separate program, not linked or shipped |
| pytest | tests | MIT |
| Playwright for Python (drives the installed Chrome) | screenshots and the demo video only | Apache-2.0 |
| ffmpeg | turns screenshots into demo.mp4 and demo.gif (media only) | LGPL/GPL; run as a separate program, not linked or shipped |
| Qwen2.5-1.5B-Instruct, GGUF q4_k_m (SHA-256 6a1a2eb6d15622bf…), optional local GGUF copy, not shipped in this repository | wrote the pass 2 held wording once; not used by the desk | Apache-2.0 |
| Ollama 0.40.16 (a separate local server on 127.0.0.1:11455, `scripts/ollama_up.sh`) | serves that model for the generator and the opt-in suggester | MIT |
| Princeton WordNet 3.0 noun database (kept outside the repo; archive SHA-256 cbda5ea6…) | `config/lexnet.json` (noun → account role, derived by `scripts/build_lexnet.py`); `config/typo_block.txt` (English words one edit from a lexicon word, derived by `scripts/build_typoblock.py`); the pass 5 held wording and the dev-only `synth/devwn.py` wording | WordNet 3.0 licence (permissive, BSD-style): "WordNet 3.0 Copyright 2006 by Princeton University. All rights reserved." Provided "as is", without warranty |

Every client, business, person, street, town, account number and EIN in `demo/`, `corpus/`, `eval/`, `tests/` and `synth/` is invented. EINs use the fake 98- prefix.

## Moby Thesaurus II (pass 6 held-set wording only)
- Source: Grady Ward's Moby Project, placed in the public domain; fetched via the MIT-licensed `words/moby` packaging.
- Kept outside the repo (SHA-256 63fcdcec…). Not shipped, not used by the desk at run time; used only by synth/make_held6.py to draw brand-name words.
