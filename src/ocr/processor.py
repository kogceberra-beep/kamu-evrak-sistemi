"""
src/ocr/processor.py

Agentix_AI - Evrensel Veri İstihracı & OCR Modülü

Görevi: Gelen evrakın türünü OTOMATİK ve GÜVENİLİR şekilde algılayıp
ilgili motorla (EasyOCR, PyMuPDF, python-docx) metni çıkarmak ve
`utils/schemas.py` sözleşmesine uygun `ResmiYazisma` nesnesi üretmek.
"""

import logging
import os
import re
import zipfile
from datetime import datetime

try:
    import easyocr
except ImportError:
    easyocr = None

try:
    import docx
except ImportError:
    docx = None

try:
    import fitz
except ImportError:
    fitz = None

try:
    from src.utils.schemas import ResmiYazisma, sozluge_donustur, yeni_resmi_yazisma_olustur
except ImportError:
    logging.warning("utils.schemas bulunamadi, yerel koruma modu devrede.")

    class ResmiYazisma:
        def __init__(self, belge_id, birim, icerik, metadata, risk_durumu="beklemede", guven_skoru=0.0):
            self.belge_id = belge_id
            self.birim = birim
            self.icerik = icerik
            self.metadata = metadata
            self.risk_durumu = risk_durumu
            self.guven_skoru = guven_skoru

    def yeni_resmi_yazisma_olustur(birim, icerik, belge_tarihi, konu, evrak_turu, guven_skoru=0.0):
        import uuid
        return ResmiYazisma(
            belge_id=str(uuid.uuid4()),
            birim=birim,
            icerik=icerik,
            metadata={
                "belge_tarihi": str(belge_tarihi),
                "konu": konu,
                "evrak_turu": evrak_turu,
            },
            guven_skoru=guven_skoru,
        )

    def sozluge_donustur(nesne):
        return {
            "belge_id": nesne.belge_id,
            "birim": nesne.birim,
            "icerik": nesne.icerik,
            "metadata": nesne.metadata,
            "risk_durumu": nesne.risk_durumu,
            "guven_skoru": nesne.guven_skoru,
        }

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

MINIMUM_GUVEN_ESIGI = 0.3
DESTEKLENEN_UZANTILAR = {".png": "png", ".jpg": "jpeg", ".jpeg": "jpeg", ".docx": "docx", ".pdf": "pdf"}


class OCROkumaHatasi(Exception):
    pass


def _zip_icerigi_docx_mu(dosya_yolu: str) -> bool:
    try:
        with zipfile.ZipFile(dosya_yolu) as z:
            return "word/document.xml" in z.namelist()
    except zipfile.BadZipFile:
        return False


def dosya_turunu_tespit_et(dosya_yolu: str) -> str:
    try:
        with open(dosya_yolu, "rb") as f:
            baslangic = f.read(8)
    except OSError as e:
        raise OCROkumaHatasi(f"Dosya okunamadı: {e}") from e

    if baslangic.startswith(b"%PDF"):
        return "pdf"
    if baslangic.startswith(b"PK\x03\x04"):
        return "docx" if _zip_icerigi_docx_mu(dosya_yolu) else "bilinmiyor"
    if baslangic.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if baslangic.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    return "bilinmiyor"


def _resim_oku(dosya_yolu: str) -> tuple:
    if easyocr is None:
        raise OCROkumaHatasi("Görsel okuyucu (easyocr) yüklü değil. 'pip install easyocr' çalıştırın.")

    reader = easyocr.Reader(["tr"])
    logger.info("Resim dosyası OCR işlemine alınıyor...")
    result = reader.readtext(dosya_yolu)

    if not result:
        raise OCROkumaHatasi("Belge boş veya metin algılanamadı.")

    ham_metin_listesi = []
    toplam_guven = 0.0

    for (_bbox, text, prob) in result:
        temiz_kelime = text.strip()
        if temiz_kelime:
            ham_metin_listesi.append(temiz_kelime)
            toplam_guven += prob

    ortalama_guven = toplam_guven / len(result)

    if ortalama_guven < MINIMUM_GUVEN_ESIGI:
        raise OCROkumaHatasi(f"Belge çözünürlüğü çok düşük (Güven skoru: {ortalama_guven:.2f})")

    return " ".join(ham_metin_listesi), round(ortalama_guven, 4)


def _docx_oku(dosya_yolu: str) -> tuple:
    if docx is None:
        raise OCROkumaHatasi("Word okuyucu (python-docx) yüklü değil. 'pip install python-docx' çalıştırın.")

    logger.info("Word dosyası metin çıkarma işlemine alınıyor...")
    try:
        belge = docx.Document(dosya_yolu)
    except Exception as e:
        raise OCROkumaHatasi(f"Word belgesi açılamadı (bozuk veya geçersiz .docx olabilir): {e}") from e

    tam_metin = " ".join(p.text.strip() for p in belge.paragraphs if p.text.strip())

    if not tam_metin:
        raise OCROkumaHatasi("Word belgesi boş veya okunamadı.")

    return tam_metin, 1.0


