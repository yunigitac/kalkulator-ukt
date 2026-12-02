import base64
import calendar
import html
import io
import math
import os
import re
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pandas as pd
import plotly.express as px
import streamlit as st


def format_rupiah(value):
    return f"Rp{value:,.0f}".replace(",", ".")


def bulatkan_atas(nilai):
    """Bulatkan KE ATAS ke angka yang enak dibaca (selalu >= nilai asli, jadi aman)."""
    if nilai < 20_000:
        langkah = 1_000
    elif nilai < 100_000:
        langkah = 5_000
    elif nilai < 1_000_000:
        langkah = 50_000
    else:
        langkah = 100_000
    return math.ceil(nilai / langkah) * langkah


# Ikon dari Canva: simpan sebagai assets/icon.png
FOLDER = os.path.dirname(os.path.abspath(__file__))
FILE_IKON = os.path.join(FOLDER, "assets", "icon.png")


def cek_png(path):
    """True hanya kalau file ada dan isinya benar-benar PNG."""
    if not os.path.isfile(path):
        return False
    with open(path, "rb") as f:
        return f.read(8) == b"\x89PNG\r\n\x1a\n"


ADA_IKON = cek_png(FILE_IKON)

st.set_page_config(
    page_title="UKTRACK",
    page_icon=FILE_IKON if ADA_IKON else "🎓",
    layout="centered"
)


# ---------------------------------------------------------------------------
# Akses premium: login Google + daftar email premium (disimpan di Secrets)
# Format di Secrets: "email@gmail.com|2027-06-30" (tanggal berakhir, tahun-bulan-tanggal)
# Tanpa "|tanggal" berarti akses tidak pernah kedaluwarsa.
# ---------------------------------------------------------------------------
def baca_secret(kunci, bawaan=None):
    """Baca Streamlit Secrets dengan aman (tidak error kalau belum ada)."""
    try:
        return st.secrets[kunci]
    except Exception:
        return bawaan


def baca_premium():
    """Hasil: {email: tanggal_berakhir_teks}. Tanggal kosong = tanpa batas."""
    hasil = {}
    for item in (baca_secret("premium_emails", []) or []):
        email, _, batas = str(item).partition("|")
        email = email.strip().lower()
        if email:
            hasil[email] = batas.strip()
    return hasil


PREMIUM = baca_premium()
AUTH_SIAP = baca_secret("auth") is not None  # True kalau bagian [auth] sudah diisi
LINK_BELI = baca_secret("link_beli", "https://lynk.id/namakamu")


def email_login():
    """Email Google pengguna yang sedang login, atau '' kalau belum login."""
    if not AUTH_SIAP:
        return ""
    try:
        if st.user.is_logged_in:
            return str(getattr(st.user, "email", "") or "").strip().lower()
    except Exception:
        pass
    return ""


def status_premium():
    """True kalau login Google, email terdaftar, dan belum lewat tanggal berakhir."""
    email = email_login()
    if not email or email not in PREMIUM:
        return False
    batas = PREMIUM[email]
    if not batas:
        return True
    try:
        return waktu_pengguna().date() <= date.fromisoformat(batas)
    except ValueError:
        return False  # format tanggal salah di Secrets: anggap tidak aktif


# ---------------------------------------------------------------------------
# Tema (terang / gelap) ikut device lewat CSS prefers-color-scheme
# ---------------------------------------------------------------------------
FONT_SISTEM = ('system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, '
               '"SamsungOne", "Helvetica Neue", Arial, sans-serif')
FONT_GRAFIK = "system-ui, -apple-system, Segoe UI, Roboto, Arial, sans-serif"

TEMA_TERANG = {
    "bg": "#F2F2F5", "card": "#FFFFFF", "text": "#111111", "muted": "#5F6368",
    "field": "#F2F2F5", "bar": "#E4E6EB", "accent": "#0072DE",
    "info-bg": "#E5F1FD", "info-text": "#0A3D73", "shadow": "rgba(0,0,0,0.06)",
    "brand": "#1A73E8", "brand-text": "#0B57C4",
    "brand-soft": "rgba(26,115,232,0.10)", "brand-line": "rgba(26,115,232,0.45)",
}
TEMA_GELAP = {
    "bg": "#0F1115", "card": "#1B1E24", "text": "#F2F3F5", "muted": "#A9AFB8",
    "field": "#2A2E36", "bar": "#363B45", "accent": "#4DA3FF",
    "info-bg": "#13304F", "info-text": "#D6E9FF", "shadow": "rgba(0,0,0,0.45)",
    "brand": "#4DA3FF", "brand-text": "#8CC4FF",
    "brand-soft": "rgba(77,163,255,0.16)", "brand-line": "rgba(77,163,255,0.55)",
}


def aturan_var(palet):
    isi = "".join(f"--{k}:{v};" for k, v in palet.items())
    return f":root{{{isi}}}"


# Murni ikut mode device (terang/gelap). Tidak ada pemaksaan dari Python,
# jadi tema tidak bisa "loncat" saat halaman rerun waktu mengetik.
st.markdown(
    "<style>"
    f":root{{--font:{FONT_SISTEM};color-scheme:light dark;}}"
    f"{aturan_var(TEMA_TERANG)}"
    f"@media (prefers-color-scheme: dark){{{aturan_var(TEMA_GELAP)}}}"
    "</style>",
    unsafe_allow_html=True,
)


def warna_grafik():
    # Warna netral yang terbaca di terang maupun gelap.
    # Warna teks grafik diatur lewat CSS (var(--text)) supaya ikut device.
    return dict(selesai="#2F8CF0", sisa="#9AA3AF", garis="rgba(0,0,0,0)", teks="#8A8F98")


def waktu_pengguna():
    """Jam sesuai zona waktu browser. Cadangan: selisih UTC browser, lalu WIB."""
    try:
        tz = st.context.timezone
        if tz:
            return datetime.now(ZoneInfo(tz))
    except Exception:
        pass
    try:
        selisih = st.context.timezone_offset  # menit, gaya JavaScript (WIB = -420)
        return datetime.now(timezone(timedelta(minutes=-selisih)))
    except Exception:
        return datetime.now(ZoneInfo("Asia/Jakarta"))


def sapaan(jam):
    if 4 <= jam < 11:
        return "Selamat pagi"
    if 11 <= jam < 15:
        return "Selamat siang"
    if 15 <= jam < 18:
        return "Selamat sore"
    return "Selamat malam"


def bersihkan_nama():
    """Dipanggil saat kolom nama berubah: hanya huruf dan spasi yang dipertahankan."""
    asli = " ".join(st.session_state.get("nama", "").split())
    bersih = " ".join("".join(c for c in asli if c.isalpha() or c == " ").split())
    st.session_state["nama"] = bersih
    st.session_state["nama_ditolak"] = bersih != asli


