"""Combined packet and honest quoted scores, including misses."""

from cpaoffice import office as off
from cpaoffice import packet, results


def test_results_quote_misses_and_are_not_boyd_signed():
    data = results.load()
    assert data["not_boyd_signed"] is True
    text = data["disclaimer"].lower()
    assert "not boyd-signed" in text
    # each desk has at least one miss on the record
    tax = next(d for d in data["desks"] if d["id"] == "tax")
    assert any("18 of 22" in p["bars"] or "17 of 22" in p["bars"] for p in tax["passes"])
    n9 = next(d for d in data["desks"] if d["id"] == "1099")
    assert n9["default_mode"] == "rules-only"
    assert any("12 of 23" in p["bars"] for p in n9["passes"])
    bank = next(d for d in data["desks"] if d["id"] == "bank")
    assert any("B21" in p["highlights"] and "not rescored" in p["highlights"] for p in bank["passes"])
    assert any(p["pass"] == 27 and "23 of 23" in p["bars"] for p in bank["passes"])
    assert "stacked" in " ".join(bank["notes"]).lower()
    assert "insurance" in data["renewal"]["note"].lower()


def test_combined_packet_gathers_each_desk_and_states_the_disclaimer(tmp_path):
    office = tmp_path / "office"
    off.upsert_client(office, {"id": "c1", "name": "Cedarwick Lighting LLC", "ein": "98-2614471"})
    root = off.client_dir(office, "c1")
    (root / "packets" / "tax").mkdir(parents=True, exist_ok=True)
    (root / "packets" / "tax" / "organizer.pdf").write_bytes(b"%PDF-1.4 fake")
    (root / "packets" / "1099").mkdir(parents=True, exist_ok=True)
    (root / "packets" / "1099" / "_1099.xlsx").write_bytes(b"PK\x03\x04fake")
    (root / "packets" / "bank").mkdir(parents=True, exist_ok=True)
    (root / "packets" / "bank" / "_Rec.xlsx").write_bytes(b"PK\x03\x04fake")
    dest = packet.build_client_packet(office, "c1")
    assert (dest / "COVER.pdf").is_file()
    assert (dest / "PACKET.xlsx").is_file()
    md = (dest / "INDEX.md").read_text()
    assert "Not Boyd-signed" in md
    assert "tax/" in md and "1099/" in md and "bank/" in md
    office_dest = packet.build_office_packet(office)
    assert "Not Boyd-signed" in (office_dest / "README.md").read_text()
    assert (office_dest / "c1" / "COVER.pdf").is_file()
