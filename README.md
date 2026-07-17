# AGENTIX_AI

**Çok Ajanlı Kamu Evrak Analiz ve Denetim Sistemi**

| | |
|:---|:---|
| **Yarışma** | TEKNOFEST 2026 — Türkçe Doğal Dil İşleme |
| **Takım** | AGENTIX_AI |
| **Kurum** | Kastamonu Üniversitesi, Tosya Meslek Yüksekokulu, Yapay Zekâ Operatörlüğü Bölümü |
| **Lisans** | Apache 2.0 |
| **Etiket** | `BilisimVadisi2026` |

---

## İçindekiler

1. [Sistem Mimarisi](#sistem-mimarisi)
2. [Veri Akışı](#veri-akışı)
3. [Teknoloji Yığını](#teknoloji-yığını)
4. [Klasör Yapısı](#klasör-yapısı)
5. [Kurulum ve Çalıştırma](#kurulum-ve-çalıştırma)
6. [Operatör Paneli](#operatör-paneli)
7. [Güvenlik Felsefesi](#güvenlik-felsefesi)
8. [Ekip ve Görev Dağılımı](#ekip-ve-görev-dağılımı)
9. [Veri Seti Beyanı](#veri-seti-beyanı)

---

## Sistem Mimarisi

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│   Evrak Yükle   │────▶│  OCR & Çıkarım  │────▶│ Mevzuat/KVKK    │
│  (PDF/DOCX/IMG) │     │  (processor.py) │     │ Denetimi        │
└─────────────────┘     └─────────────────┘     │ (rag_engine.py) │
                                                └────────┬────────┘
                                                         │
                              ┌──────────────────────────┼──────────────────────────┐
                              │                          │                          │
                              ▼                          ▼                          ▼
                       ┌─────────────┐           ┌─────────────┐           ┌─────────────────┐
                       │   Uygun     │           │   Riskli    │           │ Analiz Yapılamadı│
                       │             │           │             │           │                 │
                       └──────┬──────┘           └──────┬──────┘           └────────┬────────┘
                              │                         │                          │
                              └─────────────────────────┼──────────────────────────┘
                                                        │
                                                        ▼
                                              ┌─────────────────┐
                                              │   Veritabanı    │
                                              │ (db_manager.py) │
                                              │    SQLite       │
                                              └────────┬────────┘
                                                       │
                                                       ▼
                                              ┌─────────────────┐
                                              │  Streamlit UI   │
                                              │   (app.py)      │
                                              │ 4 Sayfa Panel   │
                                              └─────────────────┘
```

### Bileşenler

| Bileşen | Dosya | Sorumluluk |
|---------|-------|------------|
| **OCR Motoru** | `src/ocr/processor.py` | İkili imza (magic bytes) tabanlı format tespiti; PDF, DOCX, PNG, JPG'den metin çıkarımı |
| **RAG Motoru** | `src/engine/rag_engine.py` | Ollama LLM entegrasyonu; mevzuat uygunluğu ve KVKK denetimi |
| **Orkestratör** | `src/engine/orchestrator.py` | Ajan zinciri koordinasyonu (OCR → RAG → DB) |
| **Veritabanı** | `src/database/db_manager.py` | SQLite; CRUD, filtreleme, tekil sorgu, durum güncelleme |
| **Arayüz** | `src/ui/app.py` | 4 sayfalı Streamlit kontrol paneli |
| **Asistan** | `src/ui/assistant.py` | Popover sohbet botu; evrak sorgu ve istatistik |
| **Şema** | `utils/schemas.py` | Pydantic `ResmiYazisma` veri sözleşmesi |

---

## Veri Akışı

| Adım | Fonksiyon | Girdi | Çıktı |
|------|-----------|-------|-------|
| 1 | `evrak_oku()` | `file_path` (PDF/DOCX/PNG/JPG) | `ResmiYazisma` nesnesi |
| 2 | `dogrula_ve_guncelle()` | `ResmiYazisma` | `risk_durumu`, `analiz_basarili` |
| 3 | `veriyi_kaydet()` | Analiz sonucu | SQLite upsert (`INSERT ... ON CONFLICT DO UPDATE`) |
| 4 | `get_filtered_documents()` | Filtre parametreleri | Filtrelenmiş evrak listesi |
| 5 | `evrak_detayi_getir()` | `evrak_no` | Tekil evrak detayı |
| 6 | `durumu_guncelle()` | `evrak_no`, yeni durum | Güncellenmiş kayıt |

**Durum Makinesi:**

```
┌─────────────┐    ┌─────────────┐    ┌─────────────┐
│   Yeni      │───▶│  İncelemede │───▶│  Tamamlandı │
│  (Upload)   │    │  (Riskli/   │    │  (Onay)     │
└─────────────┘    │  Analiz Yok)│    └─────────────┘
                   └──────┬──────┘           │
                          │                  │
                          └─────────────────▶│
                                             ▼
                                      ┌─────────────┐
                                      │   Reddedildi│
                                      │   (Ret)     │
                                      └─────────────┘
```

---

## Teknoloji Yığını

| Kategori | Teknoloji | Amaç |
|----------|-----------|------|
| **LLM Motoru** | Ollama | Yerel LLM inference; `llama3` modeli ile mevzuat/KVKK denetimi |
| **OCR** | EasyOCR | Taranmış görsellerden metin çıkarımı |
| **PDF Ayrıştırma** | PyMuPDF (fitz) | PDF'den doğrudan metin ve görsel çıkarımı |
| **DOCX Ayrıştırma** | python-docx | Word belgelerinden metin çıkarımı |
| **Veri Doğrulama** | Pydantic | `ResmiYazisma` şeması; runtime tip kontrolü |
| **Arayüz** | Streamlit | Çok sayfalı web kontrol paneli |
| **Veri İşleme** | pandas | Arşiv tablosu biçimlendirme ve filtreleme |
| **Veritabanı** | SQLite3 (Python stdlib) | Kalıcı kayıt; `upsert` deseni |
| **Ortam/Gizli Anahtar Yönetimi** | `st.secrets` (öncelikli) → `os.environ` (yedek) | `ADMIN_PASSWORD` okuma zinciri |
| **Çekirdek** | Python | 3.10+ |

> **Not:** `requirements.txt` içinde paketler versiyon pin'i olmadan (çıplak paket adıyla) tanımlıdır; yukarıdaki liste `requirements.txt` ile birebir eşleşecek şekilde sadeleştirilmiştir.

---

## Klasör Yapısı

```
Agentix_AI/
├── data/                          # %100 sentetik test evrakları
│   ├── pdf/
│   ├── docx/
│   └── images/
│
├── src/
│   ├── ocr/
│   │   └── processor.py           # Format tespiti + OCR/PDF/DOCX çıkarımı
│   │
│   ├── engine/
│   │   ├── rag_engine.py          # Ollama LLM entegrasyonu, mevzuat/KVKK denetimi
│   │   └── orchestrator.py        # AgentOrchestrator: ajan zinciri koordinasyonu
│   │
│   ├── database/
│   │   ├── db_manager.py          # SQLite CRUD, filtreleme, durum güncelleme
│   │   └── evrak_sistemi.db       # Çalışma zamanında oluşturulan SQLite dosyası
│   │
│   ├── ui/
│   │   ├── app.py                 # 4 sayfalı Streamlit kontrol paneli
│   │   ├── assistant.py           # Popover sohbet asistanı
│   │   └── static/
│   │       └── agentix_logo.png   # Header logosu (base64 inline)
│   │
│   └── assets/
│       └── agentix_bot_icon.png   # Asistan bot ikonu
│
├── utils/
│   └── schemas.py                 # Pydantic ResmiYazisma veri sözleşmesi
│
├── temp_uploads/                  # Runtime evrak yükleme dizini (gitignore)
├── requirements.txt               # Bağımlılıklar (pydantic, streamlit, easyocr, ollama, pandas, PyMuPDF, python-docx)
└── README.md                      # Bu dosya
```

---

## Kurulum ve Çalıştırma

### 1. Depoyu Klonla

```bash
git clone https://github.com/TurkiyeAcikKaynakPlatformu/Agentix_AI.git
cd Agentix_AI
```

### 2. Sanal Ortam Oluştur

```bash
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
```

### 3. Bağımlılıkları Kur

```bash
pip install -r requirements.txt
```

### 4. Ollama'yı Kur ve Modeli İndir

```bash
# Ollama kurulumu: https://ollama.com/download
curl -fsSL https://ollama.com/install.sh | sh

# Modeli indir
ollama pull llama3

# Servisi başlat (arka planda)
ollama serve
```

### 5. Operatör Parolasını Tanımla (Önerilir)

Sistem, `ADMIN_PASSWORD` değerini şu öncelik sırasıyla okur:

1. **Streamlit secrets** — `.streamlit/secrets.toml`:
   ```toml
   ADMIN_PASSWORD = "kuruma-özel-güçlü-bir-parola"
   ```
2. **Ortam değişkeni** (secrets tanımlı değilse):
   ```bash
   export ADMIN_PASSWORD="kuruma-özel-güçlü-bir-parola"
   ```

Hiçbiri tanımlanmazsa sistem, geliştirme amaçlı bir **yedek (fallback) değer** ile çalışır (bkz. [Operatör Paneli](#operatör-paneli)); üretim ortamında bu adımın atlanmaması önerilir.

### 6. Uygulamayı Başlat

```bash
streamlit run src/ui/app.py
```

Tarayıcı: `http://localhost:8501`

---

## Operatör Paneli

| Özellik | Açıklama |
|---------|----------|
| **Erişim** | Streamlit arayüzünde "Operatör" sekmesi |
| **Kimlik Doğrulama** | Parola korumalı (`st.session_state` tabanlı oturum) |
| **Görünürlük** | Sadece `İncelemede` ve `Analiz Yapılamadı` durumundaki evraklar |
| **Eylemler** | `Tamamlandı` (onay) veya `Reddedildi` (ret) |
| **Veritabanı** | `durumu_guncelle(evrak_no, yeni_durum)` fonksiyonu ile güncelleme |

> **⚠️ Varsayılan Test Şifresi:** `agentix2026`
>
> Bu şifre geliştirme ve test amaçlı kullanılmaktadır (kod içinde `os.environ.get("ADMIN_PASSWORD", "agentix2026")` yedek değeri olarak tanımlıdır). Üretim ortamında şifre yönetimi için `st.secrets` veya kurumsal SSO kullanılmalı, bu yedek değer kaldırılmalıdır.

---

## Güvenlik Felsefesi

> **Sıfır Güven (Zero-Trust) Politikası:** Sistem, evrak içindeki her kişi adı ve kimlik numarası örüntüsünü potansiyel KVKK ihlali olarak işaretler ve nihai onayı insana devreder. "İncelemede" statüsündeki evraklar, sistem hatası değil; bilinçli bir risk yönetimi kararıdır.

| Prensip | Uygulama |
|---------|----------|
| **Zero-Trust** | Tüm kişisel veri örüntüleri riskli kabul edilir |
| **Human-in-the-Loop** | Operatör paneli ile manuel onay/red mekanizması |
| **Yerel Çalışma** | Ollama LLM; dış API (OpenAI, Anthropic vb.) yok |
| **Veri Kalıcılığı** | SQLite; tüm kararlar ve güven skorları loglanır |
| **İz Sürebilirlik** | `belge_id` üzerinden evrakın tüm durum geçmişi erişilebilir |

---

## Ekip ve Görev Dağılımı

| Üye | Rol | Modül | Sorumluluk |
|-----|-----|-------|------------|
| **Berra Nur Köğçe** | Takım Kaptanı | `orchestrator.py`, `rag_engine.py` | Ajan zinciri koordinasyonu; Ollama RAG motoru; mevzuat/KVKK denetimi |
| **Sahra Güneş** | OCR Geliştirici | `processor.py` | İkili imza tabanlı format tespiti; evrensel metin çıkarımı (PDF/DOCX/IMG) |
| **Berfin Demir** | Veritabanı Mimarisi | `db_manager.py`, `assistant.py` | SQLite CRUD; bot-veritabanı entegrasyonu; manuel durum güncelleme |
| **Yağmur Alphan** | UI Geliştirici | `app.py` | 4 sayfalı Streamlit paneli; navigasyon; operatör onay/red arayüzü |

**Kalite Kontrol (QA):** Berra Nur Köğçe ve Berfin Demir
**Kapsam:** `ResmiYazisma` şema tutarlılığı, `db_manager.py` exception handling, UI-backend entegrasyon doğrulaması.

---

## Veri Seti Beyanı

`data/` dizinindeki tüm evrak örnekleri **%100 sentetik (kurgusal)** verilerdir. Kullanılan kurum adları, kişi adları, T.C. Kimlik Numaraları, telefon numaraları, IBAN'lar ve adresler tamamen uydurmadır. Model eğitimi, ayarlama veya test süreçlerinin hiçbirinde gerçek bir vatandaşa veya kuruma ait veri kullanılmamıştır.


---

## Gelecek Vizyonu

Bu depo, TEKNOFEST 2026 sürecindeki mevcut prototip aşamasını yansıtır. Yol haritamızda:

- Kurumsal personel Beyaz Liste (Whitelist) entegrasyonu ile "Sıfır Güven" politikasının kurum-özel hâle getirilmesi
- Operatör kimlik doğrulamasının kurumsal SSO / rol tabanlı yetkilendirmeye taşınması
- Agentix_AI Bot'un kural tabanlı katmandan gerçek yerel LLM çıkarımına geçirilmesi
- Departman yönlendirme önerisinin eğitilmiş bir sınıflandırma modeline evrilmesi

yer almaktadır. AGENTIX_AI, aktif geliştirme aşamasındadır.

---

**AGENTIX_AI** — *Güvenliği varsayım olarak değil, tasarım ilkesi olarak ele alıyoruz.*