def baca_angka(teks):
    """Hasil: (angka, pesan_galat). Titik dianggap pemisah ribuan."""
    bersih = teks.strip().replace(".", "").replace(" ", "")
    if not bersih:
        return None, "wajib diisi"
    if not re.fullmatch(r"[0-9]+", bersih):
        return None, "hanya boleh berisi angka"
    return int(bersih), None


def buat_pdf(baris):
    """Membuat PDF satu halaman tanpa library tambahan."""
    data_pdf = dict(baris)
    hitam, abu = "0.07 0.07 0.07", "0.45 0.45 0.47"
    gambar = []

    def tulis(x, y, ukuran, teks, tebal=False, warna=hitam):
        teks = teks.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        font = "F2" if tebal else "F1"
        gambar.append(f"BT /{font} {ukuran} Tf {warna} rg {x} {y} Td ({teks}) Tj ET")

    def kotak(x, y, lebar, tinggi, r, warna):
        k = r * 0.45  # lengkungan sudut
        kanan, atas = x + lebar, y + tinggi
        gambar.append(
            f"{warna} rg {x + r} {y} m {kanan - r} {y} l "
            f"{kanan - k} {y} {kanan} {y + k} {kanan} {y + r} c {kanan} {atas - r} l "
            f"{kanan} {atas - k} {kanan - k} {atas} {kanan - r} {atas} c {x + r} {atas} l "
            f"{x + k} {atas} {x} {atas - k} {x} {atas - r} c {x} {y + r} l "
            f"{x} {y + k} {x + k} {y} {x + r} {y} c f"
        )

    kartu_abu = "0.955 0.955 0.962"

    # Judul
    tulis(48, 780, 22, "UKTRACK", True)
    tulis(48, 762, 10, "Lebih terencana, lebih tenang.", warna=abu)
    tulis(48, 718, 12, "Ringkasan kesiapan UKT", warna=abu)
    nama_pdf = data_pdf["Nama"]
    tulis(48, 694, 20, "Milik kamu" if nama_pdf == "-" else nama_pdf, True)

    # Kartu utama
    kotak(48, 540, 499, 128, 18, kartu_abu)
    tulis(72, 638, 11, "Kekurangan dana", warna=abu)
    tulis(72, 603, 30, data_pdf["Kekurangan Dana"], True)
    persen = float(data_pdf["Kesiapan"].rstrip("%"))
    kotak(72, 575, 451, 8, 4, "0.85 0.85 0.87")
    if persen > 0:
        kotak(72, 575, round(max(8, 451 * persen / 100), 2), 8, 4, hitam)
    tulis(72, 555, 10, f"{data_pdf['Kesiapan']} terkumpul  -  {data_pdf['Level Kesiapan']}",
          warna=abu)

    # Kartu rincian, dua kolom
    rincian = ["Nominal UKT", "Dana UKT Saat Ini", "Alokasi Tabungan Bulanan", "Batas Bayar"]
    for i, label in enumerate(rincian):
        x = 48 + (i % 2) * 255.5
        y = 448 - (i // 2) * 84
        kotak(x, y, 243.5, 72, 14, kartu_abu)
        tulis(x + 18, y + 46, 10, label, warna=abu)
        tulis(x + 18, y + 22, 15, data_pdf[label], True)

    tulis(48, 48, 9, "Proyek Kelompok Mata Kuliah Kewirausahaan Digital", warna=abu)
    data = "\n".join(gambar).encode("cp1252", errors="replace")

    huruf = b"<< /Type /Font /Subtype /Type1 /Encoding /WinAnsiEncoding /BaseFont /"
    objek = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
        b"/Resources << /Font << /F1 4 0 R /F2 5 0 R >> >> /Contents 6 0 R >>",
        huruf + b"Helvetica >>",
        huruf + b"Helvetica-Bold >>",
        b"<< /Length %d >>\nstream\n" % len(data) + data + b"\nendstream",
    ]
    pdf = bytearray(b"%PDF-1.4\n")
    posisi = []
    for nomor, badan in enumerate(objek, 1):
        posisi.append(len(pdf))
        pdf += b"%d 0 obj\n" % nomor + badan + b"\nendobj\n"
    awal_xref = len(pdf)
    pdf += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objek) + 1)
    for p in posisi:
        pdf += b"%010d 00000 n \n" % p
    pdf += b"trailer\n<< /Size %d /Root 1 0 R >>\n" % (len(objek) + 1)
    pdf += b"startxref\n%d\n%%%%EOF" % awal_xref
    return bytes(pdf)


# ---------------------------------------------------------------------------
# FITUR PREMIUM: Smart Saving Plan, Laporan Orang Tua (PDF), Pengingat (.ics)
# ---------------------------------------------------------------------------
def tambah_bulan(tgl, n):
    """Tambah n bulan ke sebuah tanggal (hari disesuaikan kalau bulan tujuan lebih pendek)."""
    indeks = tgl.month - 1 + n
    tahun = tgl.year + indeks // 12
    bulan = indeks % 12 + 1
    hari = min(tgl.day, calendar.monthrange(tahun, bulan)[1])
    return date(tahun, bulan, hari)


