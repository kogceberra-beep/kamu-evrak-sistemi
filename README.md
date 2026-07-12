

# ▲ AGENTIX AI

### Kamu Evrak ve Resmi Yazışma Süreçleri İçin Çok Ajanlı Akıllı Destek Sistemi

**TEKNOFEST 2026 — Türkçe Doğal Dil İşleme Yarışması**

*"Otonomiyi bir varsayım değil, kazanılmış bir hak olarak tasarladık."*


---

## 📖 İçindekiler

1. [Proje Özeti ve Problem Tanımı](#-proje-özeti-ve-problem-tanımı)
2. [Ekip ve Görev Dağılımı](#-ekip-ve-görev-dağılımı)
3. [Sistem Mimarisi](#-sistem-mimarisi)
4. [🛡️ Güvenlik Felsefesi: Sıfır Güven (Zero-Trust) Prototipinden Faz-2 Üretime](#️-güvenlik-felsefesi-sıfır-güven-zero-trust-prototipinden-faz-2-üretime)
5. [📊 Veri Seti ve Etik Beyan](#-veri-seti-ve-etik-beyan)
6. [Klasör Yapısı](#-klasör-yapısı)
7. [Teknoloji Yığını](#-teknoloji-yığını)
8. [Kurulum ve Çalıştırma](#️-kurulum-ve-çalıştırma)
9. [Yol Haritası](#-yol-haritası)

---

## 🎯 Proje Özeti ve Problem Tanımı

Kamu kurumlarında her gün üretilen dilekçe, genelge ve resmi yazışmaların büyük bir kısmı; mevzuata uygunluk, gizlilik derecesi ve KVKK kapsamındaki kişisel veri denetimi açısından **hâlâ manuel olarak** incelenmektedir. Bu süreç hem zaman kaybına hem de insan hatasına açık bir iş yüküne yol açmaktadır.

**Agentix AI**, bu süreci; her biri tek bir sorumluluğa sahip, birbirinden bağımsız çalışabilen özerk ajanlardan oluşan bir **Çok Ajanlı (Multi-Agent) mimari** ile otonomlaştırmayı hedefler. Sistem; bir evrağı görsel/PDF/Word formatından dijitalleştirir, yerel bir yapay zeka motoruyla mevzuata ve KVKK'ya uygunluğunu denetler, bir risk sınıflandırması üretir ve tüm süreci iz sürülebilir şekilde bir veritabanında saklar — bunların tamamı **kurum dışına tek bir bayt veri çıkmadan**, tamamen yerel (on-premise) çalışan bir altyapıda gerçekleşir.

---

## 👥 Ekip ve Görev Dağılımı

Proje, dört ana teknik bileşen üzerine, sorumluluk bazlı olarak geliştirilmiştir. Her ekip üyesi, sistemin bağımsız ama birbirine sözleşme (interface) ile bağlı bir katmanından sorumludur.

| Ekip Üyesi | Rol | Sorumluluk Alanı | İlgili Modül |
|---|---|---|---|
| **Berra Nur** | Takım Kaptanı — Orkestrasyon & RAG Motoru | Ajan zincirinin (OCR → Mevzuat → Veritabanı) uçtan uca koordinasyonu; yerel RAG mimarisi ve Ollama entegrasyonu ile mevzuat/KVKK denetim motorunun tasarımı ve geliştirilmesi | `src/engine/rag_engine.py`, `src/engine/orchestrator.py` |
| **Yağmur** | Kullanıcı Arayüzü (UI) | Sistem operatörünün ajan zincirini canlı izleyebildiği, evrak yükleyip analiz sonuçlarını ve arşivi görüntüleyebildiği Streamlit tabanlı kontrol merkezinin tasarımı ve entegrasyonu | `src/ui/app.py` |
| **Berfin** | Veritabanı Mimarisi | Analiz sonuçlarının, risk durumlarının, KVKK bayraklarının ve güven skorlarının kalıcı ve sorgulanabilir şekilde saklandığı SQLite tabanlı veri katmanının tasarımı, şema yönetimi ve dinamik filtreleme sorguları | `src/database/db_manager.py` |
| **Sahra** | OCR & Veri İstihracı | Görsel, taranmış PDF ve Word formatındaki evrakların türünü otomatik tespit edip metnini yüksek doğrulukla çıkaran evrensel okuma katmanının geliştirilmesi | `src/ocr/processor.py` |

Bu iş bölümü, mimarinin temel ilkesiyle birebir örtüşür: **her ajan yalnızca kendi sorumluluğunu üstlenir**, modüller arası veri alışverişi ise ortak bir şema (`utils/schemas.py`) ve sabit fonksiyon imzaları (Entegrasyon Sözleşmesi) üzerinden yürür — böylece ekip üyeleri birbirinin iç mantığına müdahale etmeden paralel çalışabilmiştir.

---

## 🏗️ Sistem Mimarisi

```mermaid
flowchart LR
    A["📄 Evrak Yükleme\n(PDF / DOCX / PNG / JPG)"] --> B["🔍 OCR & Veri İstihracı\nsrc/ocr/processor.py"]
    B -->|"ResmiYazisma nesnesi"| C["🧠 Mevzuat & RAG Motoru\nsrc/engine/rag_engine.py"]
    C -->|"Ollama ile yerel\nKVKK & mevzuat denetimi"| D{"Risk Durumu"}
    D -->|"riskli / beklemede"| E["⚠️ İnsan Denetim Kuyruğu"]
    D -->|"uygun"| F["💾 Veritabanı Katmanı\nsrc/database/db_manager.py"]
    E --> F
    F --> G["📊 Streamlit Kontrol Merkezi\nsrc/ui/app.py"]

    subgraph ORKESTRA["🧭 src/engine/orchestrator.py — AgentOrchestrator"]
        B
        C
        F
    end
```

Zincirin tamamı **`AgentOrchestrator`** sınıfı tarafından, `Generator` (`yield`) tabanlı bir yapıyla yönetilir; arayüz katmanı hiçbir zaman OCR, RAG veya veritabanı modülleriyle doğrudan konuşmaz — yalnızca sabit bir sözleşme üzerinden orkestratörle iletişim kurar. Bu ayrıştırma, herhangi bir modülün (örneğin OCR motorunun) ekibin geri kalanını etkilemeden bağımsız olarak geliştirilip test edilebilmesini sağlamıştır.

---

## 🛡️ Güvenlik Felsefesi: Sıfır Güven (Zero-Trust) Prototipinden Faz-2 Üretime

Bu bölüm, jürinin sistemin demo sırasında gözlemleyeceği bir davranışı açıklığa kavuşturmak için özellikle hazırlanmıştır.

### Mevcut Durum: Neden Belgelerin Çoğu "İncelemede" (🟠) Statüsünde Görünüyor?

Demo sırasında, tarafımızca üretilmiş **tamamen sentetik** test evraklarının dahi sistem tarafından sıklıkla **"İncelemede"** (turuncu) statüsüne alındığı gözlemlenecektir. **Bu bir hata veya eksik değil, bilinçli bir mimari tercihtir.**

Mevzuat/KVKK denetim motorumuz (`rag_engine.py`), şu anki prototip aşamasında kasıtlı olarak en katı **Sıfır Güven (Zero-Trust)** prensibiyle çalışacak şekilde tasarlanmıştır:

> Sistem, bir evrak içinde geçen HERHANGİ bir kişi adı, T.C. Kimlik Numarası veya benzeri bir kişisel veri örüntüsü tespit ettiğinde — bu veri bizim ürettiğimiz kurgusal bir test verisi olsa dahi — bunu **"potansiyel veri sızıntısı riski"** olarak işaretler ve nihai onayı bir insan operatöre (**Human-in-the-Loop**) bırakır.

Ayrıca, motorun yerel LLM'e (Ollama) erişemediği istisnai durumlarda dahi sistem, belgeyi sessizce "uygun" geçirmek yerine **güvenli varsayılan (fail-safe)** ilkesi gereği otomatik olarak "riskli" işaretler — çünkü kamu evrak süreçlerinde bir belgenin **yanlışlıkla onaylanması**, **yanlışlıkla incelemeye düşmesinden** çok daha ağır bir risktir.

Bu davranış, sistemin "az çalışması"nın değil, **yapay zeka ajanımızın güvenlik reflekslerinin ne denli keskin olduğunun** bir göstergesidir.

### Faz 2: Beyaz Liste (Whitelist) Entegrasyonu ile Üretime Geçiş

Proje, gerçek bir kamu kurumunda canlıya alındığında (**Faz 2**), mimari şu şekilde genişletilecektir:

1. Kurumun **yetkili personel veritabanı** (İnsan Kaynakları sistemi ile entegre bir **Beyaz Liste**) `rag_engine.py`'nin denetim bağlamına dahil edilecektir.
2. Sistem, bir evrakta geçen bir ismin **kurumun resmi bir çalışanına ait olup olmadığını** bu beyaz liste üzerinden doğrulayabilecek hâle gelecektir.
3. Bu sayede motor, iki senaryoyu birbirinden ayırt edebilecektir:
   - **Meşru kurum içi veri:** Evrakta geçen isim, beyaz listede kayıtlı bir personele aitse → mevzuata aykırılık yoksa belge **otomatik olarak "Tamamlandı" (🟢)** statüsüne geçer, insan müdahalesi gerekmez.
   - **Gerçek anomali:** Evrakta, beyaz listede karşılığı olmayan bir kişisel veri (örn. bir vatandaşın T.C. kimlik numarası, sızmış bir üçüncü taraf bilgisi) tespit edilirse → sistem bunu **gerçek bir risk** olarak işaretleyip insan operatörü uyarmaya devam edecektir.

**Sonuç:** Faz 2 sonrasında sistem, rutin kurum-içi yazışmaların **%100 otonom** şekilde (Tamamlandı/Yeşil) işlenmesini sağlarken, insan denetimini yalnızca **gerçek risk taşıyan anomalilere** yönlendirecek şekilde evrilecektir. Bugün gördüğünüz "aşırı temkinli" davranış, bu nihai hedefe giden yolda bilinçli olarak seçilmiş, güvenlik-öncelikli bir başlangıç noktasıdır.

---

## 📊 Veri Seti ve Etik Beyan

> **Bu bölüm, TEKNOFEST değerlendirme kriterleri ve KVKK uyumluluğu açısından beyan niteliğindedir.**

`data/` klasöründe yer alan ve sistemin geliştirme/test süreçlerinde kullanılan **tüm evrak örnekleri, ekibimiz tarafından sıfırdan üretilmiş, %100 sentetik (kurgusal) verilerdir.**

- Kullanılan kurum adları, kişi adları, T.C. Kimlik Numaraları, telefon numaraları, IBAN'lar ve adresler **tamamen uydurmadır**; gerçek hiçbir kişi, kurum veya kuruluşla eşleşmesi amaçlanmamıştır ve tesadüfi bir eşleşme söz konusu değildir.
- Model eğitimi, ayarlama (fine-tuning) veya test süreçlerinin **hiçbirinde gerçek bir vatandaşa veya kuruma ait veri kullanılmamıştır.**
- Sistem, [Güvenlik Felsefesi](#️-güvenlik-felsefesi-sıfır-güven-zero-trust-prototipinden-faz-2-üretime) bölümünde açıklanan Sıfır Güven prensibiyle tasarlandığından, **sentetik veri kullanımı dahi** KVKK'nın öngördüğü hassasiyetle işlenmekte, bu sayede gerçek veriyle karşılaşıldığında sistemin davranışı **baştan itibaren test edilmiş ve doğrulanmış** olmaktadır.

---

## 📁 Klasör Yapısı

```text
Agentix_AI/
│
├── data/
│   └── (Ekip tarafından üretilmiş %100 sentetik test evrakları)
│
├── src/
│   ├── ocr/
│   │   └── processor.py          # Evrensel okuyucu: PDF/DOCX/PNG/JPG → ResmiYazisma (Sahra)
│   │
│   ├── engine/
│   │   ├── rag_engine.py         # Yerel RAG ile mevzuat & KVKK denetimi (Berra Nur)
│   │   └── orchestrator.py       # Ajan zinciri orkestrasyonu (Berra Nur)
│   │
│   ├── database/
│   │   └── db_manager.py         # SQLite kayıt, risk/KVKK alanları, dinamik filtreleme (Berfin)
│   │
│   └── ui/
│       └── app.py                # Streamlit kontrol merkezi (Yağmur)
│
├── utils/
│   └── schemas.py                # Ortak veri şeması (ResmiYazisma, Pydantic tabanlı sözleşme)
│
├── requirements.txt
└── README.md
```

---

## 🧰 Teknoloji Yığını



| Katman | Teknoloji | Amaç |
|:---:|:---:|:---|
| 🧠 **Yapay Zeka Motoru** | **Ollama (Yerel LLM)** | Mevzuat ve KVKK denetimi — tamamen on-premise, sıfır dış API bağımlılığı |
| 👁️ **OCR / Görü** | **EasyOCR** | Taranmış evrak ve görsellerden metin çıkarımı |
| 📄 **Belge Ayrıştırma** | **PyMuPDF, python-docx** | PDF ve Word belgelerinden doğrudan metin çıkarımı |
| 🧬 **Veri Modelleme** | **Pydantic** | Katı tipli, doğrulanabilir ortak veri şeması (`ResmiYazisma`) |
| 🖥️ **Arayüz** | **Streamlit** | Gerçek zamanlı ajan izleme ve arşiv yönetim paneli |
| 🗄️ **Veritabanı** | **SQLite** | Risk durumu, KVKK bayrağı ve güven skoru dahil kalıcı kayıt |
| 🐍 **Çekirdek Dil** | **Python 3.10+** | Nesne yönelimli, katmanlı mimari |



---

## ⚙️ Kurulum ve Çalıştırma

### 1️⃣ Depoyu Klonlayın

```bash
git clone https://github.com/<kullanici-adi>/Agentix_AI.git
cd Agentix_AI
```

### 2️⃣ Sanal Ortam Oluşturun

```bash
python -m venv venv
source venv/bin/activate      # Windows için: venv\Scripts\activate
```

### 3️⃣ Bağımlılıkları Kurun

```bash
pip install -r requirements.txt
```

### 4️⃣ Ollama'yı Kurun ve Yerel Modeli İndirin

Sistem, yapay zeka çıkarımı için **tamamen yerel** çalışan Ollama'ya ihtiyaç duyar (bkz. [ollama.com](https://ollama.com)):

```bash
ollama pull llama3
ollama serve
```

### 5️⃣ Uygulamayı Başlatın

```bash
streamlit run src/ui/app.py
```

Uygulama ayağa kalktıktan sonra tarayıcınızda `http://localhost:8501` adresinde **Agentix AI Kontrol Merkezi** açılacaktır.

---

## 🗺️ Yol Haritası

- [x] Evrensel (PDF/DOCX/Görsel) veri istihracı katmanı
- [x] Ollama tabanlı yerel RAG / mevzuat / KVKK denetim motoru
- [x] Generator tabanlı Orkestratör (`AgentOrchestrator`)
- [x] SQLite veritabanı katmanı ve dinamik filtreleme
- [x] Streamlit kontrol merkezi
- [ ] **Faz 2:** Kurumsal personel Beyaz Liste (Whitelist) entegrasyonu
- [ ] Otomatik resmi yazı taslak motoru
- [ ] Çoklu kurum / çoklu mevzuat profili desteği

---



**🏛️ AGENTIX AI — TEKNOFEST 2026 Türkçe Doğal Dil İşleme Yarışması**

*Güvenliği varsayım olarak değil, tasarım ilkesi olarak ele alıyoruz.*

</div>
