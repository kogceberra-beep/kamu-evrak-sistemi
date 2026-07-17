
# ▲ AGENTIX_AI

### Kamu Evrak ve Resmi Yazışma Süreçleri İçin Çok Ajanlı Akıllı Destek Sistemi

**TEKNOFEST 2026 — Türkçe Doğal Dil İşleme Yarışması**

**Kastamonu Üniversitesi Tosya Meslek Yüksekokulu — Yapay Zekâ Operatörlüğü Bölümü**

*"Otonomiyi bir varsayım değil, kazanılmış bir hak olarak tasarladık."*

[![TEKNOFEST](https://img.shields.io/badge/TEKNOFEST-Türkçe%20Doğal%20Dil%20İşleme-C8102E?style=for-the-badge)](#)
[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white)](#)
[![Ollama](https://img.shields.io/badge/LLM-Ollama%20(Yerel)-000000?style=for-the-badge&logo=ollama&logoColor=white)](#)
[![Streamlit](https://img.shields.io/badge/UI-Streamlit-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](#)
[![SQLite](https://img.shields.io/badge/Veritabanı-SQLite-07405E?style=for-the-badge&logo=sqlite&logoColor=white)](#)
[![KVKK](https://img.shields.io/badge/Veri%20Güvenliği-KVKK%20Uyumlu-1E293B?style=for-the-badge)](#)
[![Zero Trust](https://img.shields.io/badge/Güvenlik%20Modeli-Zero--Trust%20%2B%20Human--in--the--Loop-991B1B?style=for-the-badge)](#)



---

## 📖 İçindekiler

1. [Proje Özeti ve Problem Tanımı](#-proje-özeti-ve-problem-tanımı)
2. [Çok Ajanlı Sistem Mimarisi ve Veri Akışı](#-çok-ajanlı-sistem-mimarisi-ve-veri-akışı)
3. [🛡️ Güvenlik Felsefesi: Sıfır Güvenden Denetimli Otonomiye](#️-güvenlik-felsefesi-sıfır-güvenden-denetimli-otonomiye)
4. [Uygulama Modülleri (Sayfa Bazlı)](#-uygulama-modülleri-sayfa-bazlı)
5. [Teknoloji Yığını](#-teknoloji-yığını)
6. [Klasör Yapısı ve Dosya Sorumlulukları](#-klasör-yapısı-ve-dosya-sorumlulukları)
7. [Kurulum ve Çalıştırma Kılavuzu](#️-kurulum-ve-çalıştırma-kılavuzu)
8. [Ekip, Görev Dağılımı ve Kalite Kontrol](#-ekip-görev-dağılımı-ve-kalite-kontrol)
9. [Veri Seti ve Etik Beyan](#-veri-seti-ve-etik-beyan)
10. [Yol Haritası](#-yol-haritası)

---

## 🎯 Proje Özeti ve Problem Tanımı

Kamu kurumlarında her gün üretilen dilekçe, genelge ve resmi yazışmaların büyük bir kısmı; mevzuata uygunluk, gizlilik derecesi ve KVKK kapsamındaki kişisel veri denetimi açısından **hâlâ manuel olarak** incelenmektedir. Bu süreç hem zaman kaybına hem de insan hatasına açık bir iş yüküne yol açmaktadır.

**AGENTIX_AI**, bu süreci; her biri tek bir sorumluluğa sahip, birbirinden bağımsız çalışabilen özerk ajanlardan oluşan bir **Çok Ajanlı (Multi-Agent) mimari** ile otonomlaştırmayı hedefler. Sistem; bir evrağı görsel/PDF/Word formatından dijitalleştirir, yerel bir yapay zeka motoruyla mevzuata ve KVKK'ya uygunluğunu denetler, bir risk sınıflandırması üretir, sonucu iz sürülebilir şekilde bir veritabanında saklar ve nihayetinde bir operatörün karar verebileceği uçtan uca bir kontrol paneli sunar — bunların tamamı **kurum dışına tek bir bayt veri çıkmadan**, tamamen yerel (on-premise) çalışan bir altyapıda gerçekleşir.

Projenin nihai vizyonu yalnızca "otomatikleştirmek" değil, **denetlenebilir bir otonomi** kurmaktır: yapay zeka nerede karar verebileceğinden eminse orada karar verir; nerede emin değilse kararı gerekçesiyle birlikte bir insana devreder ve bu devir arayüzde uçtan uca çalışan bir mekanizmaya (parola korumalı Operatör paneli) bağlanır.

---

## 🏗️ Çok Ajanlı Sistem Mimarisi ve Veri Akışı

Aşağıdaki akış, kod tabanındaki gerçek fonksiyon çağrıları incelenerek çıkarılmıştır (`src/ui/app.py` → `evrak_oku` → `dogrula_ve_guncelle` → `veriyi_kaydet` zinciri):

```mermaid
flowchart LR
    A["📄 Evrak Yükleme\n(PDF / DOCX / PNG / JPG)"] --> B["🔍 OCR & Veri İstihracı\nsrc/ocr/processor.py\nevrak_oku()"]
    B -->|"ResmiYazisma nesnesi\n(guven_skoru dahil)"| C["🧠 Mevzuat & RAG Motoru\nsrc/engine/rag_engine.py\ndogrula_ve_guncelle()"]
    C -->|"Ollama ile yerel\nKVKK & mevzuat denetimi"| D{"Analiz\nBaşarılı mı?"}
    D -->|"Hayır (Ollama'ya\nerişilemedi vb.)"| E1["🟣 Analiz Yapılamadı"]
    D -->|"Evet"| D2{"Risk\nDurumu"}
    D2 -->|"uygun"| F["💾 Veritabanı Katmanı\nsrc/database/db_manager.py\nveriyi_kaydet()"]
    D2 -->|"riskli / beklemede"| E2["🟠 İncelemede"]
    E1 --> F
    E2 --> F
    F -->|"get_filtered_documents()\nevrak_detayi_getir()"| G["📊 Streamlit Kontrol Paneli\nsrc/ui/app.py"]
    G -->|"durumu_guncelle()"| F
    G <-.->|"evrak_no sorgusu /\nistatistik özeti"| H["🤖 Agentix_AI Bot\nsrc/ui/assistant.py"]
    H -.->|"get_filtered_documents()\nevrak_detayi_getir()"| F

    subgraph ORKESTRA["🧭 src/engine/orchestrator.py — AgentOrchestrator"]
        B
        C
        F
    end
```

### Veri Akışının Teknik Ayrıntıları

1. **Girdi ve Format Tespiti** — `src/ui/app.py`, yüklenen dosyayı `temp_uploads/` dizinine yazar ve `evrak_oku(file_path)` fonksiyonuna devreder. `processor.py`, dosya uzantısına değil **ikili imzasına (magic bytes)** bakarak gerçek türünü (PDF/DOCX/PNG/JPG) tespit eder; bu, yanlış etiketlenmiş bir dosyanın yanlış motora yönlendirilmesini yapısal olarak engeller.
2. **Şema Sözleşmesi** — OCR/metin çıkarımı sonucu, `utils/schemas.py` içindeki Pydantic tabanlı `ResmiYazisma` modeline dönüştürülür (`belge_id`, `birim`, `icerik`, `metadata.{belge_tarihi, konu, evrak_turu}`, `guven_skoru`). Bu model, ajanlar arası **tek ve değişmez veri sözleşmesi** görevi görür.
3. **Mevzuat/KVKK Denetimi** — `rag_engine.py`, `ResmiYazisma` nesnesini yerel Ollama modeline göndererek mevzuat uygunluğunu ve KVKK kapsamındaki hassas veri varlığını denetler; `risk_durumu` (`uygun` / `riskli` / `beklemede`) ve `analiz_basarili` bayrağını üretir.
4. **Durum Ayrımı (Fail-Safe Mantığı)** — `db_manager.py`, **"sistem analiz edemedi"** (`analiz_basarili=False` → `Analiz Yapılamadı`) ile **"sistem analiz etti ve riskli buldu"** (`risk_durumu="riskli"` → `İncelemede`) durumlarını kasıtlı olarak **ayrı statülerde** tutar (`DURUM_ANALIZ_YAPILAMADI` sabiti). Bu ayrım, operatörün "neden bu evrak burada?" sorusuna net bir yanıt bulmasını sağlar.
5. **Kalıcı Kayıt** — `veriyi_kaydet()`, `belge_id` üzerinden `INSERT ... ON CONFLICT DO UPDATE` (upsert) deseniyle SQLite'a yazar; aynı belge birden fazla işlenirse veri tekrarlanmaz, güncellenir.
6. **Görüntüleme ve Karar** — `app.py`, `get_filtered_documents()` ile filtrelenebilir bir arşiv, `evrak_detayi_getir()` ile tekil evrak sorgusu sunar. **İncelemede** veya **Analiz Yapılamadı** durumundaki evraklar, parola korumalı **Operatör** sayfasında `durumu_guncelle()` fonksiyonuyla nihai bir karara (`Tamamlandı` / `Reddedildi`) bağlanır.
7. **Asistan Katmanı** — `assistant.py`, aynı `db_manager.py` fonksiyonlarını (`get_filtered_documents`, `evrak_detayi_getir`) kullanarak operatöre doğal dilde (evrak numarası, istatistik özeti, KVKK/mevzuat açıklaması) yanıt veren, sayfanın her yerinden erişilebilir bir sohbet katmanı sağlar.

---

## 🛡️ Güvenlik Felsefesi: Sıfır Güvenden Denetimli Otonomiye

### 1. Mevcut Durum: Neden Belgelerin Çoğu "İncelemede" Statüsünde Görünüyor?

Mevzuat/KVKK denetim motoru (`rag_engine.py`), şu anki prototip aşamasında kasıtlı olarak en katı **Sıfır Güven (Zero-Trust)** prensibiyle çalışacak şekilde tasarlanmıştır: bir evrak içinde geçen herhangi bir kişi adı veya kimlik numarası örüntüsü — bu, ekibimizce üretilmiş kurgusal bir test verisi olsa dahi — **"potansiyel veri sızıntısı riski"** olarak işaretlenir ve nihai onay bir insana bırakılır. Bu, bir eksiklik değil, bilinçli bir mimari tercihtir.

### 2. Human-in-the-Loop'un Tamamlanması: Operatör Paneli

Bu sürümle birlikte "insan denetimi" taahhüdü, arayüzde **uçtan uca çalışan bir pratiğe** dönüştürülmüştür:

- `İncelemede` ve `Analiz Yapılamadı` statüsündeki her evrak, **Operatör** sayfasında listelenir.
- Bu sayfaya erişim, ortam değişkeni (`ADMIN_PASSWORD`) veya Streamlit `secrets` üzerinden yönetilen **parola korumalı bir oturum** ile sınırlandırılmıştır.
- Kimliği doğrulanan operatör, `db_manager.py::durumu_guncelle()` fonksiyonu üzerinden belgeyi **✅ Tamamlandı** veya **❌ Reddedildi** olarak nihai bir sonuca bağlayabilir; böylece hiçbir evrak süresiz biçimde "incelemede" asılı kalmaz.

> **Güvenlik notu:** Mevcut prototipte parola doğrulaması, hızlı geliştirme amacıyla ortam değişkenine (varsayılan bir yedek değerle) dayanmaktadır. Üretim ortamına geçişte bu yedek değerin **kaldırılması** ve parolanın yalnızca `st.secrets` / kurumsal bir gizli anahtar yönetim sisteminden okunması önerilir — bu, aşağıdaki Faz 2 planında rol tabanlı yetkilendirmeye evrilecektir.

### 3. Faz 2: Beyaz Liste (Whitelist) ve Rol Tabanlı Yetkilendirme

Proje, gerçek bir kamu kurumunda canlıya alındığında, `rag_engine.py`'nin denetim bağlamına kurumun **yetkili personel veritabanı (Beyaz Liste)** dahil edilecektir. Böylece sistem, bir evrakta geçen ismin kurumun resmi bir çalışanına mı ait olduğunu, yoksa orada olmaması gereken sızmış bir kişisel veriyi mi temsil ettiğini ayırt edebilecek; rutin kurum-içi yazışmalar **%100 otonom** işlenirken, insan denetimi yalnızca gerçek anomalilere yönlendirilecektir. Aynı kapsamda, mevcut statik operatör parolası da kurumsal SSO/rol tabanlı bir yetkilendirme katmanına terfi ettirilecektir.

---

## 🖥️ Uygulama Modülleri (Sayfa Bazlı)

`src/ui/app.py`, `st.session_state.aktif_sayfa` üzerinden yönetilen dört sayfadan oluşur:

| Sayfa | İşlev |
|---|---|
| **Ana Sayfa** | Üç kolonlu operasyon merkezi: **(1)** evrak yükleme + son işlenen evraklar kuyruğu, **(2)** OCR metni, belge özeti ve mevzuat/KVKK analiz sonucu, **(3)** anahtar-kelime tabanlı departman yönlendirme önerisi ve manuel onay butonu. |
| **Evrak Analizi** | Tek bir evrağı `evrak_no` değeriyle sorgulayıp (`evrak_detayi_getir`) tam detayını (durum, risk, güven skoru, uyarılar) görüntüleme ekranı. |
| **Mevzuat Veritabanı** | Evrak türü, durum ve gönderen kurum bazında filtrelenebilir tam arşiv görünümü (`get_filtered_documents`). |
| **Operatör** | Parola korumalı, `İncelemede`/`Analiz Yapılamadı` statüsündeki evrakların manuel olarak **Onaylandı** veya **Reddedildi** olarak sonuçlandırıldığı Human-in-the-Loop kontrol paneli. |

Sayfa geçişleri arasında, sağ-alt köşede sabit konumlu **Agentix_AI Bot** (`src/ui/assistant.py`) her zaman erişilebilir durumda kalır; belirli bir evrak numarası, sistem geneli istatistik veya KVKK/mevzuat süreciyle ilgili sorulara kural tabanlı bir yanıt katmanıyla cevap verir.

---

## 🧰 Teknoloji Yığını

<div align="center">

| Kategori | Teknoloji | Amaç |
|:---:|:---:|:---|
| 🧠 **Yapay Zeka Motoru** | **Ollama (Yerel LLM)** | Mevzuat ve KVKK denetimi — tamamen on-premise, sıfır dış API bağımlılığı |
| 👁️ **OCR / Görü** | **EasyOCR** | Taranmış evrak ve görsellerden metin çıkarımı |
| 📄 **Belge Ayrıştırma** | **PyMuPDF, python-docx** | PDF ve Word belgelerinden doğrudan metin çıkarımı; ikili imza (magic-byte) tabanlı format tespiti |
| 🧬 **Veri Modelleme** | **Pydantic** | Katı tipli, doğrulanabilir ortak veri şeması (`ResmiYazisma`) |
| 🖥️ **Arayüz** | **Streamlit** | Çok sayfalı kontrol paneli, gerçek zamanlı ajan izleme, form ve popover tabanlı etkileşim |
| 📊 **Veri İşleme** | **pandas** | Arşiv tablosunun biçimlendirilmesi ve filtrelenmiş görünümü |
| 🔐 **Operatör Kimlik Doğrulama** | **Ortam Değişkeni / `st.secrets` Tabanlı Parola** | "İncelemede" statüsündeki belgelere manuel müdahale yetkisinin sınırlandırılması |
| 🗄️ **Veritabanı** | **SQLite** | Risk durumu, KVKK bayrağı, güven skoru ve operatör kararı dahil kalıcı kayıt (`upsert` deseni) |
| 🐍 **Çekirdek Dil** | **Python 3.10+** | Nesne yönelimli, katmanlı mimari |



---

## 📁 Klasör Yapısı ve Dosya Sorumlulukları

```text
Agentix_AI/
│
├── data/
│   └── (Ekip tarafından üretilmiş %100 sentetik test evrakları)
│
├── src/
│   ├── ocr/
│   │   └── processor.py          # evrak_oku(): ikili imza tabanlı format tespiti + OCR/PDF/DOCX çıkarımı
│   │
│   ├── engine/
│   │   ├── rag_engine.py         # dogrula_ve_guncelle(): Ollama ile mevzuat & KVKK denetimi
│   │   └── orchestrator.py       # AgentOrchestrator: ajan zinciri koordinasyonu
│   │
│   ├── database/
│   │   └── db_manager.py         # veriyi_kaydet(), get_filtered_documents(), evrak_detayi_getir(),
│   │                              # durumu_guncelle() — SQLite kayıt/sorgu/manuel karar katmanı
│   │
│   ├── ui/
│   │   ├── app.py                # 4 sayfalı Streamlit kontrol paneli (Ana Sayfa/Evrak Analizi/
│   │   │                          # Mevzuat Veritabanı/Operatör) + gerçek buton tabanlı navigasyon
│   │   ├── assistant.py          # render_ai_assistant(): sağ-alt FAB + popover sohbet asistanı
│   │   └── static/
│   │       └── agentix_logo.png  # Header logosu (base64 data-URI olarak CSS'e gömülür)
│   │
│   └── assets/
│       └── agentix_bot_icon.png  # Agentix_AI Bot'un görsel kimliği — statik, koddan bağımsız
│
├── utils/
│   └── schemas.py                # ResmiYazisma — ortak Pydantic veri sözleşmesi
│
├── requirements.txt
└── README.md
```

---

## ⚙️ Kurulum ve Çalıştırma Kılavuzu

### 1️⃣ Depoyu Klonlayın

```sh
git clone https://github.com/<kullanici-adi>/Agentix_AI.git
cd Agentix_AI
```

### 2️⃣ Sanal Ortam Oluşturun

```sh
python -m venv venv
source venv/bin/activate      # Windows için: venv\Scripts\activate
```

### 3️⃣ Bağımlılıkları Kurun

```sh
pip install -r requirements.txt
```

### 4️⃣ Ollama'yı Kurun ve Yerel Modeli İndirin

Sistem, mevzuat/KVKK denetimi için **tamamen yerel** çalışan Ollama'ya ihtiyaç duyar (bkz. [ollama.com](https://ollama.com)):

```sh
ollama pull llama3
ollama serve
```

### 5️⃣ Operatör Parolasını Tanımlayın (Önerilir)

```sh
export ADMIN_PASSWORD="<kuruma-özel-güçlü-bir-parola>"
```

Tanımlanmazsa sistem geliştirme amaçlı bir yedek değerle çalışır; **üretim ortamında bu adımın atlanmaması önerilir.**

### 6️⃣ Uygulamayı Başlatın

```sh
streamlit run src/ui/app.py
```

Uygulama ayağa kalktıktan sonra tarayıcınızda `http://localhost:8501` adresinde **Agentix_AI Kontrol Paneli** açılacaktır.

---

## 👥 Ekip, Görev Dağılımı ve Kalite Kontrol

| Ekip Üyesi | Rol | Sorumluluk Alanı | İlgili Modül |
|---|---|---|---|
| **Berra Nur Köğçe** | Takım Kaptanı — Orkestrasyon & RAG Motoru | Ajan zincirinin (OCR → Mevzuat → Veritabanı) uçtan uca koordinasyonu; yerel RAG mimarisi ve Ollama entegrasyonu ile mevzuat/KVKK denetim motorunun tasarımı | `src/engine/orchestrator.py`, `src/engine/rag_engine.py` |
| **Sahra Güneş** | OCR ve Veri İstihracı | Görsel, PDF ve Word formatındaki evrakların türünü otomatik tespit edip metnini yüksek doğrulukla çıkaran evrensel okuma katmanının geliştirilmesi | `src/ocr/processor.py` |
| **Berfin Demir** | Veritabanı Mimarisi & Bot Entegrasyonu | Risk durumu, KVKK bayrağı ve güven skorunun kalıcı saklanması, manuel karar (`durumu_guncelle`) ve tekil sorgu (`evrak_detayi_getir`) fonksiyonlarının geliştirilmesi; Agentix_AI Bot'un veritabanı katmanıyla entegrasyonu | `src/database/db_manager.py`, `src/ui/assistant.py` |
| **Yağmur Alphan** | Kullanıcı Arayüzü | Çok sayfalı Streamlit kontrol panelinin, gerçek navigasyon sisteminin ve operatör onay/red arayüzünün tasarım ve geliştirilmesi | `src/ui/app.py` |

**Kalite Kontrol Süreci:** Projenin nihai entegrasyonu ve son kontrolleri **Berra Nur Köğçe ve Berfin Demir** tarafından yürütülmektedir. Bu kapsamda; modüller arası veri sözleşmesinin (`ResmiYazisma` şeması ve fonksiyon imzaları) tutarlılığı, veritabanı katmanının hata toleransı (tüm `db_manager.py` fonksiyonları exception fırlatmak yerine güvenli varsayılan değerler döner) ve arayüz-backend entegrasyon noktalarının doğruluğu son kontrol aşamasında sistematik olarak doğrulanmaktadır.

---

## 📊 Veri Seti ve Etik Beyan

> **Bu bölüm, TEKNOFEST değerlendirme kriterleri ve KVKK uyumluluğu açısından beyan niteliğindedir.**

`data/` klasöründe yer alan ve sistemin geliştirme/test süreçlerinde kullanılan **tüm evrak örnekleri, ekibimiz tarafından sıfırdan üretilmiş, %100 sentetik (kurgusal) verilerdir.** Kullanılan kurum adları, kişi adları, T.C. Kimlik Numaraları, telefon numaraları, IBAN'lar ve adresler tamamen uydurmadır; gerçek hiçbir kişi, kurum veya kuruluşla eşleşmesi amaçlanmamıştır. Model eğitimi, ayarlama (fine-tuning) veya test süreçlerinin hiçbirinde gerçek bir vatandaşa veya kuruma ait veri kullanılmamıştır.

---

## 🗺️ Yol Haritası

- [x] Evrensel (PDF/DOCX/Görsel) veri istihracı katmanı — ikili imza tabanlı format tespiti
- [x] Ollama tabanlı yerel RAG / mevzuat / KVKK denetim motoru
- [x] `AgentOrchestrator` — ajan zinciri koordinasyonu
- [x] SQLite veritabanı katmanı — dinamik filtreleme, tekil sorgu, manuel durum güncelleme
- [x] "Analiz Yapılamadı" ile "Riskli Bulundu" durumlarının ayrıştırılması (fail-safe netliği)
- [x] Çok sayfalı Streamlit kontrol paneli (Ana Sayfa / Evrak Analizi / Mevzuat Veritabanı / Operatör)
- [x] Parola korumalı Operatör paneli — Human-in-the-Loop Onay/Red mekanizması
- [x] Agentix_AI Bot — evrak numarası sorgulama, istatistik özeti, KVKK/mevzuat bilgilendirme
- [ ] **Faz 2:** Kurumsal personel Beyaz Liste (Whitelist) entegrasyonu
- [ ] **Faz 2:** Operatör parolasının kurumsal SSO / rol tabanlı yetkilendirmeye terfi ettirilmesi
- [ ] Agentix_AI Bot'un genel sorularda gerçek yerel LLM (Ollama) çıkarımına bağlanması
- [ ] Departman yönlendirme önerisinin eğitilmiş bir sınıflandırma modeline evrilmesi
- [ ] Otomatik resmi yazı taslak motoru

---



**🏛️ AGENTIX_AI — TEKNOFEST 2026 Türkçe Doğal Dil İşleme Yarışması**

*Kastamonu Üniversitesi Tosya Meslek Yüksekokulu — Yapay Zekâ Operatörlüğü Bölümü*

*Güvenliği varsayım olarak değil, tasarım ilkesi olarak ele alıyoruz.*



