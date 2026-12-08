# config.py — tous les réglages du projet au même endroit.
#
# Deux lignes font deux choses différentes, et il faut les deux :
#   load_dotenv()  copie .env dans l'environnement : c'est là que les SDK (Mistral, Anthropic)
#                  vont chercher LEURS clés.
#   Reglages()     lit NOS réglages, les convertit et les valide (une faute de frappe est vue
#                  au démarrage, pas au premier appel).
from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

load_dotenv()


class Reglages(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Modèle au format de init_chat_model : "fournisseur:nom". Défaut : Ollama, local, sans clé.
    modele: str = "ollama:llama3.2"
    # Le fichier SQLite de la caisse.
    base: str = "caisse.db"
    # Au-dessus de ce montant (en ariary), l'agent refuse : presque toujours une faute de frappe.
    plafond: int = 20_000_000


# L'objet est créé une fois, à l'import. Tout le projet fait : from config import reglages
reglages = Reglages()

if __name__ == "__main__":
    print(reglages.model_dump())
