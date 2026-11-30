"""The invented 4-client office stays inside the name, SSN and EIN rules."""

from cpaoffice import demo
from cpaoffice import office as off


def test_four_invented_clients_pass_the_gates():
    assert len(demo.CLIENTS) == 4
    seen = set()
    for raw in demo.CLIENTS:
        c = off.normalize_client(raw)
        assert c["id"] not in seen
        seen.add(c["id"])
        assert c["ein"].startswith("98-")
        assert c["people"] and c["people"][0]["ssn"].startswith("9")
        assert off.name_ok(c["name"])
        for v in raw["vendors"]:
            assert off.name_ok(v["name"])
            if v.get("person"):
                assert off.name_ok(v["person"])
            tin = "".join(ch for ch in v["tin"] if ch.isdigit())
            if v.get("tin_type") == "EIN":
                assert tin.startswith("98")
            else:
                assert tin.startswith("9")
    # bank and 1099 views exist after a layout-only build
    import tempfile
    from pathlib import Path
    dest = Path(tempfile.mkdtemp()) / "office"
    # documents need the sibling desks; layout and payments/statements do not
    demo.build_office(dest, with_documents=False)
    assert len(off.load_clients(dest)) == 4
    for raw in demo.CLIENTS:
        root = off.client_dir(dest, raw["id"])
        assert (root / "1099" / "payments.xlsx").is_file()
        assert list((root / "bank" / "inbox").glob("*.csv"))
