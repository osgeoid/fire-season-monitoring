"""Make sample-data/sipongi_luas_kebakaran.csv: burned area per province and year, as SiPongi publishes it.

  python sample-data/make_sipongi.py <luas_provinsi_2015_2025.json>

The download (2026-12-18 18:07 UTC, no account needed): the JSON that the page "Indikasi Luas Kebakaran" of
SiPongi, Kementerian Kehutanan (https://sipongi.gakkum.kehutanan.go.id/indikasi-luas-kebakaran) loads its table
from: https://opsroom.sipongidata.my.id/api/list/luas-kebakaran/provinsi?tahunAwal=2015&tahunAkhir=2025
SiPongi revises these figures over time, so the date of the download matters; cite "SIPONGI KEMENHUT".

Result: one row per province and year, separated by semicolons, columns id_mendagri; provinsi; tahun; luas_ha.
`luas_ha` is copied as SiPongi writes it (empty where SiPongi gives no area: 15 entries, mostly provinces before
they were formed), in the Indonesian way: a dot between thousands and a comma before the
decimals ("9.158,45" is 9158.45 ha). The chapter that loads this file deals with that; the script also checks
every value converts.
"""
import csv
import hashlib
import json
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent / "sipongi_luas_kebakaran.csv"


def number(text: str) -> float:
    return float(text.replace(".", "").replace(",", "."))


def main() -> None:
    raw = Path(sys.argv[1]).read_bytes()
    d = json.loads(raw)
    print(f"source: {len(raw):,} bytes, SHA-1 {hashlib.sha1(raw).hexdigest()}; keys total={d.get('total')!r} "
          f"last={d.get('last')!r}")
    rows = []
    for p in d["data"]:
        for y in p["data_luas"]:
            value = y.get("luas", "")                           # 15 entries carry only "total": 0, no area
            if value:
                number(value)                                   # stops on a value that is not a number
            rows.append([p["id_mendagri"], p["nama_provinsi"], int(y["tahun"]), value])
    rows.sort(key=lambda r: (r[0], r[2]))
    empty = [f"{r[1]} {r[2]}" for r in rows if not r[3]]
    print(f"no area given ({len(empty)}): {', '.join(empty)}")
    with OUT.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["id_mendagri", "provinsi", "tahun", "luas_ha"])
        w.writerows(rows)
    print(f"{OUT.name}: {len(rows)} rows, {len({r[0] for r in rows})} provinces, years {rows[0][2]} to "
          f"{max(r[2] for r in rows)}; {OUT.stat().st_size:,} bytes, SHA-1 {hashlib.sha1(OUT.read_bytes()).hexdigest()}")
    for year in (2015, 2019, 2023):
        total = sum(number(r[3]) for r in rows if r[2] == year and r[3])
        own = [number(t["total"]) for t in d["total"] if int(t["tahun"]) == year][0]
        kt = [r[3] for r in rows if r[2] == year and r[0] == "62"]
        print(f"  {year}: sum of provinces {total:,.2f} ha, SiPongi's total {own:,.2f} ha; "
              f"Kalimantan Tengah (62) {kt[0]} ha")


if __name__ == "__main__":
    main()
