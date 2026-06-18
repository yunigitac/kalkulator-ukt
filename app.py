import streamlit as st
import math 
import pandas as pd 
import plotly.express as px 
def format_rupiah(value):
    return f"Rp{value:,.0f}".replace(",", ".") 
st.set_page_config(
    page_title="Kalkulator Kesiapan Pembayaran UKT",
    page_icon="🎓",
    layout="centered"
)
st.markdown("""
<link href="https://fonts.googleapis.com/css2?family=Poppins:wght@300;400;500;600;700&display=swap" rel="stylesheet">

<style>

html, body, [class*="css"], [data-testid="stAppViewContainer"] {
    font-family: 'Poppins', sans-serif !important; 
}

div[data-testid="stMetric"] {
    font-size: 22px;
    word-break: break-word;
    overflow-wrap: anywhere; 
    background-color: var(--secondary-background-color);
    border: 1px solid rgba(128,128,128,0.2);
    border-radius: 16px;
    padding: 20px;
    box-shadow: 0 4px 12px rgba(0,0,0,0.05);
}

div.stButton > button {
    width: 100%;
    height: 52px;
    border-radius: 14px;
    font-weight: 600;
    font-size: 16px; 
}

</style>
""", unsafe_allow_html=True) 

st.markdown("""
<div style="
background: linear-gradient(135deg,#334155,#64748B);
padding:25px;
border-radius:20px;
margin-bottom:20px;
">

<h1 style="
color:#FFFFFF; 
margin:0;
font-size:36px; 
font-weight:700;
">
Kalkulator Kesiapan Pembayaran UKT
</h1> 

<p style="
color:white;
opacity:0.9;
margin-top:10px;
font-size:15px;
">
Membantu mahasiswa merencanakan pembayaran UKT melalui analisis tabungan, kekurangan dana, dan estimasi waktu pencapaian target.
</p> 

</div>
""", unsafe_allow_html=True) 

st.divider()
st.info(
    "ℹ️ Saat pertama kali dibuka, aplikasi mungkin memerlukan 5–15 detik untuk memuat server."
)
st.subheader("📝 Data Perencanaan UKT")

ukt = st.text_input(
    "Nominal UKT (Rp)",
    placeholder="Contoh: 5.000.000"
)

tabungan = st.text_input(
    "Tabungan Saat Ini (Rp)",
    placeholder="Contoh: 2.000.000"
)

dana_bulanan = st.text_input(
    "Dana yang Dapat Disisihkan per Bulan (Rp)",
    placeholder="Contoh: 500.000"
)
try:
    ukt = int(ukt.replace(".", "")) if ukt else 0
    tabungan = int(tabungan.replace(".", "")) if tabungan else 0
    dana_bulanan = int(dana_bulanan.replace(".", "")) if dana_bulanan else 0

except ValueError:
    st.error("⚠️ Input hanya boleh berupa angka. Contoh: 5.000.000")
    st.stop() 

hitung = st.button("🚀 Mulai Analisis") 

if hitung:
 
    if ukt <= 0:
        st.error("Masukkan nominal UKT terlebih dahulu.")
        st.stop()

    kekurangan = max(0, ukt - tabungan)

    if kekurangan == 0:
        lama_menabung = 0

    elif dana_bulanan > 0:
        lama_menabung = math.ceil(kekurangan / dana_bulanan)

    else:
        lama_menabung = "-"

    persentase = (tabungan / ukt) * 100 if ukt > 0 else 0
    persentase = min(persentase, 100)

    st.divider()

    st.subheader("📊 Ringkasan Perhitungan")

    col1, col2 = st.columns(2) 
    col3, col4 = st.columns(2) 

    with col1:
        st.metric("Kesiapan", f"{persentase:.1f}%")

    with col2:
        st.metric("Tabungan", format_rupiah(tabungan))

    with col3:
        st.metric("Kekurangan Dana", format_rupiah(kekurangan))

    with col4:
        if lama_menabung == "-":
            st.metric("Estimasi Waktu", "Belum dihitung")
        else:
            st.metric("Estimasi Waktu", f"{lama_menabung} Bulan")
    
    st.write("### 📈 Progress Kesiapan Dana")

    st.progress(min(int(persentase), 100))
    
    if kekurangan > 0:

        st.warning(
            "⚠️ Dana yang tersedia masih perlu ditambah untuk mencapai target pembayaran UKT."
        )
        st.info(
        "💪 Jangan patah semangat! Target memang belum tercapai, tetapi setiap dana yang berhasil disisihkan merupakan langkah menuju tujuan. Cobalah menyusun anggaran sederhana, mengurangi pengeluaran yang kurang penting, dan menabung secara konsisten agar target dapat tercapai lebih cepat."
    )
    else:

        st.success(
            "✅ Dana yang tersedia sudah mencukupi untuk pembayaran UKT."
        ) 
        st.info(
        "🎉 Selamat! Target keuangan telah berhasil tercapai. Pertahankan kebiasaan mengelola keuangan dengan baik dan tetap bijak dalam merencanakan kebutuhan di masa mendatang."
    )
    with st.expander("📊 Lihat Grafik Perbandingan Dana"):

        data_grafik = pd.DataFrame({
        "Kategori": ["UKT", "Tabungan"],
        "Nominal": [ukt, tabungan]
        })

        fig = px.bar(
        data_grafik,
        x="Kategori",
        y="Nominal",
        color="Kategori",
        color_discrete_map={
            "UKT": "#BCA8A8",
            "Tabungan": "#8A9FBD"
        }
    )

        fig.update_layout(
        showlegend=False,
        xaxis_title="",
        yaxis_title="Nominal (Rp)",
        height=400,
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        yaxis=dict(
            tickformat=","
        )
    )

        fig.update_yaxes(
        tickprefix="Rp "
    )

        st.plotly_chart(
        fig,
        use_container_width=True
    )

        if tabungan < ukt:
            st.info(
            f"Grafik menunjukkan bahwa jumlah tabungan saat ini masih lebih rendah dibandingkan kebutuhan UKT. Masih terdapat kekurangan dana sebesar Rp{kekurangan:,.0f}".replace(",", ".")
        )
        else:
            st.info(
            "Grafik menunjukkan bahwa jumlah tabungan telah memenuhi kebutuhan pembayaran UKT."
        ) 
        st.divider()
st.divider()
st.caption(
    "© 2026 | Proyek Mata Kuliah Data Raya dan Pemrograman"
) 
