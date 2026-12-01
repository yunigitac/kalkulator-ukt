import base64
import html
import io
import math
import os
import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pandas as pd
import plotly.express as px
import streamlit as st


def format_rupiah(value):
    return f"Rp{value:,.0f}".replace(",", ".")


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
    rincian = ["Nominal UKT", "Tabungan", "Dana per Bulan",
               "Estimasi Waktu", "Batas Bayar", "Kesiapan"]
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

with st.form("data_ukt"):
    st.caption("Kolom bertanda * wajib diisi.")
    ukt_txt = st.text_input("💳 Nominal UKT (Rp) *", placeholder="Contoh: 5.000.000",
                            max_chars=15)
    tabungan_txt = st.text_input("💰 Tabungan Saat Ini (Rp) *", placeholder="Contoh: 2.000.000",
                                 max_chars=15)
    dana_txt = st.text_input("🗓️ Dana yang Disisihkan per Bulan (Rp) *",
                             placeholder="Contoh: 500.000", max_chars=15)
    deadline = st.date_input("📅 Batas Pembayaran UKT (opsional)",
                             value=None, format="DD/MM/YYYY")
    kirim = st.form_submit_button("Mulai Analisis")

# Validasi: analisis hanya jalan kalau tiga kolom wajib terisi dengan benar
if kirim:
    isian = [
        ("ukt", "Nominal UKT", ukt_txt),
        ("tabungan", "Tabungan saat ini", tabungan_txt),
        ("dana_bulanan", "Dana per bulan", dana_txt),
    ]
    nilai, galat = {}, []
    for kunci, label, teks in isian:
        angka, masalah = baca_angka(teks)
        if masalah:
            galat.append(f"{label} {masalah}.")
        else:
            nilai[kunci] = angka
    if not galat and nilai["ukt"] <= 0:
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
        lama_menabung = "-"

    persentase = min((tabungan / ukt) * 100, 100)

    estimasi = "Belum dihitung" if lama_menabung == "-" else f"{lama_menabung} Bulan"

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
<div class="kartu">💰 Tabungan<b>{format_rupiah(tabungan)}</b></div>
<div class="kartu">📌 Kekurangan<b>{format_rupiah(kekurangan)}</b></div>
</div>
<div class="kartu">⏳ Estimasi Waktu<b>{estimasi}</b></div>
""", unsafe_allow_html=True)

    # FITUR: HITUNG MUNDUR DEADLINE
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
                f'<div class="kartu merah">⚠️ Hitung Mundur'
                f'<b>Terlambat {rincian}</b>'
                f'Batas bayar sudah lewat. Segera hubungi bagian keuangan kampus '
                f'untuk menanyakan penundaan atau keringanan.</div>',
                unsafe_allow_html=True)
        else:
            judul = "Hari ini batas bayar" if sisa_hari == 0 else f"{sisa_hari} hari lagi"
            if kekurangan == 0:
                saran = "Dana sudah siap, jangan lupa bayar tepat waktu."
            elif sisa_hari == 0:
                saran = f"Masih perlu {format_rupiah(kekurangan)} hari ini."
            else:
                per_hari = math.ceil(kekurangan / sisa_hari)
                saran = f"Sisihkan sekitar {format_rupiah(per_hari)} per hari."
            st.markdown(f'<div class="kartu biru">⏰ Hitung Mundur<b>{judul}</b>{saran}</div>',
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
        teks_tambah = st.text_input("Perkiraan tambahan per bulan (Rp)",
                                    placeholder="Contoh: 300.000")
        angka = teks_tambah.replace(".", "").strip()

        if angka and not re.fullmatch(r"[0-9]+", angka):
            st.error("⚠️ Isi dengan angka saja. Contoh: 300.000")
        elif angka and int(angka) > 0:
            baru = math.ceil(kekurangan / (dana_bulanan + int(angka)))
            pesan = f"Dengan tambahan ini, target tercapai dalam {baru} bulan."
            if dana_bulanan > 0 and lama_menabung > baru:
                pesan += f" Lebih cepat {lama_menabung - baru} bulan!"
            st.markdown(f'<div class="kartu biru">{pesan}</div>', unsafe_allow_html=True)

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
        ("Tabungan", format_rupiah(tabungan)),
        ("Dana per Bulan", format_rupiah(dana_bulanan)),
        ("Kekurangan Dana", format_rupiah(kekurangan)),
        ("Kesiapan", f"{persentase:.1f}%"),
        ("Estimasi Waktu", estimasi),
    ])

    st.download_button(
        "📥 Download PDF",
        data=pdf,
        file_name="hasil_uktrack.pdf",
        mime="application/pdf",
        use_container_width=True
    )

st.divider()
st.caption(
    "© 2026 | Proyek Kelompok Mata Kuliah Kewirausahaan Digital"
)
