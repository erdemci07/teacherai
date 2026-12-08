# RELEASE-MATH-V1 model doğrulaması (yalnız OpenAI)

**Durum: kuru koşu tamam, ücretli koşu bekliyor.** Yerelde OpenAI anahtarı yok. Anahtar yalnız Secret Manager'da duruyor ve bu oturumda okunmadı. Ücretli koşuyu Erdem kendi terminalinde, kendi anahtarıyla çalıştırır. Bütçe en çok 5 USD'dir ve kod düzeyinde uygulanır. Anthropic çağrılmaz; komut Anthropic modelini reddeder.

## Model sayfaları (8 Aralık 2026'da yeniden okundu)

| Model | Fiyat (girdi / önbellekli / çıktı, 1M token, Standard, ≤272K) | Resmî tanım | Reasoning |
| --- | --- | --- | --- |
| `gpt-6.2-astra` | 8 / 0,40 / 40 | "Our most capable model for your hardest projects" | low…max (`none` reddedilir) |
| `gpt-6.2-sol` | 2 / 0,10 / 10 | "Our go-to model for everyday work" | low…max (`none` reddedilir) |
| `gpt-6.1-terra` | 1 / 0,05 / 5 | "A fast, efficient model for visual reasoning, precise computer use, and clear, natural writing" | none…max, varsayılan medium |
| `gpt-6-luna` | 0,10 / 0,01 / 0,50 | "Our most efficient model for focused, high-volume tasks" | none…max, varsayılan medium |

- `gpt-4.1-mini-2025-04-14` için kapanış tarihi 14 Ocak 2027; önerilen yerine geçen model `gpt-6-luna`.
- `gpt-6.1-terra` ve `gpt-6-luna` için kullanımdan kaldırma kaydı yok.

## Varsayılanlar

| İşlem | Model | Reasoning |
| --- | --- | --- |
| Vision | `gpt-6.1-terra` | `low` |
| Ders | `gpt-6.1-terra` | `medium` |
| Etkileşim | `gpt-6-luna` | `low` |

## Komutlar

Kuru koşu (çağrı yapmaz):

```
python -m scripts.evaluate_models release --dry-run
```

```
- vision: Vision gpt-6.1-terra:low: 10 görsel, en çok 20 çağrı, üst ≈0.4930 USD
- vision: Vision gpt-6-luna:medium: 10 görsel, en çok 20 çağrı, üst ≈0.0493 USD
- lesson: Vision gpt-6.1-terra:low, ders gpt-6.1-terra:medium: 10 görsel, en çok 50 çağrı, üst ≈3.2159 USD
Toplam üst tahmin ≈3.7582 USD, en çok 90 çağrı (her çağrı çıktı sınırını doldurursa).
```

Ücretli koşu (Erdem, `OPENAI_API_KEY` yalnız kendi oturumunda tanımlı):

```
python -m scripts.evaluate_models release --allow-paid --max-usd 5 --max-calls 120
```

Kabul ölçütü sağlanmazsa yedek adaylar aynı 5 USD içinde denenir. Kalan bütçeyi yeniden hesaplayarak `--max-usd` değeri düşürülür:

```
python -m scripts.evaluate_models release --allow-paid --max-usd <kalan> --max-calls 60 --vision gpt-6-luna:medium --lesson
python -m scripts.evaluate_models release --allow-paid --max-usd <kalan> --max-calls 60 --vision gpt-6.1-terra:low --lesson gpt-6.2-sol:low
```

## Kabul ölçütü

- `invalid_output`, `refusal` ve `incomplete` sonucu 0.
- Kendinden emin yanlış 0:
  - Vision: netleştirme istemeden çözülebilir sayılan soruda ilk ifadeyi yanlış okumak.
  - Ders: hata vermeden yanlış çözüm kümesi sunmak.
- `gpt-6.1-terra`, kendinden emin yanlışta `gpt-6-luna`'dan kötü değilse varsayılan kalır.
- Hâlâ geçmeyen varsa durulur ve Erdem'e rapor verilir.

## 24 soruluk paket

`evals/datasets/original-24.answers.json` yok, bu adım atlandı. Cevapları Erdem doldurur.

## Sonuçlar

Ücretli koşu yapılmadı. Harcanan: 0 USD.