def susun_rencana(ukt, dana_awal, kekurangan, dana_bulanan, hari_ini, deadline):
    """
    Jadwal nabung per bulan.
    Hasil: (daftar_baris, setoran_per_bulan, disesuaikan).
    - Alokasi bulanan user dipakai kalau cukup untuk keburu sebelum batas bayar.
    - Kalau tidak cukup, setoran dinaikkan (dibulatkan ke atas) supaya keburu.
    - Bulan terakhir hanya menyetor sisa kekurangan.
    """
    if kekurangan <= 0:
        return [], 0, False

    sisa_hari = (deadline - hari_ini).days
    bulan_maks = max(1, sisa_hari // 30)  # sama dengan aturan di kartu Sisa Waktu
    if dana_bulanan > 0 and math.ceil(kekurangan / dana_bulanan) <= bulan_maks:
        per_bulan, disesuaikan = dana_bulanan, False
    else:
        per_bulan = bulatkan_atas(math.ceil(kekurangan / bulan_maks))
        disesuaikan = True

    baris, terkumpul, sisa, i = [], dana_awal, kekurangan, 0
    while sisa > 0:
        i += 1
        setor = min(per_bulan, sisa)
        terkumpul += setor
        sisa -= setor
        baris.append({
            "bulan": i,
            "tanggal": min(tambah_bulan(hari_ini, i), deadline),  # tidak lewat batas bayar
            "setor": setor,
            "terkumpul": terkumpul,
            "sisa": sisa,
            "persen": min(terkumpul / ukt * 100, 100),
        })
    return baris, per_bulan, disesuaikan


def buat_ics(jadwal, deadline, sekarang):
    """File kalender (.ics): pengingat nabung tiap bulan + pengingat batas bayar."""
    def esc(t):
        return t.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")

    def lipat(b):  # aturan iCalendar: maksimal 75 karakter per baris
        if len(b) <= 73:
            return [b]
        bagian, sisa = [b[:73]], b[73:]
        while sisa:
            bagian.append(" " + sisa[:72])
            sisa = sisa[72:]
        return bagian

    stempel = sekarang.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    baris = ["BEGIN:VCALENDAR", "VERSION:2.0",
             "PRODID:-//UKTRACK//Pengingat Nabung UKT//ID",
             "CALSCALE:GREGORIAN", "METHOD:PUBLISH"]

    for r in jadwal:
        tgl = r["tanggal"].strftime("%Y%m%d")
        baris += [
            "BEGIN:VEVENT",
            f"UID:uktrack-bulan{r['bulan']}-{tgl}@uktrack",
            f"DTSTAMP:{stempel}",
            f"DTSTART:{tgl}T090000",
            f"DTEND:{tgl}T093000",
            "SUMMARY:" + esc(f"Nabung UKT bulan ke-{r['bulan']}: {format_rupiah(r['setor'])}"),
            "DESCRIPTION:" + esc(f"Sisihkan {format_rupiah(r['setor'])} untuk UKT. "
                                 f"Sisa kekurangan setelah setoran ini: {format_rupiah(r['sisa'])}."),
            "BEGIN:VALARM", "ACTION:DISPLAY", "DESCRIPTION:Pengingat nabung UKT",
            "TRIGGER:PT0S", "END:VALARM",
            "END:VEVENT",
        ]

    tgl_bayar = deadline.strftime("%Y%m%d")
    tgl_besok = (deadline + timedelta(days=1)).strftime("%Y%m%d")
    baris += [
        "BEGIN:VEVENT",
        f"UID:uktrack-batas-bayar-{tgl_bayar}@uktrack",
        f"DTSTAMP:{stempel}",
        f"DTSTART;VALUE=DATE:{tgl_bayar}",
        f"DTEND;VALUE=DATE:{tgl_besok}",
        "SUMMARY:Batas bayar UKT",
        "DESCRIPTION:" + esc("Hari ini batas pembayaran UKT. Pastikan dana sudah siap."),
        "BEGIN:VALARM", "ACTION:DISPLAY", "DESCRIPTION:Batas bayar UKT 7 hari lagi",
        "TRIGGER:-P7D", "END:VALARM",
        "BEGIN:VALARM", "ACTION:DISPLAY", "DESCRIPTION:Batas bayar UKT besok",
        "TRIGGER:-PT15H", "END:VALARM",
        "END:VEVENT",
        "END:VCALENDAR",
    ]

    teks = []
    for b in baris:
        teks += lipat(b)
    return ("\r\n".join(teks) + "\r\n").encode("utf-8")


def buat_pdf_laporan(info, jadwal):
    """Laporan PDF untuk orang tua/wali: ringkasan + tabel jadwal (bisa lebih dari 1 halaman)."""
    hitam, abu = "0.07 0.07 0.07", "0.45 0.45 0.47"
    abu_kartu, abu_garis = "0.955 0.955 0.962", "0.85 0.85 0.87"
    halaman = []

    def tulis(h, x, y, ukuran, teks, tebal=False, warna=hitam):
        teks = teks.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        font = "F2" if tebal else "F1"
        h.append(f"BT /{font} {ukuran} Tf {warna} rg {x} {y} Td ({teks}) Tj ET")

    def kotak(h, x, y, lebar, tinggi, r, warna):
        k = r * 0.45
        kanan, atas = x + lebar, y + tinggi
        h.append(
            f"{warna} rg {x + r} {y} m {kanan - r} {y} l "
            f"{kanan - k} {y} {kanan} {y + k} {kanan} {y + r} c {kanan} {atas - r} l "
            f"{kanan} {atas - k} {kanan - k} {atas} {kanan - r} {atas} c {x + r} {atas} l "
            f"{x + k} {atas} {x} {atas - k} {x} {atas - r} c {x} {y + r} l "
            f"{x} {y + k} {x + k} {y} {x + r} {y} c f"
        )

    kolom_x = [60, 130, 225, 345, 455]
    kolom_judul = ["Bulan", "Tanggal", "Setoran", "Total Terkumpul", "Sisa Kekurangan"]

    def kepala_tabel(h, y):
        for x, label in zip(kolom_x, kolom_judul):
            tulis(h, x, y, 9, label, True, abu)
        kotak(h, 48, y - 7, 499, 1, 0.4, abu_garis)

    # ----- Halaman 1: judul + ringkasan -----
    h = []
    halaman.append(h)
    tulis(h, 48, 792, 22, "UKTRACK", True)
    tulis(h, 48, 774, 10, "Laporan Rencana Tabungan UKT", warna=abu)
    tulis(h, 48, 742, 10, "Mahasiswa", warna=abu)
    tulis(h, 48, 722, 18, info["nama"], True)
    tulis(h, 48, 704, 9, f"Dibuat pada {info['tanggal_buat']}", warna=abu)

    kartu = [
        ("Nominal UKT", info["ukt"]),
        ("Dana Saat Ini", info["dana_saat_ini"]),
        ("Kekurangan Dana", info["kekurangan"]),
        ("Batas Bayar", info["batas_bayar"]),
        ("Setoran per Bulan", info["setoran"]),
        ("Kesiapan Saat Ini", info["kesiapan"]),
    ]
    for i, (label, nilai) in enumerate(kartu):
        x = 48 + (i % 2) * 255.5
        y = 630 - (i // 2) * 64
        kotak(h, x, y, 243.5, 54, 14, abu_kartu)
        tulis(h, x + 18, y + 34, 9, label, warna=abu)
        tulis(h, x + 18, y + 13, 14, nilai, True)

    kotak(h, 48, 436, 499, 48, 14, abu_kartu)
    tulis(h, 66, 466, 11, info["status"], True)
    tulis(h, 66, 448, 9, info["keterangan"], warna=abu)

    tulis(h, 48, 412, 13, "Jadwal Menabung per Bulan", True)

    if not jadwal:
        tulis(h, 48, 390, 10, "Dana UKT sudah cukup, tidak perlu jadwal menabung.", warna=abu)
    else:
        kepala_tabel(h, 388)
        y = 366
        for idx, r in enumerate(jadwal):
            if y < 80:  # halaman penuh, lanjut ke halaman berikutnya
                h = []
                halaman.append(h)
                tulis(h, 48, 790, 13, "Jadwal Menabung per Bulan (lanjutan)", True)
                kepala_tabel(h, 762)
                y = 740
            if idx % 2 == 0:
                kotak(h, 48, y - 5, 499, 18, 4, abu_kartu)
            nilai = [
                f"Bulan {r['bulan']}",
                r["tanggal"].strftime("%d/%m/%Y"),
                format_rupiah(r["setor"]),
                format_rupiah(r["terkumpul"]),
                format_rupiah(r["sisa"]),
            ]
            for x, teks in zip(kolom_x, nilai):
                tulis(h, x, y, 10, teks)
            y -= 20

    # ----- Footer tiap halaman -----
    total = len(halaman)
    for no, h in enumerate(halaman, 1):
        tulis(h, 48, 48, 8, "Perkiraan berdasarkan data yang diisi. "
                            "Aturan UKT tiap kampus dapat berbeda.", warna=abu)
        tulis(h, 500, 48, 8, f"Hal. {no}/{total}", warna=abu)

    # ----- Rakit file PDF -----
    huruf = b"<< /Type /Font /Subtype /Type1 /Encoding /WinAnsiEncoding /BaseFont /"
    kids = " ".join(f"{5 + 2 * i} 0 R" for i in range(total)).encode()
    objek = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [" + kids + b"] /Count %d >>" % total,
        huruf + b"Helvetica >>",
        huruf + b"Helvetica-Bold >>",
    ]
    for i, h in enumerate(halaman):
        isi = "\n".join(h).encode("cp1252", errors="replace")
        objek.append(
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            b"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents %d 0 R >>"
            % (6 + 2 * i))
        objek.append(b"<< /Length %d >>\nstream\n" % len(isi) + isi + b"\nendstream")

    pdf = bytearray(b"%PDF-1.4\n")
    posisi = []
    for nomor, badan in enumerate(objek, 1):
        posisi.append(len(pdf))
        pdf += b"%d 0 obj\n" % nomor + badan + b"\nendobj\n"
    awal_xref = len(pdf)
    pdf += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objek) + 1)
    for p in posisi:
        pdf += b"%010d 00000 n \n" % p
    pdf += b"trailer\n<< /Size %d /Root 1 0 R >>\n" % (len(objek) + 1)
    pdf += b"startxref\n%d\n%%%%EOF" % awal_xref
    return bytes(pdf)


