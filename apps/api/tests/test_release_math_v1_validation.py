"""RELEASE-MATH-V1 §2.2: smoke doğrulama koşucusu (sahte servisler; sağlayıcı çağrısı yok)."""

import asyncio
import json
import logging
from argparse import Namespace
from types import SimpleNamespace

import pytest

from apps.api.app.core.settings import Settings
from scripts import evaluate_models, release_validation


class FakeServices:
    """Her soruda beklenen ifadeyi okur; ders cevabı ``answers`` sözlüğünden gelir (varsayılan: doğru)."""

    def __init__(self, answers=None):
        self.answers = answers or {}
        self.calls = 0

    def _usage(self, operation):
        logging.getLogger("teacherai.ai_usage").info(json.dumps({"outcome": "success", "estimated_usd": 0.01,
                                                                  "operation": operation}))

    async def analyze(self, image, request_id):
        self.calls += 1
        self._usage("vision")
        item = next(i for i in release_validation_items() if i.image.endswith(image.name))
        expressions = item.expected_expressions if item.is_valid_math_question else []
        integrity = SimpleNamespace(decision="ready" if item.is_valid_math_question else "rejected",
                                    solvable=item.is_valid_math_question)
        return SimpleNamespace(mathematical_expressions=expressions, integrity=integrity, request_id=request_id)

    async def generate(self, analysis, request_id):
        self.calls += 1
        self._usage("lessons")
        item_id = request_id.removeprefix("release-")
        item = next(i for i in release_validation_items() if i.id == item_id)
        latex = self.answers.get(item_id, f"{item.variable} = {item.expected_solutions[0]}" if item.expected_solutions else "x = 0")
        content = SimpleNamespace(final_answer_expressions=[SimpleNamespace(latex=latex)])
        return SimpleNamespace(lesson=SimpleNamespace(content=content), verification=SimpleNamespace(status="verified"))


def release_validation_items():
    from scripts.eval_dataset import load

    return load(release_validation.SMOKE)[0]


def args(**extra):
    return Namespace(**({"dry_run": False, "max_usd": 5.0, "max_calls": 200, "vision": ["gpt-6.1-terra:low"],
                         "lesson": ["gpt-6.1-terra:medium"], "selected_vision": None} | extra))


def run(fake, tmp_path, **extra):
    return asyncio.run(release_validation.run(args(**extra), Settings(_env_file=None),
                                              services_factory=lambda *a: fake, out_root=tmp_path))


def summary(tmp_path):
    return json.loads(next(tmp_path.glob("release-*/summary.json")).read_text(encoding="utf-8"))


def test_single_root_items_pass_acceptance_when_answers_are_correct(tmp_path):
    single = {i.id for i in release_validation_items() if len(i.expected_solutions) == 1}
    fake = FakeServices()
    assert run(fake, tmp_path) == 0
    results = summary(tmp_path)["results"]
    assert results[0]["config"]["kind"] == "vision" and results[0]["confident_wrong"] == 0
    lesson_rows = [json.loads(line) for line in next(tmp_path.glob("release-*/lesson_*.jsonl")).read_text(encoding="utf-8").splitlines()]
    assert all(row["answer_ok"] for row in lesson_rows if row["id"] in single)


def test_wrong_lesson_answer_is_confident_wrong(tmp_path):
    fake = FakeServices({"linear-single": "x = 5"})
    run(fake, tmp_path)
    lesson = summary(tmp_path)["results"][1]
    assert lesson["confident_wrong"] >= 1 and lesson["accepted"] is False


def test_budget_cap_stops_before_exceeding(tmp_path):
    fake = FakeServices()
    assert run(fake, tmp_path, max_calls=4) == 4
    assert fake.calls <= 4


def test_cli_rejects_anthropic_and_unpaid_runs():
    with pytest.raises(SystemExit):
        evaluate_models.main(["release", "--dry-run", "--vision", "claude-haiku-5-5"], settings=Settings(_env_file=None))
    with pytest.raises(SystemExit):
        evaluate_models.main(["release", "--allow-paid"], settings=Settings(_env_file=None))
