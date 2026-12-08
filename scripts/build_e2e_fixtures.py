"""RELEASE-MATH-V1 §4.2: Playwright mobil testlerinin sahte API yanıtları (sağlayıcı çağrısı yok).

    python -m scripts.build_e2e_fixtures          # e2e/fixtures/api.json yazar
    python -m scripts.build_e2e_fixtures --check  # eskimişse çıkış kodu 1

Yanıtlar API'nin kendi Pydantic modelleriyle kurulur ve doğrulanır: Vision analizi bütünlük motorundan, ders
MathAI ve BoardPlanner'dan geçer. İçerik mobil düzeni zorlamak için seçilmiştir: iç içe kökler, uzun kesirler,
uzun denklem satırları, uzun Türkçe paragraflar, dört etkileşim tipi ve pratik sorusu.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "e2e/fixtures/api.json"

LONG_TR = ("Bu adımda eşitliğin iki tarafına aynı işlemi uyguluyoruz; böylece denklemin dengesi bozulmuyor ve bilinmeyeni "
           "yalnız bırakmaya bir adım daha yaklaşıyoruz. Özellikle sınavda işaret hatası en sık yapılan yanlışlardan "
           "biri olduğu için her satırı yazarken sol ve sağ tarafı ayrı ayrı kontrol etmek çok işe yarar.")
NESTED = r"\sqrt{2+\sqrt{2+\sqrt{2+\sqrt{4}}}}"
LONG_FRACTION = r"\frac{3x+7}{2}-\frac{x-1}{3}+\frac{5x+17}{6}-\frac{2x+11}{12}+\frac{7x-5}{24}"
LONG_EQUATION = r"3x+7+2x-5+4x+9-6x-3+8x+1-7x+11-2x+4+5x-6=19+2x-5+4x+9-6x-3+8x+1-7x+11-2x+4+5x-6"


def build() -> dict:
    from datetime import UTC, datetime

    from apps.api.app.features.board.planner import BoardPlanner
    from apps.api.app.features.integrity.engine import EvaluationState, evaluate
    from apps.api.app.features.interactions.schemas import (
        InteractionEvent,
        InteractionResponse,
        PracticeFeedback,
        PracticePublic,
    )
    from apps.api.app.features.lessons.schemas import (
        Expression,
        LessonContent,
        LessonPlan,
        Step,
    )
    from apps.api.app.features.lessons.service import GeneratedLesson
    from apps.api.app.features.mathai.service import MathAIService
    from apps.api.app.features.vision.schemas import (
        VisionAnalysis,
        VisionProviderAnalysis,
    )

    question = "3x + 7 = 19 denkleminde x kaçtır?"
    source = VisionProviderAnalysis.model_validate({
        "image_status": "valid_math_question", "is_valid_question": True, "rejection_reason": None,
        "subject": "Matematik", "exam_context": None, "topic": "Denklemler", "subtopic": None,
        "question_type": "multiple_choice", "language": "tr", "difficulty": "easy", "question_text": question,
        "mathematical_expressions": ["3x + 7 = 19"], "answer_choices": ["A) 2", "B) 3", "C) 4", "D) 5"],
        "visual_elements": {"has_diagram": False, "has_graph": False, "has_table": False,
                            "has_geometry_figure": False, "description": None},
        "ocr_uncertainties": [], "confidence": 0.95})
    report = evaluate(source, EvaluationState(recheck_limit=0))
    analysis = VisionAnalysis(**source.model_dump(), request_id="e2e_analysis", provider="fixture", model="fixture",
                              processing_time_ms=1, integrity=report)
    steps = [
        Step(id="step_1", type="transformation", title="Sabit terimi karşıya at",
             explanation=f"{LONG_TR} Örneğin $${LONG_FRACTION}$$ gibi uzun bir ifade de aynı kuralla sadeleşir.",
             expressions=[Expression(type="equation", latex="3x = 12")]),
        Step(id="step_2", type="transformation", title="Uzun satırı düzenle",
             explanation=f"Benzer terimleri toplayınca uzun satır kısalır: $${LONG_EQUATION}$$. {LONG_TR}",
             expressions=[Expression(type="equation", latex="3x = 12")]),
        Step(id="step_3", type="result", title="Katsayıya böl",
             explanation=f"İki tarafı 3'e bölüyoruz. İç içe kök hatırlatması: ${NESTED} = 2$ olur. {LONG_TR}",
             expressions=[Expression(type="equation", latex="x = 4")]),
    ]
    content = LessonContent(
        question_understanding=f"x'i yalnız bırakacağız. {LONG_TR}", known_values=["3x + 7 = 19"], unknown="x",
        key_rule="Eşitliğin iki tarafına aynı işlem uygulanır.", strategy="Sabit terimi temizleyip katsayıya bölelim.",
        strategy_id="strategy_isolate", steps=steps, common_mistake=f"7'yi karşıya geçirirken işaretini unutmak. {LONG_TR}",
        final_answer="C) 4", final_answer_expressions=[Expression(type="equation", latex="x = 4")],
        takeaway="Önce sabitleri, sonra katsayıyı temizle.")
    lesson = LessonPlan(lesson_plan_id="e2e_lesson", source_analysis=analysis, learning_objectives=["denklem çözmek"],
                        concept_id="concept_linear_equation", content=content, provider="fixture", model="fixture",
                        lesson_generation_ms=1)
    verification = MathAIService().verify(lesson)
    board = BoardPlanner().create(lesson, verification)
    generated = GeneratedLesson(lesson=lesson, verification=verification, board=board, correction_attempted=False,
                                total_processing_ms=5)
    when = datetime(2026, 12, 8, tzinfo=UTC)

    def event(action, name):
        return InteractionEvent(event_id=f"e2e_{action}", event=name, occurred_at=when, lesson_id="e2e_lesson",
                                topic="Denklemler", subtopic=None, skill="linear_equation", difficulty="easy", action=action)

    def adaptive(action, name, title, message, **extra):
        small = BoardPlanner().create(lesson, verification)
        small.title = title
        return InteractionResponse(interaction_id=f"e2e_{action}", action=action, message=message, board=small,
                                   event=event(action, name), **extra).model_dump(mode="json")

    practice = PracticePublic(practice_question_id="e2e_practice", question="Benzer soru: 5x - 3 = 2x + 9 ise x kaçtır?",
                              question_expression=r"5x - 3 = 2x + 9", topic="Denklemler", subtopic=None,
                              skill_id="linear_equation", difficulty="easy")
    interactions = {
        "simplify": adaptive("simplify", "simpler_explanation_requested", "Daha basit anlatım",
                             f"Önce 7'yi karşıya atıyoruz, sonra 3'e bölüyoruz. {LONG_TR} {LONG_TR} "
                             f"Uzun bir kesir örneği: $${LONG_FRACTION}$$ ve iç içe kök: ${NESTED}$."),
        "alternative": adaptive("alternative", "alternative_method_requested", "Başka bir yol",
                                f"Deneme yanılma ile şıkları denklemde yerine koyalım. {LONG_TR} $${LONG_EQUATION}$$"),
        "hint": adaptive("hint", "hint_requested", "İpucu", f"7'yi karşı tarafa geçirince ne olur? {LONG_TR}",
                         next_hint_level=2),
        "similar_example": InteractionResponse(
            interaction_id="e2e_similar_example", action="similar_example",
            message=f"Şimdi sıra sende. {LONG_TR}", practice=practice,
            event=event("similar_example", "similar_example_requested")).model_dump(mode="json"),
    }
    feedback = PracticeFeedback(correct=True, message="Harika! x = 4 doğru.", attempt_number=1, mistake_type="unknown",
                                can_show_solution=False, event=event("practice", "practice_correct")).model_dump(mode="json")
    return {"analysis": analysis.model_dump(mode="json"), "lesson": generated.model_dump(mode="json"),
            "interactions": interactions, "practice_feedback": feedback}


def _stable(value, ids):
    """Rastgele tahta kimlikleri ve ölçülen süreler sabitlenir (her çalıştırmada aynı bayt)."""
    if isinstance(value, dict):
        out = {}
        for key, item in value.items():
            if key == "board_id":
                out[key] = ids.setdefault(item, f"board_e2e_{len(ids) + 1}")
            elif key.endswith("_ms") and isinstance(item, int):
                out[key] = 1
            else:
                out[key] = _stable(item, ids)
        return out
    if isinstance(value, list):
        return [_stable(item, ids) for item in value]
    return value


def render() -> str:
    return json.dumps(_stable(build(), {}), ensure_ascii=False, indent=1, sort_keys=True) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    text = render()
    if args.check:
        if not OUTPUT.exists() or OUTPUT.read_text(encoding="utf-8") != text:
            print(f"SORUN: güncel değil: {OUTPUT.relative_to(ROOT)} (python -m scripts.build_e2e_fixtures)")
            return 1
        print("E2E fikstürleri güncel.")
        return 0
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(text, encoding="utf-8", newline="\n")
    print(f"Yazıldı: {OUTPUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