st.markdown("""
<style>
/* Font ikut sistem perangkat (iOS, Android, Windows, dll). */
html, body, .stApp, h1, h2, h3, p, li, label, input, button, textarea,
[data-testid="stCaptionContainer"], .kartu, .nama-app, .slogan, .halo, .catatan {
    font-family: var(--font) !important;
}

[data-testid="stAppViewContainer"], .stApp { background: var(--bg); color: var(--text); }
[data-testid="stHeader"] { background: transparent; }

/* Warna teks bawaan Streamlit mengikuti tema */
.stApp h1, .stApp h2, .stApp h3, .stApp p, .stApp li, .stApp label { color: var(--text); }
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p { color: var(--muted); }
[data-testid="stAlert"] p, [data-testid="stAlert"] li { color: inherit; }
.stApp hr { border-color: var(--bar) !important; background-color: var(--bar) !important; }

/* Judul: satu sumbu tengah, jarak antar elemen seragam lewat gap */
.judul {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 12px;
    width: 100%;
    box-sizing: border-box;
    text-align: center;
    padding: 24px 0 8px;
}
.judul img {
    display: block;
    width: 170px;
    max-width: 100%;
    height: auto;
    margin: 0;
}
.judul .nama-app {
    display: inline-block;
    position: relative;
    overflow: hidden;
    margin: 0;
    padding: 0;
    font-size: 40px;
    font-weight: 800;
    letter-spacing: 2px;
    color: var(--text);
}
/* "Atap": garis strip huruf T (bentuk tetap, warna ikut huruf = light/dark) */
.judul .nama-app .atap {
    display: block;
    height: 0.16em;
    margin-bottom: 0.05em;
    border-radius: 0.08em;
    background: var(--text);
}
.judul .nama-app .huruf {
    display: block;
    line-height: 0.9;
    margin-right: -2px;
    white-space: nowrap;
}
/* Batang huruf T (bentuk tetap, warna ikut huruf = light/dark) */
.judul .nama-app .t {
    display: inline-block;
    position: relative;
    width: 0.17em;
    height: 0.72em;
    margin: 0 0.06em;
    background: var(--text);
}
.judul .nama-app .t::before {
    content: "";
    position: absolute;
    left: 0;
    right: 0;
    bottom: 100%;
    height: 0.5em;
    background: var(--text);
}

/* Slogan: bentuk oval dan garis tepi tetap, hanya warna font + latar ikut light/dark */
.judul .slogan {
    display: inline-block;
    margin: 0;
    padding: 8px 20px;
    border-radius: 999px;
    font-size: 15px;
    font-weight: 600;
    color: var(--text);
    background: var(--card);
    border: 1.5px solid var(--brand-line);
}

/* Sapaan: lebih besar dan tebal, dikasih jarak dari slogan */
.halo {
    margin: 12px 0 0;
    padding: 0;
    font-size: 20px;
    font-weight: 700;
    color: var(--text);
}
.catatan {
    text-align: center;
    color: var(--muted);
    font-size: 13px;
    margin: 6px 0 4px;
}

/* Kartu, form, expander */
div[data-testid="stForm"], div[data-testid="stExpander"] details, .kartu {
    background: var(--card);
    border: none;
    border-radius: 26px;
}
div[data-testid="stExpander"] details { overflow: hidden; }
div[data-testid="stExpander"] summary { color: var(--text); }
div[data-testid="stForm"] { padding: 22px; }

/* ===== EXPANDER: semua state (tutup, buka, hover, fokus, ditekan) ikut tema device ===== */
div[data-testid="stExpander"],
div[data-testid="stExpander"] details,
div[data-testid="stExpander"] details[open],
div[data-testid="stExpander"] summary,
div[data-testid="stExpander"] summary:hover,
div[data-testid="stExpander"] summary:focus,
div[data-testid="stExpander"] summary:focus-visible,
div[data-testid="stExpander"] summary:active,
div[data-testid="stExpanderDetails"] {
    background: var(--card) !important;
    color: var(--text) !important;
    border: none !important;
    box-shadow: none !important;
    outline: none !important;
}
div[data-testid="stExpander"] summary:hover,
div[data-testid="stExpander"] summary:active {
    background: var(--field) !important;
}
div[data-testid="stExpander"] summary p,
div[data-testid="stExpander"] summary span,
div[data-testid="stExpander"] summary div,
div[data-testid="stExpanderDetails"] p,
div[data-testid="stExpanderDetails"] li,
div[data-testid="stExpanderDetails"] span {
    color: var(--text) !important;
}
div[data-testid="stExpander"] summary svg,
div[data-testid="stExpander"] summary svg path {
    color: var(--text) !important;
    fill: var(--text) !important;
}

/* ===== POPUP KALENDER + DROPDOWN: semua lapisan ikut tema device ===== */
/* Popup dirender di luar .stApp, tapi variabel :root tetap berlaku. */
div[data-baseweb="popover"],
div[data-baseweb="popover"] > div,
div[data-baseweb="popover"] div[data-baseweb="calendar"],
div[data-baseweb="popover"] ul,
div[data-baseweb="popover"] [data-baseweb="menu"] {
    background: var(--card) !important;
    color: var(--text) !important;
    color-scheme: light dark;
}
div[data-baseweb="popover"] > div {
    border-radius: 18px !important;
    box-shadow: 0 8px 30px var(--shadow) !important;
}
/* Semua elemen di dalam kalender: latar transparan, teks pakai warna tema */
div[data-baseweb="popover"] div[data-baseweb="calendar"] *,
div[data-baseweb="popover"] ul *,
div[data-baseweb="popover"] li {
    background-color: transparent !important;
    color: var(--text) !important;
    border-color: transparent !important;
}
div[data-baseweb="popover"] svg,
div[data-baseweb="popover"] svg path {
    fill: var(--text) !important;
    color: var(--text) !important;
}
/* Hari di luar bulan / nonaktif dibuat redup */
div[data-baseweb="popover"] div[data-baseweb="calendar"] [aria-disabled="true"],
div[data-baseweb="popover"] div[data-baseweb="calendar"] [aria-disabled="true"] * {
    color: var(--muted) !important;
    opacity: 0.55;
}
/* Hover / fokus tanggal dan item dropdown */
div[data-baseweb="popover"] div[data-baseweb="calendar"] [role="gridcell"]:hover,
div[data-baseweb="popover"] div[data-baseweb="calendar"] [role="button"]:hover,
div[data-baseweb="popover"] li:hover,
div[data-baseweb="popover"] li[aria-selected="true"] {
    background-color: var(--field) !important;
    border-radius: 10px;
}
/* Tanggal yang dipilih */
div[data-baseweb="popover"] div[data-baseweb="calendar"] [aria-selected="true"] {
    background-color: var(--accent) !important;
    border-radius: 50% !important;
}
div[data-baseweb="popover"] div[data-baseweb="calendar"] [aria-selected="true"],
div[data-baseweb="popover"] div[data-baseweb="calendar"] [aria-selected="true"] * {
    color: #FFFFFF !important;
}

/* Kolom isian */
div[data-testid="stTextInput"] div[data-baseweb="input"],
div[data-testid="stDateInput"] div[data-baseweb="input"] {
    background: var(--field);
    border: 2px solid transparent;
    border-radius: 18px;
    overflow: hidden;
}
div[data-testid="stTextInput"] div[data-baseweb="input"]:focus-within,
div[data-testid="stDateInput"] div[data-baseweb="input"]:focus-within {
    border-color: var(--accent);
}
div[data-testid="stTextInput"] div[data-baseweb="base-input"],
div[data-testid="stDateInput"] div[data-baseweb="base-input"],
div[data-testid="stTextInput"] input,
div[data-testid="stDateInput"] input {
    background: transparent;
    color: var(--text);
    -webkit-text-fill-color: var(--text);
    caret-color: var(--accent);
}
div[data-testid="stTextInput"] input::placeholder,
div[data-testid="stDateInput"] input::placeholder {
    color: var(--muted) !important;
    -webkit-text-fill-color: var(--muted);
    opacity: 0.75;
}
[data-testid="InputInstructions"] { display: none; }

/* Kolom nama */
.st-key-nama label,
.st-key-nama [data-testid="stWidgetLabel"] {
    width: 100%;
    display: flex;
    justify-content: center;
}
.st-key-nama label p,
.st-key-nama [data-testid="stWidgetLabel"] p {
    width: 100%;
    text-align: center;
}
.st-key-nama div[data-testid="stTextInput"] div[data-baseweb="input"] {
    background: var(--card);
    height: 54px;
    border-radius: 27px;
    box-shadow: 0 2px 10px var(--shadow);
}
.st-key-nama input { text-align: center; font-size: 17px; }

/* Tombol */
div[data-testid="stFormSubmitButton"] button,
div[data-testid="stDownloadButton"] button {
    width: 100%;
    height: 50px;
    border: none;
    border-radius: 25px;
    background: #0072DE;
}
div[data-testid="stFormSubmitButton"] button p,
div[data-testid="stDownloadButton"] button p { color: #FFFFFF; font-weight: 600; }

.grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-bottom: 12px; }
.kartu { padding: 18px 20px; color: var(--muted); font-size: 14px; margin-bottom: 12px; }
.grid .kartu { margin: 0; }
.kartu b { display: block; color: var(--text); font-size: 22px; margin-top: 4px; overflow-wrap: anywhere; }
.bar { background: var(--bar); border-radius: 99px; height: 14px; margin-top: 12px; }
.isi { background: var(--accent); border-radius: 99px; height: 14px; }
.kartu.biru { background: var(--info-bg); color: var(--info-text); }
.kartu.biru b { color: var(--info-text); }
.kartu.merah { background: #FDE8E8; color: #7A1C1C; }
.kartu.merah b { color: #7A1C1C; }
@media (prefers-color-scheme: dark) {
    .kartu.merah { background: #4A1B1B; color: #FFD9D9; }
    .kartu.merah b { color: #FFD9D9; }
}

/* Teks grafik donat ikut light/dark device */
.js-plotly-plot .annotation-text,
.js-plotly-plot .legendtext { fill: var(--text) !important; }

/* Tombol tetap solid, transparan hanya saat ditekan */
div[data-testid="stFormSubmitButton"] button:hover,
div[data-testid="stFormSubmitButton"] button:focus,
div[data-testid="stFormSubmitButton"] button:focus-visible,
div[data-testid="stDownloadButton"] button:hover,
div[data-testid="stDownloadButton"] button:focus,
div[data-testid="stDownloadButton"] button:focus-visible {
    background: #0072DE !important;
    color: #FFFFFF !important;
    opacity: 1;
}
div[data-testid="stFormSubmitButton"] button:active,
div[data-testid="stDownloadButton"] button:active {
    background: #0072DE !important;
    opacity: 0.7;
}
/* Hilangkan efek pudar saat halaman memuat ulang */
[data-stale="true"] { opacity: 1 !important; }
</style>
""", unsafe_allow_html=True)

