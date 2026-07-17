"""
src/ui/assistant.py
--------------------
AGENTIX AI - Kamu Mevzuat & Karar Destek Asistanı (Chat modülü)

Sayfanın SAĞ ALT köşesinde sabit duran (scroll ile hareket etmeyen),
AGENTIX AI robot logosunu taşıyan yuvarlak bir simge olarak görünür.
Tıklanınca üzerinde sohbet arayüzü açılan bir popover'dır.

app.py içinden tek satırla çağrılır (sayfanın herhangi bir yerinde
çağrılabilir, konumu CSS ile sabitlenmiştir):
    from src.ui.assistant import render_ai_assistant
    render_ai_assistant()
"""

import base64
import random
import re
import time
from pathlib import Path

import streamlit as st

from src.database.db_manager import get_filtered_documents, evrak_detayi_getir

# ---------------------------------------------------------------------------
# Logo (assets/agentix_bot_icon.png) — projede birkaç olası konum denenir
# ---------------------------------------------------------------------------
_HERE = Path(__file__).resolve()
_ICON_CANDIDATES = [
    _HERE.parent.parent / "assets" / "agentix_bot_icon.png",         # src/assets/...
    _HERE.parent.parent.parent / "assets" / "agentix_bot_icon.png",  # <proje_kökü>/assets/...
    _HERE.parent / "assets" / "agentix_bot_icon.png",                # src/ui/assets/...
]


@st.cache_data(show_spinner=False)
def _load_icon_base64() -> str:
    """Logoyu CSS'te data-URI olarak kullanabilmek için base64'e çevirir."""
    for path in _ICON_CANDIDATES:
        try:
            if path.exists():
                return base64.b64encode(path.read_bytes()).decode()
        except Exception:
            continue
    return ""


