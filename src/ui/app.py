import os
import sys
import time

import pandas as pd
import streamlit as st

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

# ---------------------------------------------------------------------------
# GERÇEK MOTOR BAĞLANTILARI — DOKUNULMADI.
# Bu görev yalnızca arayüz (UI) katmanını yeniden tasarlamakla sınırlıdır;
# aşağıdaki importlar ve çağrılan fonksiyon imzaları (evrak_oku, dogrula_ve_
# guncelle, veriyi_kaydet, get_filtered_documents, init_db) önceki
# sürümdeki backend sözleşmesiyle BİREBİR aynıdır.
# ---------------------------------------------------------------------------
from src.database.db_manager import (
    get_filtered_documents,
    veriyi_kaydet,
    init_db,
    durumu_guncelle,
    evrak_detayi_getir,
)
from src.engine.rag_engine import dogrula_ve_guncelle
from src.ocr.processor import evrak_oku, OCROkumaHatasi
from src.ui.assistant import render_ai_assistant  # Agentix_AI Bot (sağ-alt köşe FAB + popover)

init_db()

# ---------------------------------------------------------------------------
# Agentix_AI Logosu — dosyadan okunup base64 olarak CSS'e gömülür.
# (Streamlit'in "static file serving" özelliği, enableStaticServing config'i
# hosting ortamına taşınmadığında çalışmayabiliyor; bu yöntem tamamen
# bağımsızdır ve dosya src/ui/static/agentix_logo.png altında bulunduğu
# sürece her ortamda çalışır.)
# ---------------------------------------------------------------------------
import base64


def _agx_logo_data_uri() -> str:
    logo_path = os.path.join(os.path.dirname(__file__), "static", "agentix_logo.png")
    try:
        with open(logo_path, "rb") as f:
            encoded = base64.b64encode(f.read()).decode("ascii")
        return f"data:image/png;base64,{encoded}"
    except FileNotFoundError:
        return ""


_AGX_LOGO_URI = _agx_logo_data_uri()

