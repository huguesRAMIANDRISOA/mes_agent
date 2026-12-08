# demo_libre_sans_modele.py — voir la boucle d'outils tourner, SANS modèle.
#
# Un faux modèle joue un texte écrit d'avance : d'abord il demande deux outils, puis il répond.
# On voit ainsi ce qui circule entre les deux nœuds. Ce n'est pas une mesure.
import os
import tempfile

from langchain_core.messages import AIMessage

import agent_libre
import caisse
from config import reglages

reglages.base = os.path.join(tempfile.mkdtemp(), "demo.db")
caisse.enregistrer("vente", "riz", 285000)
caisse.enregistrer("credit", "huile", 15000, "Rakoto")

TEXTE_DU_FAUX_MODELE = iter([
    AIMessage(content="", tool_calls=[
        {"name": "resume_caisse", "args": {"periode": "aujourd'hui"}, "id": "appel_1"},
        {"name": "qui_me_doit", "args": {}, "id": "appel_2"}]),
    AIMessage(content="Aujourd'hui : 285 000 Ar d'entrées. Rakoto vous doit 15 000 Ar."),
])


class FauxModele:
    def invoke(self, messages):
        return next(TEXTE_DU_FAUX_MODELE)


agent_libre.modele = FauxModele()

etat = agent_libre.graphe_libre.invoke({"messages": [("user", "Fais-moi le point du jour.")]})
for message in etat["messages"]:
    contenu = message.content or [f"{a['name']}({a['args']})" for a in message.tool_calls]
    print(f"{message.type:7}{contenu}")
