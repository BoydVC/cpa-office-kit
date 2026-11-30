# Official IRS forms and instructions (provenance)

Downloaded 2026-11-22 13:46 EST from irs.gov with curl. Forms and publications of the U.S. federal government are
works of the U.S. Government and are in the public domain (17 U.S.C. 105). They are kept unchanged in `irs/forms/`.
1099 Desk fills the forms' own fillable fields with pypdf and stamps a draft notice on top; it never alters the
blank files. `irs/forms.sha256` holds the hashes below.

| File | Title (from the PDF) | Source URL | SHA-256 |
|---|---|---|---|
| fw9.pdf | Form W-9 (Rev. March 2024) | https://www.irs.gov/pub/irs-pdf/fw9.pdf | `2d420cbb4123dcf1fb82595b2359cfbb5d81f00b9df9d359fcc7af361d093f53` |
| f1099nec.pdf | Form 1099-NEC (Rev. December 2026) | https://www.irs.gov/pub/irs-pdf/f1099nec.pdf | `68a8f00078be6dd6a4912cc4209df317b31840d5fe19560222d39df9f2f7ff49` |
| f1099msc.pdf | Form 1099-MISC (Rev. December 2026) | https://www.irs.gov/pub/irs-pdf/f1099msc.pdf | `38051fe1cdce8fac5183a7e7b182b1a0de590dcfec3e4f66a156eba3f98943fa` |
| i1099mec.pdf | Instructions for Forms 1099-MISC and 1099-NEC (Rev. December 2026) | https://www.irs.gov/pub/irs-pdf/i1099mec.pdf | `883fb800e5100ff74a37fb0427d0c16c14031a2421a058254f71c66f8c03087e` |
| iw9.pdf | Instructions for the Requester of Form W-9 (Rev. March 2024) | https://www.irs.gov/pub/irs-pdf/iw9.pdf | `ec609a8bf9fac7da593355a57e49e0aa4d569eaceca3a7a84255104d864b1c34` |

`i1099gi.pdf` (General Instructions) returned 404 at that URL and was not downloaded; Pub. 1099 (2026) was read on
irs.gov (https://www.irs.gov/publications/p1099) for the threshold change only.

The 1099-NEC and 1099-MISC files are byte-identical to the copies Tax Intake (project52) downloaded on 2026-11-18
(same SHA-256), so the forms did not change between the two downloads.

Rules taken from these documents are listed with page references in `config/rules.toml`.
