import os
import sys
import time

import pandas as pd
import streamlit as st

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

# ---------------------------------------------------------------------------
# GERÇEK MOTOR BAĞLANTILARI (sistemdeki mevcut modüllerle birebir aynı
# fonksiyon imzaları kullanılır; başka bir isim/parametre uydurulmamıştır)
# ---------------------------------------------------------------------------
from src.database.db_manager import get_filtered_documents, veriyi_kaydet, durumu_guncelle, init_db
from src.engine.rag_engine import dogrula_ve_guncelle
from src.ocr.processor import evrak_oku, OCROkumaHatasi
from src.ui.assistant import render_ai_assistant

# ---------------------------------------------------------------------------
# Sayfa Yapılandırması
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Agentix AI | Otonom Evrak Analiz Merkezi",
    page_icon="▲",
    layout="wide",
    initial_sidebar_state="expanded",
)

init_db()

# ---------------------------------------------------------------------------
# Tasarım Sistemi (CSS)
# ---------------------------------------------------------------------------
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

    html, body, [class*="css"] { font-family: 'Inter', sans-serif; }

    .stApp {
        background: radial-gradient(circle at 15% 0%, #111C33 0%, #05070D 55%);
        color: #E7ECF3;
    }

    section[data-testid="stSidebar"] {
        background-color: #070B14;
        border-right: 1px solid #1B2436;
    }

    /* Başlık bloğu */
    .agx-header {
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding: 22px 28px;
        margin-bottom: 22px;
        border-radius: 16px;
        background: linear-gradient(135deg, #101A30 0%, #0B1220 100%);
        border: 1px solid #223051;
    }
    .agx-header h1 {
        margin: 0;
        font-size: 26px;
        font-weight: 800;
        letter-spacing: 0.5px;
        color: #F8FAFC;
    }
    .agx-header p {
        margin: 2px 0 0 0;
        color: #8CA0C4;
        font-size: 14px;
    }
    .agx-badge {
        padding: 6px 14px;
        border-radius: 999px;
        background: rgba(34, 197, 94, 0.12);
        border: 1px solid rgba(34, 197, 94, 0.35);
        color: #4ADE80;
        font-size: 13px;
        font-weight: 600;
    }

    /* Genel kart */
    .agx-card {
        background-color: #0D1526;
        border: 1px solid #1E293F;
        border-radius: 14px;
        padding: 20px 22px;
        margin-bottom: 16px;
    }
    .agx-card h3 {
        margin-top: 0;
        font-size: 15px;
        text-transform: uppercase;
        letter-spacing: 0.6px;
        color: #93A5C7;
        font-weight: 700;
    }

    /* KPI kutuları */
    .agx-kpi { text-align: left; padding: 4px 2px; }
    .agx-kpi .agx-kpi-value { font-size: 30px; font-weight: 800; color: #F8FAFC; line-height: 1.1; }
    .agx-kpi .agx-kpi-label { font-size: 12.5px; color: #8CA0C4; margin-top: 4px; }

    /* Durum / risk rozetleri */
    .agx-pill {
        display: inline-block;
        padding: 3px 11px;
        border-radius: 999px;
        font-size: 12.5px;
        font-weight: 700;
    }
    .agx-pill-uygun      { background: rgba(34,197,94,0.14);  color: #4ADE80; border: 1px solid rgba(34,197,94,0.35); }
    .agx-pill-riskli     { background: rgba(239,68,68,0.14);  color: #F87171; border: 1px solid rgba(239,68,68,0.35); }
    .agx-pill-beklemede  { background: rgba(148,163,184,0.14);color: #CBD5E1; border: 1px solid rgba(148,163,184,0.35); }
    .agx-pill-tamamlandi { background: rgba(34,197,94,0.14);  color: #4ADE80; border: 1px solid rgba(34,197,94,0.35); }
    .agx-pill-incelemede { background: rgba(251,146,60,0.14); color: #FB923C; border: 1px solid rgba(251,146,60,0.35); }
    .agx-pill-reddedildi { background: rgba(239,68,68,0.14);  color: #F87171; border: 1px solid rgba(239,68,68,0.35); }
    .agx-pill-analizyok  { background: rgba(168,85,247,0.14); color: #C084FC; border: 1px solid rgba(168,85,247,0.35); }

    div[data-testid="stFileUploaderDropzone"] {
        background-color: #0B1220;
        border: 1.5px dashed #2B3A5C;
        border-radius: 14px;
    }

    .stTabs [data-baseweb="tab-list"] { gap: 6px; }
    .stTabs [data-baseweb="tab"] {
        background-color: #0D1526;
        border-radius: 10px 10px 0 0;
        padding: 10px 18px;
        color: #8CA0C4;
    }
    .stTabs [aria-selected="true"] { color: #F8FAFC !important; background-color: #16213A !important; }

    hr { border-color: #1E293F; }
</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Yardımcı Fonksiyonlar (Görsel)
# ---------------------------------------------------------------------------

def rozet(metin: str, sinif: str) -> str:
    """Küçük renkli durum rozeti (pill) üretir."""
    return f'<span class="agx-pill agx-pill-{sinif}">{metin}</span>'


def durum_rozeti(durum: str) -> str:
    eslesme = {
        "Tamamlandı": ("Tamamlandı", "tamamlandi"),
        "İncelemede": ("İncelemede", "incelemede"),
        "Reddedildi": ("Reddedildi", "reddedildi"),
        "Analiz Yapılamadı": ("Analiz Yapılamadı", "analizyok"),
    }
    metin, sinif = eslesme.get(durum, (durum, "beklemede"))
    return rozet(metin, sinif)


def risk_rozeti(risk_durumu: str) -> str:
    eslesme = {
        "uygun": ("UYGUN", "uygun"),
        "riskli": ("RİSKLİ", "riskli"),
        "beklemede": ("BEKLEMEDE", "beklemede"),
    }
    metin, sinif = eslesme.get(risk_durumu, (str(risk_durumu).upper(), "beklemede"))
    return rozet(metin, sinif)


# ---------------------------------------------------------------------------
# Basit Yönetici Yetkilendirmesi (Onayla / Reddet için)
# ---------------------------------------------------------------------------
# Parola öncelik sırası: .streamlit/secrets.toml > ADMIN_PASSWORD ortam
# değişkeni > geliştirme varsayılanı ("agentix2026").
# Bu, kullanıcı bazlı bir kimlik doğrulama DEĞİLDİR; sadece "Onayla/Reddet"
# gibi kritik işlemleri paylaşılan bir parola arkasına kilitler.
#
# NOT: .streamlit/secrets.toml dosyasi proje KOKUNDE olmalidir
# (app.py ile ayni seviyede DEGIL, proje kokunde .streamlit/ klasoru altinda)

def _get_admin_password() -> str:
    """Parolayi secrets.toml veya ortam degiskeninden okur."""
    # 1. secrets.toml'dan dene (deploy edilmis uygulamalar icin)
    try:
        pw = st.secrets.get("ADMIN_PASSWORD")
        if pw:
            return str(pw).strip()
    except Exception:
        pass

    # 2. Ortam degiskeninden dene (lokal gelistirme icin)
    pw = os.environ.get("ADMIN_PASSWORD")
    if pw:
        return str(pw).strip()

    # 3. Varsayilan (GELISTIRME ICIN - uretimde DEGISTIRIN)
    return "agentix2026"


# Parolayi yukle
_ADMIN_PAROLA = _get_admin_password()


def admin_yetkisi_var_mi() -> bool:
    """
    Oturumda yönetici yetkisi olup olmadigini doner. Yetki yoksa, kisa bir
    parola formu cizer (form gonderilene kadar False doner).
    """
    if st.session_state.get("agx_admin_ok"):
        return True

    # Hata mesajini form disinda gostermek icin
    hata_placeholder = st.empty()

    with st.form("agx_admin_form", clear_on_submit=True, border=False):
        c_parola, c_giris = st.columns([3, 1])
        with c_parola:
            girilen = st.text_input(
                "Yonetici Parolasi",
                type="password",
                placeholder="Onaylama/Reddetme icin yonetici parolasi girin",
                label_visibility="collapsed",
                key="admin_parola_input"
            )
        with c_giris:
            gonder = st.form_submit_button("🔓 Giris Yap", use_container_width=True)

    if gonder:
        # Bos parola kontrolu
        if not girilen or not girilen.strip():
            hata_placeholder.warning("⚠️ Lutfen parola girin.")
            return False

        # Parola dogrulama
        if girilen.strip() == _ADMIN_PAROLA:
            st.session_state["agx_admin_ok"] = True
            st.rerun()
        else:
            hata_placeholder.error("❌ Parola hatali. Lutfen tekrar deneyin.")

    return False


# ---------------------------------------------------------------------------
# Üst Başlık
# ---------------------------------------------------------------------------
st.markdown("""
<div class="agx-header">
    <div>
        <h1>▲ AGENTIX AI</h1>
        <p>Otonom Evrak Analiz ve Mevzuat Uyum Merkezi</p>
    </div>
    <div class="agx-badge">🟢 Sistem Çevrimiçi</div>
</div>
""", unsafe_allow_html=True)

# Sağ alt köşede sabit AI asistan butonu (CSS ile konumlandığından
# sayfanın herhangi bir yerinde çağrılabilir).
render_ai_assistant()

# ---------------------------------------------------------------------------
# Kenar Çubuğu
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown("### ▲ AGENTIX_AI")
    st.caption("TEKNOFEST 2026 · Sürüm v2.1")
    st.divider()

    st.markdown("**Ajan Hattı**")
    st.markdown("🟢 Veri İstihracı (OCR)")
    st.markdown("🟢 Mevzuat & KVKK Analizi (Ollama)")
    st.markdown("🟢 Veritabanı Katmanı")
    st.divider()

    # Arşivden hızlı özet (sidebar KPI) — mevcut kayıtlar üzerinden hesaplanır
    try:
        _ozet_kayitlar = get_filtered_documents()
    except Exception:
        _ozet_kayitlar = []

    toplam_evrak = len(_ozet_kayitlar)
    incelemede_sayisi = sum(1 for k in _ozet_kayitlar if k[4] in ("İncelemede", "Analiz Yapılamadı"))

    st.markdown("**Arşiv Özeti**")
    st.metric("Toplam Evrak", toplam_evrak)
    st.metric("Karar Bekleyen", incelemede_sayisi)
    st.caption("🛡️ Tüm analizler yerel LLM (Ollama) ile yapılır; veri dışarı çıkmaz.")

# ---------------------------------------------------------------------------
# Sekmeler: Evrak İşleme  |  Arşiv & Analitik
# ---------------------------------------------------------------------------
tab_islem, tab_arsiv = st.tabs(["📥 Evrak İşleme", "🗄️ Arşiv & Analitik"])

# =============================================================================
# SEKME 1 — EVRAK İŞLEME
# =============================================================================
with tab_islem:
    col_yukle, col_ozet = st.columns([1.3, 1])

    with col_yukle:
        st.markdown('<div class="agx-card"><h3>Evrak Yükle</h3>', unsafe_allow_html=True)
        uploaded_file = st.file_uploader(
            "PDF, Word (.docx) veya görsel (.png / .jpg) formatında bir evrak seçin",
            type=["pdf", "docx", "png", "jpg"],
            label_visibility="collapsed",
        )
        st.markdown("</div>", unsafe_allow_html=True)

        if uploaded_file:
            # 1) Dosyayı geçici olarak diske kaydet
            temp_dir = "temp_uploads"
            os.makedirs(temp_dir, exist_ok=True)
            file_path = os.path.join(temp_dir, uploaded_file.name)
            with open(file_path, "wb") as f:
                f.write(uploaded_file.getbuffer())

            # 2) Gerçek pipeline'ı çalıştır (her adım kendi try/except'i ile
            #    korunur ki OCR/LLM/DB hatalarından biri tüm arayüzü
            #    çökertmesin, kullanıcıya anlaşılır bir mesaj gösterilsin).
            with st.status("Yapay Zeka Ajanları Çalışıyor...", expanded=True) as status:
                ham_veri = None
                analiz_sonucu = None

                st.write("🔎 **Adım 1/3 — OCR:** Evrak metni çözümleniyor...")
                try:
                    ham_veri = evrak_oku(file_path)
                    st.write(f"✅ Metin başarıyla çıkarıldı (güven skoru: **{ham_veri.guven_skoru:.2f}**).")
                except OCROkumaHatasi as e:
                    status.update(label="OCR aşamasında durduruldu", state="error")
                    st.error(f"📄 Evrak okunamadı: {e}")
                except Exception as e:
                    status.update(label="Beklenmeyen hata (OCR)", state="error")
                    st.error(f"Beklenmeyen bir hata oluştu: {e}")

                if ham_veri is not None:
                    time.sleep(0.4)
                    st.write("🧠 **Adım 2/3 — Mevzuat & KVKK Analizi:** Ollama ile denetleniyor...")
                    try:
                        analiz_sonucu = dogrula_ve_guncelle(ham_veri)
                        if analiz_sonucu.get("durum") == "basarili":
                            st.write(f"✅ Analiz tamamlandı — Risk Durumu: {risk_rozeti(analiz_sonucu['risk_durumu'])}", unsafe_allow_html=True)
                        else:
                            # durum != "basarili" HER ZAMAN geri dönülemez bir
                            # hata anlamına gelmez: rag_engine.py, Ollama'ya
                            # erişilemediğinde dahi belgeyi güvenlik amacıyla
                            # "riskli" işaretleyip kullanılabilir bir "veri"
                            # ile döner (Fail-Safe tasarım). Bu yüzden akışı
                            # durdurmuyoruz, sadece durumu açıkça bildiriyoruz.
                            st.warning(f"⚠️ Mevzuat kontrolü tam tamamlanamadı: {analiz_sonucu.get('hata_mesaji')}")
                            if analiz_sonucu.get("risk_durumu"):
                                st.write(f"Belge güvenlik amacıyla {risk_rozeti(analiz_sonucu['risk_durumu'])} olarak işaretlendi.", unsafe_allow_html=True)

                        if analiz_sonucu.get("kvkk_hassas_veri_var"):
                            st.error("🔒 **DİKKAT:** Belgede KVKK kapsamında hassas veri tespit edildi!")

                        for uyari in analiz_sonucu.get("uyari_listesi", []):
                            st.write(f"🔸 {uyari}")

                    except Exception as e:
                        status.update(label="Beklenmeyen hata (Mevzuat Analizi)", state="error")
                        st.error(f"Mevzuat analizi sırasında beklenmeyen bir hata oluştu: {e}")

                if analiz_sonucu and analiz_sonucu.get("veri"):
                    time.sleep(0.3)
                    st.write("💾 **Adım 3/3 — Kayıt:** Sonuçlar veritabanına yazılıyor...")
                    try:
                        # rag_engine.py'nin "kvkk_hassas_veri_var" ve
                        # "uyari_listesi" alanları "veri" sözlüğünün DIŞINDA
                        # döner; db_manager'ın bunları da kaydedebilmesi için
                        # kayıttan önce "veri" içine taşınır.
                        kayit_verisi = dict(analiz_sonucu["veri"])
                        kayit_verisi["kvkk_hassas_veri_var"] = analiz_sonucu.get("kvkk_hassas_veri_var", False)
                        kayit_verisi["uyari_listesi"] = analiz_sonucu.get("uyari_listesi", [])
                        # "durum" == "basarili" değilse (örn. Ollama'ya
                        # ulaşılamadı / LLM yanıtı ayrıştırılamadı),
                        # db_manager bunu gerçek bir mevzuat riskiyle
                        # karıştırmayıp ayrı ve dürüst bir "Analiz
                        # Yapılamadı" durumuna yönlendirsin diye bildirilir.
                        kayit_verisi["analiz_basarili"] = analiz_sonucu.get("durum") == "basarili"

                        basarili_mi = veriyi_kaydet(kayit_verisi)
                        if basarili_mi:
                            status.update(label="Otonom Analiz Tamamlandı!", state="complete")
                            st.write("✅ Kayıt başarıyla tamamlandı.")
                        else:
                            status.update(label="Kayıt başarısız", state="error")
                            st.error("Analiz yapıldı ancak veritabanına kaydedilirken bir hata oluştu.")
                    except Exception as e:
                        status.update(label="Beklenmeyen hata (Kayıt)", state="error")
                        st.error(f"Veritabanına kaydederken beklenmeyen bir hata oluştu: {e}")
                elif ham_veri is not None:
                    status.update(label="Kaydedilecek veri üretilemedi", state="error")
                    st.error("Belge işlenemedi, kaydedilecek veri üretilemedi.")

            if analiz_sonucu and analiz_sonucu.get("veri"):
                st.success(f"'{uploaded_file.name}' başarıyla işlendi ve arşivlendi.")

    with col_ozet:
        st.markdown("""
        <div class="agx-card">
            <h3>Süreç Hakkında</h3>
            <p style="color:#B7C3DC; font-size:14px; line-height:1.6;">
                Yüklenen evrak sırasıyla <b>OCR</b> (metin çıkarma),
                <b>yerel LLM tabanlı mevzuat/KVKK denetimi</b> ve
                <b>veritabanı kaydı</b> aşamalarından geçer. Tüm analizler
                kurum dışına veri çıkmadan, yerel olarak çalışan Ollama
                modeliyle yapılır.
            </p>
        </div>
        """, unsafe_allow_html=True)

# =============================================================================
# SEKME 2 — ARŞİV & ANALİTİK
# =============================================================================
with tab_arsiv:
    st.markdown('<div class="agx-card"><h3>Filtreler</h3>', unsafe_allow_html=True)
    f1, f2, f3 = st.columns(3)
    with f1:
        filtre_tur = st.multiselect(
            "Evrak Türü", ["Dilekçe", "Genelge", "Resmi Yazı", "Tutanak", "İhbarname", "Resmi Yazışma"],
            placeholder="Tümü",
        )
    with f2:
        filtre_durum = st.multiselect(
            "Durum", ["Tamamlandı", "İncelemede", "Reddedildi", "Analiz Yapılamadı"], placeholder="Tümü",
        )
    with f3:
        kurum_ara = st.text_input("Gönderen Kurum Ara", placeholder="Örn: Valilik, Belediye...")
    st.markdown("</div>", unsafe_allow_html=True)

    arşiv_verileri = get_filtered_documents(
        evrak_turleri=filtre_tur or None,
        durumlar=filtre_durum or None,
        kurum_ara=kurum_ara,
    )

    k1, k2, k3 = st.columns(3)
    with k1:
        st.markdown(f"""<div class="agx-card agx-kpi"><div class="agx-kpi-value">{len(arşiv_verileri)}</div>
        <div class="agx-kpi-label">FİLTREYE UYAN EVRAK</div></div>""", unsafe_allow_html=True)
    with k2:
        _incelemede = sum(1 for k in arşiv_verileri if k[4] in ("İncelemede", "Analiz Yapılamadı"))
        st.markdown(f"""<div class="agx-card agx-kpi"><div class="agx-kpi-value">{_incelemede}</div>
        <div class="agx-kpi-label">KARAR BEKLEYEN</div></div>""", unsafe_allow_html=True)
    with k3:
        _ort_guven = round(sum(k[5] for k in arşiv_verileri) / len(arşiv_verileri), 1) if arşiv_verileri else 0
        st.markdown(f"""<div class="agx-card agx-kpi"><div class="agx-kpi-value">%{_ort_guven}</div>
        <div class="agx-kpi-label">ORTALAMA GÜVEN SKORU</div></div>""", unsafe_allow_html=True)

    st.markdown('<div class="agx-card"><h3>Evrak Arşivi</h3>', unsafe_allow_html=True)
    if arşiv_verileri:
        df = pd.DataFrame(
            arşiv_verileri,
            columns=["Evrak No", "Evrak Türü", "Gönderen Kurum", "İşlem Tarihi", "Durum", "Güven Skoru"],
        )
        df["Durum"] = df["Durum"].apply(durum_rozeti)
        df["Güven Skoru"] = df["Güven Skoru"].astype(str) + "%"

        st.write(df.to_html(escape=False, index=False), unsafe_allow_html=True)
    else:
        st.info("Kriterlere uyan evrak bulunamadı. Filtreleri temizleyip tekrar deneyebilirsiniz.")
    st.markdown("</div>", unsafe_allow_html=True)

    # -------------------------------------------------------------------
    # Karar Bekleyen Evraklar: "İncelemede" ya da "Analiz Yapılamadı"
    # durumundaki evraklar burada bir insan kararıyla nihai bir sonuca
    # (Tamamlandı / Reddedildi) bağlanır — böylece hiçbir evrak süresiz
    # şekilde "incelemede" asılı kalmaz.
    # -------------------------------------------------------------------
    bekleyen_kayitlar = get_filtered_documents(durumlar=["İncelemede", "Analiz Yapılamadı"])

    st.markdown('<div class="agx-card"><h3>Karar Bekleyen Evraklar</h3>', unsafe_allow_html=True)
    if bekleyen_kayitlar:
        st.markdown(
            f'<p style="color:#8CA0C4; font-size:13.5px; margin-top:-6px;">'
            f'<b>{len(bekleyen_kayitlar)} evrak</b> otonom analizden sonra insan kararı bekliyor. '
            f'Onaylama/reddetme için yönetici parolası gerekir.</p>',
            unsafe_allow_html=True,
        )

        if admin_yetkisi_var_mi():
            c_bilgi_ust, c_kilitle = st.columns([4, 1])
            with c_bilgi_ust:
                st.markdown('<span style="color:#4ADE80; font-size:13px;">🔓 Yönetici yetkisiyle işlem yapıyorsunuz.</span>', unsafe_allow_html=True)
            with c_kilitle:
                if st.button("🔒 Kilitle", use_container_width=True):
                    st.session_state["agx_admin_ok"] = False
                    st.rerun()

            for evrak_no, evrak_turu, kurum, islem_tarihi, durum, guven in bekleyen_kayitlar:
                c_bilgi, c_durum, c_onay, c_red = st.columns([3, 1.4, 1, 1])
                with c_bilgi:
                    st.markdown(f"**{evrak_no}** — {evrak_turu}  \n<span style='color:#8CA0C4; font-size:13px;'>{kurum} · {islem_tarihi} · Güven: %{guven}</span>", unsafe_allow_html=True)
                with c_durum:
                    st.markdown(durum_rozeti(durum), unsafe_allow_html=True)
                with c_onay:
                    if st.button("✅ Onayla", key=f"onayla_{evrak_no}", use_container_width=True):
                        if durumu_guncelle(evrak_no, "Tamamlandı"):
                            st.success(f"{evrak_no} → Tamamlandı olarak işaretlendi.")
                            st.rerun()
                        else:
                            st.error("Durum güncellenemedi.")
                with c_red:
                    if st.button("❌ Reddet", key=f"reddet_{evrak_no}", use_container_width=True):
                        if durumu_guncelle(evrak_no, "Reddedildi"):
                            st.warning(f"{evrak_no} → Reddedildi olarak işaretlendi.")
                            st.rerun()
                        else:
                            st.error("Durum güncellenemedi.")
    else:
        st.caption("🎉 Karar bekleyen evrak yok — tüm evraklar bir sonuca ulaşmış durumda.")
    st.markdown("</div>", unsafe_allow_html=True)

st.markdown("---")
st.caption("🏛️ AGENTIX_AI — TEKNOFEST Türkçe Doğal Dil İşleme Yarışması | © 2026")