def _assistant_css() -> str:
    icon_b64 = _load_icon_base64()
    icon_rule = (
        f'background-image: url("data:image/png;base64,{icon_b64}");'
        if icon_b64
        else ""
    )

    return f"""
    <style>
        /* Buton ve panel için sabit konum + tam yuvarlak görünüm.
           st.container(key="agx_assistant_fab") sayesinde .st-key-agx_assistant_fab
           sınıfı üzerinden güvenilir şekilde hedefleniyor. */
        .st-key-agx_assistant_fab {{
            position: fixed !important;
            bottom: 28px;
            right: 28px;
            width: 64px !important;
            height: 64px !important;
            z-index: 9999;
        }}
        /* Elemanın normalde kapladığı satırı sıfırlayıp sayfada boşluk/şerit bırakmamak için */
        .st-key-agx_assistant_fab > div {{
            height: 100% !important;
        }}

        .st-key-agx_assistant_fab div[data-testid="stPopover"] {{
            width: 64px !important;
            height: 64px !important;
        }}
        .st-key-agx_assistant_fab button {{
            width: 64px !important;
            height: 64px !important;
            min-width: 64px !important;
            padding: 0 !important;
            border-radius: 999px !important;
            border: 2px solid rgba(29, 78, 216, 0.35) !important;
            background-color: #0F172A !important;
            {icon_rule}
            background-size: 72% !important;
            background-repeat: no-repeat !important;
            background-position: center !important;
            box-shadow: 0 4px 18px rgba(15, 23, 42, 0.28), 0 0 14px rgba(29, 78, 216, 0.25);
            transition: transform 0.15s ease, box-shadow 0.15s ease;
            overflow: hidden !important;
        }}
        .st-key-agx_assistant_fab button:hover {{
            transform: scale(1.08);
            box-shadow: 0 4px 22px rgba(15, 23, 42, 0.32), 0 0 20px rgba(29, 78, 216, 0.4);
        }}
        /* Buton üzerindeki metin/emoji etiketini tamamen gizle (logo görünsün) */
        .st-key-agx_assistant_fab button p,
        .st-key-agx_assistant_fab button span,
        .st-key-agx_assistant_fab button div[data-testid="stMarkdownContainer"] {{
            font-size: 0 !important;
            line-height: 0 !important;
            color: transparent !important;
        }}

        /* ---------- Popover içeriği (sohbet paneli) ----------
           Uygulamanın geri kalanıyla aynı "açık, kurumsal" tasarım diline
           taşındı; hafif mavimsi bir tonlamayla düz beyazdan ayrıştırıldı.
           Tüm renkler !important ile sabitlendi ki genel Streamlit tema
           ayarından (config.toml -> [theme] base) bağımsız çalışsın. */
        div[data-testid="stPopoverBody"] {{
            min-width: 360px;
            max-width: 380px;
            background: linear-gradient(180deg, #F3F7FF 0%, #FBFCFE 55%) !important;
            border: 1px solid #DCE4F2 !important;
            border-radius: 16px !important;
            box-shadow: 0 12px 32px rgba(15, 23, 42, 0.16) !important;
            padding: 18px !important;
        }}
        div[data-testid="stPopoverBody"],
        div[data-testid="stPopoverBody"] p,
        div[data-testid="stPopoverBody"] span,
        div[data-testid="stPopoverBody"] label,
        div[data-testid="stPopoverBody"] div {{
            color: #0F172A;
        }}

        .agx-assistant-header {{
            display: flex;
            align-items: center;
            gap: 8px;
            margin-bottom: 4px;
        }}
        .agx-assistant-header span.title {{
            font-size: 13.5px;
            text-transform: uppercase;
            letter-spacing: 0.6px;
            color: #0F172A !important;
            font-weight: 800;
        }}
        .agx-assistant-dot {{
            width: 8px;
            height: 8px;
            border-radius: 999px;
            background: #1D4ED8;
            box-shadow: 0 0 6px rgba(29, 78, 216, 0.55);
            flex-shrink: 0;
        }}
        .agx-assistant-sub {{
            color: #64748B !important;
            font-size: 12.5px;
            margin: 0 0 12px 0;
            line-height: 1.5;
            padding-bottom: 12px;
            border-bottom: 1px solid #E2E8F0;
        }}

        /* Sohbet balonları (asistan + kullanıcı) */
        div[data-testid="stPopoverBody"] div[data-testid="stChatMessage"] {{
            background-color: #EAF1FC !important;
            border: 1px solid #D6E3F5 !important;
            border-radius: 12px !important;
        }}
        div[data-testid="stPopoverBody"] div[data-testid="stChatMessage"] p,
        div[data-testid="stPopoverBody"] div[data-testid="stChatMessage"] span,
        div[data-testid="stPopoverBody"] div[data-testid="stChatMessage"] li {{
            color: #0F172A !important;
        }}
        div[data-testid="stPopoverBody"] div[data-testid="stChatMessage"] strong {{
            color: #1D4ED8 !important;
        }}

        /* Mesaj giriş kutusu — kenarlık eklendi, bir yazı alanı olduğu belli olsun */
        div[data-testid="stPopoverBody"] div[data-testid="stTextInput"] input {{
            background-color: #F5F8FE !important;
            border: 1.5px solid #B9C7DE !important;
            color: #0F172A !important;
            border-radius: 10px !important;
        }}
        div[data-testid="stPopoverBody"] div[data-testid="stTextInput"] input::placeholder {{
            color: #94A3B8 !important;
            opacity: 1 !important;
        }}
        div[data-testid="stPopoverBody"] div[data-testid="stTextInput"] input:focus {{
            border-color: #1D4ED8 !important;
            box-shadow: 0 0 0 3px rgba(29, 78, 216, 0.14) !important;
        }}
        div[data-testid="stPopoverBody"] .stFormSubmitButton button {{
            background-color: #1D4ED8 !important;
            color: #FFFFFF !important;
            border: none !important;
            border-radius: 10px !important;
            font-weight: 700 !important;
        }}
        div[data-testid="stPopoverBody"] .stFormSubmitButton button:hover {{
            background-color: #1E40AF !important;
        }}

        /* Önerilen soru çipleri (küçük, yuvarlak butonlar) — sarmalı (flex) satır */
        .st-key-agx_quick_chips > div {{
            display: flex !important;
            flex-wrap: wrap !important;
            gap: 6px !important;
        }}
        .st-key-agx_quick_chips button {{
            border-radius: 999px !important;
            font-size: 12px !important;
            padding: 4px 12px !important;
            height: auto !important;
            min-height: 0 !important;
            width: auto !important;
            border: 1px solid #BFDBFE !important;
            background-color: #EFF6FF !important;
            color: #1D4ED8 !important;
            font-weight: 600 !important;
            white-space: nowrap !important;
        }}
        .st-key-agx_quick_chips button:hover {{
            background-color: #DBEAFE !important;
        }}
    </style>
    """


_WELCOME_MESSAGE = (
    "Merhaba! Ben **AGENTIX AI Karar Destek Asistanı**. Kamu mevzuatları, "
    "KVKK maskeleme kuralları veya sistemdeki evrakların güncel durumları "
    "hakkında dilediğiniz soruyu sorabilirsiniz. Size nasıl yardımcı olabilirim?"
)

# Sohbet henüz yeni başlamışken (sadece karşılama mesajı varken) gösterilen,
# tek tıkla sorulabilecek örnek sorular.
_ONERILEN_SORULAR = [
    "Kaç evrak inceleniyor?",
    "KVKK maskeleme nasıl çalışıyor?",
    "Mevzuat uyum süreci nasıl işliyor?",
]


