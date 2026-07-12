import sys
import os
import time
import streamlit as st
import pandas as pd


sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

# -------------------------------------------------------------------
# GERÇEK MOTOR BAĞLANTILARI
# -------------------------------------------------------------------
from src.database.db_manager import get_filtered_documents, veriyi_kaydet, init_db
from src.engine.rag_engine import dogrula_ve_guncelle
from src.ocr.processor import evrak_oku  # Senin ocr modülündeki fonksiyon

# Veritabanını hazırla
init_db()

st.set_page_config(page_title="Agentix AI - Teknofest 2026", layout="wide")

# -------------------------------------------------------------------
# CSS ve Görsel Ayarlar
# -------------------------------------------------------------------
st.markdown("""
<style>
    .stApp { background-color: #020617; color: #F1F5F9; }
    .card { background-color: #0F172A; padding: 20px; border-radius: 12px; border: 1px solid #1E293B; margin-bottom: 15px; }
</style>
""", unsafe_allow_html=True)

# Sidebar
st.sidebar.title("▲ AGENTIX_AI")
st.sidebar.markdown("---")
st.sidebar.write("🌐 **Modül:** Otonom Mevzuat Analiz")
st.sidebar.write("⚙️ **Versiyon:** v2.0.26")
st.sidebar.write("🟢 **Sistem Durumu:** Çevrimiçi")
st.sidebar.markdown("---")

st.title("▲ AGENTIX_AI Kontrol Merkezi")

# -------------------------------------------------------------------
# İşleme Hattı (Pipeline) ve Dosya Yükleme
# -------------------------------------------------------------------
col1, col2 = st.columns([1, 2])

with col1:
    st.subheader("Otonom Ajan Durumu")
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.progress(100, text="Sistem Hazır")
    st.progress(100, text="Veritabanı Aktif")
    st.progress(100, text="OCR ve LLM Motoru Beklemede")
    st.markdown('</div>', unsafe_allow_html=True)

with col2:
    st.subheader("Evrak İşleme Hattı")
    uploaded_file = st.file_uploader("Analiz edilecek evrak yükleyiniz", type=["pdf", "docx", "png", "jpg"])

    if uploaded_file:
        # 1. Dosyayı diske geçici olarak kaydet
        temp_dir = "temp_uploads"
        os.makedirs(temp_dir, exist_ok=True)
        file_path = os.path.join(temp_dir, uploaded_file.name)

        with open(file_path, "wb") as f:
            f.write(uploaded_file.getbuffer())

        # 2. Gerçek Pipeline'ı Çalıştır
        with st.status("Yapay Zeka Ajanları Çalışıyor...", expanded=True) as status:

            # Adım A: OCR Okuması
            st.write("🔄 Adım 1: OCR Motoru evrakı çözümlüyor...")
            ham_veri = evrak_oku(file_path)
            time.sleep(0.5)  # Arayüzde akışı hissettirmek için kısa bekleme

            # Adım B: Ollama LLM Analizi
            st.write("🔄 Adım 2: Ollama LLM ile KVKK ve Mevzuat analizi yapılıyor...")
            analiz_sonucu = dogrula_ve_guncelle(ham_veri)

            # Adım C: Sonuç Raporlama
            if analiz_sonucu["durum"] == "basarili":
                st.write(f"✅ Analiz Tamamlandı! Risk Durumu: **{analiz_sonucu['risk_durumu'].upper()}**")

                if analiz_sonucu["kvkk_hassas_veri_var"]:
                    st.write("⚠️ **DİKKAT:** Belgede KVKK kapsamında hassas veri tespit edildi!")

                if analiz_sonucu["uyari_listesi"]:
                    for uyari in analiz_sonucu["uyari_listesi"]:
                        st.write(f"🔸 Uyarı: {uyari}")
            else:
                # NOT: durum != "basarili" HER ZAMAN geri dönülemez bir hata
                # anlamına gelmez. Örneğin Ollama'ya erişilemediğinde,
                # rag_engine.py belgeyi bilinçli olarak "riskli" işaretleyip
                # yine de kaydedilebilir bir "veri" ile döner (Fail-Safe
                # tasarım). Bu yüzden burada sadece bilgilendirici bir mesaj
                # gösteriyoruz; kayıt adımını (aşağıda) engellemiyoruz.
                st.write(f"⚠️ Mevzuat kontrolü tam tamamlanamadı: {analiz_sonucu.get('hata_mesaji')}")
                if analiz_sonucu.get("risk_durumu"):
                    st.write(f"Belge güvenlik amacıyla **{analiz_sonucu['risk_durumu'].upper()}** olarak işaretlendi.")

            status.update(label="Otonom Analiz Tamamlandı!", state="complete")

        # 3. Veritabanına Kayıt
        # NOT: Yalnızca durum=="basarili" DEĞİL, "veri" dolu olduğu HER
        # senaryoda kayıt denenir. Çünkü rag_engine.py'nin Fail-Safe
        # tasarımı gereği (örn. Ollama'ya erişilemediği durumda), belge
        # bilinçli olarak 'riskli' işaretlenip yine de "veri" alanında
        # doldurulmuş olarak döner -- amaç, bu belgenin sessizce
        # atlanması değil, insan denetimine düşmek üzere arşive/veritabanına
        # kaydedilmesidir (bkz. proje README'sindeki Fail-Safe ilkesi).
        if analiz_sonucu.get("veri"):
            # Senin rag_engine'den dönen "veri" sözlüğünü veritabanına gönderiyoruz
            basarili_mi = veriyi_kaydet(analiz_sonucu["veri"])

            if basarili_mi:
                st.success(f"Tebrikler! '{uploaded_file.name}' başarıyla işlendi ve arşivlendi.")
                st.balloons()
            else:
                st.error("Analiz yapıldı ancak veritabanına kaydedilirken bir hata oluştu.")
        else:
            st.error("Belge işlenemedi, kaydedilecek veri üretilemedi.")

st.markdown("---")

# -------------------------------------------------------------------
# Büyük Veri Arşivi
# -------------------------------------------------------------------
st.subheader("Büyük Veri Arşivi")
arşiv_verileri = get_filtered_documents()

if arşiv_verileri:
    df = pd.DataFrame(arşiv_verileri, columns=["Evrak No", "Evrak Türü", "Gönderen Kurum", "İşlem Tarihi", "Durum", "Güven Skoru"])
    # Varsa güven skoruna % ekle
    if "Güven Skoru" in df.columns:
        df["Güven Skoru"] = df["Güven Skoru"].astype(str) + "%"
    st.dataframe(df, use_container_width=True)
else:
    st.info("Arşiv şu an boş. Sisteme işlenen belgeler burada listelenecektir.")