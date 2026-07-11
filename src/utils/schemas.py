"""
schemas.py
==========

Sbby_AI Projesi - Ortak Veri Şemaları Modülü

Bu modül, çok ajanlı sistemdeki tüm görevlerin (gorev1, gorev2, ...) ortak
veri alışverişi için kullanacağı Pydantic modellerini tanımlar.

Tasarım Amacı:
--------------
- gorev1 (üretici ajan) bir resmi yazışmayı işleyip bu şemaya uygun veri üretir.
- gorev2 (mevzuat/risk denetim ajanı) bu veriyi okur, `risk_durumu` alanını
  doldurur ve güncellenmiş nesneyi bir sonraki adıma iletir.
- ChromaDB / LangChain katmanına aktarılacak veriler bu modeller üzerinden
  `.model_dump()` veya `.model_dump_json()` ile sözlük/JSON formatına
  kolayca dönüştürülebilir.

KVKK ve Güvenlik Notu:
-----------------------
Bu modül yalnızca veri YAPISINI tanımlar; hiçbir veri dışarıya (bulut,
üçüncü parti API vb.) göndermez. Modeller, yerel (Ollama) çalışan ajanlar
arasında bellek içi veya yerel disk üzerinde veri taşımak için tasarlanmıştır.
Bu sayede hassas resmi yazışma içerikleri yerel ortamda kalır.

Değişiklik Notu (guven_skoru alanı):
-------------------------------------
Ekip kararıyla `ResmiYazisma` modeline `guven_skoru: float = 0.0` alanı
eklenmiştir. Bu değer, `src/ocr/processor.py` tarafından hesaplanan
ortalama OCR güven olasılığını (0.0 - 1.0 arası) taşır ve artık
`extra="forbid"` kısıtına takılmadan resmi olarak şemanın bir parçasıdır.
Bu sayede güven skoru; OCR -> RAG -> Veritabanı zincirinin tamamında
kaybolmadan akabilir.
"""

from __future__ import annotations

import logging
import uuid
from datetime import date
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, field_validator, ConfigDict

# ---------------------------------------------------------------------------
# Loglama Yapılandırması
# ---------------------------------------------------------------------------
# Proje standardına uygun olarak print() yerine logging modülü kullanılır.
# Bu modül import edildiğinde handler'lar birden fazla kez eklenmesin diye
# kontrol edilir.
logger = logging.getLogger("sbby_ai.schemas")
if not logger.handlers:
    _handler = logging.StreamHandler()
    _formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    _handler.setFormatter(_formatter)
    logger.addHandler(_handler)
    logger.setLevel(logging.INFO)


# ---------------------------------------------------------------------------
# Sabit Değerler / Enum Tanımları
# ---------------------------------------------------------------------------
class RiskDurumu(str, Enum):
    """
    gorev2 (mevzuat denetim ajanı) tarafından doldurulacak risk durumu.

    Not: Enum kullanılmasının sebebi, serbest metin yerine sabit ve
    doğrulanabilir değerler ile çalışmaktır. Böylece downstream (gorev2
    sonrası) süreçlerde yazım hatası veya beklenmeyen değer riski ortadan
    kalkar.
    """

    RISKLI = "riskli"
    UYGUN = "uygun"
    BEKLEMEDE = "beklemede"  # gorev2 henüz değerlendirme yapmadıysa varsayılan


# ---------------------------------------------------------------------------
# Alt Model: Metadata
# ---------------------------------------------------------------------------
class ResmiYazismaMetadata(BaseModel):
    """
    Mevzuat kontrolü için gerekli yapılandırılmış meta veriler.

    Bu alanlar, gorev2'nin mevzuata uygunluk denetimini yaparken referans
    alacağı temel bağlam bilgilerini taşır.
    """

    model_config = ConfigDict(
        str_strip_whitespace=True,  # Baştaki/sondaki boşlukları otomatik temizle
        extra="forbid",  # Tanımsız alan gelirse hata ver (veri bütünlüğü için)
    )

    belge_tarihi: date = Field(
        ...,
        description="Resmi yazının düzenlendiği tarih (YYYY-AA-GG formatında).",
    )
    konu: str = Field(
        ...,
        min_length=3,
        description="Yazışmanın konusu / başlığı.",
    )
    evrak_turu: str = Field(
        ...,
        min_length=2,
        description="Evrakın türü (örn: 'Genelge', 'Yazı', 'Onay', 'Talimat').",
    )

    @field_validator("konu", "evrak_turu")
    @classmethod
    def bos_olamaz(cls, deger: str, info) -> str:
        """
        Metin alanlarının yalnızca boşluk karakterlerinden oluşmasını engeller.
        Pydantic'in kendi doğrulaması boşluk-only stringleri yakalamayabilir.
        """
        if not deger or not deger.strip():
            raise ValueError(f"'{info.field_name}' alanı boş bırakılamaz.")
        return deger


