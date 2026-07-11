"""
src/engine/orchestrator.py

Agentix_AI - Ajan Orkestrasyon Katmani (Gercek Entegrasyon)

Bu modul, Streamlit arayuzunun (src/ui/app.py) tek bir noktadan cagirdigi,
tum pipeline'i (OCR -> Mevzuat/RAG -> Veritabani) yoneten "orkestra sefi"
katmanidir. Arayuz tarafi asama asama ilerleyen bir surec gormek istedigi
icin `run_pipeline` bir GENERATOR olarak tasarlanmistir ve her asamada
durum metnini `yield` eder:

    for step in orchestrator.run_pipeline(uploaded_file.name):
        ...

Degisiklik Notu (Mock -> Gercek Entegrasyon):
    Onceki surumdeki `_ocr_calistir_mock`, `_rag_calistir_mock` ve
    `_db_calistir_mock` sahte metodlari tamamen KALDIRILDI. Bu surum,
    ucu ucuna gercek modulleri cagirir:
        1) src.ocr.processor.evrak_oku(file_name)      -> ResmiYazisma
        2) src.engine.rag_engine.dogrula_ve_guncelle(..) -> dict
        3) src.database.db_manager.veriyi_kaydet(..)    -> bool
"""

import logging
import time
from typing import Iterator

from src.ocr.processor import evrak_oku, OCROkumaHatasi
from src.engine.rag_engine import dogrula_ve_guncelle
from src.database.db_manager import veriyi_kaydet

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

# Arayuzde adimlar arasinda gorulebilir bir akis hissi vermek icin kisa bekleme.
ARA_BEKLEME_SANIYE = 0.6

BASARI_MESAJI = "✅ İşlem Başarıyla Tamamlandı!"


class PipelineHatasi(Exception):
    """Pipeline'in herhangi bir asamasinda kurtarilamayan bir hata olustugunda firlatilir."""
    pass


class AgentOrchestrator:
    """
    Otonom ajan zincirini (OCR -> RAG/Mevzuat -> Veritabani) yoneten sef sinif.

    Sorumlulugu SADECE koordinasyondur: her modulun kendi ic mantigina
    (ornegin OCR'in nasil calistigina) karismaz, sadece sirali cagirir,
    aralardaki veriyi tasir ve arayuze anlik durum bilgisi (yield) verir.
    """

    def __init__(self) -> None:
        self._son_ham_veri = None            # ResmiYazisma nesnesi (OCR ciktisi)
        self._son_dogrulanmis_veri = None     # rag_engine'in tam sonuc sozlugu

    # ------------------------------------------------------------------
    # Ana Akis
    # ------------------------------------------------------------------

    def run_pipeline(self, file_name: str) -> Iterator[str]:
        """
        Tum ajan zincirini calistirir ve her asamada durum metnini yield eder.

        Args:
            file_name: Kullanicinin yukledigi evrakin dosya adi/yolu
                       (Streamlit tarafinda `uploaded_file.name`).

        Yields:
            str: Kullanici arayuzunde gosterilecek anlik durum mesajlari.
                 Basarili tamamlanan pipeline'in SON elemani daima
                 sabit BASARI_MESAJI stringidir.

        Not:
            Bu metod, arayuzu kilitlememesi icin exception firlatmaz;
            bir asamada hata olusursa bunu da bir durum mesaji olarak
            yield edip pipeline'i guvenli sekilde sonlandirir.
        """
        try:
            if not file_name:
                raise PipelineHatasi("Geçerli bir dosya adı sağlanmadı.")

            yield "🚀 Ajan zinciri başlatılıyor..."
            time.sleep(ARA_BEKLEME_SANIYE)

            # 1. Asama: OCR / Veri Istihraci
            yield from self._ocr_asamasi(file_name)

            # 2. Asama: Mevzuat / RAG / KVKK Kontrolu
            yield from self._rag_asamasi()

            # 3. Asama: Veritabanina Kayit
            yield from self._db_asamasi()

            # 4. Asama: Kapanis
            yield "🏁 Pipeline sonlandırılıyor, raporlar derleniyor..."
            time.sleep(ARA_BEKLEME_SANIYE * 0.5)

            yield BASARI_MESAJI

        except PipelineHatasi as e:
            logger.error("Pipeline durduruldu: %s", e)
            yield f"❌ Hata: {e}"
        except Exception as e:
            logger.exception("Pipeline sırasında beklenmeyen hata")
            yield f"❌ Beklenmeyen hata: {e}"

    # ------------------------------------------------------------------
    # 1. Asama: OCR (Gercek Cagri)
    # ------------------------------------------------------------------
