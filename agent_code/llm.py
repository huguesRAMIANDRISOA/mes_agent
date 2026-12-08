# llm.py — un seul objet LLM pour n'importe quel fournisseur.
#
# Existe-t-il déjà un outil qui fait cela ? Oui, déjà pris : init_chat_model construit le bon client
# à partir de "fournisseur:nom". Ce fichier ne garde qu'UNE chose à lui, trouvée en exécutant :
# ChatOllama n'a pas de champ max_tokens. init_chat_model("ollama:...", max_tokens=4000) ne lève
# aucune erreur et n'applique rien (num_predict reste None). Chez Ollama la limite s'appelle
# num_predict, et la fenêtre de contexte num_ctx ; au-delà de num_ctx, le début du prompt est
# coupé sans erreur. Un agent renvoie tout son historique à chaque appel : on fixe les deux.
from langchain.chat_models import init_chat_model

from config import reglages

MODELE = reglages.modele


def creer_llm(modele=None, temperature=0, max_tokens=4000):
    """Renvoie un modèle de chat LangChain. temperature=0 : aussi reproductible que possible."""
    modele = modele or MODELE
    if modele.startswith("ollama:"):
        limites = {"num_predict": max_tokens, "num_ctx": reglages.contexte_ollama}
    else:
        limites = {"max_tokens": max_tokens}
    return init_chat_model(modele, temperature=temperature, **limites)


# Créés une fois, à l'import (aucun appel réseau à ce stade).
llm = creer_llm()
llm_relecture = creer_llm(reglages.modele_relecture) if reglages.modele_relecture else llm

if __name__ == "__main__":
    print("modèle :", MODELE)
    print(llm.invoke("Bonjour !").content)
