"""
src/engine/rag_engine.py

Agentix_AI - Mevzuat Dogrulama ve RAG Motoru
KVKK uyumlu, tamamen yerel calisan (Ollama) dogrulama motoru.

Guvenlik Notu:
    Bu modul ISTISNASIZ olarak yerel `ollama` kutuphanesini kullanir.
    OpenAI, Gemini, Claude API veya benzeri herhangi bir bulut tabanli
    LLM servisine baglanti YASAKTIR. Kisisel veriler (KVKK kapsaminda)
    sirket sunuculari disina cikarilamaz.

Sema Sozlesmesi (utils/schemas.py):
    Ana nesne alanlari : belge_id, birim, icerik, risk_durumu, metadata
    Alt (nested) alan   : metadata = { belge_tarihi, konu, evrak_turu }
    risk_durumu baslangic degeri "beklemede" olur; bu motor tarafindan
    "riskli" veya "uygun" olarak guncellenir.

Entegrasyon Sozlesmesi:
    dogrula_ve_guncelle(veri: ResmiYazisma) -> dict
"""

import json
import logging
from typing import Optional

import ollama

from src.utils.schemas import ResmiYazisma, sozluge_donustur, yeni_resmi_yazisma_olustur

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

# ---------------------------------------------------------------------------
# Yapilandirma
# ---------------------------------------------------------------------------

OLLAMA_MODEL = "llama3"  # Ihtiyaca gore "mistral", "qwen2.5" vb. ile degistirilebilir.
OLLAMA_YENIDEN_DENEME = 2  # Model yanit vermezse yeniden deneme sayisi

RISK_DURUMU_RISKLI = "riskli"
RISK_DURUMU_UYGUN = "uygun"
RISK_DURUMU_BEKLEMEDE = "beklemede"
GECERLI_RISK_DEGERLERI = {RISK_DURUMU_RISKLI, RISK_DURUMU_UYGUN}


class MevzuatKontrolHatasi(Exception):
    """Mevzuat/dogrulama surecinde beklenmeyen bir durum olustugunda firlatilir."""
    pass


# ---------------------------------------------------------------------------
# Prompt Muhendisligi
# ---------------------------------------------------------------------------

def _sistem_promptu_olustur() -> str:
    """
    Yerel LLM'e gonderilecek sistem promptunu olusturur.
    Bu prompt, modelin bir 'mevzuat denetcisi' gibi davranmasini ve
    nesnenin ic ice (nested) yapisini dogru yorumlamasini saglar.
    """
    return (
        "Sen resmi kurum yazismalarini denetleyen kidemli bir hukuk ve mevzuat "
        "uzmanisin. Gorevin, OCR ile taranmis resmi bir yaziden cikarilan verileri "
        "incelemek, tutarsizliklari tespit etmek, KVKK (Kisisel Verilerin "
        "Korunmasi Kanunu) acisindan hassas alanlari isaretlemek ve belgenin "
        "nihai RISK DURUMUNU belirlemektir.\n\n"
        "Veri Yapisi Hakkinda Onemli Bilgi:\n"
        "Sana verilecek JSON verisinde 'birim' ve 'icerik' alanlari en ust "
        "seviyededir. Bunun disinda 'metadata' adinda bir alt (nested) bolum "
        "vardir ve belge tarihi ile konu bilgisi bu bolumun icindedir:\n"
        "  - metadata.belge_tarihi\n"
        "  - metadata.konu\n"
        "  - metadata.evrak_turu\n\n"
        "Kontrol Kriterleri:\n"
        "1. 'metadata.belge_tarihi' gecerli ve mantikli bir tarih mi (gelecekte "
        "bir tarih olmamali)?\n"
        "2. 'metadata.konu' alani bos veya belirsiz mi? 'birim' bilgisi eksik mi?\n"
        "3. 'metadata.evrak_turu' ile 'icerik' alaninin genel tutarliligi.\n"
        "4. 'icerik' alaninda TC Kimlik No, adres, telefon gibi KVKK kapsaminda "
        "hassas veri var mi? Varsa 'kvkk_hassas_veri_var' alanini true yap.\n"
        "5. Yukaridaki tum kriterleri degerlendirerek belgenin nihai risk "
        "durumuna karar ver:\n"
        "   - KVKK ihlali VEYA onemli bir tutarsizlik varsa -> 'riskli'\n"
        "   - Herhangi bir sorun yoksa -> 'uygun'\n\n"
        "SADECE asagidaki JSON formatinda yanit ver, baska hicbir aciklama, "
        "markdown isareti veya metin ekleme:\n"
        "{\n"
        '  "risk_durumu": "riskli" veya "uygun",\n'
        '  "duzeltilmis_veri": { ... orijinal alanlarla ayni yapida (birim, icerik, metadata: {belge_tarihi, konu, evrak_turu}), gerekirse duzeltilmis ... },\n'
        '  "uyari_listesi": ["tespit edilen sorunlar"],\n'
        '  "kvkk_hassas_veri_var": true veya false\n'
        "}\n"
    )


