import pytest


@pytest.fixture(autouse=True)
def default_demo_theme(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEMO_THEME", "bungeoppang")
