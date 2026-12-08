# main.py — l'API FastAPI.
#
#   GET  /sante
#   POST /trier            : methode = "petit" (défaut) | "llm" | "cascade" (l'agent)
#   POST /trier/confirmer  : quand la cascade attend qu'un humain tranche
#
# Le journal ne contient jamais le texte d'un message (voir journal.py) : il sert à suivre
# la part de messages « à vérifier » jour après jour, le signal de dérive du chapitre 21.5.

import uuid
from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel, Field

from agent import confirmer, trier_agent
from config import reglages
from journal import journaliser
from llm_classifieur import classer_llm
from petit_modele import classer_petit_modele

app = FastAPI(title="Tri des messages du service client")


class Message(BaseModel):
    # min_length=5 : « ok » est refusé par Pydantic (422) avant tout modèle.
    texte: str = Field(min_length=5, max_length=2000)
    methode: Literal["petit", "llm", "cascade"] = "petit"


class Choix(BaseModel):
    thread_id: str
    categorie: Literal["reclamation", "question", "devis", "autre"]


class Tri(BaseModel):
    categorie: str | None          # None : la cascade attend un humain
    methode: str
    confiance: float | None = None
    a_verifier: bool = False       # True : un humain doit (ou a dû) relire
    detail: str = ""               # le ticket créé, ou la question posée à l'humain
    thread_id: str | None = None


@app.get("/sante")
def sante():
    return {"statut": "ok", "seuil_confiance": reglages.seuil_confiance}


@app.post("/trier", response_model=Tri)
def trier(m: Message):
    if m.methode == "petit":
        categorie, confiance = classer_petit_modele(m.texte)
        a_verifier = confiance < reglages.seuil_confiance
        journaliser(m.texte, categorie, "petit", confiance, a_verifier)
        return Tri(categorie=categorie, methode="petit", confiance=confiance, a_verifier=a_verifier)

    if m.methode == "llm":
        categorie, _, _ = classer_llm(m.texte)
        journaliser(m.texte, categorie, "llm", None, False)
        return Tri(categorie=categorie, methode="llm")

    # La cascade : le graphe décide qui appeler, et s'arrête si les deux modèles ne sont pas d'accord.
    thread_id = uuid.uuid4().hex
    categorie, methode, a_verifier, detail = trier_agent(m.texte, thread_id)
    journaliser(m.texte, categorie, methode, None, a_verifier)
    return Tri(categorie=categorie, methode=methode, a_verifier=a_verifier,
               detail=detail, thread_id=thread_id)


@app.post("/trier/confirmer", response_model=Tri)
def trier_confirmer(c: Choix):
    categorie, methode, a_verifier, detail = confirmer(c.categorie, c.thread_id)
    journaliser("(confirmation)", categorie, methode, None, a_verifier)
    return Tri(categorie=categorie, methode=methode, a_verifier=a_verifier,
               detail=detail, thread_id=c.thread_id)
