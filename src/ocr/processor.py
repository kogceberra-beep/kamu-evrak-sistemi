"""
src/ocr/processor.py

Agentix_AI - Evrensel Veri İstihracı & OCR Modülü

Görevi: Gelen evrakın türünü OTOMATİK ve GÜVENİLİR şekilde algılayıp
ilgili motorla (EasyOCR, PyMuPDF, python-docx) metni çıkarmak ve
`utils/schemas.py` sözleşmesine uygun `ResmiYazisma` nesnesi üretmek.

KRİTİK DÜZELTME (dosya türü tespiti):
    Önceki sürüm, dosya türünü YALNIZCA dosya adının UZANTISINA
    (os.path.splitext) bakarak belirliyordu. Bu, üst katmandaki
    yükleme/kaydetme mantığı bir belgeyi diske YANLIŞ veya EKSİK bir
    uzantıyla yazdığında (örn. bir .docx dosyasının temp_uploads
    altına yanlışlıkla '.png' uzantısıyla kaydedilmesi) evrakın YANLIŞ
    motora (örn. EasyOCR/görsel okuyucuya) gönderilmesine yol açıyordu.
    Gerçek belirti tam olarak buydu: bir .docx dosyası EasyOCR'ın
    kullandığı `skimage.io.imread()` fonksiyonuna gönderiliyor ve
    "Could not find a backend to open ... with iomode 'r'" hatasını
    veriyordu (bu, PyMuPDF'in değil, imageio/skimage'ın hata imzasıdır).

    Bu sürüm, dosyanın GERÇEK türünü UZANTIDAN BAĞIMSIZ olarak, dosyanın
    kendi ikili İMZASINA (magic bytes) bakarak tespit eder:
        - PDF   : b'%PDF' ile başlar
        - DOCX  : ZIP imzasıyla (b'PK\\x03\\x04') başlar VE içinde
                  'word/document.xml' bulunur (xlsx/pptx gibi diğer
                  Office ZIP formatlarıyla karıştırılmaması için)
        - PNG   : b'\\x89PNG\\r\\n\\x1a\\n' ile başlar
        - JPEG  : b'\\xff\\xd8\\xff' ile başlar

    Uzantı yalnızca LOGLAMA ve (imza tespiti başarısız olursa) YEDEK
    (fallback) ipucu olarak kullanılır; asıl yönlendirme kararını asla
    tek başına vermez. Bu sayede "başka bir modülün dosyaya müdahale
    etmesi" (örn. PDF/OCR okuyucusunun bir Word dosyasını yanlışlıkla
    işlemeye çalışması) yapısal olarak imkansız hale gelir.
"""

import logging
import os
import re
import zipfile
from datetime import datetime

# Görsel (OCR) desteği için - yalnızca gerçekten bir görsel işlenirken
# gerekli; docx/pdf işleyen kurulumlarda ZORUNLU bir bağımlılık olmasın
# diye diğer opsiyonel kütüphanelerle (docx, fitz) TUTARLI şekilde
# opsiyonel yapıldı.
try:
    import easyocr
except ImportError:
    easyocr = None

# Word desteği için
try:
    import docx
except ImportError:
    docx = None

# PDF desteği için (PyMuPDF)
try:
    import fitz
except ImportError:
    fitz = None

try:
    from utils.schemas import ResmiYazisma, sozluge_donustur, yeni_resmi_yazisma_olustur
except ImportError:
    logging.warning("utils.schemas bulunamadi, yerel koruma modu devrede.")

    class ResmiYazisma:  # type: ignore
        def __init__(self, belge_id, birim, icerik, metadata, risk_durumu="beklemede", guven_skoru=0.0):
            self.belge_id = belge_id
            self.birim = birim
            self.icerik = icerik
            self.metadata = metadata
            self.risk_durumu = risk_durumu
            self.guven_skoru = guven_skoru

    def yeni_resmi_yazisma_olustur(birim, icerik, belge_tarihi, konu, evrak_turu, guven_skoru=0.0):  # type: ignore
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

    def sozluge_donustur(nesne):  # type: ignore
        return {
            "belge_id": nesne.belge_id,
            "birim": nesne.birim,
            "icerik": nesne.icerik,
            "metadata": nesne.metadata,
            "risk_durumu": nesne.risk_durumu,
            "guven_skoru": nesne.guven_skoru,
        }

# Loglama Ayarlari
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

MINIMUM_GUVEN_ESIGI = 0.3

# Desteklenen türler ve uzantı<->tür eşlemesi (yalnızca LOGLAMA / yedek
# ipucu amaçlı; asıl karar magic-byte tespitiyle verilir).
DESTEKLENEN_UZANTILAR = {".png": "png", ".jpg": "jpeg", ".jpeg": "jpeg", ".docx": "docx", ".pdf": "pdf"}


class OCROkumaHatasi(Exception):
    pass


# ---------------------------------------------------------------------------
# Dosya Türü Tespiti (Magic Bytes / İçerik İmzası)
# ---------------------------------------------------------------------------

def _zip_icerigi_docx_mu(dosya_yolu: str) -> bool:
    """
    ZIP imzalı bir dosyanın GERÇEKTEN bir Word (.docx) belgesi olup
    olmadığını, içindeki 'word/document.xml' girdisinin varlığına
    bakarak doğrular. Bu kontrol olmadan, aynı ZIP tabanlı olan .xlsx
    veya .pptx dosyaları da yanlışlıkla .docx sanılabilirdi.
    """
    try:
        with zipfile.ZipFile(dosya_yolu) as z:
            return "word/document.xml" in z.namelist()
    except zipfile.BadZipFile:
        return False


