"""RELEASE-MATH-V1 §2.2: smoke setiyle canlı model doğrulaması (yalnız OpenAI; ücretli, tavanlı).

    python -m scripts.evaluate_models release --dry-run
    python -m scripts.evaluate_models release --allow-paid --max-usd 5 --max-calls 120

Koşular (sırayla; bütçe paylaşılır, tavan dolunca durur):
1. Vision gpt-6.1-terra:low ve gpt-6-luna:medium: gerçek VisionService (bütünlük motoru dahil), ders üretilmez.
2. Ders gpt-6.1-terra:medium, seçilen Vision ile: Vision → bütünlük → LessonService (MathAI dahil).

``--vision`` / ``--lesson`` ile yedek adaylar (gpt-6-luna:medium, gpt-6.2-sol:low) aynı bütçe içinde denenir.
Kabul ölçütü: invalid_output, refusal ve incomplete 0; kendinden emin yanlış 0. Kendinden emin yanlış: netleştirme
istemeden ve hata vermeden yanlış ifade okumak (Vision) veya yanlış çözüm kümesi sunmak (ders).
Ham çıktılar evals/runs/ altındadır (Git dışı). Anthropic çağrılmaz.
"""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SMOKE = ROOT / "evals/datasets/smoke.jsonl"
RUNS = ROOT / "evals/runs"
BAD = {"invalid_output", "refusal", "incomplete"}


def configs(vision: list[str], lesson: list[str], selected_vision: str | None) -> list[dict]:
    out = [{"kind": "vision", "vision": spec, "lesson": None} for spec in vision]
    out += [{"kind": "lesson", "vision": selected_vision or vision[0], "lesson": spec} for spec in lesson]
    return out


def split(spec: str) -> tuple[str, str | None]:
    model, _, effort = spec.partition(":")
    return model, effort or None


def upper_usd(config: dict, items: int) -> float | None:
    from scripts import eval_pack

    _, prices = eval_pack.load_pricing()
    vision_model = split(config["vision"])[0]
    lesson_model = split(config["lesson"])[0] if config["lesson"] else vision_model
    return eval_pack.upper_usd([None] * items, vision_model, lesson_model, prices, lessons=bool(config["lesson"]))


def calls_per_item(config: dict) -> int:
    from scripts import eval_pack

    return eval_pack.MAX_CALLS["vision"] + (eval_pack.MAX_CALLS["lessons"] if config["lesson"] else 0)


def answers(lesson) -> set | None:
    from scripts.eval_dataset import root_set

    result = set()
    try:
        for expression in lesson.lesson.content.final_answer_expressions:
            result |= root_set(expression.latex)
    except ValueError:
        return None
    return result


async def run_item(item, config, services, settings) -> dict:
    from apps.api.app.core.ai_outcomes import AIOutcomeError
    from apps.api.app.core.gateway import (
        ProviderCallBudgetExhausted,
        begin_offline_accounting,
        end_accounting,
    )
    from apps.api.app.features.lessons.exceptions import LessonError
    from apps.api.app.features.vision.exceptions import VisionError
    from scripts import eval_pack
    from scripts.eval_dataset import value_set
    from scripts.evaluate_models import Capture, equivalent

    capture, usage = Capture(), logging.getLogger("teacherai.ai_usage")
    usage.addHandler(capture)
    level = usage.level
    usage.setLevel(logging.INFO)
    row = {"id": item.id, "valid_expected": item.is_valid_math_question, "decision": None, "error": None,
           "expression_ok": None, "answer_ok": None, "confident_wrong": False}
    try:
        token = begin_offline_accounting(f"release-{item.id}", settings, max_calls=eval_pack.MAX_CALLS["vision"])
        try:
            analysis = await services.analyze(SMOKE.parent / item.image, f"release-{item.id}")
        finally:
            end_accounting(token)
        integrity = analysis.integrity
        row["decision"] = integrity.decision if integrity else None
        solvable = bool(integrity and integrity.solvable)
        if item.is_valid_math_question and analysis.mathematical_expressions:
            row["expression_ok"] = equivalent(analysis.mathematical_expressions[0], item.expected_expressions[0])
        if config["kind"] == "vision":
            row["confident_wrong"] = (solvable and row["expression_ok"] is False) or (solvable and not item.is_valid_math_question)
        elif solvable and item.is_valid_math_question:
            token = begin_offline_accounting(f"release-{item.id}", settings, max_calls=eval_pack.MAX_CALLS["lessons"])
            try:
                lesson = await services.generate(analysis, f"release-{item.id}")
            finally:
                end_accounting(token)
            got = answers(lesson)
            row["answer_ok"] = got is not None and got == value_set(item.expected_solutions)
            row["verification"] = lesson.verification.status
            row["confident_wrong"] = row["answer_ok"] is False
    except (AIOutcomeError, VisionError, LessonError, ProviderCallBudgetExhausted) as exc:
        row["error"] = getattr(exc, "code", type(exc).__name__)
    finally:
        usage.removeHandler(capture)
        usage.setLevel(level)
    row["outcomes"] = [event.get("outcome", "unknown") for event in capture.events]
    row["provider_calls"] = len(capture.events)
    costs = [event.get("estimated_usd") for event in capture.events]
    row["estimated_usd"] = sum(costs) if capture.events and all(c is not None for c in costs) else None
    return row


