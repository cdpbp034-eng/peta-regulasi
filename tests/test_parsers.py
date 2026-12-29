"""Parser checks on trimmed copies of the real pages (structure as seen on each site, Dec 2026).

    python -m pytest tests   or   python tests/test_parsers.py
"""
import pathlib
import sys

from bs4 import BeautifulSoup

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from scraper import status_ojk  # noqa: E402
from scraper.common import next_postback, record  # noqa: E402
from scraper.sources import aaoifi, bappebti, bi, dsn, ifsb, kneks, ojk, peraturan_go_id, ppatk  # noqa: E402

S = lambda h: BeautifulSoup(h, "lxml")  # noqa: E731


def test_dsn():
    h = """<table class="pengurus"><thead><tr><th>Nomor Fatwa</th><th>Tentang</th><th>Baca</th></tr></thead><tbody>
    <tr><td> 169/DSN-MUI/IX/2026 </td><td>Efek Beragun Aset Syariah Berbentuk Surat Partisipasi</td>
    <td><a href="https://drive.google.com/file/d/1fw0/view?usp=sharing">pdf</a></td></tr></tbody></table>"""
    r = dsn.parse_list(S(h))[0]
    assert (r["nomor"], r["tahun"], r["tanggal"], r["lembaga"]) == ("169/DSN-MUI/IX/2026", "2026", "2026-09", "DSN-MUI")
    assert r["url"].startswith("https://drive.google.com")


def test_bappebti():
    h = """<div class="news-3-box clearfix"><div class="news-3-date-small"><div class="news-day-small">21</div>
    <div class="news-month small-small-font">Des 2026</div></div><div class="news-3-content">
    <h5><a href="https://bappebti.go.id/pbk/sk_kep_kepala_bappebti/detail/16162">PERATURAN BADAN PENGAWAS PERDAGANGAN BERJANGKA KOMODITI NOMOR 7 TAHUN 2026</a></h5>
    <h6><a href="#">Tupoksi : Perdagangan Berjangka Komoditi</a></h6>
    <p><a href="#">Tentang : Ketentuan dan Tata Cara Penanganan Perselisihan Nasabah</a></p></div></div>
    <ul><li><a href="https://bappebti.go.id/aktualita/detail/13989">Perjanjian Kinerja</a></li></ul>"""
    rs = bappebti.parse_list(S(h), "pbk", "sk_kep_kepala_bappebti")
    assert len(rs) == 1
    r = rs[0]
    assert (r["nomor"], r["tanggal"], r["sektor"]) == ("Perba 7/2026", "2026-12-21", "Perdagangan Berjangka Komoditi")
    assert r["judul"].startswith("Ketentuan dan Tata Cara")


def test_ppatk():
    d = {"judul": "Peraturan PPATK Nomor 11 Tahun 2026 tentang Transaksi Keuangan Tunai", "slug": "peraturan-ppatk-11-2026",
         "tentang": "Transaksi Keuangan Tunai yang Dikecualikan", "tgl_urut": "2026-12-01",
         "lampiran_dokumen": "storage/dokumen_produk_hukum/x.pdf", "abstrak": "<p>Peraturan ini mengatur pengecualian.</p>",
         "mencabut_aturan": "PER-11/1.02/PPATK/09/2012", "meta_produk_hukum": {"nomor": "11", "tahun": "2026", "singkatan": "Peraturan PPATK",
         "status_produk_hukum": "Berlaku", "diundangkan_tgl": "2026-11-27 00:00:00"}}
    r = ppatk.to_record(d, 8)
    assert (r["nomor"], r["status"], r["tanggal"], r["sumber_status"]) == ("Peraturan PPATK 11/2026", "Berlaku", "2026-11-27", "JDIH PPATK")
    assert r["url"] == "https://jdih.ppatk.go.id/dokumen/detail/peraturan-ppatk-11-2026" and r["ringkasan"].startswith("Peraturan ini")


def test_kneks():
    d = {"id": 9, "title": "UU No. 19 Tahun 2008 tentang Surat Berharga Syariah Negara", "date": "2020-03-08T17:00:00.000Z",
         "file": ["https://cms.kneks.go.id/uploads/filesupload/a.pdf"], "content": "-", "is_publish": "on", "report_category_id": 5}
    r = kneks.to_record(d)
    assert (r["tanggal"], r["jenis"], r["ringkasan"]) == ("2020-03-09", "Regulasi", "")


def test_aaoifi():
    h = """<div class="entry-content"><table><tr><th></th></tr><tr>
    <td><a href="https://aaoifi.com/v?x=FAS1">Financial Accounting Standard (1) General Presentation and Disclosure</a></td>
    <td><a href="https://aaoifi.com/v?x=ar">معيار المحاسبة المالية 1</a></td></tr></table></div>"""
    r = aaoifi.parse_page(S(h), "Accounting Standards", "https://aaoifi.com/a")[0]
    assert (r["nomor"], r["url"]) == ("FAS 1", "https://aaoifi.com/v?x=FAS1") and "معيار" not in r["judul"]