def _kullanici_promptu_olustur(ham_veri_sozluk: dict) -> str:
    """OCR'dan gelen (nested metadata iceren) veriyi LLM'e sunulacak metne cevirir."""
    return (
        "Asagida OCR ile taranmis resmi bir yazismadan cikarilan ham veri "
        "bulunmaktadir. 'metadata' alaninin ic ice (nested) yapida oldugunu "
        "unutma. Bu veriyi yukaridaki kriterlere gore denetle ve istenen JSON "
        "formatinda yanit ver.\n\n"
        f"Ham Veri:\n{json.dumps(ham_veri_sozluk, ensure_ascii=False, indent=2)}"
    )


# ---------------------------------------------------------------------------
# Yardimci Fonksiyonlar
# ---------------------------------------------------------------------------

def _llm_yanitini_ayristir(yanit_metni: str) -> dict:
    """
    Ollama'dan gelen ham metni JSON'a cevirir.
    Model bazen aciklama eklese bile, metin icindeki JSON blogunu bulmaya calisir.
    """
    temiz_metin = yanit_metni.strip()

    if temiz_metin.startswith("```"):
        temiz_metin = temiz_metin.strip("`")
        if temiz_metin.lower().startswith("json"):
            temiz_metin = temiz_metin[4:].strip()

    try:
        return json.loads(temiz_metin)
    except json.JSONDecodeError:
        baslangic = temiz_metin.find("{")
        bitis = temiz_metin.rfind("}")
        if baslangic != -1 and bitis != -1 and bitis > baslangic:
            olasi_json = temiz_metin[baslangic:bitis + 1]
            return json.loads(olasi_json)
        raise


def _ollama_cagir(sistem_promptu: str, kullanici_promptu: str) -> str:
    """
    Ollama modeline istek gonderir. Baglanti hatalarina karsi sinirli sayida
    yeniden deneme yapar. Tamamen yerel calisir; dis ag baglantisi gerektirmez.
    """
    son_hata: Optional[Exception] = None

    for deneme in range(1, OLLAMA_YENIDEN_DENEME + 1):
        try:
            yanit = ollama.chat(
                model=OLLAMA_MODEL,
                messages=[
                    {"role": "system", "content": sistem_promptu},
                    {"role": "user", "content": kullanici_promptu},
                ],
                options={"temperature": 0.1},  # Tutarli/deterministik denetim icin dusuk sicaklik
            )
            return yanit["message"]["content"]
        except Exception as e:  # ollama.ResponseError, ConnectionError, vb.
            son_hata = e
            logger.warning(
                "Ollama cagrisi basarisiz oldu (deneme %d/%d): %s",
                deneme, OLLAMA_YENIDEN_DENEME, e
            )

    raise MevzuatKontrolHatasi(
        f"Yerel Ollama modeline ({OLLAMA_MODEL}) ulasilamadi: {son_hata}"
    )


def _veriyi_birlestir(ham_veri: dict, duzeltilmis_veri: Optional[dict]) -> dict:
    """
    LLM'den donen 'duzeltilmis_veri' bolumunu, orijinal ham veriyle birlestirir.
    'metadata' alt sozlugu ozel olarak (derinlemesine) birlestirilir; boylece
    LLM sadece 'konu' gibi tek bir alani duzeltmisse, diger metadata alanlari
    (orn. evrak_turu) kaybolmaz.
    """
    if not duzeltilmis_veri or not isinstance(duzeltilmis_veri, dict):
        return dict(ham_veri)

    birlesmis = dict(ham_veri)

    for anahtar, deger in duzeltilmis_veri.items():
        if anahtar == "metadata" and isinstance(deger, dict):
            mevcut_metadata = dict(birlesmis.get("metadata") or {})
            mevcut_metadata.update(deger)
            birlesmis["metadata"] = mevcut_metadata
        else:
            birlesmis[anahtar] = deger

    return birlesmis


