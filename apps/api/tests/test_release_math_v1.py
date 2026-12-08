"""RELEASE-MATH-V1: ara düzen profili, maliyet sınırları ve başlangıç denetimleri (canlı çağrı yok)."""

import json
import math
from pathlib import Path

import pytest
from pydantic import ValidationError

from apps.api.app.core import model_catalog
from apps.api.app.core.operations import DEFAULT_LIMITS, Operation
from apps.api.app.core.settings import Settings
from scripts import deploy_plan as dp

PROFILE = "scripts/deploy-release-math-v1.json"
CONFIG = json.loads(Path(PROFILE).read_text(encoding="utf-8"))
ENV = CONFIG["managed_env"]


@pytest.fixture
def production(monkeypatch):
    """Profilin ortamını gerçek ortam değişkeni olarak yükler (Cloud Run'daki ayrıştırmanın aynısı)."""
    def build(**env):
        for key, value in {**ENV, "TEACHERAI_ENVIRONMENT": "production", "TEACHERAI_FIREBASE_ENABLED": "true",
                           "TEACHERAI_FIREBASE_PROJECT_ID": CONFIG["project_id"],
                           "TEACHERAI_FIREBASE_AUTH_PROJECT_ID": CONFIG["project_id"],
                           "OPENAI_API_KEY": "fixture-key", **env}.items():
            monkeypatch.setenv(key, value)
        return Settings(_env_file=None)
    return build


def test_profile_is_openai_only_bounded_and_keeps_physics_closed():
    assert (CONFIG["project_id"], CONFIG["hosting_project"], CONFIG["region"], CONFIG["service"]) == (
        "math-ai-07", "teacherai-07", "europe-west1", "teacherai-api")
    assert (CONFIG["max_instances"], CONFIG["concurrency"], CONFIG["cpu"], CONFIG["memory"]) == (3, 16, "2", "1Gi")
    assert {ENV[f"TEACHERAI_PROVIDER_{op}"] for op in ("VISION", "LESSON", "INTERACTION")} == {"openai"}
    assert not any("ANTHROPIC" in key for key in ENV) and "ANTHROPIC_API_KEY" not in json.dumps(CONFIG["secret"])
    assert ENV["TEACHERAI_PHYSICS_STUDENT_ENABLED"] == "false" and ENV["TEACHERAI_MATHAI_MAX_PROCESSES"] == "2"
    assert ENV["TEACHERAI_APP_CHECK_MODE"] in {"off", "monitor"}
    assert "gpt-4.1-mini" not in json.dumps(CONFIG)


def test_profile_environment_starts_in_production(production):
    settings = production()
    assert {op: settings.model_for(op) for op in Operation} == {
        Operation.VISION: "gpt-6.1-terra", Operation.LESSONS: "gpt-6.1-terra", Operation.INTERACTION: "gpt-6-luna"}
    assert settings.reasoning_effort_by_operation == {Operation.VISION: "low", Operation.LESSONS: "medium",
                                                      Operation.INTERACTION: "low"}
    assert settings.cors_allowed_origins == ["https://teacherai-07.web.app", "https://teacherai-07.firebaseapp.com"]
    assert (settings.authenticated_daily_ai_limit, settings.daily_output_tokens) == (15, 60000)
    assert settings.physics_student_enabled is False


def test_production_refuses_anthropic_and_unpriced_models(production):
    with pytest.raises(ValidationError, match="Anthropic kapalı"):
        production(TEACHERAI_PROVIDER_LESSON="anthropic", ANTHROPIC_API_KEY="k",
                   TEACHERAI_ANTHROPIC_LESSON_MODEL="claude-sonnet-5-5",
                   TEACHERAI_REASONING_EFFORT_BY_OPERATION='{"vision":"low","interaction":"low"}')
    with pytest.raises(ValidationError, match="Fiyatı tanımsız"):
        production(OPENAI_LESSON_MODEL="gpt-unpriced", TEACHERAI_REASONING_EFFORT_BY_OPERATION="{}")


