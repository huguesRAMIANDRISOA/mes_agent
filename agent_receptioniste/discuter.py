# discuter.py — ÉTAPE 7
# Rôle : parler à l'agent dans le terminal.
# Importe : agent.py (6).
# Lancer : python discuter.py      (Ctrl+C pour quitter)

import uuid

from agent import parler
from parametres import lire_entreprise

conversation_id = str(uuid.uuid4())  # un identifiant unique pour cette conversation
nom_agent = lire_entreprise()["agent"]["nom"]
print(f"{nom_agent} vous écoute. (Ctrl+C pour quitter)\n")

while True:
    message = input("vous > ")
    if message.strip():
        print(f"{nom_agent} > {parler(message, conversation_id)}\n")
