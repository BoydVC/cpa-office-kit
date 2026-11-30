# Install CPA Office Kit

Not Boyd-signed. Not tax, accounting, or legal advice.

```bash
pip install -r requirements.txt
./kit demo
```

Open http://127.0.0.1:4456/#/tour. Python 3.11 or newer is recommended.

`poppler-utils` is optional and is **not** shipped (it is GPL). Tax Intake and 1099 Desk can read pages without it. Bank Rec Desk can also use it when the OS provides it.

The three desk runtimes live in `desks/`. No language model is required. 1099 Desk stays in rules-only mode. The kit binds to 127.0.0.1 only and does not call the network at run time.

All data in the demo is invented. SSNs are 9XX. EINs start with 98-.