def worst_case_usd(env=ENV) -> float:
    """Günlük en kötü durum: bütün küresel çağrılar en büyük (ders) girdisiyle, bütün çıktı tavanı en pahalı modelle."""
    from scripts import eval_pack

    prices = model_catalog.prices()
    models = {env["OPENAI_VISION_MODEL"], env["OPENAI_LESSON_MODEL"], env["OPENAI_INTERACTION_MODEL"]}
    in_price, out_price = max(prices[m][0] for m in models), max(prices[m][2] for m in models)
    lesson_prompt = sum(len(p.read_bytes()) for p in eval_pack.LESSON_PROMPT_DIR.glob("*.txt"))
    per_call_input = math.ceil(lesson_prompt / 2) + 6000  # eval_pack.upper_usd ile aynı üst tahmin
    calls, output = int(env["TEACHERAI_GLOBAL_DAILY_PROVIDER_CALLS"]), int(env["TEACHERAI_GLOBAL_DAILY_OUTPUT_TOKENS"])
    return (calls * per_call_input * in_price + output * out_price) / 1_000_000


def test_daily_worst_case_cost_stays_under_ten_usd():
    assert worst_case_usd() <= 10
    assert worst_case_usd({**ENV, "TEACHERAI_GLOBAL_DAILY_PROVIDER_CALLS": "700",
                           "TEACHERAI_GLOBAL_DAILY_OUTPUT_TOKENS": "1500000"}) > 10  # prompt'taki ilk değerler aşıyordu
    assert int(ENV["TEACHERAI_GLOBAL_DAILY_OUTPUT_TOKENS"]) >= max(DEFAULT_LIMITS.values())


def test_plan_uses_profile_projects_redirect_and_managed_env(tmp_path):
    cfg = dp.load_config(dp.ROOT, profile=PROFILE)
    assert cfg.hosting == "teacherai-07" and cfg.project_id == "math-ai-07"
    dp.check_rewrite(dp.ROOT, cfg)
    dp.check_consistency(dp.ROOT, cfg)
    ctx = dp.Context(cfg, "bootstrap", dp.ROOT, lambda argv, env=None: None)
    lines = "\n".join(dp.plan_lines(ctx))
    assert "Hosting: teacherai-07" in lines and "--project math-ai-07" in lines
    assert "firebase deploy --only hosting --project teacherai-07" in lines
    assert "OPENAI_INTERACTION_MODEL=gpt-6-luna" in lines and "TEACHERAI_FIREBASE_AUTH_PROJECT_ID=math-ai-07" in lines
    assert "--max-instances 3" in lines and "--concurrency 16" in lines and "--cpu 2" in lines
    env, _, _ = dp.reconcile_runtime(cfg, {}, {})
    assert env["TEACHERAI_GLOBAL_DAILY_PROVIDER_CALLS"] == "500" and env["TEACHERAI_ENVIRONMENT"] == "production"


def test_main_profile_still_requires_same_project_rewrite():
    # Tek proje profili (deploy-production.json) bugünkü firebase.json ile dağıtılamaz: ara düzen yanlışlıkla
    # teacherai-07 arka ucuna dağıtılmaz.
    cfg = dp.load_config(dp.ROOT, region="europe-west1")
    with pytest.raises(dp.DeployError, match="rewrite"):
        dp.check_rewrite(dp.ROOT, cfg)


def test_web_build_refuses_e2e_fake_auth(monkeypatch):
    monkeypatch.setenv("NEXT_PUBLIC_E2E_AUTH", "fake")
    ctx = dp.Context(dp.load_config(dp.ROOT, profile=PROFILE), "bootstrap", dp.ROOT, lambda argv, env=None: None)
    with pytest.raises(dp.DeployError, match="E2E"):
        dp.step_web_build(ctx)