def _risk_durumunu_dogrula(llm_risk_degeri, kvkk_hassas_veri_var: bool, uyari_listesi: list) -> str:
    """
    LLM'den gelen 'risk_durumu' degerinin gecerli olup olmadigini kontrol eder.
    Model beklenmeyen bir deger dondurdugunde (veya alani atladiginda), guvenli
    taraftan hareketle KVKK/uyari durumuna gore otomatik bir deger uretir.
    """
    if isinstance(llm_risk_degeri, str) and llm_risk_degeri.strip().lower() in GECERLI_RISK_DEGERLERI:
        return llm_risk_degeri.strip().lower()

    logger.warning(
        "LLM gecersiz/eksik 'risk_durumu' dondurdu (%r). Otomatik degerlendirmeye geciliyor.",
        llm_risk_degeri
    )
    if kvkk_hassas_veri_var or (uyari_listesi and len(uyari_listesi) > 0):
        return RISK_DURUMU_RISKLI
    return RISK_DURUMU_UYGUN


# ---------------------------------------------------------------------------
# Ana Fonksiyon (Entegrasyon Sozlesmesi)
# ---------------------------------------------------------------------------

def dogrula_ve_guncelle(veri: ResmiYazisma) -> dict:
    """
    OCR'dan gelen ResmiYazisma nesnesini yerel LLM (Ollama) ile mevzuat/KVKK
    acisindan dogrular, 'risk_durumu' alanini ("beklemede" -> "riskli"/"uygun")
    guncelleyerek nihai kayit icin hazir bir dict dondurur.

    Args:
        veri: `src/ocr/processor.py` icindeki `evrak_oku` fonksiyonundan
              donen ResmiYazisma nesnesi (birim, icerik, metadata={belge_tarihi,
              konu, evrak_turu}, risk_durumu="beklemede" alanlarini icerir).

    Returns:
        dict: Asagidaki yapida, veritabanina kaydedilmeye hazir bir sozluk.
            {
                "veri": {...},                # risk_durumu guncellenmis, tam belge sozlugu
                "risk_durumu": "riskli" | "uygun",
                "uyari_listesi": [str, ...],
                "kvkk_hassas_veri_var": bool,
                "durum": "basarili" | "hata",
                "hata_mesaji": str | None,
            }

        Bu fonksiyon asla exception firlatmaz; her senaryoda yukaridaki
        yapida bir sozluk doner (Entegrasyon Sozlesmesi geregi).
    """
    varsayilan_sonuc = {
        "veri": None,
        "risk_durumu": RISK_DURUMU_BEKLEMEDE,
        "uyari_listesi": [],
        "kvkk_hassas_veri_var": False,
        "durum": "hata",
        "hata_mesaji": None,
    }

    # 1. Girdi dogrulamasi
    ham_veri_sozluk = None
    try:
        if veri is None or not isinstance(veri, ResmiYazisma):
            raise TypeError("Gecersiz girdi: 'veri' bir ResmiYazisma nesnesi olmalidir.")
        ham_veri_sozluk = sozluge_donustur(veri)
    except Exception as e:
        logger.error("Girdi dogrulama hatasi: %s", e)
        varsayilan_sonuc["hata_mesaji"] = f"Girdi dogrulama hatasi: {e}"
        return varsayilan_sonuc

    # 2. Ollama ile mevzuat/KVKK kontrolu
    try:
        sistem_promptu = _sistem_promptu_olustur()
        kullanici_promptu = _kullanici_promptu_olustur(ham_veri_sozluk)
        llm_yaniti = _ollama_cagir(sistem_promptu, kullanici_promptu)
    except MevzuatKontrolHatasi as e:
        logger.error("Ollama mevzuat kontrolu basarisiz: %s", e)
        # Model erisilemezse belge "riskli" olarak isaretlenir (guvenli taraf):
        # insan denetimine dusmesi, sessizce "uygun" gecmesinden daha guvenlidir.
        birlesmis_veri = dict(ham_veri_sozluk)
        birlesmis_veri["risk_durumu"] = RISK_DURUMU_RISKLI
        varsayilan_sonuc["hata_mesaji"] = str(e)
        varsayilan_sonuc["veri"] = birlesmis_veri
        varsayilan_sonuc["risk_durumu"] = RISK_DURUMU_RISKLI
        varsayilan_sonuc["uyari_listesi"] = [
            "Mevzuat kontrolu yapilamadi: Yerel LLM'e erisilemedi. "
            "Belge guvenlik amacli 'riskli' olarak isaretlendi, manuel inceleme gerekir."
        ]
        return varsayilan_sonuc
    except Exception as e:
        logger.exception("Ollama cagrisi sirasinda beklenmeyen hata")
        varsayilan_sonuc["hata_mesaji"] = f"Beklenmeyen hata (LLM cagrisi): {e}"
        varsayilan_sonuc["veri"] = dict(ham_veri_sozluk)
        return varsayilan_sonuc

    # 3. LLM yanitinin ayristirilmasi
    try:
        ayristirilan = _llm_yanitini_ayristir(llm_yaniti)
    except Exception as e:
        logger.error(
            "LLM yaniti JSON olarak ayristirilamadi: %s | Ham yanit: %s",
            e, llm_yaniti
        )
        birlesmis_veri = dict(ham_veri_sozluk)
        birlesmis_veri["risk_durumu"] = RISK_DURUMU_RISKLI
        varsayilan_sonuc["hata_mesaji"] = f"LLM yaniti ayristirilamadi: {e}"
        varsayilan_sonuc["veri"] = birlesmis_veri
        varsayilan_sonuc["risk_durumu"] = RISK_DURUMU_RISKLI
        varsayilan_sonuc["uyari_listesi"] = [
            "LLM yaniti beklenen formatta degildi; belge guvenlik amacli "
            "'riskli' olarak isaretlendi, manuel inceleme gerekir."
        ]
        return varsayilan_sonuc

    # 4. Sonucun derlenmesi (risk_durumu, birlestirilmis veri)
    try:
        uyari_listesi = ayristirilan.get("uyari_listesi", []) or []
        kvkk_hassas_veri_var = bool(ayristirilan.get("kvkk_hassas_veri_var", False))
        risk_durumu = _risk_durumunu_dogrula(
            ayristirilan.get("risk_durumu"), kvkk_hassas_veri_var, uyari_listesi
        )

        tam_veri = _veriyi_birlestir(ham_veri_sozluk, ayristirilan.get("duzeltilmis_veri"))
        tam_veri["risk_durumu"] = risk_durumu  # nihai risk_durumu her zaman ana nesneye yazilir

        if kvkk_hassas_veri_var:
            logger.warning(
                "KVKK kapsaminda hassas veri tespit edildi. Belge ID: %s",
                tam_veri.get("belge_id", "bilinmiyor")
            )

        return {
            "veri": tam_veri,
            "risk_durumu": risk_durumu,
            "uyari_listesi": uyari_listesi,
            "kvkk_hassas_veri_var": kvkk_hassas_veri_var,
            "durum": "basarili",
            "hata_mesaji": None,
        }

    except Exception as e:
        logger.exception("Sonuc derleme asamasinda beklenmeyen hata")
        birlesmis_veri = dict(ham_veri_sozluk)
        birlesmis_veri["risk_durumu"] = RISK_DURUMU_RISKLI
        varsayilan_sonuc["hata_mesaji"] = f"Sonuc derlenirken hata: {e}"
        varsayilan_sonuc["veri"] = birlesmis_veri
        varsayilan_sonuc["risk_durumu"] = RISK_DURUMU_RISKLI
        return varsayilan_sonuc


if __name__ == "__main__":
    # Basit manuel test / hizli dogrulama amacli ornek kullanim.
    # Icerige "TC: 12345678901" eklenerek KVKK hassas veri tespiti simule edilir;
    # beklenen sonuc: kvkk_hassas_veri_var=True, risk_durumu="riskli".
    try:
        ornek_veri = yeni_resmi_yazisma_olustur(
            birim="Ornek Valilik Yazi Isleri Mudurlugu",
            icerik=(
                "Sayin ilgili, ekte sunulan basvuru sahibinin TC: 12345678901 "
                "numarali kimlik bilgisi ile islem yapilmasi rica olunur."
            ),
            belge_tarihi="2024-05-10",
            konu="Kimlik Bilgisi Talebi",
            evrak_turu="Resmi Yazi",
        )

        sonuc = dogrula_ve_guncelle(ornek_veri)
        print(json.dumps(sonuc, ensure_ascii=False, indent=2))

    except Exception as e:
        print(f"Test sirasinda hata: {e}")
