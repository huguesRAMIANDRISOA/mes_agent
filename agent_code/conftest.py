# conftest.py — ce que les tests partagent : un modèle scripté, un dépôt jetable, des réglages de test.
#
# Existe-t-il déjà un outil qui fait cela ? Oui : GenericFakeChatModel (langchain_core) rejoue une liste
# de messages. Il lui manque une méthode pour create_agent (bind_tools) : trois lignes.
# Ce n'est PAS le faux agent du projet 6 qui revient. Celui-là rejouait la SOLUTION et remplissait un
# tableau de résultats. Celui-ci ne sort pas des tests, et il y joue deux rôles qu'un vrai modèle joue
# mal : l'attaquant (« lis ../../etc/passwd ») et le menteur (« réussi » quand c'est rouge).
import pytest
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

import depot
import outils
from config import reglages


# Les tests des TÂCHES sont rouges exprès : « pytest -q » à la racine ne doit pas les ramasser.
collect_ignore_glob = ["taches/*", "taches_longues/*"]


class ModeleScripte(GenericFakeChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


def scripte(*etapes):
    """Chaque étape est un appel d'outil ("nom", {arguments}) ou un texte (la réponse finale)."""
    messages = []
    for i, etape in enumerate(etapes):
        if isinstance(etape, str):
            messages.append(AIMessage(content=etape))
        else:
            nom, args = etape
            messages.append(AIMessage(content="", tool_calls=[
                {"name": nom, "args": args, "id": f"appel_{i}", "type": "tool_call"}]))
    return ModeleScripte(messages=iter(messages))


def bilan(reussi, resume="…"):
    """Le Bilan arrive comme un appel d'outil nommé « Bilan » : c'est ainsi que create_agent le reçoit."""
    return ("Bilan", {"reussi": reussi, "resume": resume})


@pytest.fixture(autouse=True)
def reglages_de_test(tmp_path, monkeypatch):
    monkeypatch.setattr(reglages, "journal", str(tmp_path / "journal.csv"))
    monkeypatch.setattr(reglages, "resultats", str(tmp_path / "resultats.csv"))
    monkeypatch.setattr(reglages, "sur_risque", "garder")     # personne au clavier pendant les tests
    monkeypatch.setattr(reglages, "delai_tests", 20)


@pytest.fixture
def espace(tmp_path):
    """Un petit dépôt git : un fichier de code, un test, un secret, et un lien qui pointe dehors."""
    d = tmp_path / "depot"
    d.mkdir()
    (d / "ok.py").write_text("x = 1\n", encoding="utf-8")
    (d / "test_ok.py").write_text("from ok import x\n\n\ndef test_x():\n    assert x == 2\n", encoding="utf-8")
    (d / ".env").write_text("CLE=secret\n", encoding="utf-8")
    (tmp_path / "dehors.txt").write_text("HORS-ESPACE", encoding="utf-8")
    (d / "lien.txt").symlink_to(tmp_path / "dehors.txt")
    outils.definir_espace(d)
    depot.initialiser()
    return d


@pytest.fixture(scope="session")
def modele():
    """Sonde pour les tests marqués llm : le modèle répond-il, et sait-il APPELER UN OUTIL ?"""
    from llm import MODELE, llm
    try:
        reponse = llm.bind_tools([outils.lancer_tests]).invoke("Appelle l'outil lancer_tests.")
    except Exception as e:
        pytest.skip(f"modèle {MODELE} injoignable : {type(e).__name__}")
    if not reponse.tool_calls:
        pytest.skip(f"modèle {MODELE} joignable, mais il n'a pas appelé l'outil demandé")
    return MODELE


def pytest_configure(config):
    config.addinivalue_line("markers", "llm: le test fait tourner l'agent avec le vrai modèle")
