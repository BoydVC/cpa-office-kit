# Third-party licenses (CPA Office Kit)

This kit's own code is MIT (see LICENSE). Runtime packages used directly by the kit:

| Package | License | Role |
|---|---|---|
| openpyxl | MIT | Combined packet workbook |
| et_xmlfile | MIT | Pulled in by openpyxl |
| reportlab | BSD-3-Clause | Combined packet cover PDF |
| pillow | HPND-style | Used by reportlab and by the wrapped desks |
| pytest | MIT | Tests only |
| playwright | Apache-2.0 | Screenshots and demo video only |

Wheels in the offline bundle are copied from those packages on the build machine. Do not add GPL packages to the bundle. `pdftotext` / Poppler is optional on the OS and is not shipped.

The wrapped desks (Tax Intake, 1099 Desk, Bank Rec Desk) keep their own MIT licenses and their own `LICENSES-THIRD-PARTY.md` files, which travel with them in `desks/` of the offline folder. This kit does not copy their source into `cpaoffice/`.

onnxruntime, rapidocr-onnxruntime, opencv-python, numpy and pypdf are dependencies of Tax Intake and/or 1099 Desk, not of this kit's own code. Their licenses are listed in those desks' third-party files (Apache-2.0, MIT, BSD-3-Clause, as applicable).
