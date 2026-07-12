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
from pathlib import Path

import streamlit as st

from src.database.db_manager import get_filtered_documents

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
            border: 2px solid rgba(0, 210, 196, 0.6) !important;
            background-color: #0D1526 !important;
            {icon_rule}
            background-size: 72% !important;
            background-repeat: no-repeat !important;
            background-position: center !important;
            box-shadow: 0 4px 18px rgba(0, 0, 0, 0.55), 0 0 16px rgba(0, 210, 196, 0.45);
            transition: transform 0.15s ease, box-shadow 0.15s ease;
            overflow: hidden !important;
        }}
        .st-key-agx_assistant_fab button:hover {{
            transform: scale(1.08);
            box-shadow: 0 4px 22px rgba(0, 0, 0, 0.6), 0 0 24px rgba(0, 210, 196, 0.75);
        }}
        /* Buton üzerindeki metin/emoji etiketini tamamen gizle (logo görünsün) */
        .st-key-agx_assistant_fab button p,
        .st-key-agx_assistant_fab button span,
        .st-key-agx_assistant_fab button div[data-testid="stMarkdownContainer"] {{
            font-size: 0 !important;
            line-height: 0 !important;
            color: transparent !important;
        }}

        /* Popover içeriği (sohbet paneli) */
        div[data-testid="stPopoverBody"] {{
            min-width: 350px;
            max-width: 370px;
            background-color: #0D1526;
            border: 1px solid #1E293F;
            border-radius: 14px;
        }}

        .agx-assistant-header {{
            display: flex;
            align-items: center;
            gap: 8px;
            margin-bottom: 2px;
        }}
        .agx-assistant-header span.title {{
            font-size: 14px;
            text-transform: uppercase;
            letter-spacing: 0.6px;
            color: #93A5C7;
            font-weight: 700;
        }}
        .agx-assistant-dot {{
            width: 8px;
            height: 8px;
            border-radius: 999px;
            background: #00D2C4;
            box-shadow: 0 0 8px rgba(0, 210, 196, 0.8);
        }}
        .agx-assistant-sub {{
            color: #8CA0C4;
            font-size: 12.5px;
            margin: 0 0 10px 0;
        }}
        div[data-testid="stPopoverBody"] div[data-testid="stChatMessage"] {{
            background-color: #101A30;
            border: 1px solid #223051;
            border-radius: 12px;
        }}
    </style>
    """


_WELCOME_MESSAGE = (
    "Merhaba! Ben **AGENTIX AI Karar Destek Asistanı**. Kamu mevzuatları, "
    "KVKK maskeleme kuralları veya sistemdeki evrakların güncel durumları "
    "hakkında dilediğiniz soruyu sorabilirsiniz. Size nasıl yardımcı olabilirim?"
)


def init_assistant_state() -> None:
    """Sohbet geçmişini başlatır (sayfa yenilendiğinde silinmez)."""
    if "messages" not in st.session_state:
        st.session_state.messages = [{"role": "assistant", "content": _WELCOME_MESSAGE}]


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


def generate_assistant_response(user_query: str) -> str:
    """Kullanıcı sorgusuna göre hibrit cevap üretir (DB / KVKK / Mevzuat / Genel)."""
    query_lower = user_query.lower()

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
                    Yerel Llama3 (Ollama) ve SQLite veritabanı katmanıyla entegre çalışır.
                </p>
                """,
                unsafe_allow_html=True,
            )

            chat_box = st.container(height=320)
            with chat_box:
                for message in st.session_state.messages:
                    with st.chat_message(message["role"]):
                        st.markdown(message["content"])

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
                st.session_state.messages.append({"role": "user", "content": prompt.strip()})
                with st.spinner("AGENTIX AI düşünüyor..."):
                    response = generate_assistant_response(prompt.strip())
                st.session_state.messages.append({"role": "assistant", "content": response})
                st.rerun()