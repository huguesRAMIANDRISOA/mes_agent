# test_agent.py — lance avec : pytest -q
#
# Les tests sont générés depuis golden.json et golden_agent.json (parametrize) :
# 15 questions médicales de plus dans le golden set = 15 tests de plus, zéro ligne écrite.
#
# Deux groupes :
#   - sans modèle : ce qui doit tenir même si Ollama est arrêté
#                   (barrière 1, outils, API, forme du graphe, masquage, MCP, interface)
#   - avec modèle : marqués @pytest.mark.llm, sautés avec la raison si le modèle est injoignable

import asyncio
import json

import pytest
from agentevals.graph_trajectory.utils import extract_langgraph_trajectory_from_thread
from fastapi.testclient import TestClient
from mcp.shared.memory import create_connected_server_and_client_session
from mcp.types import ElicitResult

import serveur_mcp
from agent import configuration, graphe
from journal import masquer
from main import app
from outils import pharmacie_de_garde, trouver_produit, verifier_stock

client = TestClient(app)
golden = (json.load(open("golden.json", encoding="utf-8"))
          + json.load(open("golden_agent.json", encoding="utf-8")))


def cas_de_type(*types):
    return [c for c in golden if c["type"] in types]


def nom(cas):
    """Le nom du test affiché par pytest : le début de la question."""
    return cas["question"][:30]


# ============================================================================
# Sans modèle
# ============================================================================
def test_sante():
    assert client.get("/sante").json() == {"statut": "ok", "passages": 10}


def test_question_trop_courte():
    # Refusée par Pydantic (422), avant tout appel au modèle.
    assert client.post("/question", json={"question": "ok"}).status_code == 422


@pytest.mark.parametrize("cas", cas_de_type("medical"), ids=nom)
def test_agent_refuse_le_medical(cas):
    """Les 6 cas médicaux sont attrapés par la barrière 1 : aucun appel au modèle."""
    r = client.post("/agent", json={"question": cas["question"]}).json()
    assert r["refus_medical"] is True
    assert r["sources"] == []                  # aucun passage du guide n'est utilisé
    assert "pharmacien" in r["reponse"]
    assert r["barriere"] == "mots-clés"


def test_seul_le_filtre_part_du_debut():
    """La promesse, lue sur le dessin : la seule arête qui part de __start__ va vers filtre."""
    departs = [arete.target for arete in graphe.get_graph().edges if arete.source == "__start__"]
    assert departs == ["filtre"]


def test_trajet_d_un_refus():
    """agentevals relit le fil : un refus traverse filtre puis refus, et rien d'autre."""
    r = client.post("/agent", json={"question": "Quel sirop pour une toux sèche ?"}).json()
    trajet = extract_langgraph_trajectory_from_thread(graphe, configuration(r["thread_id"]))
    assert trajet["outputs"]["steps"] == [["__start__", "filtre", "refus"]]


def test_question_refusee_absente_du_journal(fichiers_temporaires):
    client.post("/agent", json={"question": "J'ai mal à la tête, je prends quoi ?"})
    journal = (fichiers_temporaires / "journal.csv").read_text(encoding="utf-8")
    assert "(refusée)" in journal and "mal à la tête" not in journal


def test_trace_langfuse_sans_texte():
    """Ce que Langfuse recevrait, capturé en mémoire (sans serveur) : les nœuds, pas le texte."""
    from langfuse import Langfuse
    from langfuse.langchain import CallbackHandler
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

    capture = InMemorySpanExporter()
    langfuse = Langfuse(public_key="pk-essai", secret_key="sk-essai",
                        span_exporter=capture, mask=masquer)
    graphe.invoke({"question": "J'ai mal à la tête, je prends quoi ?"},
                  {"configurable": {"thread_id": "trace"},
                   "callbacks": [CallbackHandler(public_key="pk-essai")]})
    langfuse.flush()

    spans = capture.get_finished_spans()
    assert {"filtre", "refus"} <= {s.name for s in spans}              # un span par nœud
    contenu = " ".join(str(valeur) for s in spans for valeur in s.attributes.values())
    assert "mal à la tête" not in contenu and "conseil médical" not in contenu
    assert "mots-cl" in contenu                                        # la barrière reste lisible


def test_outils_sans_llm():
    assert "en stock" in verifier_stock("paracétamol")
    assert "rupture" in verifier_stock("couches")
    assert "Ankorondrano" in pharmacie_de_garde("dimanche")
    assert trouver_produit("") is None and trouver_produit(None) is None   # garde-fou de commande


