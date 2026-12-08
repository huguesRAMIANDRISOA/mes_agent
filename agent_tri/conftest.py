# conftest.py — ce que pytest fait avant chaque test, sans que les tests le sachent.
#
# 1. Les tests n'écrivent ni dans le vrai journal ni dans les vrais tickets (dossier temporaire).
# 2. Les tests marqués @pytest.mark.llm ont besoin d'un modèle : une sonde fait un appel
#    minuscule au fournisseur configuré et, s'il échoue, saute ces tests avec la raison.

import pytest


@pytest.fixture(autouse=True)
def fichiers_temporaires(tmp_path, monkeypatch):
    import journal
    import outils
    monkeypatch.setattr(journal.reglages, "journal", str(tmp_path / "journal.csv"))
    monkeypatch.setattr(outils, "DOSSIER", tmp_path)


@pytest.fixture(scope="session")
def modele():
    from llm import MODELE, llm
    try:
        llm.invoke("ping")
    except Exception as e:
        pytest.skip(f"modèle {MODELE} injoignable : {type(e).__name__}")
    return MODELE


def pytest_configure(config):
    config.addinivalue_line("markers", "llm: le test appelle le modèle")
