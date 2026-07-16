"""
src/database/db_manager.py

Agentix_AI - Veritabani Katmani
SQLite tabanli, dinamik filtreleme destekli kayit/sorgulama katmani.

Merge Conflict Cozumu:
    Bu dosya, iki farkli branch'ten gelen ve birbiriyle CELISEN iki ayri
    veritabani semasini (resmi_yazismalar / evraklar) barindiran
    cozulmemis bir Git merge conflict icermekteydi. Asagidaki surum,
    NIHAI sema olarak `evraklar` tablosunu (3dc6fb2 tarafi) esas alir;
    cunku:
      1) src/ui/app.py zaten bu semaya (`evrak_no, evrak_turu,
         gonderen_kurum, islem_tarihi, durum, guven_skoru`) gore yazilmis.
      2) `get_filtered_documents` fonksiyonu -ki app.py bunu dogrudan
         import ediyor- sadece bu tarafta mevcuttu.

    Eski `resmi_yazismalar` semasindaki alanlar (evrak_no, tarih, gonderen,
    icerik_ozeti, aciliyet, mevzuat_uygunluk) ResmiYazisma modeliyle hic
    ortusmedigi icin korunmadi.

Entegrasyon Sozlesmesi:
    veriyi_kaydet(veri: dict) -> bool
    get_filtered_documents(evrak_turleri, durumlar, kurum_ara) -> list[tuple]

    `veri` parametresi, `src/engine/rag_engine.py` icindeki
    `dogrula_ve_guncelle()` fonksiyonunun dondurdugu sonucun "veri" alanidir
    (ResmiYazisma'nin risk_durumu guncellenmis dict hali):
        {
            "belge_id": str,
            "birim": str,
            "icerik": str,
            "metadata": {"belge_tarihi": str, "konu": str, "evrak_turu": str},
            "risk_durumu": "riskli" | "uygun" | "beklemede",
            "guven_skoru": float,          # utils/schemas.py -> ResmiYazisma
                                            # alaninda ARTIK GARANTI mevcut
                                            # (varsayilan 0.0), 0.0-1.0 arasi.
            # Asagidaki iki alan rag_engine.py'nin "veri" sozluguNUN
            # icinde DEGIL, dogrulama_sonucu'nun bir ust seviyesinde
            # doner. Orchestrator bunlari "veri" icine tasiyarak
            # gonderirse burada da kaydedilir; tasimazsa guvenli
            # varsayilanlarla (False / bos liste) devam edilir.
            "kvkk_hassas_veri_var": bool,   # opsiyonel
            "uyari_listesi": list[str],     # opsiyonel
        }

Onemli Tasarim Karari (guven_skoru birim donusumu):
    ResmiYazisma.guven_skoru semada 0.0-1.0 arasi bir OLASILIK olarak
    tutulur (OCR motorunun ortalama guven degeri). Ancak arayuz
    (src/ui/app.py), bu degeri `{guven_skoru}%` seklinde YUZDE olarak
    gosterir. Bu yuzden veritabanina yazarken 0-100 araligina olceklenir
    (`round(guven_skoru * 100)`); boylece hem sema (0.0-1.0) hem de
    mevcut UI (0-100 tam sayi yuzde) degismeden calismaya devam eder.
"""

import json
import logging
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

DB_PATH = Path(__file__).resolve().parent / "evrak_sistemi.db"
print("--- VERİTABANI YOLU KONTROLÜ ---")
print("Dosya yolu:", DB_PATH)

# Risk durumuna gore varsayilan islem durumu esleme mantigi:
# riskli belgeler otomatik olarak inceleme kuyruguna duser, digerleri
# tamamlanmis sayilir.
RISK_TO_DURUM_ESLEME = {
    "riskli": "İncelemede",
    "uygun": "Tamamlandı",
    "beklemede": "İncelemede",
}
VARSAYILAN_DURUM = "İncelemede"

# "Ollama'ya erisilemedi" / "LLM yaniti ayristirilamadi" gibi analiz
# SURECI basarisiz oldugunda kullanilan, ic icerik nedeniyle riskli
# bulunmaktan AYRI ve ACIKCA farkli bir durum. Boylece "sistem analiz
# edemedi" ile "sistem analiz etti ve riskli buldu" birbirine
# karismaz; kullaniciya neyin bekledigini dogru anlatir.
DURUM_ANALIZ_YAPILAMADI = "Analiz Yapılamadı"

