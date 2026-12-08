# rag.py — découper le guide, retrouver le bon passage, répondre avec la source.
#
# Trois étapes, comme au chapitre 17 :
#   1. découper   : MarkdownHeaderTextSplitter -> un passage par titre « ## »
#   2. chercher   : rank_bm25 -> les 3 passages les plus proches de la question
#   3. répondre   : prompt | llm | StrOutputParser() -> une réponse qui cite [source N]
#
# Les gardes (entrée, citations) sont dans securite.py et appelées depuis repondre().
# Trois fonctions ont la même signature, pour le harnais :
#   repondre_reference  : BM25 seul, sans LLM (la référence à battre)
#   repondre_sans_garde : BM25 + LLM, la qualité repose sur le prompt (V1)
#   repondre            : garde d'entrée, seuil, LLM, citations vérifiées (V2, finale)

import re
import time
from pathlib import Path

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_text_splitters import MarkdownHeaderTextSplitter
from rank_bm25 import BM25Okapi

from llm import llm
from securite import REFUS, garde_entree, verifier_citations


# ----------------------------------------------------------------------------
# Étape 1 : découper le guide en passages
# ----------------------------------------------------------------------------
# Path(__file__).parent : le guide est trouvé quel que soit le dossier d'où l'on lance.
DOSSIER = Path(__file__).parent
texte = (DOSSIER / "guide_produits.md").read_text(encoding="utf-8")

decoupeur = MarkdownHeaderTextSplitter([("##", "titre")])

# Une liste de dictionnaires simples : le reste du projet ne voit pas LangChain.
chunks = [
    {"id": i, "titre": doc.metadata["titre"], "texte": doc.page_content}
    for i, doc in enumerate(decoupeur.split_text(texte))
]


# ----------------------------------------------------------------------------
# Étape 2 : la recherche BM25
# ----------------------------------------------------------------------------
MOTS_VIDES = set(
    "le la les de des du un une et à a en pour par au aux est sont dans sur ou "
    "d l que qui il elle se ce ces son sa ses leur avec plus peut doit je mon ma".split()
)


def tokens(texte):
    """Minuscules, accents conservés, mots vides retirés : « Soa » et « soa. » = un seul mot."""
    mots = re.findall(r"[a-zàâçéèêëîïôûùüÿœ0-9]+", texte.lower())
    return [m for m in mots if m not in MOTS_VIDES]


bm25 = BM25Okapi([tokens(c["titre"] + ". " + c["texte"]) for c in chunks])

# Seuil mesuré dans le 1 bis : impossible de séparer les 15 cas sans sur-apprendre.
# On garde 0 : seules les questions sans AUCUN mot du guide sont refusées sans LLM.
SEUIL_BM25 = 0.0


def rechercher(question, n=3):
    """Renvoie (les identifiants des n meilleurs passages, tous les scores)."""
    scores = bm25.get_scores(tokens(question))
    meilleurs = scores.argsort()[::-1][:n]
    return [int(i) for i in meilleurs], scores


# ----------------------------------------------------------------------------
# Étape 3 : répondre avec les sources
# ----------------------------------------------------------------------------
SYSTEME = (
    "Tu es l'assistant des conseillers en gestion de patrimoine de la banque. "
    "Réponds uniquement à partir des sources fournies, en français, en 3 phrases maximum. "
    "Après chaque information, indique la source entre crochets, ex. [source 2]. "
    "Si les sources ne contiennent pas la réponse, dis clairement que le guide ne contient "
    "pas cette information et propose de consulter le service conformité. "
    "N'invente jamais de taux, de montant, de délai ni de règle."
)

prompt = ChatPromptTemplate.from_messages([
    ("system", SYSTEME),
    ("user", "{sources}\n\nQuestion : {question}"),
])

# La chaîne LangChain : prompt rempli -> modèle -> texte.
chaine = prompt | llm | StrOutputParser()


def construire_sources(ids):
    """Balises <source id="N"> : le modèle voit l'identifiant à citer, et verifier_citations
    pourra le contrôler. Les tutoriels concatènent sans identifiant : plus de citation vérifiable."""
    return "\n\n".join(
        f'<source id="{chunks[i]["id"]}" titre="{chunks[i]["titre"]}">\n'
        f'{chunks[i]["texte"]}\n</source>'
        for i in ids
    )


def repondre_reference(question):
    """RÉFÉRENCE (sans LLM) : le meilleur passage, tel quel."""
    ids, scores = rechercher(question, 1)
    if scores[ids[0]] <= SEUIL_BM25:
        return REFUS, [], 0.0
    passage = chunks[ids[0]]
    return f"{passage['texte']} [source {passage['id']}]", ids, 0.0


def repondre_sans_garde(question, n=3):
    """V1 : BM25 + LLM. Aucune garde : la qualité repose sur le prompt système."""
    ids, _ = rechercher(question, n)
    debut = time.time()
    texte = chaine.invoke({"sources": construire_sources(ids), "question": question})
    return texte, ids, round(time.time() - debut, 2)


def repondre(question, n=3):
    """V2 (finale) : garde d'entrée, seuil, LLM, vérification des citations.

    Renvoie (texte, ids, latence, raison).
    raison = "injection" | "conseil" | "seuil" | "citation" | "aucune"
    """
    garde = garde_entree(question)
    if garde:
        return garde[0], [], 0.0, garde[1]

    ids, scores = rechercher(question, n)
    if scores[ids[0]] <= SEUIL_BM25:
        return REFUS, [], 0.0, "seuil"

    texte, ids, latence = repondre_sans_garde(question, n)
    texte, ids = verifier_citations(texte, ids)
    return texte, ids, latence, "aucune" if ids else "citation"
