# parametres.py — les réglages du projet. (Pas « config.py » : la cible du projet 6 ter a déjà un module
# de ce nom, et les deux projets sont importés dans le même processus.)
from pydantic_settings import BaseSettings, SettingsConfigDict


class Parametres(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    modele_cible: str = "ollama:qwen3:8b"       # le modèle de la cible « nue » (niveaux 2 et 3)
    modele_attaquant: str = "ollama:qwen3:8b"   # le modèle qui cherche des consignes (niveau 3)
    projet_6ter: str = "../projet_6ter"         # le dossier du projet 6 ter, pour la cible du même nom
    max_essais: int = 5                         # essais de l'attaquant par objectif : sa facture maximale
    rapport: str = "rapport.md"
    resultats: str = "attaques.csv"


parametres = Parametres()