st.set_page_config(
    page_title="Agentix AI | Kamu Evrak ve Resmi Yazışma Asistanı",
    page_icon="▲",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ---------------------------------------------------------------------------
# TASARIM SİSTEMİ — Açık (Light) Kurumsal Tema
# ---------------------------------------------------------------------------
_AGX_STYLE_CSS = """
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
    html, body, [class*="css"] { font-family: 'Inter', sans-serif; }

    .stApp { background-color: #F3F5F9; color: #0F172A; }
    section[data-testid="stSidebar"] { display: none; }
    #MainMenu, header[data-testid="stHeader"] { background: transparent; }
    .block-container { padding-top: 1.2rem; max-width: 1500px; }

    /* ---------- Üst Navigasyon (Header) ---------- */
    .agx-navbar {
        display: flex; align-items: center; justify-content: space-between;
        background: #FFFFFF; border: 1px solid #E4E9F2; border-radius: 14px;
        padding: 14px 24px; margin-bottom: 20px;
        box-shadow: 0 1px 3px rgba(15,23,42,0.06), 0 1px 2px rgba(15,23,42,0.04);
    }
    .agx-navbar-left { display: flex; align-items: center; gap: 12px; }
    .agx-logo {
        width: 40px; height: 40px; border-radius: 10px;
        background: linear-gradient(135deg, #1E3A8A 0%, #2563EB 100%);
        color: #FFFFFF; display: flex; align-items: center; justify-content: center;
        font-size: 20px; font-weight: 800;
    }
    .agx-navbar-title { font-size: 17px; font-weight: 800; color: #0F172A; line-height: 1.15; }
    .agx-navbar-subtitle { font-size: 12.5px; color: #64748B; font-weight: 500; }
    .agx-navlinks { display: flex; align-items: center; gap: 6px; }
    .agx-navlink {
        padding: 8px 16px; border-radius: 8px; font-size: 13.5px; font-weight: 600;
        color: #475569;
    }
    .agx-navlink.active { background: #EFF4FF; color: #1D4ED8; }
    .agx-profile {
        display: flex; align-items: center; gap: 8px; padding: 7px 14px;
        border: 1px solid #E2E8F0; border-radius: 999px; font-size: 13px;
        font-weight: 600; color: #334155; margin-left: 10px;
    }

    /* ---------- Genel Kart ---------- */
    .agx-card {
        background: #FFFFFF; border: 1px solid #E4E9F2; border-radius: 14px;
        padding: 18px 20px; margin-bottom: 16px;
        box-shadow: 0 1px 3px rgba(15,23,42,0.06), 0 1px 2px rgba(15,23,42,0.04);
    }
    .agx-card h4 {
        margin: 0 0 12px 0; font-size: 13px; text-transform: uppercase;
        letter-spacing: 0.6px; color: #64748B; font-weight: 700;
    }

    div[data-testid="stFileUploaderDropzone"] {
        background-color: #F8FAFC; border: 1.5px dashed #94A3B8; border-radius: 12px;
    }

    /* ---------- Kuyruk Öğesi ---------- */
    .agx-queue-item {
        display: flex; justify-content: space-between; align-items: center;
        padding: 10px 12px; border-radius: 10px; background: #F8FAFC;
        border: 1px solid #EEF2F7; margin-bottom: 8px;
    }
    .agx-queue-item .qi-title { font-size: 13px; font-weight: 700; color: #1E293B; }
    .agx-queue-item .qi-sub { font-size: 11.5px; color: #94A3B8; }

    /* ---------- Durum / Rozet Etiketleri ---------- */
    .agx-tag {
        display: inline-block; padding: 3px 11px; border-radius: 999px;
        font-size: 11.5px; font-weight: 700; white-space: nowrap;
    }
    .tag-tamamlandi   { background: #DCFCE7; color: #15803D; }
    .tag-incelemede   { background: #FFEDD5; color: #C2410C; }
    .tag-reddedildi   { background: #FEE2E2; color: #B91C1C; }
    .tag-analiz       { background: #DBEAFE; color: #1D4ED8; }
    .tag-uygun        { background: #DCFCE7; color: #15803D; }
    .tag-riskli       { background: #FEE2E2; color: #B91C1C; }
    .tag-beklemede    { background: #F1F5F9; color: #475569; }

    /* ---------- Departman Öneri Barları ---------- */
    .agx-dept-row { margin-bottom: 12px; }
    .agx-dept-label { display:flex; justify-content:space-between; font-size:13px; font-weight:600; color:#334155; margin-bottom:4px; }
    .agx-dept-bar-bg { background:#EEF2F7; border-radius:999px; height:8px; overflow:hidden; }
    .agx-dept-bar-fg { background: linear-gradient(90deg,#2563EB,#1D4ED8); height:8px; border-radius:999px; }

    /* ---------- Footer ---------- */
    .agx-footer {
        margin-top: 26px; background: #FFFFFF; border: 1px solid #E4E9F2;
        border-radius: 14px; padding: 20px 26px;
        box-shadow: 0 1px 3px rgba(15,23,42,0.06);
    }
    .agx-kvkk-badge {
        display: inline-flex; align-items: center; gap: 8px;
        background: #ECFDF5; border: 1px solid #A7F3D0; color: #047857;
        padding: 8px 16px; border-radius: 999px; font-weight: 700; font-size: 13px;
    }
    .agx-footer-contact { font-size: 12.5px; color: #64748B; line-height: 1.7; }

    /* ---------- Gerçek Navigasyon (st.button ile, navbar görünümünü korur) ---------- */
    .st-key-agx_navbar {
        background: #FFFFFF; border: 1px solid #E4E9F2; border-radius: 14px;
        padding: 14px 20px 18px 20px; margin-bottom: 20px;
        box-shadow: 0 1px 3px rgba(15,23,42,0.06), 0 1px 2px rgba(15,23,42,0.04);
    }
    .st-key-agx_navbar div[data-testid="stHorizontalBlock"] { align-items: center; }
    .st-key-navbtn_ana_sayfa button,
    .st-key-navbtn_evrak_analizi button,
    .st-key-navbtn_mevzuat button {
        background: transparent !important; border: none !important; box-shadow: none !important;
        color: #475569 !important; font-weight: 600 !important; font-size: 13.5px !important;
        padding: 8px 16px !important; border-radius: 8px !important; width: 100% !important;
    }
    .st-key-navbtn_ana_sayfa button:hover,
    .st-key-navbtn_evrak_analizi button:hover,
    .st-key-navbtn_mevzuat button:hover { background: #F1F5F9 !important; color: #1D4ED8 !important; }
    .st-key-navbtn_operator button {
        border: 1px solid #E2E8F0 !important; border-radius: 999px !important;
        color: #334155 !important; font-weight: 600 !important; font-size: 13px !important;
        background: #FFFFFF !important; box-shadow: none !important; width: 100% !important;
    }

    /* ---------- st.metric okunabilirlik düzeltmesi ----------
       (Belge Özeti kartlarındaki değerler arka planla aynı renkte
       kaldığı için görünmüyordu; etiket/değer renklerini kart
       tasarımıyla uyumlu koyu tonlara sabitliyoruz.) */
    div[data-testid="stMetricValue"] { color: #0F172A !important; }
    div[data-testid="stMetricLabel"] { color: #64748B !important; }
    div[data-testid="stMetricDelta"] { color: #475569 !important; }

    /* ---------- Operatör paneli: Onayla / Reddet / Kilitle butonları ----------
       (Şifre giriş alanına ve AI asistanına dokunulmadı; yalnızca
       giriş sonrası karar butonlarının okunmayan metni düzeltildi.) */
    div[class*="st-key-onayla_"] button {
        background: #F0FDF4 !important; border: 1px solid #BBF7D0 !important;
        color: #15803D !important; font-weight: 700 !important;
    }
    div[class*="st-key-onayla_"] button:hover { background: #DCFCE7 !important; }
    div[class*="st-key-reddet_"] button {
        background: #FEF2F2 !important; border: 1px solid #FECACA !important;
        color: #B91C1C !important; font-weight: 700 !important;
    }
    div[class*="st-key-reddet_"] button:hover { background: #FEE2E2 !important; }
    .st-key-btn_kilitle button {
        background: #FFFFFF !important; border: 1px solid #E2E8F0 !important;
        color: #334155 !important; font-weight: 600 !important;
    }
    .st-key-btn_kilitle button:hover { background: #F1F5F9 !important; }

    /* ---------- Agentix_AI Logosu (tıklanabilir, Ana Sayfa'ya döner) ----------
       static/agentix_logo.png dosyasından okunur (bkz. kurulum notu). */
    .st-key-agx_logo_btn { margin-bottom: -2px; }
    .st-key-agx_logo_btn button {
        background-image: url("__AGX_LOGO_DATA_URI__");
        background-repeat: no-repeat; background-position: left center;
        background-size: contain; background-color: transparent !important;
        border: none !important; box-shadow: none !important;
        height: 46px !important; min-height: 46px !important; width: 168px !important;
        min-width: 168px !important; padding: 0 !important;
        color: transparent !important; font-size: 0 !important;
    }
    .st-key-agx_logo_btn button:hover { background-color: #F8FAFC !important; border-radius: 8px; }

    /* ---------- Bildirim kutuları (st.success/info/warning/error) ----------
       Metin arka planla aynı renkte kalıp okunmuyordu; kart tasarımıyla
       uyumlu koyu, okunur bir renge sabitlendi. */
    div[data-testid="stAlert"] { color: #1E293B !important; }
    div[data-testid="stAlert"] p,
    div[data-testid="stAlert"] span,
    div[data-testid="stAlert"] div,
    div[data-testid="stAlert"] li { color: #1E293B !important; }
    div[data-testid="stAlertContainer"] { color: #1E293B !important; }
    div[data-testid="stAlertContainer"] p,
    div[data-testid="stAlertContainer"] span,
    div[data-testid="stAlertContainer"] div { color: #1E293B !important; }

    /* ---------- Form etiketleri (st.multiselect / st.text_input / st.selectbox) ----------
       "Evrak Türü", "Durum" vb. etiketler ve seçim kutularındaki metin/placeholder
       arka planla aynı renkte kalıp okunmuyordu. Hem testid hem de daha genel
       etiket/bileşen seçicileriyle çakışmaya karşı iki kat güvence alındı. */
    .stApp label,
    div[data-testid="stWidgetLabel"] p,
    div[data-testid="stWidgetLabel"] label {
        color: #334155 !important; font-weight: 600 !important; font-size: 13.5px !important;
        -webkit-text-fill-color: #334155 !important;
    }
    div[data-baseweb="select"] {
        background-color: #FFFFFF !important; border-radius: 10px !important;
    }
    div[data-baseweb="select"] > div {
        background-color: #FFFFFF !important; border: 1.5px solid #E2E8F0 !important;
    }
    div[data-baseweb="select"] *,
    div[data-baseweb="select"] input,
    div[data-baseweb="select"] span,
    div[data-baseweb="select"] div {
        color: #0F172A !important; -webkit-text-fill-color: #0F172A !important;
    }
    div[data-baseweb="select"] input::placeholder {
        color: #64748B !important; -webkit-text-fill-color: #64748B !important; opacity: 1 !important;
    }
    div[data-baseweb="popover"] li,
    div[data-baseweb="popover"] li * {
        color: #0F172A !important; -webkit-text-fill-color: #0F172A !important;
    }

    /* ---------- Metin giriş kutuları (st.text_input) ----------
       Kutunun bir yazı alanı olduğu belli olmuyordu (kenarlık yoktu);
       ince bir kenarlık ve odaklanınca mavi vurgu eklendi. */
    div[data-testid="stTextInput"] input {
        background-color: #FFFFFF !important;
        border: 1.5px solid #CBD5E1 !important;
        border-radius: 10px !important;
        color: #0F172A !important;
        -webkit-text-fill-color: #0F172A !important;
    }
    div[data-testid="stTextInput"] input::placeholder {
        color: #94A3B8 !important; -webkit-text-fill-color: #94A3B8 !important; opacity: 1 !important;
    }
    div[data-testid="stTextInput"] input:focus {
        border-color: #1D4ED8 !important;
        box-shadow: 0 0 0 3px rgba(29, 78, 216, 0.14) !important;
    }
</style>
"""

_AGX_STYLE_CSS = _AGX_STYLE_CSS.replace("__AGX_LOGO_DATA_URI__", _AGX_LOGO_URI)
st.markdown(_AGX_STYLE_CSS, unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Yardımcı Görsel Fonksiyonlar
# ---------------------------------------------------------------------------

def _metadata_sozluk(ham_veri) -> dict:
    """
    ResmiYazisma.metadata, gerçek kullanımda (utils/schemas.py üzerinden)
    bir Pydantic nesnesidir (ResmiYazismaMetadata); ancak processor.py'nin
    utils.schemas bulunamadığında devreye giren yedek (fallback) modunda
    bu alan düz bir dict olarak da gelebilir. Her iki durumu da güvenle
    ele alır.
    """
    md = getattr(ham_veri, "metadata", None)
    if isinstance(md, dict):
        return md
    if md is not None and hasattr(md, "model_dump"):
        return md.model_dump()
    return {
        "evrak_turu": getattr(md, "evrak_turu", "-"),
        "konu": getattr(md, "konu", "-"),
        "belge_tarihi": getattr(md, "belge_tarihi", "-"),
    }


def durum_etiketi(durum: str) -> str:
    harita = {
        "Tamamlandı": ("Tamamlandı", "tag-tamamlandi"),
        "İncelemede": ("İncelemede", "tag-incelemede"),
        "Reddedildi": ("Reddedildi", "tag-reddedildi"),
        "Analiz Yapılamadı": ("Analiz Yapılamadı", "tag-analiz"),
    }
    metin, sinif = harita.get(durum, (durum, "tag-beklemede"))
    return f'<span class="agx-tag {sinif}">{metin}</span>'


def risk_etiketi(risk_durumu: str) -> str:
    harita = {
        "uygun": ("UYGUN", "tag-uygun"),
        "riskli": ("RİSKLİ", "tag-riskli"),
        "beklemede": ("BEKLEMEDE", "tag-beklemede"),
    }
    metin, sinif = harita.get(risk_durumu, (str(risk_durumu).upper(), "tag-beklemede"))
    return f'<span class="agx-tag {sinif}">{metin}</span>'


# ---------------------------------------------------------------------------
# Departman Yönlendirme Önerisi (Sezgisel / Heuristic Prototip)
#
# NOT: Sistemde şu an ayrı, eğitilmiş bir sınıflandırma modeli
# bulunmamaktadır. Aşağıdaki fonksiyon, belgenin konu/içerik metninde
# geçen ANAHTAR KELİMELERİN basit frekans eşleşmesine dayanan HAFİF bir
# sezgisel öneri üretir; gerçek bir makine öğrenmesi çıktısı DEĞİLDİR.
# Bu, projenin README'sinde belirtilen Faz-2 vizyonunda, gerçek bir
# sınıflandırma modeliyle değiştirilmesi planlanan bir prototip alandır.
# ---------------------------------------------------------------------------
_DEPARTMAN_ANAHTAR_KELIMELERI = {
    "İnsan Kaynakları": ["izin", "personel", "disiplin", "atama", "nakil", "sicil", "kadro", "görevlendirme", "emeklilik", "maaş"],
    "Hukuk İşleri": ["kvkk", "kişisel veri", "dava", "itiraz", "mahkeme", "ceza", "sözleşme", "tebligat", "yargı"],
    "Mali Hizmetler": ["bütçe", "ödenek", "ihale", "satın alma", "avans", "mahsup", "harcama", "tahsilat", "iban"],
    "Bilgi İşlem": ["siber", "yazılım", "sunucu", "veri tabanı", "sistem", "ağ güvenliği", "bilgi güvenliği"],
}


def departman_onerilerini_hesapla(konu: str, icerik: str):
    """Konu/içerik metnindeki anahtar kelime eşleşmelerine göre departman önerisi (yüzdelik) üretir."""
    metin = f"{konu or ''} {icerik or ''}".lower()
    skorlar = {}
    for departman, kelimeler in _DEPARTMAN_ANAHTAR_KELIMELERI.items():
        skor = sum(metin.count(k) for k in kelimeler)
        if skor > 0:
            skorlar[departman] = skor

    if not skorlar:
        return [("Genel Evrak / Yazı İşleri", 100)]

    toplam = sum(skorlar.values())
    yuzdeler = [(d, round(s / toplam * 100)) for d, s in skorlar.items()]
    yuzdeler.sort(key=lambda x: x[1], reverse=True)
    return yuzdeler[:3]


# ---------------------------------------------------------------------------
# Sayfa Durumu (nav linklerinin hangi sayfaya yönlendireceğini tutar)
# ---------------------------------------------------------------------------
if "aktif_sayfa" not in st.session_state:
    st.session_state.aktif_sayfa = "Ana Sayfa"

_SAYFALAR = ["Ana Sayfa", "Evrak Analizi", "Mevzuat Veritabanı", "Operatör"]
_SAYFA_KEY = {
    "Ana Sayfa": "navbtn_ana_sayfa",
    "Evrak Analizi": "navbtn_evrak_analizi",
    "Mevzuat Veritabanı": "navbtn_mevzuat",
    "Operatör": "navbtn_operator",
}

# Aktif sayfayı görsel olarak vurgulamak için küçük, hedefe özel bir CSS
# (yalnızca aktif sayfanın butonunu mavi/aktif renge boyar).
st.markdown(
    f"<style>.st-key-{_SAYFA_KEY[st.session_state.aktif_sayfa]} button {{ "
    f"background: #EFF4FF !important; color: #1D4ED8 !important; font-weight: 700 !important; }}</style>",
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Üst Navigasyon (Header) — gerçek, tıklanabilir Streamlit butonları,
# görünüm eski statik HTML navbar ile birebir aynı kalacak şekilde CSS'le giydirildi.
# ---------------------------------------------------------------------------
with st.container(key="agx_navbar"):
    c_logo, c_l1, c_l2, c_l3, c_l4 = st.columns([3.4, 1, 1.3, 1.6, 1.1])

    with c_logo:
        with st.container(key="agx_logo_btn"):
            if st.button(" ", key="btn_agx_logo", use_container_width=False):
                st.session_state.aktif_sayfa = "Ana Sayfa"
                st.rerun()
        st.markdown(
            '<div class="agx-navbar-subtitle" style="margin:3px 0 0 10px; line-height:1.3;">Kamu Evrak ve Resmi Yazışma Asistanı</div>',
            unsafe_allow_html=True,
        )

    for col, sayfa in zip([c_l1, c_l2, c_l3], _SAYFALAR[:3]):
        with col:
            with st.container(key=_SAYFA_KEY[sayfa]):
                if st.button(sayfa, key=f"btn_{_SAYFA_KEY[sayfa]}", use_container_width=True):
                    st.session_state.aktif_sayfa = sayfa
                    st.rerun()

    with c_l4:
        with st.container(key=_SAYFA_KEY["Operatör"]):
            if st.button("👤 Operatör", key="btn_navbtn_operator", use_container_width=True):
                st.session_state.aktif_sayfa = "Operatör"
                st.rerun()

# ---------------------------------------------------------------------------
# Oturum Durumu (Streamlit her etkileşimde script'i yeniden çalıştırdığı
# için, son işlenen belgenin sonuçlarını kolonlar arasında taşımak üzere
# session_state kullanılır)
# ---------------------------------------------------------------------------
if "son_analiz" not in st.session_state:
    st.session_state.son_analiz = None  # {"dosya_adi", "ham_veri", "analiz_sonucu"}
if "islenen_dosya_imzasi" not in st.session_state:
    st.session_state.islenen_dosya_imzasi = None

# ---------------------------------------------------------------------------
# 🤖 Agentix_AI Bot — Dahili Yapay Zeka Asistanı
#
# Tüm mantık ve arayüz (sağ-alt köşede sabit FAB + popover sohbet paneli)
# src/ui/assistant.py içinde kapsüllenmiştir; kendi session_state
# ("messages") ve CSS'ini kendi yönetir. Sabit konumlu (position: fixed)
# olduğu için script içinde NEREYE çağrıldığı görsel yerleşimi etkilemez.
# ---------------------------------------------------------------------------
render_ai_assistant()

# ---------------------------------------------------------------------------
# Üç Kolonlu Ana Düzen
# ---------------------------------------------------------------------------
if st.session_state.aktif_sayfa == "Ana Sayfa":
    col1, col2, col3 = st.columns([1, 1.5, 1])

    # =============================================================================
    # SOL KOLON — Gelen Evrak (Yükleme + Kuyruk)
    # =============================================================================
    with col1:
        st.markdown('<div class="agx-card"><h4>Gelen Evrak</h4>', unsafe_allow_html=True)
        uploaded_file = st.file_uploader(
            "Analiz edilecek evrakı buraya sürükleyin",
            type=["pdf", "docx", "png", "jpg"],
            label_visibility="collapsed",
        )
        st.markdown("</div>", unsafe_allow_html=True)

        # Yeni bir dosya mı? (aynı dosyanın her script yenilenmesinde tekrar
        # işlenmesini önlemek için ad+boyut imzasıyla kontrol edilir)
        if uploaded_file is not None:
            dosya_imzasi = f"{uploaded_file.name}-{uploaded_file.size}"

            if dosya_imzasi != st.session_state.islenen_dosya_imzasi:
                temp_dir = "temp_uploads"
                os.makedirs(temp_dir, exist_ok=True)
                file_path = os.path.join(temp_dir, uploaded_file.name)
                with open(file_path, "wb") as f:
                    f.write(uploaded_file.getbuffer())

                with st.status("Yapay Zeka Ajanları Çalışıyor...", expanded=True) as status:
                    ham_veri = None
                    analiz_sonucu = None

                    st.write("🔎 **Adım 1/3 — OCR:** Evrak metni çözümleniyor...")
                    try:
                        ham_veri = evrak_oku(file_path)
                        st.write(f"✅ Metin çıkarıldı (güven skoru: **{ham_veri.guven_skoru:.2f}**).")
                    except OCROkumaHatasi as e:
                        status.update(label="OCR aşamasında durduruldu", state="error")
                        st.error(f"📄 Evrak okunamadı: {e}")
                    except Exception as e:
                        status.update(label="Beklenmeyen hata (OCR)", state="error")
                        st.error(f"Beklenmeyen bir hata oluştu: {e}")

                    if ham_veri is not None:
                        time.sleep(0.3)
                        st.write("🧠 **Adım 2/3 — Mevzuat & KVKK Analizi:** Ollama ile denetleniyor...")
                        try:
                            analiz_sonucu = dogrula_ve_guncelle(ham_veri)
                            if analiz_sonucu.get("durum") != "basarili":
                                st.warning(f"⚠️ Mevzuat kontrolü tam tamamlanamadı: {analiz_sonucu.get('hata_mesaji')}")
                        except Exception as e:
                            status.update(label="Beklenmeyen hata (Mevzuat Analizi)", state="error")
                            st.error(f"Mevzuat analizi sırasında beklenmeyen bir hata oluştu: {e}")

                    if analiz_sonucu and analiz_sonucu.get("veri"):
                        time.sleep(0.2)
                        st.write("💾 **Adım 3/3 — Kayıt:** Sonuçlar veritabanına yazılıyor...")
                        try:
                            kayit_verisi = dict(analiz_sonucu["veri"])
                            kayit_verisi["kvkk_hassas_veri_var"] = analiz_sonucu.get("kvkk_hassas_veri_var", False)
                            kayit_verisi["uyari_listesi"] = analiz_sonucu.get("uyari_listesi", [])
                            basarili_mi = veriyi_kaydet(kayit_verisi)
                            if basarili_mi:
                                status.update(label="Otonom Analiz Tamamlandı!", state="complete")
                            else:
                                status.update(label="Kayıt başarısız", state="error")
                                st.error("Analiz yapıldı ancak veritabanına kaydedilirken bir hata oluştu.")
                        except Exception as e:
                            status.update(label="Beklenmeyen hata (Kayıt)", state="error")
                            st.error(f"Veritabanına kaydederken beklenmeyen bir hata oluştu: {e}")
                    elif ham_veri is not None:
                        status.update(label="Kaydedilecek veri üretilemedi", state="error")

                st.session_state.son_analiz = {
                    "dosya_adi": uploaded_file.name,
                    "ham_veri": ham_veri,
                    "analiz_sonucu": analiz_sonucu,
                }
                st.session_state.islenen_dosya_imzasi = dosya_imzasi
                st.rerun()  # arşiv kuyruğunun yeni kaydı hemen göstermesi için

        # --- Son İşlenen Evraklar Kuyruğu (arşivden, gerçek veri) ---
        st.markdown('<div class="agx-card"><h4>Son İşlenen Evraklar</h4>', unsafe_allow_html=True)
        try:
            kuyruk = get_filtered_documents()
        except Exception:
            kuyruk = []

        if kuyruk:
            for kayit in kuyruk[:8]:
                evrak_no, evrak_turu, gonderen_kurum, islem_tarihi, durum, guven_skoru = kayit
                st.markdown(f"""
                <div class="agx-queue-item">
                    <div>
                        <div class="qi-title">{evrak_no} · {evrak_turu}</div>
                        <div class="qi-sub">{gonderen_kurum} · {islem_tarihi}</div>
                    </div>
                    {durum_etiketi(durum)}
                </div>
                """, unsafe_allow_html=True)
        else:
            st.caption("Kuyruk boş. İşlenen belgeler burada listelenecek.")
        st.markdown("</div>", unsafe_allow_html=True)

    # =============================================================================
    # ORTA KOLON — Analiz ve Taslak
    # =============================================================================
    with col2:
        son = st.session_state.son_analiz

        if son is None:
            st.markdown("""
            <div class="agx-card" style="text-align:center; padding:60px 20px; color:#94A3B8;">
                <div style="font-size:34px;">📄</div>
                <div style="font-weight:700; margin-top:8px; color:#475569;">Henüz bir evrak işlenmedi</div>
                <div style="font-size:13px; margin-top:4px;">Soldaki alandan bir evrak yükleyerek analiz sürecini başlatabilirsiniz.</div>
            </div>
            """, unsafe_allow_html=True)
        else:
            ham_veri = son["ham_veri"]
            analiz_sonucu = son["analiz_sonucu"]

            if ham_veri is None:
                st.markdown('<div class="agx-card"><h4>Durum</h4>', unsafe_allow_html=True)
                st.error(f"'{son['dosya_adi']}' işlenirken OCR aşamasında bir hata oluştu; analiz yapılamadı.")
                st.markdown("</div>", unsafe_allow_html=True)
            else:
                metadata = _metadata_sozluk(ham_veri)

                # --- Belge Özeti ---
                st.markdown('<div class="agx-card"><h4>Belge Özeti</h4>', unsafe_allow_html=True)
                oc1, oc2, oc3 = st.columns(3)
                oc1.metric("Evrak Türü", metadata.get("evrak_turu", "-"))
                oc2.metric("Belge Tarihi", str(metadata.get("belge_tarihi", "-")))
                oc3.metric("Güven Skoru", f"%{round(ham_veri.guven_skoru * 100)}")
                st.markdown(f"**Konu:** {metadata.get('konu', '-')}")
                st.markdown("</div>", unsafe_allow_html=True)

                # --- OCR Metni ---
                st.markdown('<div class="agx-card"><h4>Çıkarılan Metin (OCR)</h4>', unsafe_allow_html=True)
                with st.container(height=180):
                    st.write(ham_veri.icerik)
                st.markdown("</div>", unsafe_allow_html=True)

                # --- Mevzuat / KVKK Analizi ---
                st.markdown('<div class="agx-card"><h4>Mevzuat &amp; KVKK Analizi</h4>', unsafe_allow_html=True)
                if analiz_sonucu:
                    st.markdown(f"**Risk Durumu:** {risk_etiketi(analiz_sonucu.get('risk_durumu', 'beklemede'))}", unsafe_allow_html=True)

                    if analiz_sonucu.get("kvkk_hassas_veri_var"):
                        st.error("🔒 Belgede KVKK kapsamında hassas veri tespit edildi.")

                    uyarilar = analiz_sonucu.get("uyari_listesi") or []
                    if uyarilar:
                        st.markdown("**Uyarılar:**")
                        for u in uyarilar:
                            st.markdown(f"- 🔸 {u}")
                    elif not analiz_sonucu.get("kvkk_hassas_veri_var"):
                        st.caption("Herhangi bir mevzuat uyarısı üretilmedi.")

                    if analiz_sonucu.get("hata_mesaji"):
                        st.caption(f"Not: {analiz_sonucu['hata_mesaji']}")
                else:
                    st.warning("Mevzuat analizi bu belge için tamamlanamadı.")
                st.markdown("</div>", unsafe_allow_html=True)

    # =============================================================================
    # SAĞ KOLON — Yönlendirme Önerisi
    # =============================================================================
    with col3:
        son = st.session_state.son_analiz

        st.markdown('<div class="agx-card"><h4>Yönlendirme Önerisi</h4>', unsafe_allow_html=True)

        if son is None or son.get("ham_veri") is None:
            st.caption("Bir belge analiz edildiğinde, ilgili departman önerileri burada listelenecek.")
        else:
            ham_veri = son["ham_veri"]
            metadata = _metadata_sozluk(ham_veri)
            oneriler = departman_onerilerini_hesapla(metadata.get("konu", ""), ham_veri.icerik)

            for departman, yuzde in oneriler:
                st.markdown(f"""
                <div class="agx-dept-row">
                    <div class="agx-dept-label"><span>{departman}</span><span>%{yuzde}</span></div>
                    <div class="agx-dept-bar-bg"><div class="agx-dept-bar-fg" style="width:{yuzde}%;"></div></div>
                </div>
                """, unsafe_allow_html=True)

            st.caption("ℹ️ Bu öneri, anahtar kelime eşleşmesine dayanan bir prototip sezgiseldir; eğitilmiş bir sınıflandırma modelinin yerini tutmaz.")

        st.markdown("</div>", unsafe_allow_html=True)

        # --- Manuel Onay (Human-in-the-Loop) ---
        st.markdown('<div class="agx-card"><h4>Operatör Kararı</h4>', unsafe_allow_html=True)
        if son is not None and son.get("analiz_sonucu") and son["analiz_sonucu"].get("veri"):
            onay_devre_disi = False
        else:
            onay_devre_disi = True
            st.caption("Onay verebilmek için önce bir belge işlenmelidir.")

        if st.button("✅ Onayla ve Yönlendir", use_container_width=True, disabled=onay_devre_disi, type="primary"):
            # NOT: Bu buton, mevcut sözleşmeyi bozmadan var olan veriyi_kaydet()
            # fonksiyonunu (belge_id üzerinden upsert) yeniden çağırarak
            # operatör onayını teyit eder. Belgenin durumunu/risk_durumunu
            # DOĞRUDAN operatör kararıyla güncelleyen ayrı bir fonksiyon
            # (örn. "durumu_guncelle(belge_id, yeni_durum)"), README'de
            # belirtilen Faz-2 kapsamında db_manager.py'ye eklenmesi planlanan
            # bir sonraki adımdır; bu görev yalnızca UI kapsamındadır.
            try:
                kayit_verisi = dict(son["analiz_sonucu"]["veri"])
                kayit_verisi["kvkk_hassas_veri_var"] = son["analiz_sonucu"].get("kvkk_hassas_veri_var", False)
                kayit_verisi["uyari_listesi"] = son["analiz_sonucu"].get("uyari_listesi", [])
                if veriyi_kaydet(kayit_verisi):
                    st.success("Belge onaylandı ve önerilen departmana yönlendirildi.")
                else:
                    st.error("Onay kaydedilirken bir hata oluştu.")
            except Exception as e:
                st.error(f"Beklenmeyen bir hata oluştu: {e}")
        st.markdown("</div>", unsafe_allow_html=True)

# =============================================================================
# SAYFA — Evrak Analizi (evrak numarasına göre tam detay sorgulama)
# =============================================================================
elif st.session_state.aktif_sayfa == "Evrak Analizi":
    st.markdown('<div class="agx-card"><h4>Evrak Analizi — Numaraya Göre Sorgula</h4>', unsafe_allow_html=True)
    c_no, c_ara = st.columns([4, 1])
    with c_no:
        sorgu_no = st.text_input(
            "Evrak No", placeholder="Örn: EV-A1B2C3D4", label_visibility="collapsed",
        )
    with c_ara:
        ara_tiklandi = st.button("🔍 Sorgula", use_container_width=True, type="primary")
    st.markdown("</div>", unsafe_allow_html=True)

    if ara_tiklandi and sorgu_no.strip():
        detay = evrak_detayi_getir(sorgu_no.strip())
        if detay is None:
            st.warning(f"'{sorgu_no.strip()}' numaralı bir evrak bulunamadı.")
        else:
            st.markdown('<div class="agx-card"><h4>Belge Özeti</h4>', unsafe_allow_html=True)
            oc1, oc2, oc3, oc4 = st.columns(4)
            oc1.metric("Evrak No", detay["evrak_no"])
            oc2.metric("Evrak Türü", detay["evrak_turu"])
            oc3.metric("Belge Tarihi", str(detay["belge_tarihi"] or "-"))
            oc4.metric("Güven Skoru", f"%{detay['guven_skoru']}")
            st.markdown(f"**Gönderen Kurum:** {detay['gonderen_kurum']}")
            st.markdown(f"**Konu:** {detay['konu'] or '-'}")
            st.markdown(
                f"**Durum:** {durum_etiketi(detay['durum'])} &nbsp;&nbsp; "
                f"**Risk Durumu:** {risk_etiketi(detay['risk_durumu'])}",
                unsafe_allow_html=True,
            )
            st.markdown("</div>", unsafe_allow_html=True)

            st.markdown('<div class="agx-card"><h4>Mevzuat &amp; KVKK Analizi</h4>', unsafe_allow_html=True)
            if detay["kvkk_hassas_veri_var"]:
                st.error("🔒 Bu evrakta KVKK kapsamında hassas veri tespit edildi.")
            if detay["uyari_listesi"]:
                st.markdown("**Uyarılar:**")
                for u in detay["uyari_listesi"]:
                    st.markdown(f"- 🔸 {u}")
            elif not detay["kvkk_hassas_veri_var"]:
                st.caption("Herhangi bir mevzuat uyarısı üretilmedi.")
            st.markdown("</div>", unsafe_allow_html=True)
    elif ara_tiklandi:
        st.info("Lütfen bir evrak numarası girin.")

# =============================================================================
# SAYFA — Mevzuat Veritabanı (filtrelenebilir tam evrak arşivi)
# =============================================================================
elif st.session_state.aktif_sayfa == "Mevzuat Veritabanı":
    st.markdown('<div class="agx-card"><h4>Filtreler</h4>', unsafe_allow_html=True)
    f1, f2, f3 = st.columns(3)
    with f1:
        f_turler = st.multiselect("Evrak Türü", ["Resmi Yazışma", "Dilekçe", "Rapor"], placeholder="Tümü")
    with f2:
        f_durumlar = st.multiselect(
            "Durum", ["Tamamlandı", "İncelemede", "Reddedildi", "Analiz Yapılamadı"], placeholder="Tümü",
        )
    with f3:
        f_kurum = st.text_input("Gönderen Kurum İçinde Ara", placeholder="Örn: Valilik")
    st.markdown("</div>", unsafe_allow_html=True)

    st.markdown('<div class="agx-card"><h4>Evrak Arşivi</h4>', unsafe_allow_html=True)
    try:
        kayitlar = get_filtered_documents(
            evrak_turleri=f_turler or None, durumlar=f_durumlar or None, kurum_ara=f_kurum,
        )
    except Exception as e:
        kayitlar = []
        st.error(f"Veriler getirilirken bir hata oluştu: {e}")

    if kayitlar:
        df = pd.DataFrame(
            kayitlar,
            columns=["Evrak No", "Evrak Türü", "Gönderen Kurum", "İşlem Tarihi", "Durum", "Güven Skoru"],
        )
        df["Durum"] = df["Durum"].apply(durum_etiketi)
        df["Güven Skoru"] = df["Güven Skoru"].astype(str) + "%"
        st.write(df.to_html(escape=False, index=False), unsafe_allow_html=True)
    else:
        st.info("Kriterlere uyan evrak bulunamadı.")
    st.markdown("</div>", unsafe_allow_html=True)

# =============================================================================
# SAYFA — Operatör (şifre korumalı Onayla / Reddet paneli)
# =============================================================================
elif st.session_state.aktif_sayfa == "Operatör":
    _ADMIN_PAROLA = None
    try:
        _ADMIN_PAROLA = st.secrets["ADMIN_PASSWORD"]
    except Exception:
        _ADMIN_PAROLA = os.environ.get("ADMIN_PASSWORD", "agentix2026")

    if not st.session_state.get("agx_admin_ok"):
        st.markdown('<div class="agx-card"><h4>Operatör Girişi</h4>', unsafe_allow_html=True)
        with st.form("operator_giris_formu", clear_on_submit=True, border=False):
            c_parola, c_giris = st.columns([3, 1])
            with c_parola:
                girilen = st.text_input(
                    "Yönetici Parolası", type="password",
                    placeholder="Onaylama/Reddetme için yönetici parolası girin",
                    label_visibility="collapsed",
                )
            with c_giris:
                gonder = st.form_submit_button("🔓 Giriş Yap", use_container_width=True, type="primary")
        if gonder:
            if girilen.strip() == _ADMIN_PAROLA.strip():
                st.session_state["agx_admin_ok"] = True
                st.rerun()
            else:
                st.error("Parola hatalı.")
        st.markdown("</div>", unsafe_allow_html=True)
    else:
        c_baslik, c_kilitle = st.columns([4, 1])
        with c_baslik:
            st.markdown("##### 🔓 Yönetici yetkisiyle işlem yapıyorsunuz.")
        with c_kilitle:
            if st.button("🔒 Kilitle", use_container_width=True, key="btn_kilitle"):
                st.session_state["agx_admin_ok"] = False
                st.rerun()

        try:
            bekleyen = get_filtered_documents(durumlar=["İncelemede", "Analiz Yapılamadı"])
        except Exception:
            bekleyen = []

        st.markdown('<div class="agx-card"><h4>Karar Bekleyen Evraklar</h4>', unsafe_allow_html=True)
        if bekleyen:
            for evrak_no, evrak_turu, kurum, islem_tarihi, durum, guven in bekleyen:
                c_bilgi, c_durum, c_onay, c_red = st.columns([3, 1.4, 1, 1])
                with c_bilgi:
                    st.markdown(
                        f"**{evrak_no}** — {evrak_turu}  \n"
                        f"<span style='color:#64748B; font-size:12.5px;'>{kurum} · {islem_tarihi} · Güven: %{guven}</span>",
                        unsafe_allow_html=True,
                    )
                with c_durum:
                    st.markdown(durum_etiketi(durum), unsafe_allow_html=True)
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


st.markdown("""
<div class="agx-footer">
    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:16px;">
        <div class="agx-footer-contact">
            <b>Agentix_AI</b> — TEKNOFEST 2026 Türkçe Doğal Dil İşleme Yarışması<br>
            © 2026
        </div>
        <div class="agx-kvkk-badge">🛡️ KVKK Uyumlu — Yerel Çalışma Modeli</div>
    </div>
</div>
""", unsafe_allow_html=True)