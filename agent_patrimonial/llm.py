# llm.py — un seul objet LLM pour n'importe quel fournisseur.
#
# init_chat_model (LangChain) construit le bon client à partir d'une chaîne :
#   "ollama:llama3.2"                 -> ChatOllama     (gratuit, local)
#   "mistralai:mistral-small-latest"  -> ChatMistralAI  (clé MISTRAL_API_KEY)
#   "anthropic:claude-sonnet-4-5"     -> ChatAnthropic  (clé ANTHROPIC_API_KEY)
#   "openai:gpt-4.1-mini"             -> ChatOpenAI     (clé OPENAI_API_KEY)
#
# Le reste du projet ne connaît pas le fournisseur : il importe `llm` et appelle
# .invoke(...) ou .with_structured_output(...). Changer de modèle = une ligne de .env.

from langchain.chat_models import init_chat_model

from config import reglages

MODELE = reglages.modele


def creer_llm(temperature=0, max_tokens=500):
    """Renvoie un modèle de chat LangChain.

    temperature=0 : réponses aussi stables que possible (utile pour le routeur et la synthèse).
    max_tokens=500 : une réponse tient en 3 phrases, une synthèse en quelques lignes ; inutile d'en payer plus.
    """
    return init_chat_model(MODELE, temperature=temperature, max_tokens=max_tokens)


# Créé une fois, à l'import. Tous les autres fichiers font : from llm import llm
llm = creer_llm()


if __name__ == "__main__":
    print("modèle :", MODELE)
    print(llm.invoke("Bonjour !").content)
