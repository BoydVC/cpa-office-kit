# Third-party licenses

| Component | Use | License |
|---|---|---|
| RapidOCR (rapidocr-onnxruntime) and its bundled PP-OCR ONNX models | OCR of scans and photos | Apache-2.0 |
| ONNX Runtime | runs the OCR models on the CPU | MIT |
| OpenCV (opencv-python) | image handling inside RapidOCR, deskew, ink trimming of the 1095-C code cell | Apache-2.0 |
| NumPy | arrays | BSD-3-Clause |
| Pillow | images, phone-photo crop | HPND (MIT-style) |
| openpyxl | the _Intake.xlsx export | MIT |
| ReportLab | the organizer PDF, and the dev generator's digital PDFs | BSD-3-Clause |
| Poppler (pdftotext, pdftoppm), called as programs | PDF text layer and page images | GPL-2.0, run as separate tools, not linked or shipped |
| pypdf | fills the official IRS forms through their form fields (synth/irs.py) | BSD-3-Clause |
| Official IRS fillable forms (irs/forms/*.pdf, from https://www.irs.gov/pub/irs-pdf/) | blank forms for the pass-10/11 held offices and practice fills, and the box layouts in taxintake/official.json (scripts/build_official.py reads the widget boxes and printed lines of the blank forms); sources and sha256 in irs/SOURCES.md | U.S. Government work, public domain |
| pytest, Playwright | tests and demo media only | MIT, Apache-2.0 |
| Fonts used by the invented-corpus generator: Liberation, DejaVu, Courier Prime, Lato, PT Sans, IBM Plex Mono, Cousine, Space Mono, Asap Condensed, Alegreya Sans, DM Mono, Andika, Be Vietnam Pro, Martel Sans, Overpass Mono, Bai Jamjuree, Albert Sans, Azeret Mono, Sarabun, Figtree, JetBrains Mono, Red Hat Text, Karla, Cabin, Martian Mono, Libre Franklin, Manrope | synth/ only | OFL-1.1 / Bitstream Vera / Apache-2.0 |

No language model is used or downloaded. No network calls.