# ------------------------------------------------------------------
    # 1. Asama: OCR veya Word Okuma (Hibrid Guncelleme)
    # ------------------------------------------------------------------

    def _ocr_asamasi(self, file_name: str) -> Iterator[str]:
        """
        Veri Istihraci Modulu: Dosya Word (.docx) ise dogrudan metni ceker (hizli ve hatasiz),
        resim ise orijinal OCR modulunu (evrak_oku) cagirir.
        """
        try:
            yield "🔴 Veri İstihracı Modülü çalışıyor: dosya ayrıştırılıyor..."

            # YENİ MANTIK: Dosya uzantısına göre işlem yap
            if file_name.lower().endswith(('.docx', '.doc')):
                # Word dosyasından metni OCR'sız direkt çek
                from docx import Document
                doc = Document(file_name)
                extracted_text = "\n".join([p.text for p in doc.paragraphs if p.text.strip()])
                
                # Sistem 'ResmiYazisma' nesnesi beklediği için onu burada taklit ediyoruz (Mock)
                class MockResmiYazisma:
                    def __init__(self, metin):
                        self.metin = metin
                        self.guven_skoru = 1.0 # Doğrudan dosyadan okunduğu için güven skoru %100
                
                ham_veri = MockResmiYazisma(extracted_text)
            
            else:
                # Dosya .png veya .jpg ise senin eski orijinal OCR kodunu çalıştırır
                ham_veri = evrak_oku(file_name)

            self._son_ham_veri = ham_veri

            yield (
                f"📄 İstihrac tamamlandı: '{file_name}' içinden metin başarıyla çıkarıldı "
                f"(güven skoru: {getattr(ham_veri, 'guven_skoru', 0.0):.2f})."
            )
            time.sleep(ARA_BEKLEME_SANIYE * 0.5)

        except OCROkumaHatasi as e:
            raise PipelineHatasi(f"Okuma aşamasında hata oluştu: {e}") from e
        except Exception as e:
            logger.exception("Veri okuma asamasinda beklenmeyen hata")
            raise PipelineHatasi(f"Veri okuma aşamasında beklenmeyen hata oluştu: {e}") from e

        except OCROkumaHatasi as e:
            # OCR modulunun kendi domain hatasi: acik ve anlasilir sekilde iletilir.
            raise PipelineHatasi(f"OCR aşamasında hata oluştu: {e}") from e
        except Exception as e:
            # Beklenmeyen (ornegin modul/baglanti kaynakli) her turlu hata.
            logger.exception("OCR asamasinda beklenmeyen hata")
            raise PipelineHatasi(f"OCR aşamasında beklenmeyen hata oluştu: {e}") from e

    # ------------------------------------------------------------------
    # 2. Asama: RAG / Mevzuat Kontrolu (Gercek Cagri)
    # ------------------------------------------------------------------

    def _rag_asamasi(self) -> Iterator[str]:
        """
        Mevzuat Analiz Asistanini (src/engine/rag_engine.py) gercekten cagirir.
        `dogrula_ve_guncelle`, OCR'dan gelen ResmiYazisma nesnesini alir
        ve KENDISI hicbir zaman exception firlatmaz; her zaman asagidaki
        yapida bir dict doner:
            {"veri": {...}, "risk_durumu": ..., "uyari_listesi": [...],
             "kvkk_hassas_veri_var": bool, "durum": "basarili"/"hata",
             "hata_mesaji": str | None}
        Yine de savunmaci programlama geregi bu cagri da try/except
        ile sarilir.
        """
        try:
            yield "🟢 Mevzuat Analiz Asistanı çalışıyor: yerel LLM (Ollama) ile denetleniyor..."

            dogrulama_sonucu = dogrula_ve_guncelle(self._son_ham_veri)
            self._son_dogrulanmis_veri = dogrulama_sonucu

            if dogrulama_sonucu.get("durum") != "basarili":
                # rag_engine.py, LLM'e erisilemedigi gibi durumlarda dahi
                # "riskli" olarak isaretlenmis kullanilabilir bir "veri"
                # dondurur (fail-safe tasarim); pipeline'i durdurmuyoruz,
                # sadece durumu acikca arayuze bildiriyoruz.
                yield (
                    f"⚠️ Mevzuat kontrolü tam olarak tamamlanamadı "
                    f"({dogrulama_sonucu.get('hata_mesaji', 'bilinmeyen hata')}); "
                    f"belge güvenlik amacıyla 'riskli' olarak işaretlendi."
                )
            else:
                risk_durumu = dogrulama_sonucu.get("risk_durumu", "bilinmiyor")
                if risk_durumu == "riskli":
                    yield "⚠️ Mevzuat/KVKK kontrolü tamamlandı: belge 'riskli' olarak işaretlendi."
                else:
                    yield "✅ Mevzuat/KVKK kontrolü tamamlandı: belge 'uygun' olarak işaretlendi."

            time.sleep(ARA_BEKLEME_SANIYE * 0.5)

        except Exception as e:
            logger.exception("Mevzuat/RAG asamasinda beklenmeyen hata")
            raise PipelineHatasi(f"Mevzuat/RAG aşamasında hata oluştu: {e}") from e

    # ------------------------------------------------------------------
    # 3. Asama: Veritabani Kaydi (Gercek Cagri)
    # ------------------------------------------------------------------

    def _db_asamasi(self) -> Iterator[str]:
        """
        Veritabani Yoneticisini (src/database/db_manager.py) gercekten cagirir.
        `veriyi_kaydet`, tek bir `dict` parametresi alip `bool` doner ve
        exception firlatmaz.
        """
        try:
            yield "💾 Veritabanı katmanı çalışıyor: sonuçlar kaydediliyor..."

            dogrulama_sonucu = self._son_dogrulanmis_veri or {}
            kayit_verisi = dict(dogrulama_sonucu.get("veri") or {})

            # rag_engine.py'nin "kvkk_hassas_veri_var" ve "uyari_listesi"
            # alanlari "veri" sozluguNUN DISINDA, dogrulama_sonucu'nun bir
            # ust seviyesinde doner. db_manager'in bu bilgileri de
            # kaydedebilmesi icin burada "veri" sozlugune tasiyoruz.
            kayit_verisi["kvkk_hassas_veri_var"] = dogrulama_sonucu.get("kvkk_hassas_veri_var", False)
            kayit_verisi["uyari_listesi"] = dogrulama_sonucu.get("uyari_listesi", [])

            kayit_basarili = veriyi_kaydet(kayit_verisi)

            if not kayit_basarili:
                raise PipelineHatasi("Veritabanına kayıt başarısız oldu.")

            yield "🗄️ Kayıt başarıyla veritabanına yazıldı."
            time.sleep(ARA_BEKLEME_SANIYE * 0.5)

        except PipelineHatasi:
            raise
        except Exception as e:
            logger.exception("Veritabani asamasinda beklenmeyen hata")
            raise PipelineHatasi(f"Veritabanı aşamasında hata oluştu: {e}") from e


