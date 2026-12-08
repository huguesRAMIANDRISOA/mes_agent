# llm_classifieur.py — le GRAND modèle avec un prompt, en sortie structurée.
#
# Dans le projet 5, le modèle devait répondre « UN SEUL mot » et on nettoyait le texte
# (strip, lower, point final) ; une réponse hors liste devenait « question » en silence.
# Ici, with_structured_output impose le schéma : la catégorie est un Literal, le modèle
# ne peut pas répondre autre chose. Et le modèle peut dire « autre » (spam, remerciement) :
# la 4e catégorie que le petit modèle ne connaît pas (amélioration n° 6 du projet 5).
#
# Les tokens sont les VRAIS (usage_metadata du message), pas « 4 caractères par token ».

import time
from typing import Literal

from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field

from llm import llm

SYSTEME = (
    "Tu tries les messages reçus par le service client d'un vendeur d'équipements. "
    "Catégories : reclamation (le client est mécontent, signale un problème ou un retard), "
    "question (le client demande une information), "
    "devis (le client demande un prix ou une proposition), "
    "autre (spam, remerciement, message sans demande)."
)


class Tri(BaseModel):
    # Literal : le modèle est OBLIGÉ de choisir dans la liste. Plus de parsing, plus de « hors liste ».
    categorie: Literal["reclamation", "question", "devis", "autre"] = Field(
        description="La catégorie du message"
    )


prompt = ChatPromptTemplate.from_messages([("system", SYSTEME), ("user", "{texte}")])

# Deux chaînes sur le même prompt :
#   chaine_tri    : renvoie un objet Tri (la catégorie, garantie dans la liste)
#   chaine_tokens : renvoie le message brut, pour lire usage_metadata (les vrais tokens)
chaine_tri = prompt | llm.with_structured_output(Tri)
chaine_tokens = prompt | llm


def classer_llm(texte):
    """Renvoie (catégorie, latence en s, (tokens entrée, tokens sortie)).

    Les tokens sont lus sur un second appel « brut » quand le fournisseur ne les expose pas
    sur la sortie structurée ; en évaluation on accepte ce coût, pas en production (voir agent.py).
    """
    debut = time.time()
    tri = chaine_tri.invoke({"texte": texte})
    latence = round(time.time() - debut, 2)
    return tri.categorie, latence, compter_tokens(texte)


def compter_tokens(texte):
    """Les vrais tokens d'un appel sur ce texte : (entrée, sortie). (0, 0) si le fournisseur ne les donne pas."""
    msg = chaine_tokens.invoke({"texte": texte})
    usage = getattr(msg, "usage_metadata", None) or {}
    return usage.get("input_tokens", 0), usage.get("output_tokens", 0)


if __name__ == "__main__":
    print(classer_llm("Bonjour, mon climatiseur ne refroidit plus, j'attends depuis 10 jours !"))