# Bir evragin manuel karar (insan denetimi) ile ulasabilecegi nihai
# durumlar. `durumu_guncelle()` sadece bu degerleri kabul eder.
GECERLI_NIHAI_DURUMLAR = {"Tamamlandı", "Reddedildi", "İncelemede"}


class VeritabaniHatasi(Exception):
    """Veritabani katmaninda kurtarilamayan bir hata olustugunda firlatilir."""
    pass


# ---------------------------------------------------------------------------
# Baglanti ve Kurulum
# ---------------------------------------------------------------------------

def get_connection() -> sqlite3.Connection:
    """
    evrak_sistemi.db veritabanina YENI ve BAGIMSIZ bir baglanti acar.
    Bu modul icindeki fonksiyonlar disaridan `conn` parametresi ALMAZ;
    her fonksiyon kendi baglantisini kendi acar ve kendi kapatir. Bu
    sayede cagiran taraf (orchestrator, app.py) SQLite baglanti yonetimi
    detaylariyla ilgilenmek zorunda kalmaz.
    """
    return sqlite3.connect(str(DB_PATH))


def init_db() -> None:
    """
    Veritabanini ve `evraklar` tablosunu ilk kez ayaga kaldirir.
    Tablo zaten varsa dokunmaz (CREATE TABLE IF NOT EXISTS).
    """
    conn: Optional[sqlite3.Connection] = None
    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS evraklar (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            belge_id TEXT UNIQUE NOT NULL,
            evrak_no TEXT NOT NULL,
            evrak_turu TEXT NOT NULL,
            gonderen_kurum TEXT NOT NULL,
            konu TEXT,
            belge_tarihi TEXT,
            islem_tarihi TEXT NOT NULL,
            durum TEXT NOT NULL,
            risk_durumu TEXT NOT NULL DEFAULT 'beklemede',
            kvkk_hassas_veri_var INTEGER NOT NULL DEFAULT 0,
            uyari_listesi TEXT,
            guven_skoru INTEGER NOT NULL DEFAULT 0,
            icerik TEXT
        )
        """)
        conn.commit()
        logger.info("'evraklar' tablosu hazir (mevcut ya da yeni olusturuldu).")
    except sqlite3.Error as e:
        raise VeritabaniHatasi(f"Veritabani/tablo olusturulurken hata: {e}") from e
    finally:
        if conn is not None:
            conn.close()


# ---------------------------------------------------------------------------
# Yardimci Fonksiyonlar
# ---------------------------------------------------------------------------

def _evrak_no_uret(belge_id: str) -> str:
    """
    ResmiYazisma'da ayri bir 'evrak_no' alani olmadigi icin, kullaniciya
    gosterilecek kisa ve okunabilir bir evrak numarasini `belge_id`
    (UUID) uzerinden turetir. belge_id benzersiz oldugu icin bu deger de
    pratikte benzersizdir.
    """
    kisa_kod = (belge_id or "").replace("-", "")[:8].upper() or "00000000"
    return f"EV-{kisa_kod}"


def _guven_skoru_yuzdeye_cevir(guven_skoru) -> int:
    """
    ResmiYazisma.guven_skoru (0.0-1.0 olasilik) degerini, arayuzun
    beklegi 0-100 tam sayi yuzdeye cevirir. Beklenmeyen/gecersiz bir
    deger gelirse (None, negatif, 1'den buyuk vb.) 0 dondurup
    veritabaninin bozulmasini engeller.
    """
    try:
        deger = float(guven_skoru)
    except (TypeError, ValueError):
        return 0

    deger = max(0.0, min(deger, 1.0))
    return round(deger * 100)


# ---------------------------------------------------------------------------
# Ana Fonksiyon (Entegrasyon Sozlesmesi): Kayit
# ---------------------------------------------------------------------------

def veriyi_kaydet(veri: dict) -> bool:
    """
    `rag_engine.dogrula_ve_guncelle()`'den gelen dogrulanmis belge
    sozlugunu `evraklar` tablosuna kaydeder (ayni belge_id zaten varsa
    gunceller/upsert yapar). Kendi veritabani baglantisini kendi acar ve
    kapatir; disaridan `conn` almaz.

    Args:
        veri: ResmiYazisma'nin risk_durumu guncellenmis dict hali.
              Zorunlu alanlar: belge_id, birim, icerik, metadata
              (belge_tarihi, konu, evrak_turu), risk_durumu, guven_skoru.
              Opsiyonel alanlar: kvkk_hassas_veri_var, uyari_listesi.

    Returns:
        bool: Kayit basariliysa True, herhangi bir hata durumunda False.
              Bu fonksiyon asla exception firlatmaz (Entegrasyon
              Sozlesmesi geregi); tum hatalar loglanip False donulur.
    """
    conn: Optional[sqlite3.Connection] = None
    try:
        if not isinstance(veri, dict):
            raise TypeError("'veri' bir dict olmalidir.")

        belge_id = veri.get("belge_id")
        birim = veri.get("birim")
        icerik = veri.get("icerik", "")

        if not belge_id or not birim:
            raise ValueError(
                "Zorunlu alanlar eksik: 'belge_id' ve 'birim' bos birakilamaz."
            )

        metadata = veri.get("metadata") or {}
        belge_tarihi = metadata.get("belge_tarihi")
        konu = metadata.get("konu")
        evrak_turu = metadata.get("evrak_turu", "Bilinmiyor")

        risk_durumu = veri.get("risk_durumu", "beklemede")

        # rag_engine.py, Ollama'ya erisilemedigi ya da LLM yanitini
        # ayristiramadigi durumlarda da guvenli taraftan "riskli"
        # risk_durumu doner (fail-safe). Cagiran taraf (app.py /
        # orchestrator.py) bu iki senaryoyu ayirt edebilmemiz icin
        # "analiz_basarili" bayragini iletir (varsayilan True — eski
        # cagiranlarla geriye donuk uyumluluk icin).
        analiz_basarili = bool(veri.get("analiz_basarili", True))

        if not analiz_basarili:
            durum = DURUM_ANALIZ_YAPILAMADI
        else:
            durum = RISK_TO_DURUM_ESLEME.get(risk_durumu, VARSAYILAN_DURUM)

        # guven_skoru artik ResmiYazisma semasinda GARANTI mevcut
        # (varsayilan 0.0); yine de savunmaci sekilde .get() kullanilir.
        guven_skoru_yuzde = _guven_skoru_yuzdeye_cevir(veri.get("guven_skoru", 0.0))

        # kvkk_hassas_veri_var / uyari_listesi su an rag_engine.py'nin
        # "veri" sozluguNDE degil, dogrulama_sonucu'nun ust seviyesinde
        # doner; cagiran taraf tasimadiysa guvenli varsayilanlar kullanilir.
        kvkk_hassas_veri_var = int(bool(veri.get("kvkk_hassas_veri_var", False)))
        uyari_listesi_json = json.dumps(veri.get("uyari_listesi", []), ensure_ascii=False)

        evrak_no = _evrak_no_uret(belge_id)
        islem_tarihi = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO evraklar
                (belge_id, evrak_no, evrak_turu, gonderen_kurum, konu,
                 belge_tarihi, islem_tarihi, durum, risk_durumu,
                 kvkk_hassas_veri_var, uyari_listesi, guven_skoru, icerik)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(belge_id) DO UPDATE SET
                evrak_turu=excluded.evrak_turu,
                gonderen_kurum=excluded.gonderen_kurum,
                konu=excluded.konu,
                belge_tarihi=excluded.belge_tarihi,
                islem_tarihi=excluded.islem_tarihi,
                durum=excluded.durum,
                risk_durumu=excluded.risk_durumu,
                kvkk_hassas_veri_var=excluded.kvkk_hassas_veri_var,
                uyari_listesi=excluded.uyari_listesi,
                guven_skoru=excluded.guven_skoru,
                icerik=excluded.icerik
        """, (
            belge_id, evrak_no, evrak_turu, birim, konu,
            str(belge_tarihi) if belge_tarihi is not None else None,
            islem_tarihi, durum, risk_durumu,
            kvkk_hassas_veri_var, uyari_listesi_json, guven_skoru_yuzde, icerik,
        ))
        conn.commit()

        logger.info(
            "Belge kaydedildi/guncellendi: evrak_no=%s, risk_durumu=%s, guven_skoru=%%%d",
            evrak_no, risk_durumu, guven_skoru_yuzde,
        )
        return True

    except (sqlite3.Error, TypeError, ValueError) as e:
        logger.error("Veri kaydedilirken hata olustu: %s", e)
        return False
    except Exception as e:
        logger.exception("Veri kaydedilirken beklenmeyen hata olustu: %s", e)
        return False
    finally:
        if conn is not None:
            conn.close()


