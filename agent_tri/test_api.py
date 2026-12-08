# test_api.py — lance avec : pytest -q
#
# Les tests du petit modèle sont GÉNÉRÉS depuis le jeu de test (parametrize) : les mêmes
# 49 messages que le harnais. Un échec affiche le message fautif.
# Les tests qui appellent le LLM sont marqués `llm` : sautés avec la raison sans modèle.

import pytest
from fastapi.testclient import TestClient

from config import reglages
from main import app
from petit_modele import charger, classer_petit_modele

client = TestClient(app)

X_train, X_test, y_train, y_test = charger()
CAS_TEST = list(zip(X_test, y_test))


def nom(cas):
    return cas[0][:30]


# ============================================================================
# Sans modèle
# ============================================================================
def test_sante():
    assert client.get("/sante").json()["statut"] == "ok"


def test_message_trop_court():
    assert client.post("/trier", json={"texte": "ok"}).status_code == 422


@pytest.mark.parametrize("cas", CAS_TEST, ids=nom)
def test_petit_modele_sur_le_jeu_de_test(cas):
    """Un test par message de test : le petit modèle doit retrouver l'étiquette."""
    texte, attendu = cas
    r = client.post("/trier", json={"texte": texte}).json()
    assert r["categorie"] == attendu
    assert r["a_verifier"] is (r["confiance"] < reglages.seuil_confiance)


def test_cascade_sans_llm_quand_le_petit_est_confiant():
    """Un message confiant va directement au ticket : le LLM n'est pas appelé, donc testable partout."""
    texte = "Je souhaite un devis pour 3 onduleurs pour notre bureau de Toamasina."
    assert classer_petit_modele(texte)[1] >= reglages.seuil_confiance     # l'hypothèse du test
    r = client.post("/trier", json={"texte": texte, "methode": "cascade"}).json()
    assert r["categorie"] == "devis" and r["methode"] == "petit modèle"
    assert "Ticket" in r["detail"] and "commercial" in r["detail"]


def test_reclamation_va_au_sav_en_priorite_haute():
    texte = "Mon climatiseur livré il y a une semaine ne fonctionne plus, c'est inadmissible."
    r = client.post("/trier", json={"texte": texte, "methode": "cascade"}).json()
    assert r["categorie"] == "reclamation" and "SAV" in r["detail"] and "haute" in r["detail"]


# ============================================================================
# Avec modèle
# ============================================================================
@pytest.mark.llm
def test_llm_categorie_dans_la_liste(modele):
    r = client.post("/trier", json={"texte": "Mon climatiseur est en panne, je veux un remboursement.",
                                    "methode": "llm"}).json()
    assert r["categorie"] in ["reclamation", "question", "devis", "autre"]


@pytest.mark.llm
def test_cascade_appelle_le_llm_quand_le_petit_hesite(modele):
    """« Livrez-vous à Mahajanga ? » : confiance 0.41. Le LLM tranche, ou l'humain si désaccord."""
    texte = "Livrez-vous à Mahajanga ?"
    assert classer_petit_modele(texte)[1] < reglages.seuil_confiance
    r = client.post("/trier", json={"texte": texte, "methode": "cascade"}).json()
    assert r["methode"] in ("cascade", "humain ?")
    if r["methode"] == "humain ?":
        r2 = client.post("/trier/confirmer", json={"thread_id": r["thread_id"], "categorie": "question"}).json()
        assert r2["methode"] == "humain" and "Ticket" in r2["detail"]
