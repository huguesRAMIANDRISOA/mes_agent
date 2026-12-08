# voir_trace.py — ce que Langfuse recevrait pour une question, SANS serveur.
#
# Langfuse est bâti sur OpenTelemetry : au lieu d'envoyer les « spans » à un serveur, on les
# garde en mémoire et on les affiche. Utile pour vérifier le masquage AVANT de brancher
# le vrai serveur. Aucun modèle appelé : la question est refusée par la barrière 1.

import json

from langfuse import Langfuse
from langfuse.langchain import CallbackHandler
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from agent import graphe
from journal import masquer

capture = InMemorySpanExporter()
langfuse = Langfuse(public_key="pk-essai", secret_key="sk-essai",
                    span_exporter=capture, mask=masquer)

graphe.invoke({"question": "J'ai mal à la tête, je prends quoi ?"},
              {"configurable": {"thread_id": "trace"},
               "callbacks": [CallbackHandler(public_key="pk-essai")]})
langfuse.flush()

for span in sorted(capture.get_finished_spans(), key=lambda s: s.start_time):
    duree = (span.end_time - span.start_time) / 1e6
    sortie = span.attributes.get("langfuse.observation.output", "")
    try:
        sortie = json.dumps(json.loads(sortie), ensure_ascii=False)     # \u00e9 -> é
    except ValueError:
        pass
    print(f"{span.name:18}{duree:6.2f} ms   {sortie[:72]}")