sekarang = waktu_pengguna()
nama = st.session_state.get("nama", "").strip()


def png_terpangkas(path):
    """Buang ruang kosong di sekeliling logo supaya jaraknya ke judul rapat."""
    try:
        from PIL import Image, ImageChops
        gambar = Image.open(path).convert("RGBA")
        kotak = gambar.getchannel("A").getbbox()
        if kotak is None or kotak == (0, 0) + gambar.size:
            # Latar tidak transparan: pangkas berdasarkan warna sudut
            latar = Image.new("RGBA", gambar.size, gambar.getpixel((0, 0)))
            kotak = ImageChops.difference(gambar, latar).getbbox()
        if kotak:
            gambar = gambar.crop(kotak)
        buf = io.BytesIO()
        gambar.save(buf, format="PNG")
        return buf.getvalue()
    except Exception:
        with open(path, "rb") as f:
            return f.read()


if ADA_IKON:
    kode = base64.b64encode(png_terpangkas(FILE_IKON)).decode()
    ikon = f'<img src="data:image/png;base64,{kode}" width="180">'
else:
    ikon = '<div style="font-size:48px">🎓</div>'

halo = sapaan(sekarang.hour) + (f", {html.escape(nama)}" if nama else "")

st.markdown(f"""
<div class="judul">
{ikon}
<div class="nama-app" role="img" aria-label="UKTRACK"><span class="atap"></span><span class="huruf">UK<span class="t"></span>RACK</span></div>
<div class="slogan">Lebih terencana, lebih tenang.</div>
<div class="halo">{halo} 👋</div>
</div>
""", unsafe_allow_html=True)