def init_assistant_state() -> None:
    """Sohbet geçmişini başlatır (sayfa yenilendiğinde silinmez)."""
    if "messages" not in st.session_state:
        st.session_state.messages = [{"role": "assistant", "content": _WELCOME_MESSAGE}]


def _kullanici_mesaji_gonder(soru: str) -> None:
    """
    Kullanıcı mesajını geçmişe ekler ve bir yanıt üretilmesi gerektiğini
    işaretler. Hem soru çipleri hem de mesaj formu bu fonksiyonu kullanır.
    """
    soru = (soru or "").strip()
    if not soru:
        return
    st.session_state.messages.append({"role": "user", "content": soru})
    st.session_state["agx_bekleyen_soru"] = soru
    st.rerun()


def _yazarak_goster(placeholder, tam_metin: str) -> None:
    """
    Asistan cevabını daktilo/typing efektiyle karakter karakter değil,
    ~25 adımda göstererek daha "canlı" bir sohbet hissi verir.
    """
    adim_sayisi = 24
    uzunluk = len(tam_metin)
    adim = max(1, uzunluk // adim_sayisi)
    for i in range(0, uzunluk, adim):
        placeholder.markdown(tam_metin[: i + adim] + "▌")
        time.sleep(0.012)
    placeholder.markdown(tam_metin)


def get_db_stats_summary() -> str:
    """Veritabanından anlık istatistik özeti üretir."""
    try:
        evraklar = get_filtered_documents()
        toplam = len(evraklar)
        riskli = sum(1 for x in evraklar if x[4] == "İncelemede")
        tamamlanan = sum(1 for x in evraklar if x[4] == "Tamamlandı")
        reddedilen = toplam - riskli - tamamlanan
        parcalar = [
            f"Sistemde şu an toplam **{toplam}** evrak kayıtlı.",
            f"**{riskli}** adedi incelemede,",
            f"**{tamamlanan}** adedi tamamlandı,",
            f"**{reddedilen}** adedi reddedildi." if reddedilen > 0 else "reddedilen evrak bulunmuyor.",
        ]
        return " ".join(parcalar)
    except Exception:
        return "Sistem veritabanına şu an erişemiyorum, ancak teknik altyapı aktif durumda."


_EVRAK_NO_DESENI = re.compile(r"\bEV[-\s]?[A-Z0-9]{6,10}\b", re.IGNORECASE)


def _evrak_sorgusu_cevapla(evrak_no: str) -> str:
    """Belirli bir evrak numarasının güncel durumunu veritabanından getirir."""
    normal_no = "EV-" + re.sub(r"[^A-Z0-9]", "", evrak_no.upper()).removeprefix("EV")

    detay = evrak_detayi_getir(normal_no)
    if detay is None:
        return (
            f"'{normal_no}' numaralı bir evrak bulamadım. Evrak numarasını "
            f"kontrol edip tekrar dener misiniz? (Örnek biçim: EV-A1B2C3D4)"
        )

    durum_aciklama = {
        "Tamamlandı": "✅ işlemi tamamlanmış",
        "İncelemede": "🟠 insan kararı bekliyor (incelemede)",
        "Reddedildi": "❌ reddedilmiş",
        "Analiz Yapılamadı": "🟣 otomatik analiz yapılamamış, manuel inceleme gerekiyor",
    }.get(detay["durum"], detay["durum"])

    yanit = (
        f"**{detay['evrak_no']}** ({detay['evrak_turu']}) — {detay['gonderen_kurum']} tarafından "
        f"gönderilmiş. Konu: _{detay['konu'] or 'belirtilmemiş'}_.\n\n"
        f"Güncel durum: {durum_aciklama}. Güven skoru: **%{detay['guven_skoru']}**."
    )

    if detay["kvkk_hassas_veri_var"]:
        yanit += "\n\n⚠️ Bu evrakta KVKK kapsamında hassas veri tespit edilmiş."

    if detay["uyari_listesi"]:
        uyarilar = "; ".join(detay["uyari_listesi"][:3])
        yanit += f"\n\n📋 Tespit edilen uyarılar: {uyarilar}"

    return yanit


def generate_assistant_response(user_query: str) -> str:
    """Kullanıcı sorgusuna göre hibrit cevap üretir (Evrak No / DB / KVKK / Mevzuat / Genel)."""
    query_lower = user_query.lower()

    # 0) Belirli bir evrak numarası sorgusu ("EV-A1B2C3D4 ne durumda?")
    evrak_no_eslesme = _EVRAK_NO_DESENI.search(user_query)
    if evrak_no_eslesme:
        return _evrak_sorgusu_cevapla(evrak_no_eslesme.group(0))

    # 1) Veritabanı istatistik soruları
    if any(k in query_lower for k in ["kaç", "istatistik", "durum", "evraklar", "veritabanı", "riskli"]):
        return f"Veritabanını sizin için analiz ettim: {get_db_stats_summary()}"

    # 2) KVKK / veri maskeleme soruları
    if any(k in query_lower for k in ["kvkk", "maske", "tc kimlik", "telefon", "kişisel veri"]):
        return (
            "AGENTIX AI, dokümanlardaki T.C. Kimlik Numaralarını, telefon "
            "numaralarını ve adres bilgilerini yerel NLP modelleriyle saptar. "
            "Bu veriler veritabanına kaydedilmeden önce otomatik olarak "
            "maskelenir ('Tasarım Yoluyla Gizlilik' ilkesi)."
        )

    # 3) Mevzuat / resmi yazışma soruları
    if any(k in query_lower for k in ["mevzuat", "yönetmelik", "resmi yazı", "taslak"]):
        return (
            "Sistemimiz, Resmi Yazışmalarda Uygulanacak Esas ve Usuller "
            "Hakkında Yönetmelik kurallarına uyumlu çalışır. Gelen evrakların "
            "konusuna göre RAG mimarisi ilgili kanun maddelerini eşleştirir "
            "ve kurumsal cevap taslakları hazırlar."
        )

    # 4) Genel karar destek (gerçek entegrasyonda yerel Ollama/Llama3 çağrılır)
    # response = ollama.chat(model="llama3", messages=[{"role": "user", "content": user_query}])
    fallback_responses = [
        "İlettiğiniz konuyu kamu evrak iş akışları çerçevesinde değerlendirdim. "
        "Bu tür evraklar genellikle Yazı İşleri Müdürlüğü tarafından işleme alınmalıdır.",
        "Yapay zeka modelimizin güven skoru kritik sınırın altına düşerse, sistem "
        "evrakı otomatik onaylamak yerine doğrudan insan denetimine (Fail-Safe) sevk eder.",
        "Mevzuata uygun bir analiz için evrakın OCR kalitesinin yüksek olması önemlidir; "
        "EasyOCR katmanımız bu doğruluğu optimize eder.",
    ]
    return random.choice(fallback_responses)


def render_ai_assistant() -> None:
    """
    Sayfanın sağ alt köşesinde sabit duran, AGENTIX AI logolu bir simge
    gösterir. Tıklanınca açılan popover içinde sohbet arayüzü render edilir.
    """
    st.markdown(_assistant_css(), unsafe_allow_html=True)
    init_assistant_state()

    with st.container(key="agx_assistant_fab"):
        with st.popover("🤖", help="AGENTIX AI Asistanı", use_container_width=False):
            st.markdown(
                """
                <div class="agx-assistant-header">
                    <span class="agx-assistant-dot"></span>
                    <span class="title">Karar Destek Asistanı</span>
                </div>
                <p class="agx-assistant-sub">
                    Kural tabanlı hızlı yanıt katmanı ve SQLite veritabanı entegrasyonuyla çalışır.
                </p>
                """,
                unsafe_allow_html=True,
            )

            # Sohbet henüz yeni başlamışken örnek soru çipleri göster
            if len(st.session_state.messages) == 1:
                with st.container(key="agx_quick_chips"):
                    for soru in _ONERILEN_SORULAR:
                        if st.button(soru, key=f"chip_{soru}"):
                            _kullanici_mesaji_gonder(soru)

            chat_box = st.container(height=320)
            with chat_box:
                for message in st.session_state.messages:
                    with st.chat_message(message["role"]):
                        st.markdown(message["content"])

                # Bekleyen bir soru varsa, cevabı daktilo efektiyle üret
                bekleyen_soru = st.session_state.pop("agx_bekleyen_soru", None)
                if bekleyen_soru:
                    with st.chat_message("assistant"):
                        yer_tutucu = st.empty()
                        yanit = generate_assistant_response(bekleyen_soru)
                        _yazarak_goster(yer_tutucu, yanit)
                    st.session_state.messages.append({"role": "assistant", "content": yanit})

            # Not: st.chat_input popover/expander gibi kapanıp açılan
            # bileşenlerin içinde güvenilir çalışmadığından, giriş için
            # form + metin kutusu kullanılıyor (her ortamda stabil çalışır).
            with st.form("agx_assistant_form", clear_on_submit=True, border=False):
                col_input, col_send = st.columns([5, 1])
                with col_input:
                    prompt = st.text_input(
                        "Mesajınız",
                        placeholder="Örn: Kaç evrak inceleme bekliyor?",
                        label_visibility="collapsed",
                    )
                with col_send:
                    gonder = st.form_submit_button("➤", use_container_width=True)

            if gonder and prompt.strip():
                _kullanici_mesaji_gonder(prompt)