# ---------------------------------------------------------------------------
# Ana Model: ResmiYazisma
# ---------------------------------------------------------------------------
class ResmiYazisma(BaseModel):
    """
    Kamu kurumu resmi yazışmalarını temsil eden ana veri modeli.

    Akış:
        gorev1 -> ResmiYazisma nesnesi üretir (risk_durumu = BEKLEMEDE,
                  guven_skoru = OCR'ın hesapladığı ortalama güven olasılığı)
        gorev2 -> nesneyi okur, mevzuat denetimi yapar, risk_durumu günceller

    Tüm modüller arası veri alışverişi bu sınıf üzerinden yapılmalıdır.
    """

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
        validate_assignment=True,  # Nesne oluşturulduktan sonra alan
        # güncellemelerinde de (örn: gorev2'nin risk_durumu'nu set etmesi)
        # doğrulama çalışsın diye eklendi.
        json_schema_extra={
            "example": {
                "belge_id": "b3f1c2d4-5678-4abc-9a1b-1234567890ab",
                "birim": "İnsan Kaynakları Daire Başkanlığı",
                "icerik": "İlgi yazı kapsamında personel atama işlemleri...",
                "metadata": {
                    "belge_tarihi": "2026-07-01",
                    "konu": "Personel Atama Onayı",
                    "evrak_turu": "Onay Yazısı",
                },
                "risk_durumu": "beklemede",
                "guven_skoru": 0.94,
            }
        },
    )

    belge_id: str = Field(
        default_factory=lambda: str(uuid.uuid4()),
        description="Belgeye ait benzersiz kimlik (UUID4). Zorunludur; "
        "değer verilmezse otomatik üretilir.",
    )
    birim: str = Field(
        ...,
        min_length=2,
        description="Yazışmayı düzenleyen/gönderen kurumsal birim.",
    )
    icerik: str = Field(
        ...,
        min_length=1,
        description="Yazının temizlenmiş (ön işlemden geçmiş) metin içeriği.",
    )
    metadata: ResmiYazismaMetadata = Field(
        ...,
        description="Mevzuat kontrolü için gerekli yapılandırılmış meta veri alt-modeli.",
    )
    risk_durumu: RiskDurumu = Field(
        default=RiskDurumu.BEKLEMEDE,
        description="gorev2 tarafından doldurulacak mevzuat uygunluk sonucu.",
    )
    guven_skoru: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description=(
            "OCR modülünün (src/ocr/processor.py) hesapladığı ortalama "
            "metin tanıma güven olasılığı (0.0 - 1.0 arası). Varsayılan "
            "0.0'dır; gorev1 tarafından OCR sonrası doldurulur."
        ),
    )

    # ------------------------------------------------------------------
    # Doğrulayıcılar
    # ------------------------------------------------------------------
    @field_validator("belge_id")
    @classmethod
    def gecerli_uuid_dogrula(cls, deger: str) -> str:
        """
        belge_id alanının geçerli bir UUID string'i olduğunu garanti eder.
        Hatalı bir kimlik (örn: elle yanlış girilmiş bir string) sisteme
        girmeden önce burada yakalanır.
        """
        try:
            uuid.UUID(str(deger))
        except (ValueError, AttributeError, TypeError) as exc:
            logger.error("Geçersiz belge_id formatı: %s", deger)
            raise ValueError(
                f"belge_id geçerli bir UUID formatında olmalıdır. Alınan: {deger!r}"
            ) from exc
        return deger

    @field_validator("birim", "icerik")
    @classmethod
    def bos_metin_engelle(cls, deger: str, info) -> str:
        """Kritik metin alanlarının boş/whitespace-only olmasını engeller."""
        if not deger or not deger.strip():
            raise ValueError(f"'{info.field_name}' alanı boş bırakılamaz.")
        return deger


