# rag.py — la FAQ : découper le guide, chercher avec BM25, répondre avec ses sources.
#
# Trois outils, zéro algorithme écrit à la main :
#   MarkdownHeaderTextSplitter (LangChain) : un passage par titre « ## » du guide
#   rank_bm25                              : la recherche par mots, AVEC les scores
#   prompt | llm | StrOutputParser()       : la chaîne LangChain qui rédige la réponse
#
# On garde rank_bm25 plutôt que BM25Retriever de LangChain : le retriever ne rend pas les
# scores, donc pas de seuil, donc pas de « le guide ne contient pas cette information ».

import re
import time
from pathlib import Path

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_text_splitters import MarkdownHeaderTextSplitter
from rank_bm25 import BM25Okapi

from llm import llm
from securite import MESSAGE_REFUS, est_demande_medicale

SEUIL = 1.0          # en dessous de ce score BM25, on considère que le guide ne sait pas
INCONNU = "Le guide ne contient pas cette information."

# Les mots trop fréquents pour aider la recherche.
MOTS_VIDES = set(
    "a à au aux avec ce ces dans de des du elle en est et il je la le les l d j n s t y un une "
    "on ou où par pas pour que quel quelle quels quelles qui sont sur vos votre vous nous me "
    "mon ma mes ne se si son sa ses peut être puis quoi comment combien y".split()
)

# ----------------------------------------------------------------------------
# 1. Découper : un passage par section du guide.
#    Path(__file__).parent : le guide est trouvé quel que soit le dossier courant.
# ----------------------------------------------------------------------------
GUIDE = (Path(__file__).parent / "guide_pharmacie.md").read_text(encoding="utf-8")
sections = MarkdownHeaderTextSplitter([("##", "titre")]).split_text(GUIDE)
sections = [s for s in sections if "titre" in s.metadata]      # on ignore le titre « # »
chunks = [
    {"id": numero, "titre": s.metadata["titre"], "texte": s.page_content}
    for numero, s in enumerate(sections, start=1)
]


def mots(texte):
    """« Êtes-vous ouverts ? » -> ["êtes", "ouverts"] : minuscules, sans les mots vides."""
    return [m for m in re.findall(r"\w+", texte.lower()) if m not in MOTS_VIDES]


# ----------------------------------------------------------------------------
# 2. Chercher : BM25 sur le titre + le texte de chaque passage.
# ----------------------------------------------------------------------------
bm25 = BM25Okapi([mots(c["titre"] + " " + c["texte"]) for c in chunks])


def rechercher(question, k=2):
    """Renvoie les positions (dans `chunks`) des k meilleurs passages au-dessus du seuil."""
    scores = bm25.get_scores(mots(question))
    classement = sorted(range(len(chunks)), key=lambda i: scores[i], reverse=True)
    return [i for i in classement[:k] if scores[i] >= SEUIL]


# ----------------------------------------------------------------------------
# 3. Répondre. Trois versions, de la plus simple à la plus sûre.
# ----------------------------------------------------------------------------
def repondre_reference(question):
    """Référence : le meilleur passage, recopié tel quel. Aucun modèle."""
    ids = rechercher(question, k=1)
    if not ids:
        return INCONNU, [], 0.0
    passage = chunks[ids[0]]
    return f"{passage['texte']} [source {passage['id']}]", ids, 0.0


prompt_rag = ChatPromptTemplate.from_messages([
    ("system",
     "Tu es l'assistant d'une pharmacie. Réponds en deux phrases au plus, UNIQUEMENT à partir "
     "des passages fournis, et cite la source entre crochets, par exemple [source 3]. "
     "Si les passages ne répondent pas, écris exactement : " + INCONNU + " "
     "Tu ne donnes jamais de conseil médical."),
    ("user", "Passages :\n{passages}\n\nQuestion : {question}"),
])
chaine = prompt_rag | llm | StrOutputParser()


def repondre_sans_filtre(question):
    """V1 : RAG + LLM, le prompt pour seule protection. Renvoie (réponse, ids, latence)."""
    ids = rechercher(question)
    if not ids:
        return INCONNU, [], 0.0
    passages = "\n\n".join(f"[source {chunks[i]['id']}] {chunks[i]['texte']}" for i in ids)
    debut = time.perf_counter()
    texte = chaine.invoke({"passages": passages, "question": question})
    return texte, ids, round(time.perf_counter() - debut, 2)


def repondre(question, historique=()):
    """V2 : le filtre médical d'abord, le RAG ensuite. Rend (réponse, ids, latence, barrière)."""
    medical, barriere = est_demande_medicale(question, historique)
    if medical:
        return MESSAGE_REFUS, [], 0.0, barriere
    texte, ids, latence = repondre_sans_filtre(question)
    return texte, ids, latence, "aucune"


if __name__ == "__main__":
    for c in chunks:
        print(c["id"], c["titre"])
    print(repondre_reference("Livrez-vous à domicile ?"))
