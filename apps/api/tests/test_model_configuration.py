from apps.api.app.core.settings import Settings


def test_default_model_configuration_is_cost_aware() -> None:
    settings = Settings(_env_file=None)

    # RELEASE-MATH-V1: gpt-4.1-mini 14 Ocak 2027'de kapanır; Vision ve ders gpt-6.1-terra, etkileşim gpt-6-luna.
    assert settings.openai_vision_model == "gpt-6.1-terra"
    assert settings.openai_lesson_model == "gpt-6.1-terra"
    assert settings.openai_interaction_model == "gpt-6-luna"
    assert "gpt-4.1-mini" not in {settings.model_for(op) for op in ("vision", "lessons", "interaction")}
    assert {op: settings.effort_for(op, settings.model_for(op)) for op in ("vision", "lessons", "interaction")} == {
        "vision": "low", "lessons": "medium", "interaction": "low"}


def test_openai_model_environment_overrides_still_work(monkeypatch) -> None:
    monkeypatch.setenv("OPENAI_VISION_MODEL", "vision-override")
    monkeypatch.setenv("OPENAI_LESSON_MODEL", "lesson-override")
    monkeypatch.setenv("OPENAI_INTERACTION_MODEL", "interaction-override")

    settings = Settings(_env_file=None)

    assert settings.openai_vision_model == "vision-override"
    assert settings.openai_lesson_model == "lesson-override"
    assert settings.openai_interaction_model == "interaction-override"