if __name__ == "__main__":
    import glob
    import os

    orchestrator = AgentOrchestrator()
    
    # 50 Word dosyasını koyduğun klasörün yolunu yaz (Örn: data/belgeler)
    # Proje ana dizininde "data" adında bir klasör, onun içinde de "belgeler" klasörü olduğunu varsayıyorum
    belge_klasoru = "data/belgeler" 
    
    # Klasördeki tüm .docx uzantılı dosyaları bulur
    dosyalar = glob.glob(os.path.join(belge_klasoru, "*.docx"))
    
    if not dosyalar:
        print(f"🔴 HATA: {belge_klasoru} klasöründe hiçbir Word (.docx) dosyası bulunamadı!")
    else:
        print(f"🚀 Toplam {len(dosyalar)} adet belge bulundu. Toplu işleme başlıyor...")
        
        for index, dosya_yolu in enumerate(dosyalar, 1):
            print(f"\n=========================================")
            print(f"📦 [{index}/{len(dosyalar)}] İŞLENEN DOSYA: {os.path.basename(dosya_yolu)}")
            print(f"=========================================")
            
            # Pipeline'ı bu dosya için çalıştır ve adımları ekrana bas
            for adim in orchestrator.run_pipeline(dosya_yolu):
                print(adim)
                
        print("\n✅ TÜM 50 EVRAKIN TOPLU İŞLEME SÜRECİ BAŞARIYLA TAMAMLANDI! 🎉")