# ---------------------------------------------------------------------------
# Ana Fonksiyon (Entegrasyon Sozlesmesi): Filtreli Sorgulama
# ---------------------------------------------------------------------------

def get_filtered_documents(evrak_turleri=None, durumlar=None, kurum_ara: str = ""):
    """
    Arayuzdeki (src/ui/app.py) filtrelere gore veritabanindan dinamik
    sorgu yapar. Kendi veritabani baglantisini kendi acar/kapatir.

    Args:
        evrak_turleri: Filtrelenecek evrak turleri listesi (orn. ["Dilekçe"]).
        durumlar: Filtrelenecek islem durumlari listesi (orn. ["Tamamlandı"]).
        kurum_ara: Gonderen kurum adinda aranacak serbest metin (LIKE ile).

    Returns:
        list[tuple]: Her satir app.py'nin bekledigi sirayla 6 elemanli:
            (evrak_no, evrak_turu, gonderen_kurum, islem_tarihi, durum, guven_skoru)
        Hata durumunda bos liste doner (arayuz cokmesin diye exception
        firlatilmaz).
    """
    conn: Optional[sqlite3.Connection] = None
    try:
        conn = get_connection()
        cursor = conn.cursor()

        query = (
            "SELECT evrak_no, evrak_turu, gonderen_kurum, islem_tarihi, "
            "durum, guven_skoru FROM evraklar WHERE 1=1"
        )
        params = []

        if evrak_turleri:
            query += f" AND evrak_turu IN ({','.join(['?'] * len(evrak_turleri))})"
            params.extend(evrak_turleri)

        if durumlar:
            query += f" AND durum IN ({','.join(['?'] * len(durumlar))})"
            params.extend(durumlar)

        if kurum_ara:
            query += " AND gonderen_kurum LIKE ?"
            params.append(f"%{kurum_ara}%")

        query += " ORDER BY islem_tarihi DESC"

        cursor.execute(query, params)
        return cursor.fetchall()

    except sqlite3.Error as e:
        logger.error("Filtrelenmis veriler getirilirken hata olustu: %s", e)
        return []
    finally:
        if conn is not None:
            conn.close()


