"""
src/engine/orchestrator.py

Agentix_AI - Ajan Orkestrasyon Katmani (Gercek Entegrasyon)

Bu modul, Streamlit arayuzunun tek bir noktadan cagirdigi,
tum pipeline'i (OCR -> Mevzuat/RAG -> Veritabani) yoneten katmandir.
`run_pipeline` bir GENERATOR olarak tasarlanmistir.
"""

import logging
import time
from typing import Iterator
import os
import glob

from src.ocr.processor import evrak_oku, OCROkumaHatasi
from src.engine.rag_engine import dogrula_ve_guncelle
from src.database.db_manager import veriyi_kaydet

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

ARA_BEKLEME_SANIYE = 0.6
BASARI_MESAJI = "✅ İşlem Başarıyla Tamamlandı!"


class PipelineHatasi(Exception):
    """Pipeline'in herhangi bir asamasinda kurtarilamayan hata."""
    pass


class AgentOrchestrator:
    """
    Otonom ajan zincirini (OCR -> RAG/Mevzuat -> Veritabani) yoneten sef sinif.
    """

    def __init__(self) -> None:
        self._son_ham_veri = None
        self._son_dogrulanmis_veri = None

    def run_pipeline(self, file_name: str) -> Iterator[str]:
        """
        Tum ajan zincirini calistirir ve her asamada durum metnini yield eder.
        """
        try:
            if not file_name:
                raise PipelineHatasi("Geçerli bir dosya adı sağlanmadı.")

            yield "🚀 Ajan zinciri başlatılıyor..."
            time.sleep(ARA_BEKLEME_SANIYE)

            yield from self._ocr_asamasi(file_name)
            yield from self._rag_asamasi()
            yield from self._db_asamasi()

            yield "🏁 Pipeline sonlandırılıyor, raporlar derleniyor..."
            time.sleep(ARA_BEKLEME_SANIYE * 0.5)

            yield BASARI_MESAJI

        except PipelineHatasi as e:
            logger.error("Pipeline durduruldu: %s", e)
            yield f"❌ Hata: {e}"
        except Exception as e:
            logger.exception("Pipeline sırasında beklenmeyen hata")
            yield f"❌ Beklenmeyen hata: {e}"

    def _ocr_asamasi(self, file_name: str) -> Iterator[str]:
        """
        Veri Istihracı Modulu: Dosyayı isler, ResmiYazisma nesnesi uretir.
        processor.py zaten Word/PDF/Resim destegi icerir.
        """
        try:
            yield "🔴 Veri İstihracı Modülü çalışıyor: dosya ayrıştırılıyor..."

            ham_veri = evrak_oku(file_name)
            self._son_ham_veri = ham_veri

            yield (
                f"📄 İstihrac tamamlandı: '{file_name}' içinden metin başarıyla çıkarıldı "
                f"(güven skoru: {getattr(ham_veri, 'guven_skoru', 0.0):.2f})."
            )
            time.sleep(ARA_BEKLEME_SANIYE * 0.5)

        except OCROkumaHatasi as e:
            raise PipelineHatasi(f"OCR aşamasında hata oluştu: {e}") from e
        except Exception as e:
            logger.exception("OCR asamasinda beklenmeyen hata")
            raise PipelineHatasi(f"OCR aşamasında beklenmeyen hata oluştu: {e}") from e

    def _rag_asamasi(self) -> Iterator[str]:
        """
        Mevzuat Analiz Asistani calistirir.
        """
        try:
            yield "🟢 Mevzuat Analiz Asistanı çalışıyor: yerel LLM (Ollama) ile denetleniyor..."

            dogrulama_sonucu = dogrula_ve_guncelle(self._son_ham_veri)
            self._son_dogrulanmis_veri = dogrulama_sonucu

            if dogrulama_sonucu.get("durum") != "basarili":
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

    def _db_asamasi(self) -> Iterator[str]:
        """
        Veritabanina kayit yapar.
        """
        try:
            yield "💾 Veritabanı katmanı çalışıyor: sonuçlar kaydediliyor..."

            dogrulama_sonucu = self._son_dogrulanmis_veri or {}
            kayit_verisi = dict(dogrulama_sonucu.get("veri") or {})

            kayit_verisi["kvkk_hassas_veri_var"] = dogrulama_sonucu.get("kvkk_hassas_veri_var", False)
            kayit_verisi["uyari_listesi"] = dogrulama_sonucu.get("uyari_listesi", [])
            # app.py'deki canlı akışla tutarlılık için: Ollama'ya
            # ulaşılamadığı gibi analiz SÜRECİ başarısız senaryoları,
            # gerçek bir mevzuat riskinden ayrı, dürüst bir "Analiz
            # Yapılamadı" durumuna yönlendirilir (db_manager.py).
            kayit_verisi["analiz_basarili"] = dogrulama_sonucu.get("durum") == "basarili"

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

    orchestrator = AgentOrchestrator()
    belge_klasoru = "data/belgeler"
    dosyalar = glob.glob(os.path.join(belge_klasoru, "*.docx"))

    if not dosyalar:
        print(f"🔴 HATA: {belge_klasoru} klasöründe hiçbir .docx dosyası bulunamadı!")
    else:
        print(f"🚀 Toplam {len(dosyalar)} adet belge bulundu. İşleme başlıyor...")
        for index, dosya_yolu in enumerate(dosyalar, 1):
            print(f"\n{'='*40}")
            print(f"📦 [{index}/{len(dosyalar)}] {os.path.basename(dosya_yolu)}")
            print(f"{'='*40}")
            for adim in orchestrator.run_pipeline(dosya_yolu):
                print(adim)
        print(f"\n✅ TÜM EVRAKLAR BAŞARIYLA İŞLENDİ! 🎉")