def _pdf_oku(dosya_yolu: str) -> tuple:
    if fitz is None:
        raise OCROkumaHatasi("PDF okuyucu (PyMuPDF) yüklü değil. 'pip install PyMuPDF' çalıştırın.")

    logger.info("PDF dosyası metin çıkarma işlemine alınıyor...")
    try:
        pdf_belge = fitz.open(dosya_yolu)
    except Exception as e:
        raise OCROkumaHatasi(f"PDF belgesi açılamadı (bozuk veya geçersiz .pdf olabilir): {e}") from e

    tam_metin = " ".join(sayfa.get_text().strip() for sayfa in pdf_belge)

    if not tam_metin.strip():
        raise OCROkumaHatasi("PDF belgesi metin içermiyor (Taranmış PDF ise resim formatına çevirip yükleyiniz).")

    return tam_metin, 1.0


_TUR_OKUYUCU_HARITASI = {
    "png": _resim_oku,
    "jpeg": _resim_oku,
    "docx": _docx_oku,
    "pdf": _pdf_oku,
}


def evrak_oku(dosya_yolu: str) -> ResmiYazisma:
    try:
        if not os.path.isfile(dosya_yolu):
            raise OCROkumaHatasi(f"Dosya bulunamadı: {dosya_yolu}")

        _, uzanti = os.path.splitext(dosya_yolu)
        uzanti = uzanti.lower()
        uzantidan_beklenen = DESTEKLENEN_UZANTILAR.get(uzanti)

        gercek_tur = dosya_turunu_tespit_et(dosya_yolu)

        logger.info(
            "Dosya işleniyor: %s | Uzantı: %s | GERÇEK tür: %s",
            os.path.basename(dosya_yolu), uzanti or "(yok)", gercek_tur,
        )

        if uzantidan_beklenen and uzantidan_beklenen != gercek_tur:
            logger.warning(
                "UYUMSUZLUK: '%s' uzantısı '%s' bekleniyordu, içerik '%s'. İÇERİĞE göre yönlendiriliyor.",
                os.path.basename(dosya_yolu), uzantidan_beklenen, gercek_tur,
            )

        okuyucu = _TUR_OKUYUCU_HARITASI.get(gercek_tur)
        if okuyucu is None:
            raise OCROkumaHatasi(
                f"Desteklenmeyen dosya formatı (uzantı: '{uzanti or 'yok'}', tespit: '{gercek_tur}'). "
                f"Desteklenen: PDF, DOCX, PNG, JPEG."
            )

        temiz_tam_metin, guven_skoru = okuyucu(dosya_yolu)

        tarih_str = datetime.today().strftime("%d.%m.%Y")
        evrak_no = "Belirtilmemiş"

        tarih_deseni = re.search(
            r"(?:tarih\s*[:\-]?\s*)(\d{2}\.\d{2}\.\d{4}|\d{4}-\d{2}-\d{2})",
            temiz_tam_metin, re.IGNORECASE,
        )
        if tarih_deseni:
            tarih_str = tarih_deseni.group(1)

        evrak_no_deseni = re.search(
            r"(?:sayı|sayi|evrak\s*no)\s*[:\-]?\s*([A-Z0-9\-\/]+)",
            temiz_tam_metin, re.IGNORECASE,
        )
        if evrak_no_deseni:
            evrak_no = evrak_no_deseni.group(1)

        try:
            if "." in tarih_str:
                belge_tarihi_obj = datetime.strptime(tarih_str, "%d.%m.%Y").date()
            else:
                belge_tarihi_obj = datetime.strptime(tarih_str, "%Y-%m-%d").date()
        except ValueError:
            belge_tarihi_obj = datetime.today().date()

        evrak_no_gecerli = evrak_no != "Belirtilmemiş" and len(evrak_no) >= 3
        konu_metni = f"Evrak No: {evrak_no}" if evrak_no_gecerli else "Resmi Evrak İşlemi"

        ayiklanan_veri = yeni_resmi_yazisma_olustur(
            birim="Gelen Evrak Birimi",
            icerik=temiz_tam_metin,
            belge_tarihi=belge_tarihi_obj,
            konu=konu_metni,
            evrak_turu="Resmi Yazışma",
            guven_skoru=guven_skoru,
        )

        logger.info("Belge başarıyla işlendi (tür: %s, güven: %s)", gercek_tur, guven_skoru)
        return ayiklanan_veri

    except OCROkumaHatasi:
        raise
    except Exception as e:
        logger.exception("Evrak işleme sırasında beklenmeyen hata.")
        raise OCROkumaHatasi(f"Beklenmeyen hata: {e}") from e


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        try:
            sonuc = evrak_oku(sys.argv[1])
            print("Başarılı:", sozluge_donustur(sonuc))
        except OCROkumaHatasi as e:
            print("OCR Hatası:", e)
    else:
        print("Kullanım: python processor.py <dosya_yolu>")