def test_ojk_list_and_pager():
    h = """<form><input name="__VIEWSTATE" value="v"></form><table><tr><td>17 Tahun 2026</td><td>Rencana Bisnis Bank Umum
    <br>Peraturan OJK • Perbankan • 2026</td><td><a href="/id/regulasi/Pages/POJK-17-Tahun-2026.aspx">x</a></td></tr></table>
    <div id="x_DataPagerArticles"><span>1</span><a href="javascript:__doPostBack('pg$2','')">2</a></div>"""
    s = S(h)
    row = ojk.parse_list(s)[0]
    assert (row["jenis"], row["sektor"], row["url"]) == ("Peraturan OJK", "Perbankan", "https://ojk.go.id/id/regulasi/Pages/POJK-17-Tahun-2026.aspx")
    assert next_postback(s, "DataPager") == (1, "pg$2")
    assert ojk.to_record(row, {})["nomor"] == "POJK 17/2026"


def test_bi_list():
    h = """<div class="berita-item-ubaed"><a class="link-berita-item-sp-iru" href="/id/publikasi/peraturan/Pages/PADG_402026.aspx">
    Peraturan Anggota Dewan Gubernur Nomor 40 Tahun 2026 tentang Perubahan Kedelapan LTV</a>
    <p>3 Desember 2026</p><p>Peraturan Anggota Dewan Gubernur • Makroprudensial</p></div>"""
    r = bi.to_record(bi.parse_list(S(h))[0], {"status": "Berlaku"})
    assert (r["nomor"], r["tanggal"], r["sektor"], r["status"]) == ("PADG 40/2026", "2026-12-03", "Makroprudensial", "Berlaku")


def test_ojk_status():
    a = record(lembaga="OJK", nomor="POJK 10/2020", jenis="Peraturan OJK", judul="Lama")
    b = record(lembaga="OJK", nomor="POJK 5/2025", jenis="Peraturan OJK", judul="Baru",
               teks_cabut="Peraturan Otoritas Jasa Keuangan Nomor 10 Tahun 2020 dicabut dan dinyatakan tidak berlaku.")
    c = record(lembaga="OJK", nomor="POJK 6/2025", jenis="Peraturan OJK", judul="Perubahan atas POJK Nomor 5 Tahun 2025 tentang X")
    status_ojk.apply([a, b, c])
    assert (a["status"], a["status_oleh"]) == ("Dicabut", "POJK 5/2025")
    assert b["status"] == "Diubah" and c["status"] == "Tidak ada catatan pencabutan"


def test_peraturan_go_id():
    h = """<div class="row"><div class="col-md-12"><div class="strip grid"><div class="wrapper">
    <a class="float-right" href="/perlpnk/peraturan baznas">PERLPNK</a> <a class="wish_bt" href="/id/#">2025</a><hr>
    <p>Peraturan Badan Amil Zakat Nasional Nomor 2 Tahun 2025</p>
    <p><a href="/id/peraturan-baznas-no-2-tahun-2025" title="lihat detail">Pedoman Keprotokolan Badan Amil Zakat Nasional</a></p></div>
    <ul><li>Dokumen : <a href="/files/peraturan-baznas-no-2-tahun-2025.pdf"></a></li></ul></div></div></div>
    <ul class="pagination"><li><a href="/cari?x=1&amp;page=1">1</a></li><li><a href="/cari?x=1&amp;page=3">3</a></li></ul>"""
    s = S(h)
    row = peraturan_go_id.parse_list(s)[0]
    assert peraturan_go_id.last_page(s) == 3
    det = peraturan_go_id.parse_detail("<p>Ditetapkan Tanggal03 Oktober 2025 Pejabat StatusBerlaku Dokumen Tanggal Pengundangan09 Oktober 2025</p>")
    assert det == {"status": "Berlaku", "tanggal": "2025-10-09"}
    r = peraturan_go_id.to_record("BAZNAS", row, det)
    assert (r["nomor"], r["judul"], r["tahun"], r["pdf"]) == ("Perbaznas 2/2025", "Pedoman Keprotokolan Badan Amil Zakat Nasional", "2025",
                                                             "https://peraturan.go.id/files/peraturan-baznas-no-2-tahun-2025.pdf")
    assert r["url"] == "https://peraturan.go.id/id/peraturan-baznas-no-2-tahun-2025" and r["sumber_status"] == "peraturan.go.id"


def test_ifsb():
    h = """<section><div><h2>Guiding Principles for Effective Supervision of Shariah Governance</h2><p>Adopted:</p>
    <div class="elementor-button-wrapper"><a href="https://www.ifsb.org/wp-content/uploads/2025/07/IFSB-31-Guiding-Principles.pdf">ENGLISH</a></div>
    <div><a href="https://www.ifsb.org/wp-content/uploads/2025/07/IFSB-31-Arabic.pdf">ARABIC</a></div></div></section>"""
    rs = ifsb.parse_page(S(h), "Standard")
    assert len(rs) == 1 and (rs[0]["nomor"], rs[0]["tahun"]) == ("IFSB-31", "2025")
    assert rs[0]["judul"].startswith("Guiding Principles")


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f()
            print("ok", k)
