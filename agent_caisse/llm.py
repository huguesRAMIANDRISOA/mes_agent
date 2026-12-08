# llm.py — un seul objet LLM pour n'importe quel fournisseur.
#
# init_chat_model (LangChain) construit le bon client à partir d'une chaîne :
#   "ollama:llama3.2"                 -> ChatOllama     (gratuit, local, sans clé)
#   "mistralai:mistral-small-latest"  -> ChatMistralAI  (clé MISTRAL_API_KEY)
#   "anthropic:claude-haiku-5-5"      -> ChatAnthropic  (clé ANTHROPIC_API_KEY)
#
# Le reste du projet ne connaît pas le fournisseur : il importe `llm`.
# Changer de modèle = une ligne de .env.
from langchain.chat_models import init_chat_model

from config import reglages

MODELE = reglages.modele

# temperature=0 : la même phrase doit donner le même classement, autant que possible.
# max_tokens=300 : le modèle ne rend qu'un petit objet JSON ; inutile d'en payer plus.
llm = init_chat_model(MODELE, temperature=0, max_tokens=300)

if __name__ == "__main__":
    print("modèle :", MODELE)
    print(llm.invoke("Bonjour !").content)