# ---------------------------------------------------------------------------
# Yardımcı Fonksiyonlar (utils/ altındaki diğer modüllerden çağrılabilir)
# ---------------------------------------------------------------------------
def yeni_resmi_yazisma_olustur(
    birim: str,
    icerik: str,
    belge_tarihi: date,
    konu: str,
    evrak_turu: str,
    guven_skoru: float = 0.0,
) -> ResmiYazisma:
    """
    gorev1 tarafından kullanılmak üzere; ham verilerden doğrulanmış bir
    ResmiYazisma nesnesi üretir. Modülerlik gereği tüm oluşturma mantığı
    burada toplanmıştır; diğer modüller doğrudan ResmiYazisma(**dict)
    yazmak yerine bu fonksiyonu çağırabilir.

    Args:
        birim: Yazışmayı yapan birim.
        icerik: Temizlenmiş yazı içeriği.
        belge_tarihi: Yazının düzenlendiği tarih.
        konu: Yazışma konusu.
        evrak_turu: Evrak türü (örn. 'Yazı', 'Genelge').
        guven_skoru: OCR'ın hesapladığı ortalama güven olasılığı
            (0.0 - 1.0 arası). Belirtilmezse 0.0 kabul edilir.

    Returns:
        ResmiYazisma: Doğrulanmış, risk_durumu='beklemede' olan yeni nesne.

    Raises:
        ValueError: Girdi verileri Pydantic doğrulamasından geçemezse.
    """
    try:
        yazisma = ResmiYazisma(
            birim=birim,
            icerik=icerik,
            metadata=ResmiYazismaMetadata(
                belge_tarihi=belge_tarihi,
                konu=konu,
                evrak_turu=evrak_turu,
            ),
            guven_skoru=guven_skoru,
        )
        logger.info(
            "Yeni ResmiYazisma nesnesi oluşturuldu. belge_id=%s, birim=%s, guven_skoru=%.2f",
            yazisma.belge_id,
            yazisma.birim,
            yazisma.guven_skoru,
        )
        return yazisma
    except Exception:
        logger.exception("ResmiYazisma nesnesi oluşturulurken hata oluştu.")
        raise


def sozluge_donustur(yazisma: ResmiYazisma) -> dict:
    """
    Bir ResmiYazisma nesnesini ChromaDB / LangChain katmanına aktarılabilecek
    saf Python sözlüğüne dönüştürür (JSON-uyumlu, ör. date -> ISO string).

    Args:
        yazisma: Dönüştürülecek ResmiYazisma nesnesi.

    Returns:
        dict: JSON uyumlu (mode="json") sözlük gösterimi.
    """
    try:
        return yazisma.model_dump(mode="json")
    except Exception:
        logger.exception("ResmiYazisma sözlüğe dönüştürülürken hata oluştu.")
        raise


def json_stringe_donustur(yazisma: ResmiYazisma) -> str:
    """
    Bir ResmiYazisma nesnesini JSON string'e dönüştürür. Dosyaya yazma veya
    ajanlar arası mesajlaşma (örn. CrewAI task input/output) için kullanılabilir.

    Args:
        yazisma: Dönüştürülecek ResmiYazisma nesnesi.

    Returns:
        str: JSON formatında string.
    """
    try:
        return yazisma.model_dump_json(indent=2)
    except Exception:
        logger.exception("ResmiYazisma JSON string'e dönüştürülürken hata oluştu.")
        raise


def sozlukten_yukle(veri: dict) -> ResmiYazisma:
    """
    gorev2 tarafından, önceki adımdan (dict/JSON) gelen veriyi ResmiYazisma
    nesnesine yükleyip doğrulamak için kullanılır.

    Args:
        veri: `dict` formatında ham veri (örn. json.loads() çıktısı).

    Returns:
        ResmiYazisma: Doğrulanmış nesne.

    Raises:
        ValueError: Veri şemaya uymuyorsa (pydantic.ValidationError sarmalanır).
    """
    try:
        yazisma = ResmiYazisma.model_validate(veri)
        logger.info("ResmiYazisma nesnesi sözlükten başarıyla yüklendi. belge_id=%s", yazisma.belge_id)
        return yazisma
    except Exception:
        logger.exception("Sözlükten ResmiYazisma yüklenirken doğrulama hatası oluştu.")
        raise


# ---------------------------------------------------------------------------
# Modül Doğrudan Çalıştırıldığında Basit Kendi Kendini Test (Manuel Debug İçin)
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    # Not: Bu blok yalnızca geliştirme/hata ayıklama amaçlıdır;
    # production akışında import edilip yukarıdaki fonksiyonlar kullanılır.
    ornek = yeni_resmi_yazisma_olustur(
        birim="İnsan Kaynakları Daire Başkanlığı",
        icerik="İlgi yazı kapsamında personel atama işlemleri başlatılmıştır.",
        belge_tarihi=date.today(),
        konu="Personel Atama Onayı",
        evrak_turu="Onay Yazısı",
        guven_skoru=0.93,
    )
    print(json_stringe_donustur(ornek))

    # gorev2'nin risk_durumu güncellemesini simüle et
    ornek.risk_durumu = RiskDurumu.UYGUN
    print(sozluge_donustur(ornek))
