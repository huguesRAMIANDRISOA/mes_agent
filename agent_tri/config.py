# config.py — tous les réglages du projet au même endroit.
#
# Pourquoi une classe plutôt que os.getenv() dispersé dans chaque fichier ?
#   - une seule source de vérité : on sait où chaque réglage est lu ;
#   - Pydantic valide le type (une faute de frappe est vue au démarrage) ;
#   - dans les tests, monkeypatch.setattr(reglages, ...) remplace une valeur
#     sans toucher à l'environnement.
#
# pydantic-settings lit, dans cet ordre : les variables d'environnement, puis .env.
# Le nom du champ est le nom de la variable, sans tenir compte de la casse :
#   modele  <-  MODELE=ollama:llama3.2

from pydantic_settings import BaseSettings, SettingsConfigDict


class Reglages(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Modèle au format de init_chat_model : "fournisseur:nom".
    # Défaut : Ollama, gratuit et local, sans clé.
    modele: str = "ollama:llama3.2"

    # En dessous de cette confiance, le petit modèle « hésite » : la cascade appelle le LLM.
    seuil_confiance: float = 0.6

    # Volume mensuel de l'entreprise : c'est lui qui transforme un coût par message en facture.
    messages_par_mois: int = 10_000

    # Serveur Langfuse auto-hébergé (section 3.3) ; vide = journal CSV seulement.
    langfuse_host: str | None = None

    # Fichier du journal CSV.
    journal: str = "journal.csv"


# L'objet est créé une fois, à l'import. Tout le projet fait : from config import reglages
reglages = Reglages()


if __name__ == "__main__":
    print(reglages.model_dump())
