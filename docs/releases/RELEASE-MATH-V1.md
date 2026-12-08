# RELEASE-MATH-V1: matematik için acil, kararlı canlı sürüm

**Durum: kod ve testler hazır. PR, merge ve canlıya alma beklemede.**

Bekleyen dört adım var:

1. `gh` CLI kurulu değil; PR açılamadı ve CI izlenemedi.
2. Canlı denetim betiği izin denetleyicisi tarafından reddedildi.
3. Yerelde OpenAI anahtarı yok; ücretli model doğrulaması yapılamadı.
4. Dağıtım yalnız merge sonrası main commit'inden yapılır.

Canlı ortamda hiçbir komut çalıştırılmadı. Hiçbir kaynak oluşturulmadı, değiştirilmedi veya silinmedi. Anthropic ve OpenAI çağrısı yapılmadı.

## Commit'ler

| | Commit |
| --- | --- |
| Başlangıç (`origin/main`, TA-009B, PR #30) | `32674d7bfad3b6bee9187ee50d43ad6101bb9a2e` |
| Dal | `release-math-v1` (bu raporu ekleyen commit dalın ucudur) |
| Merge | bekliyor |
| Etiket `v1.0.0-math` | bekliyor (merge sonrası main commit'i) |

CI çalıştırma bağlantıları: yok. CI yalnız PR ve main üzerinde çalışır. PR açılmadı ve uzak CI çalıştığı iddia edilmiyor.

## Denetim ve mimari karar

Ara düzen kuruldu:

- Hosting `teacherai-07`'de kalır, kullanıcı adresi değişmez.
- Auth, Firestore (eur3), Secret Manager ve yeni Cloud Run (`europe-west1`) `math-ai-07`'dedir.
- Eski us-east4 servisi geri dönüş için dokunulmadan kalır.
- Arka uçta `TEACHERAI_FIREBASE_PROJECT_ID = TEACHERAI_FIREBASE_AUTH_PROJECT_ID = math-ai-07`.
- Ayrıntı: [runbook "Ara düzen"](../migration/TA-005-runbook.md#ara-düzen-release-math-v1).

Canlı denetim (`audit_projects`) bu oturumda izin denetleyicisi tarafından reddedildi. Erdem'in kendi terminalinde çalıştırması gerekir. TA-005 denetimine göre bütün Firebase web uygulamaları ve `authDomain` math-ai-07'dedir; teacherai-07'de uygulama yoktur. Kullanıcı sayıları ve UID kesişimi bu oturumda doğrulanmadı. **Durma koşulu:** kullanıcılar teacherai-07'deyse ya da iki projede de varsa durulur.

Bu düzen için yapılan kod ve yapılandırma değişiklikleri:

- **`scripts/deploy-release-math-v1.json`** (yeni profil): `deploy_plan --profile` ile okunur. Ana `deploy-production.json` tek proje hedefi olarak kalır. Gerekçe: ara düzen hedef mimariyi değiştirmemelidir.
- **`firebase.json`:** `/s/**` için Cloud Run rewrite'ı yerine yeni servisin belirlenimci adresine 302 yönlendirmesi. Projeler arası rewrite çalışmaz.
- **`git grep math-ai-07` kabul testi:** ara düzen dosyalarına izin verir. Gerekçe: "Acil sürüm: arka uç math-ai-07'de; tek proje geçişi ertelendi."
- **Dağıtım planı denetimleri:**
  - Hosting projesini ayrı denetler.
  - 302 hedefinin yeni servise ulaştığını `/api/v1/health` ile doğrular.
  - `NEXT_PUBLIC_E2E_AUTH` tanımlıysa web derlemesini reddeder.
- **Çalışma zamanı hesabı** `teacherai-api-runtime@math-ai-07` en az yetkiyle çalışır:
  - `roles/datastore.user`
  - `roles/firebaseauth.admin` (hesap silme, token iptali, `verify_id_token(check_revoked=True)`)
  - yalnız `openai-api-key` secret'ı üzerinde `secretmanager.secretAccessor`
  - Editor/Owner rolü yoktur.

Plan çıktısı yalnız planı yazdırır, hiçbir komut çalıştırmaz:

```
python -m scripts.deploy_plan --profile scripts/deploy-release-math-v1.json --mode bootstrap
Mod: bootstrap  Profil: release-math-v1  Proje: math-ai-07  Hosting: teacherai-07  Bölge: europe-west1  Servis: teacherai-api
gcloud run deploy teacherai-api --image europe-west1-docker.pkg.dev/math-ai-07/teacherai/teacherai-api@<digest> --region europe-west1
  --platform managed --port 8000 --service-account teacherai-api-runtime@math-ai-07.iam.gserviceaccount.com --max-instances 3
  --min-instances 0 --concurrency 16 --timeout 300 --cpu 2 --memory 1Gi --set-env-vars ^|^… --set-secrets OPENAI_API_KEY=openai-api-key:latest
  --allow-unauthenticated --project math-ai-07
```

Production ortam değişkenleri (yalnız adlar):

- **Yönetilen:**
  - `TEACHERAI_ENVIRONMENT`, `TEACHERAI_FIREBASE_ENABLED`, `TEACHERAI_FIREBASE_PROJECT_ID`, `TEACHERAI_FIREBASE_AUTH_PROJECT_ID`
  - `TEACHERAI_CORS_ALLOWED_ORIGINS`, `PUBLIC_APP_URL`, `PUBLIC_SHARE_URL_BASE`, `TEACHERAI_APP_CHECK_MODE`
  - `TEACHERAI_PROVIDER_VISION`, `TEACHERAI_PROVIDER_LESSON`, `TEACHERAI_PROVIDER_INTERACTION`
  - `OPENAI_VISION_MODEL`, `OPENAI_LESSON_MODEL`, `OPENAI_INTERACTION_MODEL`, `TEACHERAI_REASONING_EFFORT_BY_OPERATION`
  - `TEACHERAI_PHYSICS_STUDENT_ENABLED`, `TEACHERAI_AUTHENTICATED_DAILY_AI_LIMIT`, `TEACHERAI_DAILY_OUTPUT_TOKENS`
  - `TEACHERAI_GLOBAL_DAILY_PAID_OPERATIONS`, `TEACHERAI_GLOBAL_DAILY_PROVIDER_CALLS`, `TEACHERAI_GLOBAL_DAILY_OUTPUT_TOKENS`
  - `TEACHERAI_AI_CONCURRENCY`, `TEACHERAI_MATHAI_MAX_PROCESSES`
- **Secret:** `OPENAI_API_KEY`.
- `ANTHROPIC_API_KEY` tanımlanmaz.
- `TEACHERAI_APP_CHECK_MODE=off`: web için App Check site anahtarı yapılandırılmadı. `enforce` kullanılmaz.

## Model seçimi

| İşlem | Model | Reasoning |
| --- | --- | --- |
| Vision | `gpt-6.1-terra` | `low` |
| Ders | `gpt-6.1-terra` | `medium` |
| Etkileşim | `gpt-6-luna` | `low` |

- Model sayfaları 8 Aralık 2026'da yeniden okundu. Fiyatlar beklenen değerlerle aynı.
- Varsayılan reasoning düzeyi yalnız varsayılan model çağrılırken uygulanır (`Settings.effort_for`); açık ayar önce gelir.
- Doğrulama tablosu ve komutlar: [docs/evals/RELEASE-MATH-V1.md](../evals/RELEASE-MATH-V1.md).
- Kuru koşu üst tahmini ≈3,76 USD, en çok 90 çağrı. **Harcanan: 0 USD** (ücretli koşu yapılmadı).
- 24 soruluk paket: cevap anahtarı yok, atlandı.

## Maliyet sınırları

| Değişken | Değer |
| --- | --- |
| `TEACHERAI_AUTHENTICATED_DAILY_AI_LIMIT` | 15 |
| `TEACHERAI_DAILY_OUTPUT_TOKENS` (kullanıcı başına) | 60000 |
| `TEACHERAI_GLOBAL_DAILY_PAID_OPERATIONS` | 300 |
| `TEACHERAI_GLOBAL_DAILY_PROVIDER_CALLS` | **500** (önerilen 700) |
| `TEACHERAI_GLOBAL_DAILY_OUTPUT_TOKENS` | **1.000.000** (önerilen 1.500.000) |
| `TEACHERAI_AI_CONCURRENCY` | 4 |
| Cloud Run `max_instances` | 3 |

**Günlük en kötü durum hesabı.** Varsayımlar:

- Bütün küresel çağrılar en büyük girdiyle yapılır. Ders istemi bayt/2 + 6.000 bağlam ≈ 8.842 token.
- Bütün küresel çıktı tavanı en pahalı modelin fiyatından harcanır: `gpt-6.1-terra`, girdi 1 USD/1M, çıktı 5 USD/1M.
- Reasoning tokenları çıktı tokenına dahildir ve çıktı tavanına sayılır.

Sonuçlar:

- Önerilen sınırlarla: 700 × 8.842 × 1/1M + 1.500.000 × 5/1M = 6,19 + 7,50 ≈ **13,7 USD/gün**. 10 USD'yi aştığı için düşürüldü.
- Uygulanan sınırlarla: 500 × 8.842 × 1/1M + 1.000.000 × 5/1M = 4,42 + 5,00 ≈ **9,4 USD/gün**.

Test: `test_daily_worst_case_cost_stays_under_ten_usd`. Görsel token sayısı tahmindir; gerçek görsel girdisi bu tahminden büyükse en kötü durum da büyür. Ön ödemeli bakiye kesin üst sınırdır (aşağıdaki kontrol listesi).

**Başlangıç denetimi.** Production'da uygulama şu durumlarda başlamaz:

- bir işlem Anthropic'e atanmışsa (`TEACHERAI_ANTHROPIC_PRODUCTION_ENABLED=false`),
- seçilen modelin fiyatı katalogda yoksa,
- işlem desteği katalogda doğrulanmamışsa,
- modelin kapanış tarihi geçmişse.

Testler: `test_production_refuses_anthropic_and_unpriced_models`, `test_profile_environment_starts_in_production`.

## Erdem'in OpenAI kontrol listesi

- [ ] TeacherAI için ayrı bir OpenAI projesi ve yalnız bu projeye ait bir API anahtarı.
- [ ] Proje için aylık bütçe ve uyarı.
- [ ] Otomatik bakiye yüklemesi kapalı. Ön ödemeli bakiye harcamanın kesin üst sınırıdır.
- [ ] Yeni anahtarı Secret Manager'a (`openai-api-key`, math-ai-07) yeni sürüm olarak Erdem girer. Dağıtım `latest` sürümü kullanır. Anahtar bu oturumda görülmedi ve yazdırılmadı.

## Mobil sorunlar

| Sorun | Neden | Düzeltme | Test |
| --- | --- | --- | --- |
| "Daha basit anlat" yanıtı yatay diziliyor, kesiliyor, kaydırılamıyor (375 px'te kart sağ kenarı 1.338 px) | `.postSolution div{display:flex;flex-wrap:wrap}` paneldeki bütün div'lere (yanıt, başlık metni, KaTeX kutusu) uygulanıyordu; uzun ifade kartı genişletiyor, `.afterSolutionActions`/`.teacherBoard{overflow:hidden}` ve `html,body{overflow-x:hidden}` taşanı kesiyordu | Genel seçiciler kaldırıldı; yanıt dikey ızgara; `min-width:0`; KaTeX `.katex-display`/`.richMathDisplay`/`.boardMath` kendi kutusunda `overflow-x:auto`; sayfa düzeyindeki gizleme kaldırıldı | `mobile.spec.ts`: dikey akış, kesilen içerik, sayfa taşması |
| Yanıt metni küçük ve soluk | `.postSolution p{font-size:.8rem;color:var(--muted)}` | Yanıt metni 1rem, `--ink` | ekran görüntüsü |
| Eylem düğmeleri tarayıcının serif yazı tipinde | `.postSolution button` kuralı vardı, `font` miras alınmıyordu | `.teacherActionList button{font:inherit}` | ekran görüntüsü |
| Pratik giriş alanı iOS'ta yakınlaştırıyor | Biçimsiz `input` (~13 px) | 16 px, en az 48 px yükseklik | `inputFontSize` |
| 390 px'te 4 px sayfa taşması | Yapışkan "Soruyu Çöz" çubuğunda sabit −14 px kenar boşluğu, kart iç boşluğu ise 12–22 px arasında değişiyor | Yatay kenar boşluğu 0 | `noPageOverflow` |
| Masaüstünde tahta ~160 px'e sıkışıyor, panel kesiliyor | Yan yana düzen ekran genişliğine göre açılıyordu; çözüm alanı ise ~470 px sütun | Çözüm sayfasında tahta ve yan panel alt alta; panel ızgarası `minmax(0,1fr)` | masaüstü 1280 projesi |
| "Temizle" 38 px, yatay ekranda "Sil" 39 px | Dokunma hedefi küçük | En az 44×44 | `touchTargets` |
| Konsolda 404 (segment ön yükleme) | Statik dışa aktarım `solve/__next.solve/__PAGE__.txt` yazıyor, istemci `solve/__next.solve.__PAGE__.txt` istiyor; Hosting'de de 404 | Derleme sonrası `apps/web/scripts/rsc-aliases.mjs` | konsol hatası denetimi |

**CSS toplama.**

- Çözüm sonrası panelin dağınık kuralları `globals.css` sonunda tek bölümde toplandı.
- Kullanılmayan `practiceCard`/`practiceFeedback` kuralları kaldırıldı.
- Doğrulama: toplama öncesi ve sonrası, panel ve tahtadaki her öğenin bütün hesaplanmış stilleri 5 ekranda ve 3 durumda karşılaştırıldı. Fark yok; tek istisna ızgarada etkisiz kalan `flex-wrap`. Yazı tipi yükleme zamanlamasından kaynaklanan 1 piksellik KaTeX yüksekliği değişkenliği aynı derlemenin iki ölçümünde de görüldü.

**Önce ve sonra ekran görüntüleri:** `docs/ui/release-math-v1/`. Her ekran (`iphone-se-375`, `iphone-14-390`, `iphone-pro-max-430`, `android-360`, `narrow-320`, `iphone-landscape`, `desktop-1280`) için iki görüntü var:

- `before-simplify-*.png` / `after-simplify-*.png`: "Daha basit anlat" yanıtı
- `before-board-*.png` / `after-board-*.png`: çözüm tahtası

**Playwright.**

- 17 test: 7 ekranda 14 mobil test ve 3 PWA testi.
- API yakalanır; fikstürler `scripts/build_e2e_fixtures.py` ile API'nin Pydantic modellerinden üretilir.
- Sahte oturum yalnız `NEXT_PUBLIC_E2E_AUTH=fake` derlemesinde vardır.
- CI'da `e2e` işi koşar; tarayıcılar önbelleğe alınır.

## PWA dosyaları

| Dosya | Boyut |
| --- | --- |
| `apps/web/app/apple-icon.png` | 180×180, opak `#f6f1e7` zemin, ~%12 iç boşluk |
| `apps/web/app/icon.png` | 512×512 |
| `apps/web/public/icons/icon-192.png`, `icon-512.png` | 192, 512 |
| `apps/web/public/icons/icon-maskable-512.png` | 512, opak, %80 güvenli alan içinde |
| `apps/web/app/favicon.ico` | 16, 32, 48 |
| `apps/web/app/manifest.ts` | `/manifest.webmanifest` |

- Üretim: `python -m scripts.generate_pwa_icons`. Belirlenimcidir ve CI `--check` uygular.
- `layout.tsx`: `applicationName`, `manifest`, `appleWebApp`.
- `firebase.json` başlıkları:
  - HTML için `no-cache`,
  - manifest için `application/manifest+json`,
  - simgeler için 1 gün önbellek,
  - `/_next/static` için kalıcı önbellek.
- Service worker yoktur.

## Canlıya alma

| Adım | Durum |
| --- | --- |
| PR ve yeşil CI | **Bekliyor.** `gh` kurulu değil. Dal itildi: https://github.com/erdemci07/teacherai/compare/main...release-math-v1 |
| Merge ve `v1.0.0-math` etiketi | Bekliyor |
| Canlı denetim (A1) | **Reddedildi** (izin denetleyicisi); Erdem çalıştırır |
| Artifact Registry, hizmet hesabı, roller, secret erişimi (B1–B5) | Bekliyor (komutlar runbook'ta) |
| Firestore ön kontrolü ve dağıtımı (C1–C2) | Bekliyor |
| Arka uç dağıtımı, `/health`, revizyon | Bekliyor |
| Önizleme kanalı ve smoke testleri | Bekliyor |
| Canlı Hosting | Bekliyor |
| Eski `/s/<id>` bağlantıları | Bekliyor |

**Firestore ön kontrolü (C1) için bilinenler:**

- Dosyada 1 bileşik indeks var: `lessons(student_id ASC, created_at DESC)`.
- 6 TTL alanı var (`expires_at`): `lesson_analyses`, `practice_questions`, `ai_daily_usage`, `ai_output_usage`, `ai_global_usage`, `account_deletions`. `shared_solutions` TTL'li değildir.
- TTL alanlarının `indexes: []` tanımı `expires_at` tek alan indekslerini kapatır. Kodda `expires_at` ile sorgu yoktur.
- Kurallar yalnız sahip okumasına izin verir ve bütün yazmaları kapatır; web Firestore'a doğrudan erişmez.

## Geri dönüş

1. **Hosting:** Firebase Console → Hosting (teacherai-07) → Release history → Rollback. Önceki sürüm `/s/**` isteklerini us-east4 servisine yönlendirir.
2. **Eski servis:** us-east4 servisi yerinde ve değişmemiştir.
3. **Yeni servis:** silinmez; trafik almaz.
4. **Firestore:** indeks ve kurallar yalnız eklemeli dağıtılır. TTL `--disable-ttl` ile kapatılır.

## 14 Ocak 2027 kontrolü

- Varsayılanlar ve production profili `gpt-4.1-mini` kullanmaz (`test_profile_is_openai_only_bounded_and_keeps_physics_closed`, `test_release_math_v1_defaults_avoid_shutdown_model`).
- Kapanışı geçmiş model atanırsa uygulama başlamaz (TA-009B).

## Açık kalanlar

- Tek proje geçişi (teacherai-07: Blaze, Firestore, Auth taşıma, veri kopyalama).
- Cevap anahtarı (`original-24.answers.json`) ve 24 soruluk paket ölçümü.
- App Check `enforce`.
- GitHub Actions ile otomatik dağıtım (Workload Identity Federation gerektirir; bu sürümde yapılmadı).
- Fizik ve FKB öğrenciye kapalı (`TEACHERAI_PHYSICS_STUDENT_ENABLED=false`).

## Yerel denetimler

| Denetim | Sonuç |
| --- | --- |
| Ruff | temiz |
| Python testleri (emülatörsüz) | 1170 geçti, 94 atlandı (emülatör gerektiren), 0 başarısız (`-W error::SyntaxWarning`) |
| Python testleri (Firestore emülatörü) | **yerelde koşulamadı**: yerel Java kurulumu bozuk (`jvm.cfg` yok); emülatörlü paket CI `api` işinde koşar |
| CI `python -m scripts.*` (16 komut) | hepsi çıkış 0 (fizik 42/42, matematik 97/97) |
| `npm ci`, lint, typecheck, test, build | geçti; TypeScript 39/39 |
| Playwright | 17/17 |
| `npm audit` | 0 açık (`npm audit fix`: cross-spawn, minimatch, websocket-driver) |
| `git diff --check` | temiz |

## iPhone'da elle kontrol (Erdem)

- [ ] Safari → Paylaş → "Ana Ekrana Ekle": simge (maskot, krem zemin) ve ad "TeacherAI" doğru mu?
- [ ] Ana ekrandan açınca uygulama tam ekran mı (adres çubuğu yok)?
- [ ] Giriş yapılabiliyor mu?
- [ ] Fotoğraf çekilip çözüm alınabiliyor mu?
- [ ] "Daha basit anlat" yanıtı alt alta mı, tamamı görünüyor ve kaydırılabiliyor mu?
