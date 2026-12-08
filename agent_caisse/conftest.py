# conftest.py — ce que pytest fait avant chaque test, sans que les tests le sachent.
#
#   1. Chaque test travaille sur une base SQLite vide, dans un dossier temporaire :
#      les tests ne touchent jamais au vrai cahier de caisse.
#   2. `faux_routeur` remplace le routeur par une réponse fixe : on teste le CODE
#      (contrôles, pause, écriture) sans dépendre d'un modèle.
#   3. Les tests marqués @pytest.mark.llm ont besoin d'un modèle : une sonde fait un appel
#      minuscule et, s'il échoue (Ollama arrêté, clé absente), saute ces tests en le disant.
import pytest


@pytest.fixture(autouse=True)
def base_temporaire(tmp_path, monkeypatch):
    from config import reglages
    monkeypatch.setattr(reglages, "base", str(tmp_path / "test.db"))
    return tmp_path


@pytest.fixture
def faux_routeur(monkeypatch):
    """Renvoie une fonction : faux_routeur(intention="vente", montant=95000, ...)."""
    import agent

    class Fixe:
        def __init__(self, routage):
            self.routage = routage

        def invoke(self, entree):
            return self.routage

    def installer(**champs):
        monkeypatch.setattr(agent, "routeur", Fixe(agent.Routage(**champs)))

    return installer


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
    config.addinivalue_line("markers", "llm: le test appelle le modèle (le routeur)")