# ---------------------------------------------------------------------------
# Ana Fonksiyon (Entegrasyon Sozlesmesi): Tekil Evrak Detayi
# ---------------------------------------------------------------------------

def evrak_detayi_getir(evrak_no: str) -> Optional[dict]:
    """
    Tek bir evragin tum detaylarini `evrak_no` degerine gore getirir.
    AGENTIX AI Asistani'nin "EV-XXXXXXXX ne durumda?" gibi dogrudan evrak
    sorgularina cevap verebilmesi icin kullanilir.

    Args:
        evrak_no: Sorgulanacak evragin numarasi (buyuk/kucuk harf duyarsiz).

    Returns:
        dict | None: Evrak bulunursa asagidaki alanlari iceren bir sozluk,
            bulunamazsa veya hata olusursa None:
            {
                "evrak_no", "evrak_turu", "gonderen_kurum", "konu",
                "belge_tarihi", "islem_tarihi", "durum", "risk_durumu",
                "kvkk_hassas_veri_var" (bool), "uyari_listesi" (list[str]),
                "guven_skoru" (int, 0-100),
            }
    """
    conn: Optional[sqlite3.Connection] = None
    try:
        if not evrak_no or not isinstance(evrak_no, str):
            return None

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT evrak_no, evrak_turu, gonderen_kurum, konu, belge_tarihi,
                   islem_tarihi, durum, risk_durumu, kvkk_hassas_veri_var,
                   uyari_listesi, guven_skoru
            FROM evraklar
            WHERE evrak_no = ? COLLATE NOCASE
            """,
            (evrak_no.strip(),),
        )
        satir = cursor.fetchone()
        if satir is None:
            return None

        return {
            "evrak_no": satir[0],
            "evrak_turu": satir[1],
            "gonderen_kurum": satir[2],
            "konu": satir[3],
            "belge_tarihi": satir[4],
            "islem_tarihi": satir[5],
            "durum": satir[6],
            "risk_durumu": satir[7],
            "kvkk_hassas_veri_var": bool(satir[8]),
            "uyari_listesi": json.loads(satir[9]) if satir[9] else [],
            "guven_skoru": satir[10],
        }

    except (sqlite3.Error, json.JSONDecodeError) as e:
        logger.error("Evrak detayi getirilirken hata olustu: %s", e)
        return None
    finally:
        if conn is not None:
            conn.close()


# ---------------------------------------------------------------------------
# Ana Fonksiyon (Entegrasyon Sozlesmesi): Manuel Karar / Durum Guncelleme
# ---------------------------------------------------------------------------

def durumu_guncelle(evrak_no: str, yeni_durum: str) -> bool:
    """
    Bir evragin durumunu MANUEL KARAR (insan denetimi) sonrasinda gunceller.
    `İncelemede` veya `Analiz Yapılamadı` durumundaki bir evragi nihai bir
    sonuca (`Tamamlandı` / `Reddedildi`) baglamak icin kullanilir; boylece
    hicbir evrak sonsuza kadar "incelemede" asilmis kalmaz.

    Args:
        evrak_no: Guncellenecek evragin `evrak_no` degeri (get_filtered_documents
                   sonucundaki ilk sutun).
        yeni_durum: "Tamamlandı", "Reddedildi" veya "İncelemede" (GECERLI_NIHAI_DURUMLAR).

    Returns:
        bool: Guncelleme basariliysa (evrak bulunup satir etkilendiyse) True,
              aksi halde (gecersiz durum, evrak bulunamadi, hata) False.
              Bu fonksiyon asla exception firlatmaz.
    """
    if yeni_durum not in GECERLI_NIHAI_DURUMLAR:
        logger.error("Gecersiz durum degeri: %s", yeni_durum)
        return False

    conn: Optional[sqlite3.Connection] = None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE evraklar SET durum = ? WHERE evrak_no = ?",
            (yeni_durum, evrak_no),
        )
        conn.commit()

        basarili = cursor.rowcount > 0
        if basarili:
            logger.info("Evrak durumu guncellendi: evrak_no=%s, yeni_durum=%s", evrak_no, yeni_durum)
        else:
            logger.warning("Guncellenecek evrak bulunamadi: evrak_no=%s", evrak_no)
        return basarili

    except sqlite3.Error as e:
        logger.error("Durum guncellenirken hata olustu: %s", e)
        return False
    finally:
        if conn is not None:
            conn.close()


if __name__ == "__main__":
    init_db()

    # Basit manuel test: sozlesmeye uygun ornek "dogrulanmis veri" ile
    # kayit deneyip, ardindan filtrelenmis sorguyla geri okuyoruz.
    ornek_veri = {
        "belge_id": "d290f1ee-6c54-4b01-90e6-d701748f0851",
        "birim": "Örnek Valilik Yazı İşleri Müdürlüğü",
        "icerik": "Bu bir test evrak içeriğidir.",
        "metadata": {
            "belge_tarihi": "2026-07-01",
            "konu": "Test Konusu",
            "evrak_turu": "Resmi Yazı",
        },
        "risk_durumu": "uygun",
        "guven_skoru": 0.91,
        "kvkk_hassas_veri_var": False,
        "uyari_listesi": [],
    }

    basarili = veriyi_kaydet(ornek_veri)
    print(f"Kayit basarili mi? {basarili}")

    sonuclar = get_filtered_documents()
    print(f"Toplam {len(sonuclar)} kayit bulundu:")
    for satir in sonuclar:
        print(satir)