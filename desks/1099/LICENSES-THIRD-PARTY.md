# Third-party licenses

1099 Desk is MIT (LICENSE). Everything it uses is permissive or public domain. No GPL code is linked or shipped,
and nothing calls the internet. Since round 6 a small local language model labels the printed lines of substitute
W-9s (desk1099/labelmodel.py). It runs in the desk's own Ollama on 127.0.0.1:11454 (scripts/ollama_up.sh); no cloud
inference. Since round 9 the default is the rule reader alone (`DESK_LABELS=rules`); `DESK_LABELS=model` turns the
label model on. When that server is not running, the desk uses its rule reader alone.

| Component | Use | License |
|---|---|---|
| RapidOCR (rapidocr-onnxruntime) and its bundled PP-OCR ONNX models | OCR of scanned and photographed W-9s | Apache-2.0 |
| ONNX Runtime | runs the OCR models on the CPU | MIT |
| OpenCV (opencv-python) | image handling, lining a scan up with the blank form | Apache-2.0 |
| NumPy | arrays | BSD-3-Clause |
| Pillow, pillow-heif | images, HEIC phone photos | HPND (MIT-style), BSD-3-Clause |
| pypdf | reads W-9 form fields; fills the official 1099 and W-9 PDFs through their own fields | BSD-3-Clause |
| ReportLab | the DRAFT stamp and the W-9 request letters | BSD-3-Clause |
| openpyxl | payment-list import and the `_1099.xlsx` workbook | MIT |
| Poppler (pdftoppm, pdftotext), called as separate programs | PDF page images and text layer | GPL-2.0, run as external tools, not linked or shipped |
| Liberation Sans/Mono, DejaVu Sans/Mono (system fonts, read at run time) | drawn glyphs that cross-check single OCR characters (desk1099/glyphs.py) | OFL-1.1, Bitstream Vera (permissive) |
| Official IRS forms and instructions (irs/forms/, from https://www.irs.gov/pub/irs-pdf/) | blank forms to fill; rules cited in config/rules.toml; sources and SHA-256 in irs/SOURCES.md | U.S. Government work, public domain |
| Qwen2.5-1.5B-Instruct, GGUF q4_k_m (qwen2.5-1.5b-instruct-q4_k_m.gguf, SHA-256 6a1a2eb6…; from the Qwen/Qwen2.5-1.5B-Instruct-GGUF repository on Hugging Face; optional local GGUF copy, not shipped in this repository) | label model (default) | Apache-2.0 |
| Qwen2.5-0.5B-Instruct, GGUF q4_k_m (SHA-256 74a4da8c…, same source) | smaller label model, measured, not the default | Apache-2.0 |
| Ollama 0.40.16 (binary run as a separate local server) | serves the label model on 127.0.0.1 | MIT |
| pytest, Playwright | tests, screenshots and the demo video only | MIT, Apache-2.0 |
