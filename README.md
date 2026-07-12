


# ▲ AGENTIX AI

### Kamu Evrak ve Resmi Yazışma Süreçleri İçin Çok Ajanlı Akıllı Destek Sistemi

**TEKNOFEST 2026 — Türkçe Doğal Dil İşleme Yarışması**

*"Otonomiyi bir varsayım değil, kazanılmış bir hak olarak tasarladık."*

[![TEKNOFEST](https://img.shields.io/badge/TEKNOFEST-Türkçe%20Doğal%20Dil%20İşleme-C8102E?style=for-the-badge)](#)
[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white)](#)
[![Ollama](https://img.shields.io/badge/LLM-Ollama%20(Yerel)-000000?style=for-the-badge&logo=ollama&logoColor=white)](#)
[![Streamlit](https://img.shields.io/badge/UI-Streamlit-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](#)
[![KVKK](https://img.shields.io/badge/Veri%20Güvenliği-KVKK%20Uyumlu-1E293B?style=for-the-badge)](#)
[![Zero Trust](https://img.shields.io/badge/Güvenlik%20Modeli-Zero--Trust%20%2B%20Human--in--the--Loop-991B1B?style=for-the-badge)](#)



---

## 📖 İçindekiler

1. [Proje Özeti ve Problem Tanımı](#-proje-özeti-ve-problem-tanımı)
2. [Ekip ve Görev Dağılımı](#-ekip-ve-görev-dağılımı)
3. [Sistem Mimarisi](#-sistem-mimarisi)
4. [🛡️ Güvenlik Felsefesi: Sıfır Güvenden Denetimli Otonomiye](#️-güvenlik-felsefesi-sıfır-güvenden-denetimli-otonomiye)
5. [🤖 Agentix_AI Bot — Dahili Yapay Zeka Asistanı](#-agentix_ai-bot--dahili-yapay-zeka-asistanı)
6. [📊 Veri Seti ve Etik Beyan](#-veri-seti-ve-etik-beyan)
7. [Klasör Yapısı](#-klasör-yapısı)
8. [Teknoloji Yığını](#-teknoloji-yığını)
9. [Kurulum ve Çalıştırma](#️-kurulum-ve-çalıştırma)
10. [Yol Haritası](#-yol-haritası)

---

## 🎯 Proje Özeti ve Problem Tanımı

Kamu kurumlarında her gün üretilen dilekçe, genelge ve resmi yazışmaların büyük bir kısmı; mevzuata uygunluk, gizlilik derecesi ve KVKK kapsamındaki kişisel veri denetimi açısından **hâlâ manuel olarak** incelenmektedir. Bu süreç hem zaman kaybına hem de insan hatasına açık bir iş yüküne yol açmaktadır.

**Agentix AI**, bu süreci; her biri tek bir sorumluluğa sahip, birbirinden bağımsız çalışabilen özerk ajanlardan oluşan bir **Çok Ajanlı (Multi-Agent) mimari** ile otonomlaştırmayı hedefler. Sistem; bir evrağı görsel/PDF/Word formatından dijitalleştirir, yerel bir yapay zeka motoruyla mevzuata ve KVKK'ya uygunluğunu denetler, bir risk sınıflandırması üretir ve tüm süreci iz sürülebilir şekilde bir veritabanında saklar — bunların tamamı **kurum dışına tek bir bayt veri çıkmadan**, tamamen yerel (on-premise) çalışan bir altyapıda gerçekleşir.

Sistemin nihai vizyonu yalnızca "otomatikleştirmek" değil, **denetlenebilir bir otonomi** kurmaktır: yapay zeka nerede karar verebileceğinden eminse orada karar verir; nerede emin değilse, kararı gerekçesiyle birlikte bir insana devreder. Bu yaklaşım, projenin bu sürümünde eklenen **Agentix_AI Bot** asistanı ve **Manuel Onay/Red mekanizması** ile artık teoriden çıkıp uçtan uca çalışan bir pratiğe dönüşmüştür.

---

## 👥 Ekip ve Görev Dağılımı

Proje, dört ana teknik bileşen üzerine, sorumluluk bazlı olarak geliştirilmiştir. Her ekip üyesi, sistemin bağımsız ama birbirine sözleşme (interface) ile bağlı bir katmanından sorumludur.

| Ekip Üyesi | Rol | Sorumluluk Alanı | İlgili Modül |
|---|---|---|---|
| **Berra Nur** | Takım Kaptanı — Orkestrasyon & RAG Motoru | Ajan zincirinin (OCR → Mevzuat → Veritabanı) uçtan uca koordinasyonu; yerel RAG mimarisi ve Ollama entegrasyonu ile mevzuat/KVKK denetim motorunun tasarımı ve geliştirilmesi | `src/engine/rag_engine.py`, `src/engine/orchestrator.py` |
| **Yağmur** | Kullanıcı Arayüzü (UI) & Asistan Entegrasyonu | Sistem operatörünün ajan zincirini canlı izleyebildiği, evrak yükleyip analiz sonuçlarını ve arşivi görüntüleyebildiği Streamlit kontrol merkezinin tasarımı; dahili **Agentix_AI Bot** asistanının ana arayüze entegrasyonu ve manuel onay/red arayüzünün geliştirilmesi | `src/ui/app.py`, `src/ui/assistant.py` |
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
    D -->|"uygun"| F["💾 Veritabanı Katmanı\nsrc/database/db_manager.py"]
    D -->|"riskli / beklemede"| E["⚠️ İncelemede\n(İnsan Denetim Kuyruğu)"]
    E -->|"🔐 Parola Doğrulamalı\nManuel Operatör Kararı"| H{"Operatör\nKararı"}
    H -->|"Onaylandı"| F
    H -->|"Reddedildi"| F
    F --> G["📊 Streamlit Kontrol Merkezi\nsrc/ui/app.py"]
    G <-.->|"soru / yönlendirme"| I["🤖 Agentix_AI Bot\nsrc/ui/assistant.py"]

    subgraph ORKESTRA["🧭 src/engine/orchestrator.py — AgentOrchestrator"]
        B
        C
        F
    end
```

Zincirin otonom kısmı **`AgentOrchestrator`** sınıfı tarafından, `Generator` (`yield`) tabanlı bir yapıyla yönetilir; arayüz katmanı hiçbir zaman OCR, RAG veya veritabanı modülleriyle doğrudan konuşmaz — yalnızca sabit bir sözleşme üzerinden orkestratörle iletişim kurar. Bu sürümle birlikte mimari, tamamen otonom karar döngüsünün yanına **iki yeni katman** eklemiştir: riskli belgeler için devreye giren **parola korumalı manuel operatör kararı** ve arayüze gömülü **Agentix_AI Bot** asistanı. Her iki katman da mevcut sözleşme yapısını bozmadan, orkestratörün ürettiği `risk_durumu` çıktısının üzerine eklemlenmiştir.

---

## 🛡️ Güvenlik Felsefesi: Sıfır Güvenden Denetimli Otonomiye

Bu bölüm, jürinin sistemin demo sırasında gözlemleyeceği davranışları açıklığa kavuşturmak için özellikle hazırlanmıştır.

### 1. Mevcut Durum: Neden Belgelerin Çoğu "İncelemede" (🟠) Statüsünde Görünüyor?

Demo sırasında, tarafımızca üretilmiş **tamamen sentetik** test evraklarının dahi sistem tarafından sıklıkla **"İncelemede"** (turuncu) statüsüne alındığı gözlemlenecektir. **Bu bir hata veya eksik değil, bilinçli bir mimari tercihtir.**

Mevzuat/KVKK denetim motorumuz (`rag_engine.py`), şu anki prototip aşamasında kasıtlı olarak en katı **Sıfır Güven (Zero-Trust)** prensibiyle çalışacak şekilde tasarlanmıştır:

> Sistem, bir evrak içinde geçen HERHANGİ bir kişi adı, T.C. Kimlik Numarası veya benzeri bir kişisel veri örüntüsü tespit ettiğinde — bu veri bizim ürettiğimiz kurgusal bir test verisi olsa dahi — bunu **"potansiyel veri sızıntısı riski"** olarak işaretler ve nihai onayı bir insana bırakır.

Ayrıca, motorun yerel LLM'e (Ollama) erişemediği istisnai durumlarda dahi sistem, belgeyi sessizce "uygun" geçirmek yerine **güvenli varsayılan (fail-safe)** ilkesi gereği otomatik olarak "riskli" işaretler — çünkü kamu evrak süreçlerinde bir belgenin **yanlışlıkla onaylanması**, **yanlışlıkla incelemeye düşmesinden** çok daha ağır bir risktir.

### 2. Human-in-the-Loop'un Tamamlanması: Manuel Onay/Red Mekanizması

Önceki sürümde bu bölüm, "İncelemede" statüsüne düşen bir belgenin nihai kararının **bir insana bırakıldığını** belirtiyordu — ancak bu, arayüzde henüz işlevsel bir karşılığı olmayan teorik bir taahhütteydi. **Bu sürümle birlikte bu taahhüt, uçtan uca çalışan bir pratiğe dönüştürülmüştür:**

- "İncelemede" kuyruğuna düşen her belge, artık Streamlit kontrol merkezi üzerinden **doğrudan görüntülenebilir ve karara bağlanabilir** durumdadır.
- Bu yetki, yetkisiz veya yanlışlıkla yapılacak müdahaleleri engellemek amacıyla **parola doğrulamalı bir operatör kimlik doğrulamasının** arkasına konumlandırılmıştır; yalnızca geçerli operatör kimlik bilgisine sahip bir kullanıcı belge durumunu değiştirebilir.
- Kimliği doğrulanan operatör, kendi insani muhakemesiyle belgeyi inceledikten sonra iki kararından birini verebilir:
  - ✅ **Onaylandı / Tamamlandı** (Yeşil) — belge mevzuata uygun bulunmuş, süreç tamamlanmıştır.
  - ❌ **Reddedildi** (Kırmızı) — belge gerçekten risk taşıdığı için sürecin devamına izin verilmemiştir.

Bu mekanizma, projenin "Human-in-the-Loop" (İnsan Denetimli Yapay Zeka) iddiasını, sadece bir tasarım prensibi olmaktan çıkarıp **operatörün nihai sözü söyleyebildiği, denetlenebilir bir kontrol noktasına** dönüştürmektedir. Yapay zeka riski tespit eder ve gerekçelendirir; nihai sorumluluk ve karar yetkisi ise her zaman insanda kalır.

> **Güvenlik notu:** Mevcut prototipte operatör kimlik doğrulaması, hızlı geliştirme amacıyla tek bir statik parola ile yapılmaktadır. Bilinçli bir güvenlik tercihi olarak bu parolayı bu belgede **yayımlamıyoruz** — bir kimlik bilgisinin herkese açık bir depoda/dokümanda yer alması, projenin savunduğu Sıfır Güven felsefesiyle doğrudan çelişir. Parola, ekip içi güvenli bir kanaldan paylaşılmaktadır ve Faz 2 kapsamında aşağıda açıklanan rol tabanlı kimlik doğrulama sistemiyle değiştirilmesi planlanmaktadır.

### 3. Faz 2: Beyaz Liste (Whitelist) ve Rol Tabanlı Yetkilendirme ile Üretime Geçiş

Proje, gerçek bir kamu kurumunda canlıya alındığında (**Faz 2**), mimari şu şekilde genişletilecektir:

1. Kurumun **yetkili personel veritabanı** (İnsan Kaynakları sistemi ile entegre bir **Beyaz Liste**) `rag_engine.py`'nin denetim bağlamına dahil edilecektir.
2. Sistem, bir evrakta geçen bir ismin **kurumun resmi bir çalışanına ait olup olmadığını** bu beyaz liste üzerinden doğrulayabilecek hâle gelecektir:
   - **Meşru kurum içi veri:** İsim beyaz listede kayıtlıysa → mevzuata aykırılık yoksa belge **otomatik olarak "Tamamlandı" (🟢)** statüsüne geçer, insan müdahalesi gerekmez.
   - **Gerçek anomali:** Beyaz listede karşılığı olmayan bir kişisel veri (örn. bir vatandaşın T.C. kimlik numarası) tespit edilirse → sistem bunu **gerçek bir risk** olarak işaretlemeye devam eder.
3. Bu sürümde tanıtılan **tekil statik parola**, kurumun kendi kimlik yönetim sistemiyle (örn. LDAP/Active Directory veya kurumsal SSO) entegre, **rol tabanlı** ve her operatörün kararının kendi kimliğiyle loglandığı bir yetkilendirme katmanına terfi ettirilecektir.

**Sonuç:** Faz 2 sonrasında sistem, rutin kurum-içi yazışmaların **%100 otonom** şekilde işlenmesini sağlarken, insan denetimini yalnızca **gerçek risk taşıyan anomalilere** yönlendirecek şekilde evrilecektir. Bugün gördüğünüz "aşırı temkinli" davranış ve buna eşlik eden manuel onay/red mekanizması, bu nihai hedefe giden yolda bilinçli olarak kurgulanmış, güvenlik-öncelikli bir başlangıç noktasıdır.

---

## 🤖 Agentix_AI Bot — Dahili Yapay Zeka Asistanı

Bu sürümle birlikte, sistem operatörünün yalnızca pasif bir izleyici değil, süreç boyunca **yapay zeka destekli bir rehbere** sahip bir karar verici olması hedeflenmiştir.

- **Agentix_AI Bot**, Streamlit arayüzüne gömülü, operatöre eşlik eden dahili bir asistandır. Operatörün; bir belgenin neden "İncelemede" statüsüne düştüğünü sorgulamasına, sistemin genel durumu hakkında bilgi almasına ve arayüzde gezinirken yönlendirilmesine yardımcı olur.
- Asistanın karar/etkileşim mantığı, arayüz kodundan **bilinçli olarak ayrıştırılarak** kendi modülünde (`src/ui/assistant.py`) geliştirilmiş ve ana kontrol merkezine (`src/ui/app.py`) bir bileşen olarak bağlanmıştır — bu ayrım, projenin genelindeki "her modül tek bir sorumluluk üstlenir" ilkesinin arayüz katmanına da taşınmasıdır.
- Asistanın görsel kimliğini oluşturan tasarım varlıkları (logo/ikon vb.), koddan tamamen bağımsız olarak `src/assets/` altında, statik bir dizinde tutulur; böylece görsel kimlik güncellemeleri kod değişikliği gerektirmez.

---

## 📊 Veri Seti ve Etik Beyan

> **Bu bölüm, TEKNOFEST değerlendirme kriterleri ve KVKK uyumluluğu açısından beyan niteliğindedir.**

`data/` klasöründe yer alan ve sistemin geliştirme/test süreçlerinde kullanılan **tüm evrak örnekleri, ekibimiz tarafından sıfırdan üretilmiş, %100 sentetik (kurgusal) verilerdir.**

- Kullanılan kurum adları, kişi adları, T.C. Kimlik Numaraları, telefon numaraları, IBAN'lar ve adresler **tamamen uydurmadır**; gerçek hiçbir kişi, kurum veya kuruluşla eşleşmesi amaçlanmamıştır ve tesadüfi bir eşleşme söz konusu değildir.
- Model eğitimi, ayarlama (fine-tuning) veya test süreçlerinin **hiçbirinde gerçek bir vatandaşa veya kuruma ait veri kullanılmamıştır.**
- Sistem, [Güvenlik Felsefesi](#️-güvenlik-felsefesi-sıfır-güvenden-denetimli-otonomiye) bölümünde açıklanan Sıfır Güven prensibiyle tasarlandığından, **sentetik veri kullanımı dahi** KVKK'nın öngördüğü hassasiyetle işlenmekte, bu sayede gerçek veriyle karşılaşıldığında sistemin davranışı **baştan itibaren test edilmiş ve doğrulanmış** olmaktadır.
- Manuel onay/red mekanizmasının test edilmesinde kullanılan operatör kararları da yine bu sentetik evraklar üzerinde alınmış örnek kararlardır; gerçek bir idari işlem teşkil etmez.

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
│   ├── ui/
│   │   ├── app.py                # Streamlit kontrol merkezi + manuel onay/red arayüzü (Yağmur)
│   │   └── assistant.py          # Agentix_AI Bot — dahili yapay zeka asistanı (Yağmur)
│   │
│   └── assets/
│       └── (Agentix_AI Bot'un görsel kimliği: logo/ikon — statik tasarım dizini, koddan bağımsız)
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
| 🧠 **Yapay Zeka Motoru** | **Ollama (Yerel LLM)** | Mevzuat/KVKK denetimi ve Agentix_AI Bot — tamamen on-premise, sıfır dış API bağımlılığı |
| 👁️ **OCR / Görü** | **EasyOCR** | Taranmış evrak ve görsellerden metin çıkarımı |
| 📄 **Belge Ayrıştırma** | **PyMuPDF, python-docx** | PDF ve Word belgelerinden doğrudan metin çıkarımı |
| 🧬 **Veri Modelleme** | **Pydantic** | Katı tipli, doğrulanabilir ortak veri şeması (`ResmiYazisma`) |
| 🖥️ **Arayüz** | **Streamlit** | Gerçek zamanlı ajan izleme, arşiv yönetimi ve manuel onay/red paneli |
| 🔐 **Operatör Kimlik Doğrulama** | **Parola Korumalı Oturum (Prototip)** | "İncelemede" statüsündeki belgelere manuel müdahale yetkisinin sınırlandırılması |
| 🗄️ **Veritabanı** | **SQLite** | Risk durumu, KVKK bayrağı, güven skoru ve operatör kararı dahil kalıcı kayıt |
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

Sistem, yapay zeka çıkarımı (hem mevzuat denetimi hem de Agentix_AI Bot) için **tamamen yerel** çalışan Ollama'ya ihtiyaç duyar (bkz. [ollama.com](https://ollama.com)):

```bash
ollama pull llama3
ollama serve
```

### 5️⃣ Uygulamayı Başlatın

```bash
streamlit run src/ui/app.py
```

Uygulama ayağa kalktıktan sonra tarayıcınızda `http://localhost:8501` adresinde **Agentix AI Kontrol Merkezi** açılacaktır. "İncelemede" statüsündeki bir belgeye manuel müdahale etmek için operatör parolanızı kullanınız (parola ekip içi güvenli bir kanaldan paylaşılmaktadır).

---

## 🗺️ Yol Haritası

- [x] Evrensel (PDF/DOCX/Görsel) veri istihracı katmanı
- [x] Ollama tabanlı yerel RAG / mevzuat / KVKK denetim motoru
- [x] Generator tabanlı Orkestratör (`AgentOrchestrator`)
- [x] SQLite veritabanı katmanı ve dinamik filtreleme
- [x] Streamlit kontrol merkezi
- [x] **Agentix_AI Bot** — dahili yapay zeka asistanı
- [x] **Manuel Onay/Red mekanizması** — parola korumalı Human-in-the-Loop kontrol noktası
- [ ] **Faz 2:** Kurumsal personel Beyaz Liste (Whitelist) entegrasyonu
- [ ] **Faz 2:** Statik parolanın kurumsal SSO / rol tabanlı yetkilendirmeye terfi ettirilmesi
- [ ] Otomatik resmi yazı taslak motoru
- [ ] Çoklu kurum / çoklu mevzuat profili desteği

---



**🏛️ AGENTIX AI — TEKNOFEST 2026 Türkçe Doğal Dil İşleme Yarışması**

*Güvenliği varsayım olarak değil, tasarım ilkesi olarak ele alıyoruz.*

