"""peraturan.go.id (Ditjen PP, Kemenkum): one search form for many issuers, with official Berlaku/Tidak Berlaku status.

Covers LPS, BAZNAS, BWI, BPJPH, plus Permenag and PMK filtered by topic words. `fetch_for(name)` builds the
fetch function the runner calls for each of these names.
"""
import datetime
import re

from bs4 import BeautifulSoup

from ..common import record, tanggal_id, ws

BASE = "https://peraturan.go.id"
# name: (pemrakarsa_id, jenis_peraturan_id, topic words or None, sektor label, short prefix for nomor)
CONFIG = {
    "LPS": ("58", "", None, "Penjaminan Simpanan dan Resolusi Bank", "PLPS"),
    "BAZNAS": ("149", "", None, "Zakat, Infak, dan Sedekah", "Perbaznas"),
    "BWI": ("20", "", None, "Wakaf", "Perbwi"),
    "BPJPH": ("186", "", None, "Jaminan Produk Halal", "Peraturan BPJPH"),
    "Kemenag": ("24", "12", None, "Agama, Zakat, dan Wakaf", "PMA"),
    "Kemenkeu": ("31", "12", None, "Keuangan Negara dan Sektor Keuangan", "PMK"),
}


def params(cfg, tentang="", status="", page=1, tahun=""):
    pem, jenis, _, _, _ = cfg
    p = {"PeraturanSearch[tentang]": tentang, "PeraturanSearch[nomor]": "", "PeraturanSearch[tahun]": tahun,
         "PeraturanSearch[jenis_peraturan_id]": jenis, "PeraturanSearch[pemrakarsa_id]": pem, "PeraturanSearch[status]": status}
    if page > 1:
        p["page"] = str(page)
    return p


def parse_list(soup):
    out = []
    for w in soup.select(".strip.grid .wrapper"):
        a = w.select_one('a[href^="/id/"][title]') or next((x for x in w.select('a[href^="/id/"]') if x["href"] != "/id/#"), None)
        if not a:
            continue
        ps = [ws(p.get_text()) for p in w.find_all("p")]
        box = w.parent
        pdf = box.select_one('a[href$=".pdf"]') if box else None
        yr = w.select_one("a.wish_bt")
        out.append(dict(resmi=ps[0] if ps else "", tentang=ws(a.get_text()), url=BASE + a["href"],
                        tahun=ws(yr.get_text()) if yr else "", pdf=BASE + pdf["href"] if pdf else ""))
    return out


def last_page(soup):
    nums = [int(m.group(1)) for a in soup.select(".pagination a") for m in [re.search(r"[?&]page=(\d+)", a.get("href", ""))] if m]
    return max(nums or [1])


def parse_detail(html):
    t = ws(BeautifulSoup(html, "lxml").get_text(" "))
    st = re.search(r"Status\s*(Berlaku|Tidak Berlaku|Dicabut)", t)
    tgl = re.search(r"Tanggal Pengundangan\s*(\d{1,2} \w+ \d{4})", t) or re.search(r"Ditetapkan Tanggal\s*(\d{1,2} \w+ \d{4})", t)
    tanggal = tanggal_id(tgl.group(1)) if tgl else ""
    return dict(status=st.group(1) if st else "", tanggal="" if tanggal.startswith("1970") else tanggal)  # site shows 1 Jan 1970 for unknown dates


def to_record(name, row, det):
    cfg = CONFIG[name]
    m = re.search(r"Nomor\s+([\w./\-]+)\s+Tahun\s+(\d{4})", row["resmi"], re.I)
    nomor = f"{cfg[4]} {m.group(1)}/{m.group(2)}" if m else ws(row["resmi"])[:60]
    st = det.get("status", "")
    judul = row["tentang"].capitalize() if row["tentang"].isupper() else row["tentang"]  # Permenag/PMK titles come in capitals
    return record(lembaga=name, nomor=nomor, judul=judul, jenis=re.sub(r"\s+Nomor.*$", "", row["resmi"]) or "Peraturan",
                  sektor=cfg[3], tahun=(m.group(2) if m else row["tahun"]), tanggal=det.get("tanggal", ""),
                  status=st or "Tidak diketahui", sumber_status="peraturan.go.id" if st else "Tidak tercantum",
                  url=row["url"], pdf=row["pdf"])


def _since_2013(rows):
    return {u: r for u, r in rows.items() if not r["tahun"].isdigit() or int(r["tahun"]) >= 2013}


def _rows(http, cfg, status, max_pages, years=("",)):
    out = {}
    for word, tahun in [(w, y) for w in cfg[2] or [""] for y in years]:
        page, last = 1, 1
        while page <= min(last, max_pages):
            soup = BeautifulSoup(http.get(BASE + "/cari", params=params(cfg, word, status, page, tahun)).text, "lxml")
            for r in parse_list(soup):
                out[r["url"]] = r
            last = last_page(soup)
            page += 1
    return _since_2013(out)


_down = []  # set once the site is unreachable, so the other issuers in the same run fail at once


def fetch_for(name):
    cfg = CONFIG[name]

    def fetch(http, known, mode, log):
        if _down:
            raise RuntimeError(f"peraturan.go.id tidak terjangkau pada run ini: {_down[0]}")
        try:
            return _fetch(http, known, mode, log)
        except RuntimeError as e:
            if "HTTPSConnectionPool" in str(e) or "timed out" in str(e):
                _down.append(str(e)[:120])
            raise

    def _fetch(http, known, mode, log):
        if mode == "quick":
            rows = _rows(http, cfg, "", 1)  # newest page only
            new = [r for u, r in rows.items() if u not in known]
            out = []
            for r in new:
                try:
                    det = parse_detail(http.get(r["url"]).text)
                except Exception as e:
                    log(f"{name} detail gagal {r['url']}: {e}")
                    det = {}
                out.append(to_record(name, r, det))
            log(f"{name}: {len(out)} baru")
            return out
        # full: status comes from the site's own Berlaku / Tidak Berlaku filter, for every row
        out = []
        for st in ("Berlaku", "Tidak Berlaku"):
            rows = _rows(http, cfg, st, 100, [str(y) for y in range(2013, datetime.date.today().year + 1)])
            for r in rows.values():
                det = {"status": st}
                if r["url"] not in known:
                    try:
                        det["tanggal"] = parse_detail(http.get(r["url"]).text)["tanggal"]
                    except Exception as e:
                        log(f"{name} detail gagal {r['url']}: {e}")
                out.append(to_record(name, r, det))
            log(f"{name} {st}: {len(rows)}")
        return out

    return fetch