def dosya_turunu_tespit_et(dosya_yolu: str) -> str:
    """
    Dosyanın GERÇEK türünü, adına/uzantısına DEĞİL, ilk birkaç baytındaki
    ikili imzaya (magic bytes) bakarak tespit eder.

    Returns:
        'pdf' | 'docx' | 'png' | 'jpeg' | 'bilinmiyor'
    """
    try:
        with open(dosya_yolu, "rb") as f:
            baslangic = f.read(8)
    except OSError as e:
        raise OCROkumaHatasi(f"Dosya okunamadı: {e}") from e

    if baslangic.startswith(b"%PDF"):
        return "pdf"

    if baslangic.startswith(b"PK\x03\x04"):
        # ZIP tabanlı bir Office dosyası (docx/xlsx/pptx) olabilir;
        # kesin ayrım için içerik doğrulaması yapılır.
        return "docx" if _zip_icerigi_docx_mu(dosya_yolu) else "bilinmiyor"

    if baslangic.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"

    if baslangic.startswith(b"\xff\xd8\xff"):
        return "jpeg"

    return "bilinmiyor"


# ---------------------------------------------------------------------------
# Türe Özel Okuyucular
# ---------------------------------------------------------------------------

def _resim_oku(dosya_yolu: str) -> tuple:
    """Görsel dosyalarını easyOCR ile okur."""
    if easyocr is None:
        raise OCROkumaHatasi("Görsel okuyucu (easyocr) yüklü değil. 'pip install easyocr' çalıştırın.")

    reader = easyocr.Reader(['tr'])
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
    """Word (.docx) dosyalarındaki metni doğrudan çeker."""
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

    return tam_metin, 1.0  # Doğrudan metin olduğu için güven skoru %100 (1.0)


def _pdf_oku(dosya_yolu: str) -> tuple:
    """PDF dosyalarındaki metni doğrudan çeker."""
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

    return tam_metin, 1.0  # Doğrudan metin olduğu için güven skoru %100 (1.0)


# Gerçek türe göre doğru okuyucuya yönlendiren, TEK ve GÜVENİLİR harita.
_TUR_OKUYUCU_HARITASI = {
    "png": _resim_oku,
    "jpeg": _resim_oku,
    "docx": _docx_oku,
    "pdf": _pdf_oku,
}


# ---------------------------------------------------------------------------
# Evrensel Giriş Noktası
# ---------------------------------------------------------------------------

def evrak_oku(dosya_yolu: str) -> ResmiYazisma:
    """Evrensel Belge Okuyucu: Dosyanın GERÇEK türünü (magic bytes) tespit edip doğru motoru seçer."""
    try:
        if not os.path.isfile(dosya_yolu):
            raise OCROkumaHatasi(f"Dosya bulunamadı: {dosya_yolu}")

        _, uzanti = os.path.splitext(dosya_yolu)
        uzanti = uzanti.lower()
        uzantidan_beklenen = DESTEKLENEN_UZANTILAR.get(uzanti)

        gercek_tur = dosya_turunu_tespit_et(dosya_yolu)

        logger.info(
            "Dosya işleniyor: %s | Uzantı: %s | İçerikten tespit edilen GERÇEK tür: %s",
            os.path.basename(dosya_yolu), uzanti or "(yok)", gercek_tur,
        )

        if uzantidan_beklenen and uzantidan_beklenen != gercek_tur:
            logger.warning(
                "UYUMSUZLUK: Dosya adı '%s' uzantısına göre '%s' bekleniyordu, "
                "ancak dosyanın gerçek içeriği '%s' olarak tespit edildi. "
                "Yönlendirme İÇERİĞE göre yapılacak (uzantıya değil).",
                os.path.basename(dosya_yolu), uzantidan_beklenen, gercek_tur,
            )

        okuyucu = _TUR_OKUYUCU_HARITASI.get(gercek_tur)
        if okuyucu is None:
            raise OCROkumaHatasi(
                f"Desteklenmeyen veya tanınamayan dosya formatı "
                f"(uzantı: '{uzanti or 'yok'}', tespit edilen içerik: '{gercek_tur}'). "
                f"Desteklenen formatlar: PDF, DOCX, PNG, JPEG."
            )

        temiz_tam_metin, guven_skoru = okuyucu(dosya_yolu)

        # Regex ile Akıllı Veri Ayıklama (Ortak İşlem)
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

        logger.info("Belge başarıyla işlendi (tür: %s, güven skoru: %s)", gercek_tur, guven_skoru)
        return ayiklanan_veri

    except OCROkumaHatasi:
        raise
    except Exception as e:
        logger.exception("Evrak işleme sırasında beklenmeyen bir hata oluştu.")
        raise OCROkumaHatasi(f"Beklenmeyen hata: {e}") from e


if __name__ == "__main__":
    # Basit manuel test: dosya_turunu_tespit_et fonksiyonunun uzantıdan
    # BAĞIMSIZ çalıştığını göstermek için, elle bir test dosyası vererek
    # deneyebilirsiniz:
    #   python processor.py /path/to/dosya.herhangi_bir_uzanti
    import sys
    if len(sys.argv) > 1:
        try:
            sonuc = evrak_oku(sys.argv[1])
            print("Başarılı:", sozluge_donustur(sonuc))
        except OCROkumaHatasi as e:
            print("OCR Hatası:", e)
    else:
        print("Kullanım: python processor.py <dosya_yolu>")
