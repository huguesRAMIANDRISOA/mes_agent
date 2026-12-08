# chat.py — parler à l'agent dans le terminal. Il faut un modèle (Ollama lancé, ou une clé).
#
#   python chat.py        puis écris tes phrases ; « quitter » pour sortir
#
# Toute l'intelligence est dans agent.dialoguer : ce fichier ne fait qu'afficher.
# Une autre interface (Telegram, une page web) ferait exactement les mêmes trois lignes.
import uuid

from agent import AIDE, dialoguer
from llm import MODELE

fil = uuid.uuid4().hex          # un fil par conversation
print(f"Cahier de caisse (modèle : {MODELE}). « quitter » pour sortir.\n{AIDE}\n")

while True:
    try:
        message = input("> ").strip()
    except (EOFError, KeyboardInterrupt):      # Ctrl-D ou Ctrl-C : on sort proprement
        break
    if message.lower() in ("quitter", "exit", "q"):
        break
    if not message:
        continue
    try:
        reponse, attente = dialoguer(message, fil)
    except Exception as erreur:      # modèle injoignable, clé absente, réponse mal formée...
        print(f"  [erreur : {type(erreur).__name__}] Rien n'a été enregistré. Réessayez.\n")
        continue
    print(f"  {reponse}\n")
