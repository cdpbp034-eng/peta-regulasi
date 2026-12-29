# Peta Regulasi

Dashboard regulasi keuangan dan syariah Indonesia dalam satu halaman: OJK, Bank Indonesia, DSN-MUI, Bappebti, PPATK, KNEKS, dan AAOIFI.

- **Halaman:** `docs/index.html`, ditayangkan GitHub Pages dari folder `docs/`.
- **Data:** `docs/data/regulasi.json` (semua regulasi) dan `docs/data/meta.json` (waktu dan hasil penarikan tiap sumber).
- **Robot:** `.github/workflows/update.yml` menjalankan `python -m scraper.run quick` setiap jam dan `full` setiap Minggu, lalu meng-commit data yang berubah.

## Yang diambil dari tiap sumber

| Lembaga | Sumber | Status | Ringkasan |
|---|---|---|---|
| OJK | ojk.go.id/id/regulasi | disimpulkan dari regulasi OJK lain | abstrak di halaman detail |
| BI | bi.go.id/id/publikasi/peraturan | dari situs BI | ringkasan di halaman detail |
| PPATK | API JDIH PPATK | dari JDIH | abstrak |
| DSN-MUI | dsnmui.or.id/kategori/fatwa | tidak tercantum | tidak ada (PDF di Google Drive) |
| Bappebti | bappebti.go.id/{pbk,srg,pl}/… | tidak tercantum | judul "Tentang" |
| KNEKS | e-Pustaka (Regulasi, Roadmap/Masterplan) | tidak tercantum | deskripsi bila ada |
| AAOIFI | daftar standar yang terbit | tidak tercantum | tidak ada, isi standar berbayar |

Kalau satu situs gagal, data lamanya tetap dipakai dan galatnya tercatat di `meta.json` serta di tabel "Sumber dan pembaruan terakhir" pada halaman.

## Menjalankan sendiri

```bash
pip install -r requirements.txt
python tests/test_parsers.py
python -m scraper.run quick          # atau: full
python -m scraper.run full PPATK,KNEKS   # hanya sumber tertentu
```

## Sumber tambahan

| Lembaga | Sumber | Status |
|---|---|---|
| LPS, BAZNAS, BWI, BPJPH | peraturan.go.id (Ditjen PP), semua peraturan lembaga | Resmi dari peraturan.go.id |
| Kemenag | peraturan.go.id, semua Permenag sejak 2013 | Resmi dari peraturan.go.id |
| Kemenkeu | peraturan.go.id, semua PMK sejak 2013 | Resmi dari peraturan.go.id |
| IFSB | ifsb.org, standar dan technical notes (PDF bahasa Inggris) | Tidak tercantum |

BEI tidak dimasukkan: idx.co.id menolak akses otomatis (tantangan Cloudflare).

## Robot di komputer lokal

peraturan.go.id, ifsb.org, dan KNEKS menolak koneksi dari server GitHub, jadi delapan sumber itu (LPS, BAZNAS, BWI, BPJPH, Kemenag, Kemenkeu, IFSB, KNEKS) ditarik oleh `lokal/perbarui.ps1` dari komputer Windows di Indonesia lewat Task Scheduler. Skrip ini menarik halaman terbaru tiap kali jalan dan menarik ulang semuanya (termasuk perubahan status) sekali seminggu. Server GitHub tetap menarik OJK, BI, DSN-MUI, Bappebti, PPATK, dan AAOIFI tiap jam.