st.text_input("Siapa nama kamu?", key="nama", placeholder="🙂 Tulis nama panggilan",
              max_chars=30, on_change=bersihkan_nama)
if st.session_state.get("nama_ditolak"):
    st.markdown('<div class="catatan">Nama hanya boleh berisi huruf ya 🙂</div>',
                unsafe_allow_html=True)

# Login Google (opsional, hanya perlu untuk Premium). Ditaruh di atas form karena
# login memuat ulang halaman, jadi isian form akan hilang kalau login belakangan.
if AUTH_SIAP:
    if not st.user.is_logged_in:
        st.button("🔐 Masuk dengan Google (untuk Premium)", on_click=st.login,
                  args=["google"], use_container_width=True)
    else:
        st.caption(f"Masuk sebagai {email_login()}")
        st.button("Keluar", on_click=st.logout)

with st.form("data_ukt"):
    ukt_txt = st.text_input("💳 Nominal UKT (Rp)", placeholder="Contoh: 5.000.000",
                            max_chars=15)
    tabungan_txt = st.text_input("💰 Dana Saat Ini yang Disiapkan untuk UKT (Rp)",
                                 placeholder="Contoh: 2.000.000", max_chars=15)
    st.caption("Isi hanya uang yang memang dialokasikan untuk UKT, "
               "tidak termasuk uang untuk kebutuhan sehari-hari.")
    dana_txt = st.text_input("🗓️ Alokasi Tabungan Bulanan (Rp)",
                             placeholder="Contoh: 500.000", max_chars=15)
    st.caption("Masukkan nominal dana yang dapat disisihkan setiap bulan "
               "untuk pembayaran UKT.")
    deadline = st.date_input("📅 Batas Waktu Pembayaran UKT",
                             value=None, format="DD/MM/YYYY")
    st.caption("Isi tanggal batas pembayaran UKT. "
               "Informasi ini digunakan untuk menganalisis apakah target dana UKT "
               "dapat terpenuhi sebelum tanggal pembayaran.")
    kirim = st.form_submit_button("Mulai Analisis")

# Validasi: analisis hanya jalan kalau tiga kolom wajib terisi dengan benar
if kirim:
    isian = [
        ("ukt", "Nominal UKT", ukt_txt),
        ("tabungan", "Dana saat ini yang disiapkan untuk UKT", tabungan_txt),
        ("dana_bulanan", "Alokasi tabungan bulanan", dana_txt),
    ]
    nilai, galat = {}, []
    for kunci, label, teks in isian:
        angka, masalah = baca_angka(teks)
        if masalah:
            galat.append(f"{label} {masalah}.")
        else:
            nilai[kunci] = angka
    if deadline is None:
        galat.append("Batas waktu pembayaran UKT wajib diisi.")
    elif deadline < sekarang.date():
        galat.append("Batas waktu pembayaran UKT sudah lewat. Hubungi bagian keuangan "
                     "kampus untuk menanyakan penundaan atau keringanan, lalu isi "
                     "tanggal batas pembayaran yang baru.")
    if "ukt" in nilai and nilai["ukt"] <= 0:
        galat.append("Nominal UKT harus lebih dari 0.")

    if galat:
        st.session_state["hitung"] = False
        st.session_state["galat"] = galat
    else:
        nilai["deadline"] = deadline
        st.session_state["data"] = nilai
        st.session_state["galat"] = []
        st.session_state["hitung"] = True

if st.session_state.get("galat"):
    st.error("\n".join(f"- {g}" for g in st.session_state["galat"]))

