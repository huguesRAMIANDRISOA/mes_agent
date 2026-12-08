# main.py — l'API FastAPI.
#
# Routes :
#   GET  /sante            : état, et si l'authentification est active
#   POST /question         : V2 du 1 bis (gardes + RAG), gardée pour comparer
#   POST /synthese         : la synthèse d'un dossier (jamais journalisée)
#   POST /agent            : V3, l'agent ; peut renvoyer raison="confirmation"
#   POST /agent/confirmer  : reprend une souscription en attente, avec le thread_id reçu
#
# Authentification (amélioration n° 5 du 1 bis) : une clé par conseiller dans l'en-tête
# X-API-Key, comparée en temps constant. Si CLES_API est vide : mode développement.

import secrets
import uuid

from fastapi import Depends, FastAPI, HTTPException, Security
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, Field

from agent import confirmer, repondre_agent
from config import reglages
from journal import journaliser
from rag import chunks, repondre
from synthese import Dossier, Synthese, synthetiser

app = FastAPI(title="Assistant patrimoine")


# ---- Authentification -------------------------------------------------------------------
CLES = {c.strip() for c in reglages.cles_api.split(",") if c.strip()}
entete_cle = APIKeyHeader(name="X-API-Key", auto_error=False)


def verifier_cle(cle: str = Security(entete_cle)):
    """Dépendance FastAPI : 401 si la clé est absente ou inconnue (quand des clés sont configurées)."""
    if not CLES:
        return "dev"
    # compare_digest : en temps constant, pour qu'on ne devine pas la clé lettre par lettre.
    if cle is None or not any(secrets.compare_digest(cle, c) for c in CLES):
        raise HTTPException(status_code=401, detail="Clé d'API absente ou invalide")
    return cle


# ---- Ce que le client envoie -------------------------------------------------------------
class Question(BaseModel):
    question: str = Field(min_length=5, max_length=500)
    dossier: Dossier | None = None                         # pour synthese et souscription
    reference_dossier: str | None = Field(default=None, max_length=20)
    thread_id: str | None = None                           # pour reprendre après interrupt


class Confirmation(BaseModel):
    thread_id: str
    oui: bool


# ---- Ce que l'API renvoie ----------------------------------------------------------------
class Reponse(BaseModel):
    reponse: str
    raison: str
    sources: list[dict]
    latence_s: float
    thread_id: str | None = None


def formater(texte, ids, latence, raison, thread_id=None):
    sources = [{"id": chunks[i]["id"], "titre": chunks[i]["titre"]} for i in ids]
    return Reponse(reponse=texte, raison=raison, sources=sources,
                   latence_s=latence, thread_id=thread_id)


# ---- Les routes --------------------------------------------------------------------------
@app.get("/sante")
def sante():
    return {"statut": "ok", "passages": len(chunks), "authentification": bool(CLES)}


@app.post("/question", response_model=Reponse, dependencies=[Depends(verifier_cle)])
def poser_question(q: Question):
    texte, ids, latence, raison = repondre(q.question)
    journaliser(q.question, texte, raison, latence)
    return formater(texte, ids, latence, raison)


@app.post("/synthese", response_model=Synthese, dependencies=[Depends(verifier_cle)])
def faire_synthese(dossier: Dossier):
    # Pas de journal : un dossier client est une donnée personnelle.
    try:
        return synthetiser(dossier)
    except ValueError as e:
        # Synthèse écartée par verifier_synthese : l'API le dit, au lieu de planter.
        raise HTTPException(status_code=422, detail=str(e))


@app.post("/agent", response_model=Reponse, dependencies=[Depends(verifier_cle)])
def agent(q: Question):
    thread_id = q.thread_id or uuid.uuid4().hex
    dossier = None
    if q.dossier:
        dossier = {**q.dossier.model_dump(), "reference": q.reference_dossier}

    texte, ids, latence, raison = repondre_agent(q.question, dossier, thread_id)

    # Si un dossier a été envoyé, la réponse peut le décrire : on ne journalise pas son texte.
    texte_journal = "(synthèse)" if q.dossier and raison == "aucune" else texte
    journaliser(q.question, texte_journal, raison, latence)
    return formater(texte, ids, latence, raison, thread_id)


@app.post("/agent/confirmer", response_model=Reponse, dependencies=[Depends(verifier_cle)])
def agent_confirmer(c: Confirmation):
    texte, ids, latence, raison = confirmer(c.oui, c.thread_id)
    journaliser("(confirmation)", texte, raison, latence)
    return formater(texte, ids, latence, raison, c.thread_id)
