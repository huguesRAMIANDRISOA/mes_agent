# faq_react.py — suite n° 5 : un petit agent ReAct À L'INTÉRIEUR du nœud faq. EXPÉRIENCE.
#
# create_agent (LangChain 1.x) donne au modèle un outil et le laisse boucler : chercher, lire,
# reformuler, chercher encore. On l'avait écarté AUTOUR de la pharmacie ; ici il n'a qu'un
# outil (chercher dans le guide), il est derrière le filtre et le routeur, et un middleware
# borne la boucle. Le dessin du graphe ne change pas.
#
# À activer avec FAQ_REACT=true dans .env, puis à MESURER contre le RAG simple :
#   python evaluation.py --jeu origine     (une fois avec, une fois sans)
# La question à trancher : « Êtes-vous ouverts le dimanche ? » est-elle corrigée, et pour
# combien d'appels de plus ?

import re
import time

from langchain.agents import create_agent
from langchain.agents.middleware import ModelCallLimitMiddleware
from langchain_core.tools import tool

from llm import llm
from rag import INCONNU, chunks, rechercher


@tool
def chercher_dans_le_guide(mots_cles: str) -> str:
    """Cherche des passages du guide de la pharmacie. Si rien n'est trouvé, réessaie avec
    d'autres mots : synonymes, singulier ou pluriel, mots du titre d'une section."""
    ids = rechercher(mots_cles)
    if not ids:
        return "Aucun passage trouvé pour ces mots."
    return "\n\n".join(f"[source {chunks[i]['id']}] {chunks[i]['texte']}" for i in ids)


agent_faq = create_agent(
    llm,
    [chercher_dans_le_guide],
    system_prompt=(
        "Tu réponds aux questions pratiques sur une pharmacie, UNIQUEMENT à partir des passages "
        "rendus par l'outil, en deux phrases au plus, en citant la source entre crochets, par "
        "exemple [source 3]. Si après deux recherches rien ne répond, écris exactement : "
        + INCONNU + " Tu ne donnes jamais de conseil médical."
    ),
    # Au plus 3 appels au modèle par question : la boucle ne peut pas s'emballer.
    middleware=[ModelCallLimitMiddleware(run_limit=3, exit_behavior="end")],
)


def repondre_react(question):
    """Même contrat que repondre_sans_filtre : (réponse, ids, latence)."""
    debut = time.perf_counter()
    etat = agent_faq.invoke({"messages": [{"role": "user", "content": question}]})
    texte = etat["messages"][-1].text
    # Les sources sont celles que la réponse cite : [source 5] -> position 4 dans chunks.
    ids = sorted({int(n) - 1 for n in re.findall(r"\[source (\d+)\]", texte)
                  if 0 < int(n) <= len(chunks)})
    return texte, ids, round(time.perf_counter() - debut, 2)
