"""Bappebti: bappebti.go.id/{pbk|srg|pl}/{jenis}/index/{offset} — 5 items per page in .news-3-box."""
import re

from ..common import BULAN_PENDEK, record, ws

BASE = "https://bappebti.go.id"
GROUPS = {"pbk": "Perdagangan Berjangka Komoditi", "srg": "Sistem Resi Gudang", "pl": "Pasar Lelang"}
JENIS = {"undang_undang": "Undang-Undang", "peraturan_pemerintah": "Peraturan Pemerintah", "keppres": "Keputusan Presiden",
         "per_kep_menteri": "Peraturan/Keputusan Menteri", "sk_kep_kepala_bappebti": "Peraturan/Keputusan Kepala Bappebti",
         "edaran_kepala_bappebti": "Surat Edaran Kepala Bappebti"}


def nomor_dari(judul, jenis):
    m = re.search(r"NOMOR\s*:?\s*([\w./\-]+?)(?:\s+TAHUN\s+(\d{4}))?(?:\s|$)", judul, re.I)
    if not m:
        return ws(judul)[:60]
    singkat = {"Peraturan/Keputusan Kepala Bappebti": "Perba", "Surat Edaran Kepala Bappebti": "SE Bappebti",
               "Undang-Undang": "UU", "Peraturan Pemerintah": "PP", "Keputusan Presiden": "Keppres",
               "Peraturan/Keputusan Menteri": "Permen/Kepmen"}.get(jenis, "")
    return f"{singkat} {m.group(1)}" + (f"/{m.group(2)}" if m.group(2) else "")


def parse_list(soup, group, jenis):
    out = []
    for box in soup.select(".news-3-box"):
        a = box.select_one("h5 a[href]")
        if not a or "/detail/" not in a["href"]:
            continue
        day = ws(box.select_one(".news-day-small").get_text()) if box.select_one(".news-day-small") else ""
        mon = ws(box.select_one(".news-month").get_text()) if box.select_one(".news-month") else ""
        mm = re.match(r"(\w+)\s+(\d{4})", mon)
        bln = BULAN_PENDEK.get(mm.group(1)[:3].lower()) if mm else None
        tanggal = f"{mm.group(2)}-{bln:02d}-{int(day):02d}" if mm and bln and day.isdigit() else ""
        h6 = ws(box.select_one("h6").get_text()) if box.select_one("h6") else ""
        p = ws(box.select_one("p").get_text()) if box.select_one("p") else ""
        judul_raw = ws(a.get_text())
        tentang = re.sub(r"^Tentang\s*:\s*", "", p, flags=re.I)
        jn = JENIS[jenis]
        out.append(record(lembaga="Bappebti", nomor=nomor_dari(judul_raw, jn), judul=tentang or judul_raw, jenis=jn,
                          sektor=re.sub(r"^Tupoksi\s*:\s*", "", h6, flags=re.I) or GROUPS[group],
                          tahun=tanggal[:4] or (re.search(r"(\d{4})", judul_raw) or [None, ""])[1],
                          tanggal=tanggal, status="Tidak tercantum", sumber_status="Situs Bappebti tidak mencantumkan status",
                          ringkasan="", url=a["href"] if a["href"].startswith("http") else BASE + a["href"]))
    return out


def fetch(http, known, mode, log):
    out, seen, fails = [], set(known), 0
    for g in GROUPS:
        for j in JENIS:
            for k in range(1 if mode == "quick" else 200):
                url = f"{BASE}/{g}/{j}" + (f"/index/{k * 5}" if k else "")
                try:
                    page = parse_list(http.soup(url), g, j)
                except Exception as e:
                    log(f"Bappebti {g}/{j} gagal: {e}")
                    fails += 1
                    break
                new = [r for r in page if r["url"] not in seen]
                seen.update(r["url"] for r in new)
                out += new
                if not page or not new:
                    break
    if fails == len(GROUPS) * len(JENIS):
        raise RuntimeError("semua halaman Bappebti gagal diakses")
    log(f"Bappebti: {len(out)} peraturan baru")
    return out
