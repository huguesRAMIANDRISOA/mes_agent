# config.py — tous les réglages du projet au même endroit.
#
# Deux lignes font deux choses différentes, et il faut les deux :
#   load_dotenv()  copie .env dans l'environnement : c'est là que les SDK (Mistral, Anthropic,
#                  OpenAI, Langfuse) vont chercher LEURS clés. Sans cette ligne, une clé écrite
#                  dans .env n'est vue par personne (c'était le cas dans le 4 ter).
#   Reglages()     lit NOS réglages, les convertit et les valide (une faute de frappe est vue
#                  au démarrage, pas au premier appel).
#
# Dans les tests : monkeypatch.setattr(reglages, "journal", ...) remplace une valeur
# sans toucher à l'environnement.

from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

load_dotenv()


class Reglages(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Modèle au format de init_chat_model : "fournisseur:nom".
    # Défaut : Ollama, gratuit et local, sans clé.
    modele: str = "ollama:llama3.2"

    # Serveur Langfuse auto-hébergé ; vide = journal CSV seulement, expériences en local.
    langfuse_host: str | None = None

    # Fichier du journal CSV.
    journal: str = "journal.csv"

    # Suite n° 5 : un petit agent ReAct À L'INTÉRIEUR du nœud faq (expérience, éteinte).
    faq_react: bool = False

    # Suite n° 7 : mots-clés malgaches dans la barrière 1 (éteints tant que le pharmacien
    # ne les a pas validés).
    malgache: bool = False


# L'objet est créé une fois, à l'import. Tout le projet fait : from config import reglages
reglages = Reglages()


if __name__ == "__main__":
    print(reglages.model_dump())