if st.session_state.get("hitung"):
    st.divider()
    st.subheader("📋 Hasil Analisis")
    d = st.session_state["data"]
    ukt = d["ukt"]
    tabungan = d["tabungan"]
    dana_bulanan = d["dana_bulanan"]
    deadline = d["deadline"]

    kekurangan = max(0, ukt - tabungan)

    if kekurangan == 0:
        lama_menabung = 0
    elif dana_bulanan > 0:
        lama_menabung = math.ceil(kekurangan / dana_bulanan)
    else:
        lama_menabung = None  # belum bisa dihitung karena rencana nabung 0

    persentase = min((tabungan / ukt) * 100, 100)

    # FITUR: LEVEL KESIAPAN
    if persentase >= 100:
        level = "✨ Siap Bayar"
    elif persentase >= 50:
        level = "🚀 Setengah Jalan"
    else:
        level = "💪 Perlu Usaha"

    st.markdown(f"""
<div class="kartu">🏅 Level Kesiapan<b>{level}</b></div>
<div class="kartu">📈 Kesiapan Dana<b>{persentase:.1f}%</b>
<div class="bar"><div class="isi" style="width:{persentase}%"></div></div></div>
<div class="grid">
<div class="kartu">💰 Dana UKT Saat Ini<b>{format_rupiah(tabungan)}</b></div>
<div class="kartu">📌 Kekurangan<b>{format_rupiah(kekurangan)}</b></div>
</div>
<div class="kartu">🗓️ Alokasi Tabungan Bulanan<b>{format_rupiah(dana_bulanan)}</b></div>
""", unsafe_allow_html=True)

    # FITUR: SISA WAKTU SAMPAI BATAS BAYAR + PERBANDINGAN DENGAN TARGET
    info_deadline = "Tidak diisi"
    if deadline:
        sisa_hari = (deadline - sekarang.date()).days
        info_deadline = deadline.strftime("%d/%m/%Y")

        if sisa_hari < 0:
            lewat = abs(sisa_hari)
            tahun, hari = divmod(lewat, 365)
            if tahun:
                rincian = f"{tahun} tahun {hari} hari" if hari else f"{tahun} tahun"
            else:
                rincian = f"{lewat} hari"
            st.markdown(
                f'<div class="kartu merah">⚠️ Sisa Waktu Sampai Batas Bayar'
                f'<b>Terlambat {rincian}</b>'
                f'Batas bayar sudah lewat. Segera hubungi bagian keuangan kampus '
                f'untuk menanyakan penundaan atau keringanan.</div>',
                unsafe_allow_html=True)
        else:
            judul = "Hari ini batas bayar" if sisa_hari == 0 else f"{sisa_hari} hari lagi"
            warna = "biru"
            if kekurangan == 0:
                saran = "Dana sudah siap, jangan lupa bayar tepat waktu."
            else:
                bulan_tersedia = max(sisa_hari / 30, 1)
                perlu_per_bulan = bulatkan_atas(math.ceil(kekurangan / bulan_tersedia))
                if sisa_hari == 0:
                    warna = "merah"
                    saran = (f"Masih perlu {format_rupiah(kekurangan)} hari ini. "
                             f"Segera hubungi bagian keuangan kampus untuk menanyakan "
                             f"cicilan atau penundaan.")
                elif lama_menabung is None:
                    warna = "merah"
                    saran = (f"Alokasi tabungan bulanan kamu Rp0, jadi dana belum bisa "
                             f"terkumpul. Supaya keburu sebelum batas bayar, sisihkan "
                             f"sekitar {format_rupiah(perlu_per_bulan)} per bulan.")
                elif lama_menabung * 30 > sisa_hari:
                    warna = "merah"
                    saran = (f"Dengan {format_rupiah(dana_bulanan)} per bulan, dana baru "
                             f"cukup sekitar {lama_menabung} bulan lagi, tidak keburu "
                             f"sebelum batas bayar. Supaya keburu, sisihkan sekitar "
                             f"{format_rupiah(perlu_per_bulan)} per bulan, atau ajukan "
                             f"cicilan/penundaan.")
                else:
                    saran = (f"Dengan {format_rupiah(dana_bulanan)} per bulan, dana cukup "
                             f"sekitar {lama_menabung} bulan lagi, masih keburu sebelum "
                             f"batas bayar. Tetap konsisten ya.")
            st.markdown(
                f'<div class="kartu {warna}">⏰ Sisa Waktu Sampai Batas Bayar'
                f'<b>{judul}</b>{saran}</div>',
                unsafe_allow_html=True)

    # FITUR: KALIMAT SEMANGAT
    if kekurangan == 0:
        pesan_semangat = ("🎉 Selamat, dana UKT kamu sudah cukup! Pertahankan kebiasaan "
                          "mengatur keuangan, simpan dananya sampai waktu bayar, "
                          "dan mulai sisihkan untuk semester depan.")
    elif persentase >= 50:
        pesan_semangat = ("🔥 Kamu sudah lebih dari setengah jalan! Tetap konsisten, "
                          "tinggal sedikit demi sedikit lagi menuju target.")
    else:
        pesan_semangat = ("💪 Jangan menyerah, setiap rupiah yang kamu sisihkan itu berarti. "
                          "Mulai dari nominal kecil dan kurangi pengeluaran yang kurang penting.")
    st.markdown(f'<div class="kartu biru">{pesan_semangat}</div>', unsafe_allow_html=True)

    if kekurangan > 0:
        # FITUR: OPSI KALAU DANA KURANG
        st.subheader("🧩 Kalau dana masih kurang")
        with st.expander("🔁 Ajukan cicilan"):
            st.write("- Tanyakan ke bagian keuangan apakah UKT bisa dicicil.\n"
                     "- Cek jadwal pengajuan, jumlah cicilan, dan syaratnya.\n"
                     "- Siapkan surat permohonan dan dokumen pendukung.")
        with st.expander("🗓️ Ajukan penundaan"):
            st.write("- Ajukan sebelum batas pembayaran.\n"
                     "- Tanyakan batas waktu baru dan dampaknya ke KRS.\n"
                     "- Simpan bukti persetujuan.")
        with st.expander("🎓 Keringanan atau beasiswa"):
            st.write("- Cek program keringanan UKT di kampus.\n"
                     "- Cari info beasiswa dari bagian kemahasiswaan.")
        st.caption("Aturan setiap kampus dapat berbeda. Silakan hubungi admin fakultas atau bagian keuangan untuk memperoleh informasi lebih lanjut.")

        # FITUR: IDE TAMBAH PEMASUKAN
        st.subheader("💼 Ide tambah pemasukan")
        st.write("- 🎨 Jasa desain atau edit video\n"
                 "- 📚 Mengajar Les\n"
                 "- 📱 Admin media sosial UMKM\n"
                 "- 👕 Jual barang preloved\n"
                 "- 🛍️ Jaga stan atau jadi reseller")

    # GRAFIK BULAT (DONAT)
    st.subheader("📊 Komposisi Dana UKT")
    w = warna_grafik()
    data_grafik = pd.DataFrame({
        "Kategori": ["Terkumpul", "Kekurangan"],
        "Nominal": [min(tabungan, ukt), kekurangan],
    })
    fig = px.pie(
        data_grafik,
        names="Kategori",
        values="Nominal",
        hole=0.72,
        color="Kategori",
        color_discrete_map={"Terkumpul": w["selesai"], "Kekurangan": w["sisa"]},
    )
    fig.update_traces(
        sort=False,
        textinfo="none",
        marker=dict(line=dict(color=w["garis"], width=4)),
        hovertemplate="%{label}: Rp %{value:,.0f}<extra></extra>",
    )
    fig.add_annotation(
        text=f"<b>{int(persentase)}%</b><br><span style='font-size:14px'>terkumpul</span>",
        x=0.5, y=0.5, showarrow=False, font=dict(size=38, color=w["teks"]),
    )
    fig.update_layout(
        height=360,
        separators=",.",
        margin=dict(t=10, b=10, l=10, r=10),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=FONT_GRAFIK, color=w["teks"]),
        legend=dict(orientation="h", x=0.5, xanchor="center", y=-0.05),
    )
    st.plotly_chart(fig, use_container_width=True)

    pdf = buat_pdf([
        ("Nama", st.session_state.get("nama", "").strip() or "-"),
        ("Level Kesiapan", level.split(" ", 1)[1]),
        ("Batas Bayar", info_deadline),
        ("Nominal UKT", format_rupiah(ukt)),
        ("Dana UKT Saat Ini", format_rupiah(tabungan)),
        ("Alokasi Tabungan Bulanan", format_rupiah(dana_bulanan)),
        ("Kekurangan Dana", format_rupiah(kekurangan)),
        ("Kesiapan", f"{persentase:.1f}%"),
    ])

    st.download_button(
        "📥 Download PDF",
        data=pdf,
        file_name="hasil_uktrack.pdf",
        mime="application/pdf",
        use_container_width=True
    )

    # =======================================================================
    # FITUR PREMIUM: hanya terbuka untuk email Google yang terdaftar
    # dan belum lewat tanggal berakhirnya (6 bulan sejak beli)
    # =======================================================================
    st.divider()
    st.subheader("⭐ Fitur Premium")
    premium = status_premium()

    if not premium:
        email = email_login()
        if not AUTH_SIAP:
            info_akses = "Fitur ini belum diaktifkan."
        elif not email:
            info_akses = ("Masuk dengan Google di bagian atas halaman, lalu beli akses "
                          "premium. Pakai email Google yang sama saat membeli.")
        elif email in PREMIUM:
            info_akses = (f"Akses premium untuk {html.escape(email)} sudah berakhir. "
                          f"Perpanjang dengan membeli lagi.")
        else:
            info_akses = (f"Email {html.escape(email)} belum terdaftar sebagai premium. "
                          f"Beli akses premium dengan email yang sama.")
        st.markdown(
            '<div class="kartu">🔒 Terkunci<b>Smart Saving Plan + Laporan Orang Tua</b>'
            'Jadwal nabung per bulan, laporan PDF untuk orang tua/wali, dan file '
            f'pengingat kalender. {info_akses}</div>',
            unsafe_allow_html=True)
        st.link_button("🛒 Beli Akses Premium (Rp15.000 / 6 bulan)", LINK_BELI,
                       use_container_width=True)
    else:
        batas_aktif = PREMIUM.get(email_login(), "")
        if batas_aktif:
            try:
                st.caption("Premium aktif sampai "
                           + date.fromisoformat(batas_aktif).strftime("%d/%m/%Y") + ".")
            except ValueError:
                pass

        hari_ini = sekarang.date()
        jadwal, per_bulan, disesuaikan = susun_rencana(
            ukt, tabungan, kekurangan, dana_bulanan, hari_ini, deadline)

        if kekurangan == 0:
            status = "Dana UKT sudah cukup"
            keterangan = "Tidak perlu jadwal menabung. Simpan dana sampai waktu bayar."
        elif disesuaikan:
            status = "Perlu penyesuaian"
            keterangan = (f"Alokasi {format_rupiah(dana_bulanan)}/bulan belum cukup untuk keburu, "
                          f"disarankan {format_rupiah(per_bulan)}/bulan.")
        else:
            status = "Sesuai rencana"
            keterangan = (f"Dengan {format_rupiah(per_bulan)}/bulan, dana terkumpul dalam "
                          f"{len(jadwal)} bulan, sebelum batas bayar.")

        # --- Premium 1: Smart Saving Plan ---
        st.subheader("🗓️ Smart Saving Plan")
        if not jadwal:
            st.markdown('<div class="kartu biru">✅ Dana sudah cukup'
                        '<b>Tidak perlu jadwal menabung</b>'
                        'Simpan dananya sampai waktu bayar.</div>',
                        unsafe_allow_html=True)
        else:
            warna_kartu = "merah" if disesuaikan else "biru"
            if disesuaikan:
                catatan = (f"Alokasi bulanan kamu ({format_rupiah(dana_bulanan)}) belum cukup "
                           f"untuk keburu sebelum batas bayar, jadi rencana disesuaikan.")
            else:
                catatan = "Sesuai alokasi bulanan kamu, dan masih keburu sebelum batas bayar."
            st.markdown(
                f'<div class="kartu {warna_kartu}">📌 Rencana Setoran'
                f'<b>{format_rupiah(per_bulan)} x {len(jadwal)} bulan</b>{catatan}</div>',
                unsafe_allow_html=True)
            tabel = pd.DataFrame({
                "Bulan": [f"Bulan {r['bulan']}" for r in jadwal],
                "Tanggal": [r["tanggal"].strftime("%d/%m/%Y") for r in jadwal],
                "Setoran": [format_rupiah(r["setor"]) for r in jadwal],
                "Total Terkumpul": [format_rupiah(r["terkumpul"]) for r in jadwal],
                "Sisa Kekurangan": [format_rupiah(r["sisa"]) for r in jadwal],
                "Progres": [f"{r['persen']:.0f}%" for r in jadwal],
            })
            st.dataframe(tabel, hide_index=True)

        # --- Premium 2: Laporan Orang Tua + Pengingat ---
        st.subheader("👨‍👩‍👧 Laporan Orang Tua dan Pengingat")
        info_laporan = {
            "nama": st.session_state.get("nama", "").strip() or "-",
            "tanggal_buat": hari_ini.strftime("%d/%m/%Y"),
            "ukt": format_rupiah(ukt),
            "dana_saat_ini": format_rupiah(tabungan),
            "kekurangan": format_rupiah(kekurangan),
            "batas_bayar": deadline.strftime("%d/%m/%Y"),
            "setoran": format_rupiah(per_bulan) if jadwal else "-",
            "kesiapan": f"{persentase:.1f}%",
            "status": status,
            "keterangan": keterangan,
        }
        st.download_button(
            "📄 Download Laporan untuk Orang Tua (PDF)",
            data=buat_pdf_laporan(info_laporan, jadwal),
            file_name="laporan_uktrack_orang_tua.pdf",
            mime="application/pdf",
            use_container_width=True,
        )
        st.download_button(
            "🔔 Download Pengingat Nabung (.ics)",
            data=buat_ics(jadwal, deadline, sekarang),
            file_name="pengingat_uktrack.ics",
            mime="text/calendar",
            use_container_width=True,
        )
        st.caption("File .ics bisa dibuka di Google Calendar, kalender iPhone, atau Outlook. "
                   "Hasilnya pengingat nabung tiap bulan dan pengingat batas bayar di HP kamu.")

st.divider()
st.caption(
    "© 2026 | Proyek Kelompok Mata Kuliah Kewirausahaan Digital"
)
