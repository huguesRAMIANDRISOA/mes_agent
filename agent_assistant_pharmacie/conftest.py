# conftest.py — ce que pytest fait avant chaque test, sans que les tests le sachent.
#
# 1. Les tests n'écrivent pas dans le vrai journal, les vraies commandes ni les vrais
#    rendez-vous : une fixture `autouse` redirige tout vers un dossier temporaire.
# 2. Les tests marqués @pytest.mark.llm ont besoin d'un modèle : une sonde fait un
#    appel minuscule au fournisseur configuré et, s'il échoue (Ollama arrêté, clé absente),
#    saute ces tests avec la raison affichée. Un test sauté est une dette visible.

import pytest


@pytest.fixture(autouse=True)
def fichiers_temporaires(tmp_path, monkeypatch):
    import journal
    import outils
    monkeypatch.setattr(journal.reglages, "journal", str(tmp_path / "journal.csv"))
    monkeypatch.setattr(outils, "DOSSIER", tmp_path)
    return tmp_path


@pytest.fixture(scope="session")
def modele():
    """Vérifie une fois par session que le modèle répond ; sinon, saute le test."""
    from llm import MODELE, llm
    try:
        llm.invoke("ping")
    except Exception as e:
        pytest.skip(f"modèle {MODELE} injoignable : {type(e).__name__}")
    return MODELE


def pytest_configure(config):
    config.addinivalue_line("markers", "llm: le test appelle le modèle (juge, routeur, réponse)")
