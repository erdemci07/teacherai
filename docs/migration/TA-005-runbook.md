# TA-005 runbook: math-ai-07 → teacherai-07 tek proje geçişi

**Bu fazda hiçbir adım çalıştırılmadı (TA-005, TA-005B, TA-005C).** Aşağıdaki [W] komutların her biri, Erdem'in o adım için ayrı ve açık onayıyla çalıştırılır. [R] komutlar salt okunurdur. Her komutta `--project` açıkça verilir; `gcloud config set project` ve `firebase use` kullanılmaz.

### TA-005C ile eklenen işletim ön koşulları

1. **Kopya, çakışmayı kendiliğinden ezmez.** Önce `--verify --report-out fark.json` alınır. Hedefte farklı olan belgeler yalnız `--overwrite-from fark.json` ile ve rapordaki aynı hedef ve kaynak özetiyle ezilir. Rapor en çok 1 saatliktir, aynı kaynak/hedef çiftine aittir ve `--authority source` ile üretilmiş olmalıdır. Onaysız çakışma `conflict_held_unapproved` olarak sayılır ve `conflicts` listesinde görünür.
2. **Eşzamanlılık güvencesi tek proje içindir.** Her yazma ve budama silmesi hedef belgeyi aynı Firestore işleminde yeniden okur. Arada değişen belge `skipped_target_changed` veya `skipped_changed_before_delete` sayılır. Kaynak belge yazmadan hemen önce yeniden okunur (`skipped_source_changed`). Projeler arası tek işlem yoktur. Bu yüzden kopya ve son fark kopyası sırasında **iki proje de `read_only` bakım modunda** olmalıdır (4.2). Budama manifesti tek başına eşzamanlı değişikliğe karşı koruma sağlamaz.
3. **Yeni sayaçlar.**
   - `orphan_parent`: üst belgesi olmayan alt koleksiyon. Alt belgeler sahibi bilinmediği için yazılmaz.
   - `owner_mismatch`: iki tarafta sahibi farklı belge. Hiçbir yöne yazılmaz.
   - `skipped_*`: yukarıdaki eşzamanlılık atlamaları.

   Bu sayılardan biri sıfırdan büyükse geçiş durur ve nedeni incelenir.
4. **Dağıtımda ortam uzlaştırması.** `-Mode Update`, çalışan servisin ortamını okur. Onaylı ayarlar (`runtime_env_policy.preserve_env`) ve secret referansları (`preserve_secrets`) korunur. Politikada olmayan veya yasaklı bir ad dağıtımı değişiklikten önce durdurur. Kaldırma yalnız `-DropEnv AD` ile yapılır. Bakım modu (`TEACHERAI_MAINTENANCE_MODE`) bu yüzden normal bir Update ile kaybolmaz.
5. **Firebase web yapılandırması.** `-Execute`, değişiklikten önce `firebase apps:list WEB` ve `firebase apps:sdkconfig WEB <appId>` [R] ile hedef uygulamanın gerçek SDK yapılandırmasını alan alan karşılaştırır. Plan kipi yalnız çevrimdışı biçim denetimi yapar ve bunu açıkça yazar. Özel `authDomain` yalnız `deploy-production.json` → `firebase_web.approved_auth_domains` listesine açıkça eklenince kabul edilir.

Değişkenler:

```
SRC=math-ai-07
DST=teacherai-07
REGION=<K2>          # DST Cloud Run bölgesi; öneri europe-west1 (eur3 seçilirse). SRC servisi us-east4'te kalır.
DB_LOCATION=<K2>     # örn. eur3
```

## 0. Karar kapıları (adım 2'den önce)