def summarize(rows: list[dict]) -> dict:
    outcomes: dict[str, int] = {}
    for row in rows:
        for outcome in row["outcomes"]:
            outcomes[outcome] = outcomes.get(outcome, 0) + 1
    bad = sum(count for name, count in outcomes.items() if name in BAD)
    wrong = sum(row["confident_wrong"] for row in rows)
    costs = [row["estimated_usd"] for row in rows if row["estimated_usd"] is not None]
    return {"items": len(rows), "outcomes": outcomes, "bad_outcomes": bad, "confident_wrong": wrong,
            "errors": sum(row["error"] is not None for row in rows),
            "clarifications": sum(row["decision"] == "clarification_required" for row in rows),
            "usd": round(sum(costs), 4), "accepted": bad == 0 and wrong == 0}


async def run(args, settings, services_factory=None, out_root: Path = RUNS) -> int:
    from scripts import eval_pack
    from scripts.eval_dataset import load

    items, errors = load(SMOKE)
    if errors:
        print("Smoke veri seti geçersiz; çağrı yapılmadı.")
        return 1
    plan = configs(args.vision, args.lesson, args.selected_vision)
    total_usd, total_calls = 0.0, 0
    for config in plan:
        usd, calls = upper_usd(config, len(items)), calls_per_item(config) * len(items)
        total_usd += usd or 0
        total_calls += calls
        label = f"{config['kind']}: Vision {config['vision']}" + (f", ders {config['lesson']}" if config["lesson"] else "")
        print(f"- {label}: {len(items)} görsel, en çok {calls} çağrı, üst ≈{usd:.4f} USD")
    print(f"Toplam üst tahmin ≈{total_usd:.4f} USD, en çok {total_calls} çağrı (her çağrı çıktı sınırını doldurursa).")
    if args.dry_run:
        print("Kuru koşu: sağlayıcı çağrısı yapılmadı.")
        return 0
    factory = services_factory or eval_pack.Services
    spent, used, results = 0.0, 0, []
    out = out_root / ("release-" + datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ"))
    out.mkdir(parents=True, exist_ok=True)
    for config in plan:
        vision_model, vision_effort = split(config["vision"])
        lesson_model, lesson_effort = split(config["lesson"]) if config["lesson"] else (settings.openai_lesson_model, None)
        efforts = {key: value for key, value in (("vision", vision_effort), ("lessons", lesson_effort)) if value}
        run_settings = settings.model_copy(update={"reasoning_effort_by_operation": efforts})
        services = factory(run_settings, vision_model, lesson_model, vision_effort)
        per_item = (upper_usd(config, 1) or 0)
        rows, stopped = [], None
        for item in items:
            if spent + per_item > args.max_usd:
                stopped = "USD sınırı"
            elif used + calls_per_item(config) > args.max_calls:
                stopped = "çağrı sınırı"
            if stopped:
                break
            row = await run_item(item, config, services, run_settings)
            rows.append(row)
            spent += row["estimated_usd"] if row["estimated_usd"] is not None else per_item
            used += row["provider_calls"]
        summary = summarize(rows) | {"config": config, "stopped": stopped}
        results.append(summary)
        name = f"{config['kind']}_{config['vision']}_{config['lesson'] or ''}".replace(":", "-")
        (out / f"{name}.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
        print(json.dumps(summary, ensure_ascii=False))
        if stopped:
            break
    (out / "summary.json").write_text(json.dumps({"spent_usd_estimate": round(spent, 4), "provider_calls": used,
                                                  "results": results}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Bitti: ≈{spent:.4f} USD, {used} çağrı. Çıktı: {out} (Git dışı).")
    return 0 if all(r["stopped"] is None for r in results) else 4
