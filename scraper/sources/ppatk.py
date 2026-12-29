"""PPATK: JDIH JSON API jdih.ppatk.go.id/api/filter-dokumen — has status, abstract, revoked rules and PDF."""
from ..common import excerpt, record, strip_html, ws

BASE = "https://jdih.ppatk.go.id"
JENIS = {2: "Undang-Undang", 3: "Peraturan Pemerintah", 4: "Peraturan Presiden", 8: "Peraturan PPATK",
         9: "Keputusan Kepala PPATK", 10: "Peraturan Bersama PPATK", 11: "Surat Edaran Kepala PPATK"}


def to_record(d, jenis_id):
    meta = d.get("meta_produk_hukum") or {}
    nomor, tahun = ws(str(meta.get("nomor") or "")), ws(str(meta.get("tahun") or ""))
    singkat = ws(meta.get("singkatan") or JENIS[jenis_id])
    st = ws(meta.get("status_produk_hukum") or d.get("status_produk_hukum") or "")
    cabut = ws(d.get("mencabut_aturan") or "")
    ab = strip_html(d.get("abstrak") or "")
    tgl = (meta.get("diundangkan_tgl") or meta.get("ditetapkan_tgl") or d.get("tgl_urut") or "")[:10]
    lamp = d.get("lampiran_dokumen") or ""
    return record(lembaga="PPATK", nomor=f"{singkat} {nomor}/{tahun}".strip() if nomor else ws(d.get("judul"))[:60],
                  judul=ws(d.get("tentang") or d.get("judul")), jenis=JENIS[jenis_id], sektor="Anti Pencucian Uang dan Pendanaan Terorisme",
                  tahun=tahun or tgl[:4], tanggal=tgl, status=st or "Tidak diketahui",
                  status_oleh="", sumber_status="JDIH PPATK" if st else "Tidak tercantum",
                  ringkasan=excerpt(ab) if ab and ab != "-" else "",
                  teks_cabut=("Mencabut " + cabut) if cabut and cabut != "-" else "",
                  url=f"{BASE}/dokumen/detail/{d['slug']}" if d.get("slug") else f"{BASE}/{lamp}",
                  pdf=f"{BASE}/{lamp}" if lamp else "")


def fetch(http, known, mode, log):
    page_html = http.get(f"{BASE}/dokumen?jenis=8").text
    token = ""
    if 'name="csrf-token"' in page_html:
        token = page_html.split('name="csrf-token" content="', 1)[1].split('"', 1)[0]
    hdr = {"X-Requested-With": "XMLHttpRequest", "X-CSRF-TOKEN": token, "Referer": f"{BASE}/dokumen?jenis=8"}
    out = []
    for jid in JENIS:
        page = 1
        while True:
            j = http.post(f"{BASE}/api/filter-dokumen", headers=hdr,
                          data=dict(nama_produk="", nomor="", tipe="1", tahun="", limit="50", jenis=str(jid), page=str(page))).json()
            rows = [to_record(d, jid) for d in j.get("data", [])]
            out += [r for r in rows if r["url"] not in known]
            if mode == "quick" or page >= int(j.get("last_page") or 1):
                break
            page += 1
    log(f"PPATK: {len(out)} dokumen baru")
    return out