| Kapı | Durum (TA-005 denetimi; TA-005B: canlı sayılar **beklemede**) | Gerekli karar |
| --- | --- | --- |
| K1 Auth | (b) kanıtı güçlü: bütün web uygulamaları ve `authDomain` SRC'de. Kullanıcı sayıları ve UID kesişimi **doğrulanamadı**: `TA-005-audit-live.md` yok. | Erdem `audit_projects` betiğini çalıştırır. Kesişim > 0 ise (c) kolu uygulanır ve **durulur**. |
| K2 Firestore konumu | DST'de veritabanı yok. SRC **eur3**'te, Cloud Run us-east4'te. Dağıtım betiğinde bölge kodda sabit değil: `scripts/deploy-production.json` içinde `region: null`. | Konum seçimi. Konum sonradan **değiştirilemez**. Öneri: eur3 + Cloud Run europe-west1. Karar verilince `deploy-production.json` ve `firebase.json` `run.region` birlikte güncellenir. |
| K3 Blaze | DST Spark planında. Dağıtım planı billing kapalıysa hiçbir değişiklik yapmadan durur. | Ücretli yükseltme onayı |
| K4 run.app bağlantıları | Olası (26 Ağustos'ta ~3 saatlik pencere). Bugünkü bağlantılar run.app'e 302 ile gidiyor. Paylaşım sayısı ve tarih aralığı **doğrulanamadı**. | Eski serviste en az 30 gün yönlendirme. Sahipsiz eski paylaşımların taşınıp taşınmayacağı (`--copy-ownerless-shares`) |
| Hedef | Denetime göre SRC'de her şey var; DST'de yalnız Hosting sitesi var | Aşağıdaki not |

**Hedefin yeniden değerlendirilmesi (bilgi notu, karar Erdem'in).** DST'ye taşımak şunları gerektirir: Auth dışa/içe aktarımı (kullanıcılar yeniden oturum açar), yeni Firestore veritabanı ve veri kopyası, yeni Secret Manager, Artifact Registry ve Cloud Run kaynakları. Tersi yönde, yani her şeyi SRC'de toplamak, yalnız Hosting'in taşınmasını gerektirir. Ancak `teacherai-07.web.app` alan adı DST projesine bağlıdır ve taşınamaz. Alan adını korumak için ya DST'de bir yönlendirme sitesi kalmalı ya da özel alan adı kullanılmalıdır. Bu runbook verilen hedefe (DST) göre yazıldı.

### K2: konum karşılaştırması

| Seçenek | Cloud Run ile gecikme | Veri konumu ve KVKK (hukuki değerlendirme Erdem'de) | Not |
| --- | --- | --- | --- |
| **eur3** (europe-west1 + europe-west4) | Cloud Run europe-west1'e taşınırsa aynı bölge. us-east4'te kalırsa bugünkü gibi Atlantik ötesi. | Veri bugünkü konumunda kalır. Gizlilik metninde konum değişmez. | europe-west1 Hosting rewrite listesinde var ve "en iyi performans" listesinde. Önerilen eşleşme: Cloud Run **europe-west1**. |
| nam5 (us-central1 + us-central2) | us-east4 ile bölgeler arası, ABD içi | Veri ABD'ye taşınır. Yurt dışı aktarım metni güncellenir. | Çok bölgeli dayanıklılık |
| us-east4 (tek bölge) | Cloud Run ile aynı bölge | Veri ABD'ye taşınır | Tek bölge, daha düşük dayanıklılık |

Kaynaklar:

- Firestore konumları ve konumun sonradan değiştirilemeyeceği: https://cloud.google.com/firestore/docs/locations
- Hosting rewrite bölgeleri: https://firebase.google.com/docs/hosting/cloud-run

## 1. Yedek

| # | Komut | Sınıf / onay | Beklenen / doğrulama | Geri dönüş |
| --- | --- | --- | --- | --- |
| 1.1 | `gcloud firestore databases describe --database="(default)" --project=$SRC --format="value(pointInTimeRecoveryEnablement,locationId)"` | [R] | Denetimdeki değer: `POINT_IN_TIME_RECOVERY_DISABLED eur3`. Çıktı kayda geçirilir. | — |
| 1.2 | `gcloud storage buckets create gs://$SRC-migration-backup --location=EU --uniform-bucket-level-access --project=$SRC` | [W] onay | Bucket oluşur. Belgeye göre bucket "veritabanı konumuna yakın" olmalı; eur3 için EU çok bölgeli bucket. | `gcloud storage rm -r gs://$SRC-migration-backup` [W] |
| 1.3 | `gcloud firestore export gs://$SRC-migration-backup/$(date +%Y%m%dT%H%M) --database="(default)" --project=$SRC` | [W] onay, ücretli | `gcloud firestore operations list --project=$SRC` [R] ile `SUCCESSFUL` görülür | Dışa aktarım veriyi değiştirmez |
| 1.4 | K1(b)/(c) ise: `firebase auth:export auth-$SRC.json --format=json --project $SRC` | [S]/[W] **yalnız Erdem**, şifreli diskte | Dosya repoya ve paylaşılan dizinlere girmez. İşlemden sonra güvenli silinir. | — |
| 1.5 | `gcloud run services describe teacherai-api --region=us-east4 --project=$SRC --format="value(status.latestReadyRevisionName)"` | [R] | Bugün: `teacherai-api-00055-78x`. Kaydedilir. | — |
| 1.6 | `firebase hosting:channel:list --project $DST` | [R] | Canlı sürüm zamanı kaydedilir (bugün 2026-09-01 19:31) | Hosting geri alma Console'daki "Release history" ile |

## 2. Hedef hazırlığı ([W], onaylı, ücretli)

| # | Komut | Doğrulama | Geri dönüş |
| --- | --- | --- | --- |
| 2.1 | Billing hesabını DST'ye bağla (Console → Billing) ve bütçe uyarılarını kur: aylık bütçe, %50 / %90 / %100 e-posta | `gcloud billing projects describe $DST` [R] → `billingEnabled: true` | Billing bağlantısını kaldır |
| 2.2 | `gcloud services enable run.googleapis.com firestore.googleapis.com secretmanager.googleapis.com artifactregistry.googleapis.com cloudbuild.googleapis.com iam.googleapis.com --project=$DST` | `gcloud services list --enabled --project=$DST` [R] | `gcloud services disable …` |
| 2.3 | `gcloud firestore databases create --database="(default)" --location=$DB_LOCATION --type=firestore-native --project=$DST` | `gcloud firestore databases list --project=$DST` [R]. **Konum kalıcıdır.** | Veritabanı silinebilir ama aynı ad bir süre kullanılamaz |
| 2.4 | `gcloud artifacts repositories create teacherai --repository-format=docker --location=$REGION --project=$DST` | `gcloud artifacts repositories list --project=$DST` [R] | `… repositories delete teacherai` |
| 2.5 | Yeni bir OpenAI projesi ve harcama limiti oluştur (OpenAI Console). Ardından `printf %s "$NEW_KEY" \| gcloud secrets create openai-api-key --data-file=- --replication-policy=automatic --project=$DST`. Anahtar SRC'den **kopyalanmaz**. | `gcloud secrets versions list openai-api-key --project=$DST` [R] → 1 etkin | Sürümü devre dışı bırak. OpenAI anahtarını iptal et. |
| 2.6 | `gcloud iam service-accounts create teacherai-api-runtime --project=$DST` ve gerekli rollerin bağlanması (aşağıdaki tablo) | `gcloud projects get-iam-policy $DST` [R] | Hesabı veya bağları sil |
| 2.7 | Cloud Run servisi: önce `.\scripts\deploy-production.ps1 -Mode Bootstrap -Region $REGION` (yalnız plan), onaydan sonra aynı komut `-Execute` ile. Hosting yayını ayrıca `-PublishHosting` ister (adım 4.5). Ayar eşliği tablosu aşağıda. | `gcloud run services describe teacherai-api --region=$REGION --project=$DST` [R] | `gcloud run services delete` |
| 2.8 | Kurallar, indeksler ve TTL: `firebase deploy --only firestore --project $DST` | `gcloud firestore indexes composite list` ve `gcloud firestore fields ttls list --project=$DST` [R]. Beklenen: 1 bileşik indeks, 6 TTL. | Önceki kural sürümüne Console'dan dön |
| 2.9 | App Check: API etkinleştirme, web uygulaması kaydı, reCAPTCHA Enterprise anahtarı. Önce `TEACHERAI_APP_CHECK_MODE=monitor`. | Günlükte doğrulama oranı | Modu `off` yap |
| 2.10 | K1(b) ise DST'de bir web uygulaması oluştur (`firebase apps:create WEB "TeacherAI Web" --project $DST`). Auth sağlayıcılarını (e-posta/parola, Google), yetkili alan adlarını ve e-posta şablonlarını yeniden yapılandır. | `firebase apps:sdkconfig` [R] → `authDomain: $DST.firebaseapp.com` | Uygulamayı sil |

### 2.6: çalışma zamanı hesabının rolleri

Aşağıdaki roller kodun yaptığı işlerden çıkarıldı. **Resmî rol belgeleriyle doğrulanmadı.** Bağlamadan önce doğrulanmalı.

Resmî olarak doğrulanan tek şey şudur: Google varsayılan Compute hesabını değil, kullanıcı tarafından yönetilen bir hesabı önerir ve otomatik Editor rolünün kaldırılmasını "kuvvetle" önerir (https://cloud.google.com/run/docs/securing/service-identity). Bugün SRC'de varsayılan hesap **Editor** rolündedir.

| Rol | Neden |
| --- | --- |
| `roles/datastore.user` | Firestore okuma, yazma ve işlemler |
| `roles/secretmanager.secretAccessor` (yalnız `openai-api-key` üzerinde) | `--set-secrets` |
| `roles/firebaseauth.admin` | Hesap silme ve token iptali (`FirebaseIdentity.delete/revoke`), `check_revoked=True` doğrulaması |

### 2.7: Cloud Run ayar eşliği

| Ayar | Eski (SRC, denetim) | Yeni (DST) |
| --- | --- | --- |
| Bölge | us-east4 | K2'ye göre (öneri: eur3 seçilirse europe-west1) |
| min / max instance | 0 / 20 | 0 / **20 (açık `--max-instances`)** |
| Eşzamanlılık, zaman aşımı, CPU, bellek | 80, 300 sn, 1, 512Mi | aynı |
| Ingress, `allUsers` invoker | all, evet | aynı (kimlik uygulama içinde doğrulanır) |
| Hizmet hesabı | varsayılan Compute (Editor) | `teacherai-api-runtime` (en az yetki) |
| `TEACHERAI_ENVIRONMENT` | **tanımsız (development)** | `production` (artık Cloud Run'da zorunlu) |
| Firebase proje kimlikleri | tanımsız (koddaki varsayılan) | `TEACHERAI_FIREBASE_PROJECT_ID` = `TEACHERAI_FIREBASE_AUTH_PROJECT_ID` = $DST (eşitlik zorunlu) |
| Secret | `OPENAI_API_KEY ← openai-api-key:latest` | aynı ad, **yeni anahtar** |
| Geri bildirim e-posta değişkenleri | var | Erdem karar verir (Resend anahtarı DST'de yok) |

K2 kararı verilince `scripts/deploy-production.json` içindeki `region` ile `firebase.json` içindeki `run.region` birlikte değiştirilir. Bugün `region` boştur (`null`); bölgede kodda varsayılan yoktur ve karar yazılana kadar `-Region` zorunludur. Dağıtım planı rewrite bölgesi farklıysa hiçbir değişiklik yapmadan durur.

### 2.7a: dağıtım betiğinin modları (TA-005B)

| Mod | Ne zaman | Fark |
| --- | --- | --- |
| `-Mode Bootstrap` | Servis DST'de yok (ilk kurulum) | `--allow-unauthenticated` ile oluşturur |
| `-Mode Update` | Servis var | IAM'e dokunmaz |

- Mod, servisin gerçek varlığıyla uyuşmazsa betik hiçbir değişiklik yapmadan durur.
- Varsayılan yalnız plandır (`-PlanOnly`); dış komut çalışmaz.
- TA-005C: yapılandırma adımı değişiklikten önce şunları denetler:
  - `.firebaserc` varsayılan projesi
  - `cloudbuild.api.yaml` image yolu (bölge değişkeni, `teacherai` deposu, servis)
  - Cloud Run'a giden **her** Hosting rewrite'ının servis ve bölgesi
  - web yapılandırmasının hedef uygulamayla eşliği
  - Update'te çalışan ortamın uzlaştırılması (yukarıdaki ön koşul 4)

  Çıktıda yalnız ayar adları yazılır, değerler yazılmaz.
- Sıra: yerel kapılar → ön koşullar (yalnız kontrol) → yapılandırma → image build ve digest → Cloud Run (digest ile) → hazır revizyon ve digest eşliği → `/health` → URL → web Firebase yapılandırması → web build → rewrite → Hosting (yalnız `-PublishHosting`).
- Geri alma için hazır revizyon adı ve image digest'i çıktıda yazılır: `gcloud run services update-traffic teacherai-api --to-revisions=<önceki>=100 --region=$REGION --project=$DST`.

### 2.7b: TA-009B Bootstrap planı (yalnız plan, 27 Kasım 2026)

`python -m scripts.deploy_plan --mode bootstrap --region europe-west1` komutu çalıştırıldı. Bu, `-PlanOnly` ile aynıdır: hiçbir dış komut çalışmaz. Bölge K2 önerisidir, karar değildir; `deploy-production.json` içinde `region` hâlâ `null`.

```
Mod: bootstrap  Proje: teacherai-07  Bölge: europe-west1  Servis: teacherai-api
 1. Yerel kapılar: main dalı, temiz ağaç, origin/main, API testleri
 2. Ön koşullar (yalnız kontrol): proje, billing, API'ler, Artifact Registry, secret, hizmet hesabı, mod
 3. Yapılandırma doğrulaması (değişiklikten önce): bölge, instance sınırları, rewrite, .firebaserc ve image yolu, web yapılandırması (biçim + firebase apps:sdkconfig ile gerçek uygulama), çalışan ortamın uzlaştırılması
 4. Image build ve digest
 5. Cloud Run dağıtımı (digest ile)
 6. Hazır revizyon ve digest eşliği
 7. /api/v1/health doğrulaması
 8. API URL'si
 9. Web Firebase yapılandırması
10. Web build (NEXT_PUBLIC_API_BASE_URL = Cloud Run URL/api/v1)
11. firebase.json /s/** rewrite tutarlılığı (servis ve bölge)
12. Hosting yayını (yalnız --publish-hosting)
    gcloud run deploy teacherai-api --image europe-west1-docker.pkg.dev/teacherai-07/teacherai/teacherai-api@<digest> --region europe-west1 --platform managed --port 8000 --service-account teacherai-api-runtime@teacherai-07.iam.gserviceaccount.com --max-instances 20 --min-instances 0 --concurrency 80 --timeout 300 --cpu 1 --memory 512Mi --set-env-vars TEACHERAI_ENVIRONMENT=production,TEACHERAI_FIREBASE_ENABLED=true,TEACHERAI_FIREBASE_PROJECT_ID=teacherai-07,TEACHERAI_FIREBASE_AUTH_PROJECT_ID=teacherai-07 --set-secrets OPENAI_API_KEY=openai-api-key:latest --allow-unauthenticated --project teacherai-07
    Firebase web yapılandırması (çevrimdışı): Firebase web yapılandırması eksik: API_KEY, AUTH_DOMAIN, PROJECT_ID, APP_ID
    Hosting yayımlanmayacak; sonra: firebase deploy --only hosting --project teacherai-07
```

Model seçimi: TA-009B ölçümü beklemede olduğu için plan model değişkeni yazmaz ve uygulama varsayılanları geçerlidir: Vision ve etkileşim `gpt-4.1-mini`, ders `gpt-5.6-terra`. Uygulama, kapanışı geçmiş modelle başlamaz (TA-009B §2). `gpt-4.1-mini` 14 Ocak 2027'de kapanır. Bootstrap bu tarihten sonra yapılacaksa model kararı ondan önce verilmelidir. Karar ya yeni varsayılan commit'i ya da `OPENAI_VISION_MODEL` ve `OPENAI_INTERACTION_MODEL` çalışma zamanı ayarıdır; ikisi de `preserve_env` içindedir.

## 3. Prova

1. **[W]** Anlık görüntüyü kopyala. Geçişten önce SRC yetkilidir (`--authority source`). Kopya, yetkili tarafın (SRC) Auth UID listesini okur; sahibi orada olmayan kullanıcı belgesi yazılmaz. Önce kuru koşu:
   ```
   python -m scripts.migration.copy_firestore --source $SRC --target $DST --authority source
   ```
   Sonra gerçek kopya:
   ```
   python -m scripts.migration.copy_firestore --execute --source $SRC --target $DST --authority source --confirm-target $DST
   ```
   Çıktıdaki şu sayılar kayda geçirilir:
   - `blocked_deleted_owner`, `blocked_owner_not_in_auth`, `blocked_no_owner`, `blocked_ownerless_share`
   - TA-005C: `blocked_owner_mismatch`, `orphan_parent`, `conflict_held_unapproved`, `skipped_target_changed`, `skipped_source_changed`

   **Sahipsiz eski paylaşımlar** (`blocked_ownerless_share`) varsayılan olarak taşınmaz; taşınıp taşınmayacağına Erdem karar verir (`--copy-ownerless-shares`).

   Hedefte zaten farklı içerikle bulunan belge ilk kopyada ezilmez. Ezilmesi gerekiyorsa önce adım 2'deki `--verify` raporu alınır, `conflicts` listesi incelenir ve kopya `--overwrite-from fark.json` ile yeniden çalıştırılır. Ezilen hedef içeriğinin özeti `conflicts` listesinde `replaced_target_digest` olarak kalır.
2. **[R]** İki yönlü doğrula:
   ```
   python -m scripts.migration.copy_firestore --verify --source $SRC --target $DST --authority source --auth-uids target --report-out fark.json
   ```
   Beklenen: her koleksiyon ve alt koleksiyon satırında `only_source`, `only_target` ve `different` yok; `deleted_owner_in_target` yok. K1(b)'de Auth içe aktarımından önce `owner_not_in_auth` olması beklenir. `fark.json` belge yolu içermez (yalnız sha256 özetleri); yine de repoya girmez.
3. **[W, onaylı]** Önizleme kanalında yeni web build'i: `NEXT_PUBLIC_API_BASE_URL=<DST Cloud Run URL>/api/v1` ve DST web yapılandırmasıyla `npm run build:web`, ardından `firebase hosting:channel:deploy ta005-prova --expires 3d --project $DST`. Önizleme alan adı CORS listesine geçici olarak eklenir.
4. **Duman testleri** (önizleme kanalında, test hesabıyla): giriş, foto analiz, ders, etkileşim, paylaşım (`/s/…` rewrite), hesap silme ve makbuz sorgusu, kota sınırı.
5. Gerekirse prova verisini sil. Silme yalnız son 1 saat içinde üretilmiş `--verify` raporunda görülen ve o andan beri değişmemiş hedef belgelerine uygulanır. Önce kuru koşu, sonra `--execute`:
   ```
   python -m scripts.migration.copy_firestore --prune --source $SRC --target $DST --authority source --confirm-prune $DST --prune-from fark.json [--execute]
   ```
   Budama adayı: yalnız hedefte olan belge (yetkili taraf kaynaksa) veya sahibinin silme kaydı bulunan hedef belgesi. Raporda olmayan ya da değişmiş belge silinmez, sayılır. TA-005C: rapordan sonra değişen belge ziyarette, ziyaretle silme arasında değişen belge ise işlem içi yeniden okumayla ayıklanır (`skipped_changed_before_delete`).

## 4. Kontrollü geçiş

| # | Adım | Sınıf | Doğrulama |
| --- | --- | --- | --- |
| 4.1 | Duyuru (zaman penceresi, beklenen kesinti: yazma kapalı ~30 dk) | — | — |
| 4.2 | Eski serviste salt okunur mod: `gcloud run services update teacherai-api --region=us-east4 --project=$SRC --update-env-vars TEACHERAI_MAINTENANCE_MODE=read_only` | [W] | `POST` istekleri 503 + `Retry-After` döner. Web bakım mesajı gösterir. |
| 4.3 | K1(b): `firebase auth:import auth-$SRC.json --hash-algo=SCRYPT --hash-key=<…> --salt-separator=<…> --rounds=<…> --mem-cost=<…> --project $DST`. Parametreler SRC Console → Authentication → kullanıcı menüsü → "Password hash parameters" ekranından alınır ve repoya girmez. | [W] yalnız Erdem | Kullanıcı sayısı eşit. UID'ler korunur. Token iptal zamanları **taşınmaz**, kullanıcılar yeniden oturum açar. |
| 4.4 | İki proje de `read_only` iken: `--verify --report-out fark.json` [R], ardından son fark kopyası `--execute --authority source --overwrite-from fark.json` [W], ardından yeniden `--verify` [R] | [R] / [W] / [R] | `only_source`, `different`, `owner_not_in_auth`, `owner_mismatch` ve `deleted_owner_in_target` yok. Kopya çıktısında `conflict_held_unapproved` ve `skipped_*` sıfır. |
| 4.5 | Yeni web build'i (DST API URL'si ve DST web yapılandırması) ve `firebase deploy --only hosting --project $DST` | [W] | `/s/<id>` 200 döner, adres Hosting'de kalır |
| 4.6 | Yeni serviste yazmayı aç (`TEACHERAI_MAINTENANCE_MODE=off`, varsayılan) | [W] | Yeni ders kaydı DST'de |
| 4.7 | İzleme (ilk 24 saat): 5xx oranı, p95 gecikme, `ai_global_budget_exhausted` / `usage_limit` hataları, `account_deletion` sonuçları | [R] | Cloud Run metrikleri ve günlükler |

**Kota etkisi:** `ai_daily_usage`, `ai_output_usage` ve `ai_global_usage` kopyalandığı için günün kotası sıfırlanmaz. Bu koleksiyonlar kopyalanmazsa bütün kullanıcıların o günkü kotası ve küresel bütçe sıfırlanır.

## 5. Geri alma

- **Son karar zamanı:** 4.6'dan sonraki **24 saat**. Bu süreden sonra geri alma yalnız fark geri kopyasıyla yapılır.
- **Yazma açılmadan önce (4.6'dan önce):**
  1. DST Hosting'i önceki sürüme döndür (Console → Release history → Rollback).
  2. Eski serviste `TEACHERAI_MAINTENANCE_MODE=off` yap.
  Veri kaybı olmaz.
- **Yazma açıldıktan sonra:**
  1. Yeni serviste `read_only` modunu aç.
  2. Farkı geri kopyala. Geçişten sonra DST yetkilidir; betikte DST kaynak olduğu için `--authority source` verilir. SRC'de silme kaydı olan kullanıcının verisi SRC'ye geri yazılmaz (iki taraftaki silme kayıtlarının birleşimi uygulanır):
     ```
     python -m scripts.migration.copy_firestore --execute --source $DST --target $SRC --authority source --confirm-target $SRC --allow-reverse
     ```
  3. `--verify --authority source` ile denetle. SRC'de yalnız orada kalan belgeler `only_target` görünür ve otomatik silinmez.
     - TA-005C: SRC'de farklı içerikle duran belgeler geri kopyada ezilmez (`conflict_held_unapproved`). Ezilmeleri gerekiyorsa bu `--verify` raporu `--overwrite-from` ile verilir.
     - Silme kaydı TTL ile kaybolmuş hesap DST Auth'unda olmadığı için geri yazılmaz (`blocked_owner_not_in_auth`).
  4. Hosting'i geri al ve eski serviste yazmayı aç.

  K1(b)'de DST'de yeni oluşan Auth hesapları SRC'ye otomatik dönmez. Bu hesaplar için ayrı bir dışa/içe aktarım gerekir.

## 6. Eski projenin emekliye ayrılması

1. **[W]** Eski servisi yönlendirme moduna al:
   ```
   gcloud run services update teacherai-api --region=us-east4 --project=$SRC \
     --update-env-vars TEACHERAI_MAINTENANCE_MODE=redirect,TEACHERAI_LEGACY_REDIRECT_BASE=https://teacherai-07.web.app \
     --min-instances 0
   ```
   Servis en az 30 gün bu modda kalır. run.app `/s/…` bağlantıları 301 ile Hosting'e gider.
2. **[W]** `math-ai-07.web.app` sitesi bugün 404 döndürüyor. 25–26 Ağustos'tan kalan `/s/…` bağlantıları için bu siteye `"redirects": [{"source": "/s/:id", "destination": "https://teacherai-07.web.app/s/:id", "type": 301}]` içeren tek kurallı bir yönlendirme sürümü dağıtılır.
3. **[W]** App Hosting backend'leri (`my-web-app`, `math-ai`) kullanılmıyorsa silinir.
4. **[W, ayrı açık onay]** Proje silme: `gcloud projects delete $SRC`. Runbook yalnız komutu yazar. Önce 30 günlük yönlendirme süresi ve dışa aktarım saklama süresi dolmalıdır.

## 7. KVKK ve gizlilik metni

Veri konumu değişirse (`docs/privacy/gizlilik-metni-taslak.md`) şunlar güncellenir:

- Verinin işlendiği ve saklandığı ülke ve bölge
- Yurt dışına aktarım dayanağı
- Alt işleyenler: Google Cloud ve Firebase bölgeleri
- Saklama süreleri (değişmez)
- Hesap silmenin yeni projede çalıştığı bilgisi

K1(b)'de kullanıcılara yeniden giriş gerekeceği duyurulur. Hukuki değerlendirme Erdem'e aittir.

## Ara düzen (release-math-v1)

Acil matematik sürümü için tek proje geçişi ertelendi. Blaze yükseltmesi, Firestore oluşturma, Auth taşıma ve veri kopyalama bu sürümde yapılmaz. Mevcut kaynaklarla şu düzen kurulur:

| Parça | Yer |
| --- | --- |
| Hosting (kullanıcı adresi aynı) | `teacherai-07` → `https://teacherai-07.web.app` |
| Auth, Firestore (eur3), Secret Manager, yeni Cloud Run | `math-ai-07`, Cloud Run `europe-west1` |
| Eski Cloud Run (us-east4) | Dokunulmaz; geri dönüş yolu |

- Dağıtım profili: `scripts/deploy-release-math-v1.json`. Plan: `python -m scripts.deploy_plan --profile scripts/deploy-release-math-v1.json --mode bootstrap`.
- Arka uçta proje kimliği tektir: `TEACHERAI_FIREBASE_PROJECT_ID = TEACHERAI_FIREBASE_AUTH_PROJECT_ID = math-ai-07`.
- `firebase.json`: projeler arası Cloud Run rewrite'ı çalışmaz. `/s/:id` yeni servisin belirlenimci adresine (`https://teacherai-api-584518659954.europe-west1.run.app/s/:id`) 302 ile yönlenir. Dağıtım planı bu adresin gerçekten yeni servise ulaştığını `/api/v1/health` ile doğrular.
- Web: `NEXT_PUBLIC_API_BASE_URL` yeni servis URL'si, `NEXT_PUBLIC_FIREBASE_*` math-ai-07 "TeacherAI Web" uygulamasının yapılandırması. Auth yetkili alan adlarında `teacherai-07.web.app` ve `teacherai-07.firebaseapp.com` bulunmalıdır.

### Kurulum sırası ([W] adımlar yalnız onayla; her komut çalıştırılmadan önce tam metniyle gösterilir)

| # | Adım | Sınıf |
| --- | --- | --- |
| A1 | `python -m scripts.migration.audit_projects --source math-ai-07 --target teacherai-07 --output docs/migration/TA-005-audit-live.md`. Auth kullanıcıları ve web uygulaması math-ai-07'de değilse dur. | [R] |
| A2 | `firebase apps:sdkconfig WEB <appId> --project math-ai-07` (yalnız okunur; değerler repoya yazılmaz) | [R] |
| A3 | Auth yetkili alan adları (Firebase Console). Eksikse Erdem ekler. | [R]/Erdem |
| B1 | `gcloud artifacts repositories create teacherai --repository-format=docker --location=europe-west1 --project math-ai-07` | [W] |
| B2 | `gcloud iam service-accounts create teacherai-api-runtime --display-name="TeacherAI API runtime" --project math-ai-07` | [W] |
| B3 | `gcloud projects add-iam-policy-binding math-ai-07 --member=serviceAccount:teacherai-api-runtime@math-ai-07.iam.gserviceaccount.com --role=roles/datastore.user --condition=None` | [W] |
| B4 | `gcloud projects add-iam-policy-binding math-ai-07 --member=serviceAccount:teacherai-api-runtime@math-ai-07.iam.gserviceaccount.com --role=roles/firebaseauth.admin --condition=None` (hesap silme: `delete_user`, `revoke_refresh_tokens`; `verify_id_token(check_revoked=True)`) | [W] |
| B5 | `gcloud secrets add-iam-policy-binding openai-api-key --member=serviceAccount:teacherai-api-runtime@math-ai-07.iam.gserviceaccount.com --role=roles/secretmanager.secretAccessor --project math-ai-07` (yalnız bu secret) | [W] |
| C1 | Firestore ön kontrolü: 6 TTL alanında süresi geçmiş belge sayısı; canlı indeksler ve kurallarla dosya farkı. `shared_solutions` silinecekse dur. | [R] |
| C2 | `firebase deploy --only firestore:indexes,firestore:rules --project math-ai-07` (indeks silme sorusuna "hayır"; `--force` yok) ve 6 TTL alanı için `gcloud firestore fields ttls update` | [W] |
| D1 | `python -m scripts.deploy_plan --profile scripts/deploy-release-math-v1.json --mode bootstrap` (plan), sonra `--execute` (main'den, etiketli commit) | [W] |
| D2 | `firebase hosting:channel:deploy release-math-v1 --project teacherai-07` → smoke testleri | [W] |
| D3 | `firebase deploy --only hosting --project teacherai-07` → kısa tekrar ve eski `/s/<id>` bağlantıları | [W] |

### Geri dönüş

1. Hosting: Firebase Console → Hosting (teacherai-07) → Release history → önceki sürüm → Rollback. Önceki sürüm `/s/**` isteklerini us-east4 servisine yönlendirir; o servis yerinde ve değişmemiştir.
2. Yeni servis (europe-west1) silinmez; trafik almaz hale gelir. Gerekirse `gcloud run services update-traffic` ile önceki revizyona dönülür.
3. Firestore indeks ve kuralları yalnız eklemeli dağıtıldığı için geri alma gerektirmez; TTL politikası `gcloud firestore fields ttls update --disable-ttl` ile kapatılır.
4. Eski servis `development` modunda ve eski kodla çalışır (TA-005 denetimi); geri dönüş yalnız kesinti sırasında kullanılmalıdır.

### Tek proje geçişine dönüş

Geçiş yapılınca `firebase.json` `/s/**` rewrite'ına döner, `scripts/deploy-production.json` kullanılır ve `test_deployment_contract.py` içindeki ara düzen izni kaldırılır.
