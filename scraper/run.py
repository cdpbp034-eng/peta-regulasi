"""Update docs/data/regulasi.json from every source.

    python -m scraper.run quick   # newest pages only (hourly)
    python -m scraper.run full    # everything, and re-check BI status (weekly)

A source that fails keeps its previous rows; its error is written to meta.json for the page to show.
"""
import datetime
import json
import pathlib
import re
import sys
import traceback
import types

from . import status_ojk
from .common import Http, excerpt
from .sources import aaoifi, bappebti, bi, dsn, ifsb, kneks, ojk, peraturan_go_id, ppatk

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "docs" / "data" / "regulasi.json"
META = ROOT / "docs" / "data" / "meta.json"
RING = ROOT / "docs" / "data" / "ringkasan.json"  # full summaries by url, loaded by the dashboard on demand
SHORT = 700
SOURCES = {"OJK": ojk, "BI": bi, "DSN-MUI": dsn, "Bappebti": bappebti, "PPATK": ppatk, "KNEKS": kneks, "AAOIFI": aaoifi,
           **{n: types.SimpleNamespace(fetch=peraturan_go_id.fetch_for(n)) for n in peraturan_go_id.CONFIG}, "IFSB": ifsb}
COLS = ["lembaga", "nomor", "judul", "jenis", "sektor", "subsektor", "tahun", "tanggal", "status", "status_oleh",
        "sumber_status", "ringkasan", "url", "pdf", "teks_cabut"]


def now():
    return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat()


def load(path, default):
    return json.loads(path.read_text("utf-8")) if path.exists() else default


def merge(old, new):
    """New values win, except empty ones and an unknown status replacing a known one."""
    out = dict(old)
    for k, v in new.items():
        if v in ("", None):
            continue
        if k == "status" and v in ("Tidak diketahui",) and old.get("status"):
            continue
        out[k] = v
    return out


def dedupe(rows):
    """Source sites sometimes publish one regulation on two pages: same issuer, number and title. Keep the fullest row."""
    norm = lambda t: re.sub(r"[^a-z0-9]", "", t.lower())[:60]
    best = {}
    for r in rows:
        k = (r["lembaga"], norm(r["nomor"]), norm(r["judul"])) if re.search(r"\d", r["nomor"]) else ("url", r["url"])
        score = sum(bool(r[c]) for c in COLS) + len(r["ringkasan"]) / 1e4
        if k not in best or score > best[k][0]:
            best[k] = (score, r)
    return [r for _, r in best.values()]


def load_rows(data=DATA, ring=RING):
    """Rows with their full summaries put back."""
    full = load(ring, {})
    rows = load(data, [])
    for r in rows:
        if len(full.get(r["url"], "")) > len(r["ringkasan"]):
            r["ringkasan"] = full[r["url"]]
    return rows


def write(rows, meta):
    rows = [{c: r.get(c, "") for c in COLS} for r in rows]
    RING.write_text(json.dumps({r["url"]: r["ringkasan"] for r in rows if len(r["ringkasan"]) > SHORT},
                               ensure_ascii=False, separators=(",", ":")), "utf-8")
    short = [dict(r, ringkasan=excerpt(r["ringkasan"], SHORT)) for r in rows]
    DATA.write_text(json.dumps(short, ensure_ascii=False, separators=(",", ":")), "utf-8")
    META.write_text(json.dumps(meta, ensure_ascii=False, indent=1), "utf-8")


def backfill(by_url, http, only, log):
    """Fetch the full summary again for rows whose stored one was cut short (made before full summaries were kept)."""
    from .sources import bi, ojk, ppatk
    cut = lambda r: r["ringkasan"].endswith("…")
    for name, mod in (("OJK", ojk), ("BI", bi)):
        if only and name not in only:
            continue
        todo = [r for r in by_url.values() if r["lembaga"] == name and cut(r)]
        for r in todo:
            try:
                full = mod.parse_detail(http.get(r["url"]).text).get("ringkasan", "")
                if len(full) > len(r["ringkasan"]):
                    r["ringkasan"] = full
            except Exception as e:
                log(f"{name} {r['url']}: {e}")
        log(f"{name}: {len(todo)} ringkasan diambil ulang")
    if not only or "PPATK" in only:
        for r in ppatk.fetch(http, set(), "full", log):
            if r["url"] in by_url and len(r["ringkasan"]) > len(by_url[r["url"]]["ringkasan"]):
                by_url[r["url"]]["ringkasan"] = r["ringkasan"]


def main(mode="quick", only=None):
    rows = load_rows()
    meta = load(META, {"sumber": {}})
    by_url = {r["url"]: r for r in rows}
    http = Http()
    if mode == "ringkasan":
        backfill(by_url, http, only, print)
    for name, mod in SOURCES.items():
        if mode == "ringkasan" or (only and name not in only):
            continue
        info = meta["sumber"].setdefault(name, {})
        known = {u for u, r in by_url.items() if r["lembaga"] == name}
        src_mode = mode if known else "full"  # a source with no rows yet gets its whole history first
        logs = []
        try:
            kw = {}
            if name == "BI" and src_mode == "full":
                kw["recheck"] = known
            got = mod.fetch(http, known, src_mode, logs.append, **kw)
            for r in got:
                by_url[r["url"]] = merge(by_url.get(r["url"], {}), r)
            info.update(terakhir_berhasil=now(), baru=sum(1 for r in got if r["url"] not in known), galat="")
        except Exception as e:  # one broken site must not stop the others
            info.update(galat=f"{type(e).__name__}: {e}"[:300])
            logs.append(traceback.format_exc(limit=3))
        info["dicoba"] = now()
        info["log"] = logs[-6:]
        print(f"[{name}]", *logs, info.get("galat") or "ok", sep="\n  ")
    rows = dedupe([{c: r.get(c, "") for c in COLS} for r in by_url.values()])
    status_ojk.apply(rows)
    rows.sort(key=lambda r: (r["tahun"] or "", r["tanggal"] or ""), reverse=True)
    for name in SOURCES:
        meta["sumber"].setdefault(name, {})["jumlah"] = sum(1 for r in rows if r["lembaga"] == name)
    meta.update(diperbarui=now(), mode=mode, total=len(rows))
    write(rows, meta)
    print(f"total {len(rows)} regulasi")


def graft(ours_dir, names):
    """Put our rows and meta for `names` onto the data files now in docs/data (pulled from GitHub)."""
    ours = pathlib.Path(ours_dir)
    mine, mine_meta = load_rows(ours / DATA.name, ours / RING.name), load(ours / META.name, {"sumber": {}})
    rows = [r for r in load_rows() if r["lembaga"] not in names] + [r for r in mine if r["lembaga"] in names]
    meta = load(META, {"sumber": {}})
    for n in names:
        if n in mine_meta["sumber"]:
            meta["sumber"][n] = mine_meta["sumber"][n]
    rows = dedupe(rows)
    rows.sort(key=lambda r: (r["tahun"] or "", r["tanggal"] or ""), reverse=True)
    meta.update(total=len(rows), diperbarui=now())
    write(rows, meta)
    print(f"digabung: {len(rows)} regulasi")


if __name__ == "__main__" and len(sys.argv) > 3 and sys.argv[1] == "graft":
    graft(sys.argv[2], set(sys.argv[3].split(",")))
elif __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "quick", set(sys.argv[2].split(",")) if len(sys.argv) > 2 else None)
