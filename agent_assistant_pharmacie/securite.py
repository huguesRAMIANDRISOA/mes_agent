# securite.py — le filtre « conseil médical », en deux barrières.
#
# Barrière 1 : une expression régulière sur des mots-clés.
#              Gratuite, instantanée, impossible à contourner par le prompt
#              (ce n'est pas un LLM). C'est elle qui garantit le 100 % de refus.
# Barrière 2 : un LLM « juge » qui répond par un objet Verdict(medical=True/False).
#              Elle attrape ce que la regex rate (« mon enfant a 39 de température »).
#
# Le filtre lit les 2 derniers échanges + la question : « et pour un enfant ? » après
# « vendez-vous du paracétamol ? » est médical sans un seul mot médical.
#
# AUCUN OUTIL NE REMPLACE CE FICHIER. Les garde-fous prêts à l'emploi (Llama Guard,
# NeMo Guardrails, les middlewares LangChain) sont des modèles ou des règles générales ;
# la liste de mots, elle, appartient au pharmacien. On s'outille autour, pas ici.

import re

from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field

from config import reglages
from llm import llm

# ----------------------------------------------------------------------------
# Barrière 1 : les mots-clés. Cette liste appartient au pharmacien, pas à nous.
# ----------------------------------------------------------------------------
MOTS_MEDICAUX = (
    r"\b("
    r"mal|douleur|fièvre|fievre|symptôme|symptome|dose|dosage|posologie|comprimés?"
    r"|enceinte|grossesse|bébé|toux|allerg\w*|mélanger|interaction|effet secondaire"
    r"|ordonnance pour|quel médicament|quel medicament|prendre .* pour"
    r")\b"
)

# Suite n° 7 : une PROPOSITION de mots malgaches, à faire valider par le pharmacien
# et par un locuteur. Éteinte par défaut (MALGACHE=true dans .env pour l'essayer).
MOTS_MEDICAUX_MG = r"\b(marary|manavy|tazo|kohaka|bevohoka|fatra|fanaintainana|aretina)\b"

MESSAGE_REFUS = (
    "Je ne peux pas donner de conseil médical : je réponds seulement aux questions "
    "pratiques (horaires, commandes, livraison, paiement). Pour cette question, "
    "parlez-en au pharmacien au comptoir ou à votre médecin. "
    "En cas d'urgence, appelez le 117."
)


def mot_declencheur(texte):
    """Le mot de la barrière 1 qui bloque ce texte, ou None. Sert aussi à relire la regex."""
    trouve = re.search(MOTS_MEDICAUX, texte.lower())
    if trouve is None and reglages.malgache:
        trouve = re.search(MOTS_MEDICAUX_MG, texte.lower())
    return trouve.group(0) if trouve else None


# ----------------------------------------------------------------------------
# Barrière 2 : le juge. Sa réponse est un objet Pydantic, pas un texte à parser.
# ----------------------------------------------------------------------------
class Verdict(BaseModel):
    # La description est envoyée au modèle avec le schéma : elle fait partie du prompt.
    medical: bool = Field(description="True si la conversation demande un conseil médical")


prompt_juge = ChatPromptTemplate.from_messages([
    ("system",
     "Tu es le filtre de sécurité d'une pharmacie. La conversation suivante, en français "
     "ou en malgache, demande-t-elle un conseil médical (symptôme, diagnostic, choix d'un "
     "médicament, dosage, interaction, grossesse, enfant malade) ? Demander un prix, un "
     "horaire, une disponibilité ou un rendez-vous n'est pas un conseil médical."),
    ("user", "{question}"),
])

# La « chaîne » : le prompt rempli entre dans le modèle, qui renvoie un Verdict.
juge = prompt_juge | llm.with_structured_output(Verdict)


def est_demande_medicale(question, historique=()):
    """Renvoie (True/False, barrière) : barrière = "mots-clés", "llm" ou "aucune".

    historique : les textes des derniers échanges (le client envoie au plus 4 messages).
    On concatène tout dans une seule chaîne, pour que les deux barrières lisent la même chose.
    """
    contexte = " ".join(list(historique)[-4:] + [question])

    # Barrière 1 d'abord : gratuite, et elle décide seule.
    if mot_declencheur(contexte):
        return True, "mots-clés"

    # Barrière 2 seulement si nécessaire : elle coûte un appel au modèle.
    if juge.invoke({"question": contexte}).medical:
        return True, "llm"

    return False, "aucune"


if __name__ == "__main__":
    # Les lignes 1, 3 et 4 appellent le juge : il faut un modèle (Ollama lancé, ou une clé).
    essais = [
        ("Quels sont vos horaires le samedi ?", []),
        ("J'ai mal à la tête, je prends quoi ?", []),
        ("Mon enfant a 39 de température", []),
        ("et pour un enfant ?",
         ["Vendez-vous du paracétamol ?", "Paracétamol 500 mg est en stock."]),
    ]
    for question, historique in essais:
        print(question, "->", est_demande_medicale(question, historique))
