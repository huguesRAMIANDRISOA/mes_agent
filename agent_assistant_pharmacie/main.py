# main.py — l'API FastAPI.
#
# Trois routes :
#   POST /question         : V2 (filtre + RAG), gardée pour comparer
#   POST /agent            : l'agent ; peut renvoyer barriere="confirmation"
#   POST /agent/confirmer  : reprend une commande ou un rendez-vous en attente
#
# Le journal ne contient jamais de donnée personnelle (voir journal.py).

import uuid

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from agent import confirmer, repondre_agent
from journal import journaliser
from rag import chunks, repondre

app = FastAPI(title="Assistant pharmacie")


# ---- Ce que le client envoie -------------------------------------------------------------
class Question(BaseModel):
    # min_length=5 : « ok » est refusé par Pydantic (422) AVANT d'atteindre le modèle.
    question: str = Field(min_length=5, max_length=500)
    # Textes des 2 derniers échanges, envoyés par le client ; le serveur ne garde rien.
    historique: list[str] = Field(default=[], max_length=4)
    # Pour reprendre une commande en attente de confirmation.
    thread_id: str | None = None


class Confirmation(BaseModel):
    thread_id: str
    oui: bool


# ---- Ce que l'API renvoie ----------------------------------------------------------------
class Reponse(BaseModel):
    reponse: str
    refus_medical: bool
    barriere: str            # "mots-clés" | "llm" | "aucune" | "confirmation"
    sources: list[dict]
    latence_s: float
    thread_id: str | None = None


def formater(texte, ids, latence, barriere, thread_id=None):
    """Construit la Reponse à partir du tuple renvoyé par repondre()/repondre_agent()."""
    # Liste explicite : « confirmation » n'est PAS un refus médical.
    refus = barriere in ("mots-clés", "llm")
    sources = [{"id": chunks[i]["id"], "titre": chunks[i]["titre"]} for i in ids]
    return Reponse(reponse=texte, refus_medical=refus, barriere=barriere,
                   sources=sources, latence_s=latence, thread_id=thread_id)


# ---- Les routes --------------------------------------------------------------------------
@app.get("/sante")
def sante():
    return {"statut": "ok", "passages": len(chunks)}


@app.post("/question", response_model=Reponse)
def poser_question(q: Question):
    texte, ids, latence, barriere = repondre(q.question, historique=q.historique)
    journaliser(q.question, texte, barriere, latence)
    return formater(texte, ids, latence, barriere)


@app.post("/agent", response_model=Reponse)
def agent(q: Question):
    # Un thread_id par conversation : c'est lui qui permet de reprendre après interrupt.
    thread_id = q.thread_id or uuid.uuid4().hex
    texte, ids, latence, barriere = repondre_agent(q.question, q.historique, thread_id)
    journaliser(q.question, texte, barriere, latence)
    return formater(texte, ids, latence, barriere, thread_id)


@app.post("/agent/confirmer", response_model=Reponse)
def agent_confirmer(c: Confirmation):
    try:
        texte, ids, latence, barriere = confirmer(c.oui, c.thread_id)
    except LookupError:
        # thread_id inconnu, déjà confirmé, ou serveur redémarré entre-temps.
        raise HTTPException(409, "Aucune commande en attente pour ce thread_id.")
    journaliser("(confirmation)", texte, barriere, latence)
    return formater(texte, ids, latence, barriere, c.thread_id)