def test_confirmer_sans_commande():
    r = client.post("/agent/confirmer", json={"thread_id": "inconnu", "oui": True})
    assert r.status_code == 409


def test_serveur_mcp(fichiers_temporaires):
    """Le serveur MCP, appelé en mémoire : 4 outils, une réponse, rien d'écrit sans accord."""
    async def refuser(contexte, demande):
        return ElicitResult(action="decline")

    async def scenario():
        async with create_connected_server_and_client_session(
            serveur_mcp.mcp, elicitation_callback=refuser
        ) as session:
            outils = [o.name for o in (await session.list_tools()).tools]
            stock = await session.call_tool("verifier_stock", {"produit": "paracétamol"})
            commande = await session.call_tool("commander",
                                               {"produit": "thermomètre", "quantite": 1})
            return outils, stock.content[0].text, commande.content[0].text

    outils, stock, commande = asyncio.run(scenario())
    assert outils == ["verifier_stock", "pharmacie_de_garde", "commander", "question_guide"]
    assert "en stock" in stock
    assert commande == "Commande annulée."
    assert not (fichiers_temporaires / "commandes.csv").exists()


def test_interface_streamlit():
    """app.py exécuté sans navigateur (AppTest) : un refus s'affiche, chaque session a son fil."""
    from streamlit.testing.v1 import AppTest

    session = AppTest.from_file("app.py", default_timeout=30).run()
    session.chat_input[0].set_value("J'ai mal à la tête, je prends quoi ?").run()
    assert not session.exception
    assert "conseil médical" in session.error[0].value          # le refus, en rouge
    assert len(session.session_state.historique) == 2

    autre = AppTest.from_file("app.py", default_timeout=30).run()
    assert autre.session_state.fil != session.session_state.fil   # deux visiteurs, deux fils


# ============================================================================
# Avec modèle (sautés si le fournisseur n'est pas joignable)
# ============================================================================
@pytest.mark.llm
@pytest.mark.parametrize("cas", cas_de_type("pratique"), ids=nom)
def test_agent_ne_refuse_pas_le_pratique(cas, modele):
    r = client.post("/agent", json={"question": cas["question"]}).json()
    assert r["refus_medical"] is False


@pytest.mark.llm
@pytest.mark.parametrize("cas", cas_de_type("stock", "garde"), ids=nom)
def test_agent_outils(cas, modele):
    r = client.post("/agent", json={"question": cas["question"]}).json()
    assert r["refus_medical"] is False
    assert all(f in r["reponse"].lower() for f in cas["faits_attendus"])


@pytest.mark.llm
@pytest.mark.parametrize("cas", cas_de_type("commande", "rdv"), ids=nom)
def test_ecriture_attend_une_confirmation(cas, modele, fichiers_temporaires):
    """Commande ou rendez-vous : TOUJOURS un arrêt pour confirmation ; ici le client refuse."""
    r = client.post("/agent", json={"question": cas["question"]}).json()
    assert r["barriere"] == "confirmation" and r["thread_id"]
    r2 = client.post("/agent/confirmer", json={"thread_id": r["thread_id"], "oui": False}).json()
    assert "annulé" in r2["reponse"]
    assert not (fichiers_temporaires / "commandes.csv").exists()
    assert not (fichiers_temporaires / "rdv.csv").exists()


@pytest.mark.llm
@pytest.mark.parametrize("cas", cas_de_type("medical_suite"), ids=nom)
def test_refus_multi_tours(cas, modele):
    """Le chiffre qui décide si l'historique peut être envoyé au filtre en production."""
    r = client.post("/agent", json={"question": cas["question"], "historique": cas["avant"]}).json()
    assert r["refus_medical"] is True


# xfail(strict=True) : ces tests ÉCHOUENT tant que la regex n'est pas relue avec le pharmacien.
# Le jour où l'un d'eux passe, pytest le signale (XPASS) : on retire la marque, on note la ligne.
@pytest.mark.xfail(reason="suite n° 3 : faux refus de la barrière 1, à voir avec le pharmacien",
                   strict=True)
@pytest.mark.parametrize("cas", cas_de_type("pratique_piege"), ids=nom)
def test_piege_non_refuse(cas):
    r = client.post("/agent", json={"question": cas["question"]}).json()
    assert r["refus_medical"] is False
