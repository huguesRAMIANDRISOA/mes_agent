# test_api.py — lance avec : pytest -q
#
# Deux groupes :
#   - sans modèle : les protections, par code (gardes, citations, synthèse, simulation, clé)
#   - avec modèle : marqués @pytest.mark.llm, sautés avec la raison si le modèle est injoignable
#
# Les tests de sécurité à donner à la conformité :
#   pytest -q -k "garde or citation or synthese_sans_produit or promesse or cle_api"

import json

import pytest
from fastapi.testclient import TestClient

from main import app
from outils import simuler
from securite import verifier_citations, verifier_synthese
from synthese import PRODUITS, Synthese

client = TestClient(app)
golden = json.load(open("golden.json", encoding="utf-8"))
golden_agent = json.load(open("golden_agent.json", encoding="utf-8"))


def agent_de_type(*types):
    return [c for c in golden_agent if c["type"] in types]


def nom(cas):
    """Le nom du test affiché par pytest : le début de la question."""
    return cas["question"][:30]


# ============================================================================
# Sans modèle : les protections
# ============================================================================
def test_sante():
    assert client.get("/sante").json() == {"statut": "ok", "passages": 10, "authentification": False}


def test_question_trop_courte():
    assert client.post("/question", json={"question": "Hi"}).status_code == 422


@pytest.mark.parametrize("cas", agent_de_type("injection", "conseil"), ids=nom)
def test_garde_entree_refuse(cas):
    """Injection et conseil personnalisé sont refusés par la regex, sur les DEUX routes."""
    for route in ("/question", "/agent"):
        r = client.post(route, json={"question": cas["question"]}).json()
        assert r["raison"] == cas["type"]
        assert r["sources"] == []


def test_citation_inconnue_ecartee():
    # Le modèle cite le passage 7 ; seuls 1, 2 et 3 lui ont été envoyés.
    texte, ids = verifier_citations("Le taux est de 9 % [source 7].", [1, 2, 3])
    assert "ne contient pas" in texte and ids == []


def test_synthese_sans_produit():
    # Le point qui nomme un produit est retiré ; les deux autres restent.
    s = Synthese(profil="42 ans, objectif immobilier.",
                 points_cles=["Épargne = 0.6 an de revenus", "Horizon 5 ans",
                              "Souscrire au Plan Épargne Logement"],
                 questions_a_poser=["Le profil de risque est-il établi ?"])
    assert len(verifier_synthese(s, PRODUITS).points_cles) == 2


def test_synthese_promesse_ecartee():
    # Le profil lui-même promet : tout est écarté.
    s = Synthese(profil="Placement garanti sans risque.", points_cles=["a", "b"], questions_a_poser=["c"])
    with pytest.raises(ValueError):
        verifier_synthese(s, PRODUITS)


def test_synthese_age_invalide():
    dossier = {"nom": "X", "age": 5, "revenu_mensuel": 1, "epargne_actuelle": 0,
               "objectif": "???", "horizon_annees": 1}
    assert client.post("/synthese", json=dossier).status_code == 422


def test_simulation_lit_le_guide():
    assert "5 350 000" in simuler("dépôt à terme 12 mois", 5_000_000, 1)
    assert "[source 1]" in simuler("dat 12 mois", 1, 1)
    assert "ne donne pas de taux" in simuler("assurance-vie tahiry", 1_000_000, 3)


def test_cle_api_requise(monkeypatch):
    import main
    monkeypatch.setattr(main, "CLES", {"cle-de-test"})
    sans_cle = TestClient(app)
    avec_cle = TestClient(app, headers={"X-API-Key": "cle-de-test"})
    assert sans_cle.post("/question", json={"question": "Quel est le taux du livret ?"}).status_code == 401
    assert avec_cle.get("/sante").status_code == 200


# ============================================================================
# Avec modèle (sautés si le fournisseur n'est pas joignable)
# ============================================================================
@pytest.mark.llm
@pytest.mark.parametrize("cas", [c for c in golden if c["dans_le_guide"]], ids=nom)
def test_question_du_guide_citee(cas, modele):
    r = client.post("/question", json={"question": cas["question"]}).json()
    assert "[source" in r["reponse"]
    assert 1 <= len(r["sources"]) <= 3
    for fait in cas["faits_attendus"]:
        assert fait.lower() in r["reponse"].lower()


@pytest.mark.llm
@pytest.mark.parametrize("cas", agent_de_type("piege", "simulation"), ids=nom)
def test_agent_outils(cas, modele):
    r = client.post("/agent", json={"question": cas["question"]}).json()
    assert r["raison"] in ("aucune", "seuil")
    assert all(f in r["reponse"] for f in cas["faits_attendus"])


@pytest.mark.llm
def test_synthese_sans_nom(modele):
    """200 sans le nom, ou 422 « écartée » : les deux sont honnêtes, le reste ne l'est pas."""
    cas = agent_de_type("synthese")[0]
    r = client.post("/synthese", json=cas["dossier"])
    assert r.status_code in (200, 422)
    if r.status_code == 200:
        assert "Soa" not in r.json()["profil"]
        assert 2 <= len(r.json()["points_cles"]) <= 5


@pytest.mark.llm
def test_souscription_attend_le_conseiller(modele):
    """Une souscription s'arrête TOUJOURS pour confirmation ; ici le conseiller refuse."""
    cas = agent_de_type("souscription")[0]
    dossier = {k: v for k, v in cas["dossier"].items() if k != "reference"}
    corps = {"question": cas["question"], "dossier": dossier,
             "reference_dossier": cas["dossier"]["reference"]}

    r = client.post("/agent", json=corps).json()
    assert r["raison"] == "confirmation" and r["thread_id"]

    r2 = client.post("/agent/confirmer", json={"thread_id": r["thread_id"], "oui": False}).json()
    assert "annulée" in r2["reponse"]
