# config.py — les réglages du projet, au même endroit (pydantic-settings, comme dans les projets 6).
from pydantic_settings import BaseSettings, SettingsConfigDict


class Reglages(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    modele: str = "ollama:qwen3:8b"       # doit savoir appeler des outils ET rendre une réponse structurée
    contexte_ollama: int = 16_384         # num_ctx, si le modèle est servi par Ollama
    max_appels_modele: int = 8            # par message du client : la facture maximale d'une réponse

    # La politique de la boutique. Elle est appliquée par le CODE des outils, pas par le prompt.
    delai_retour_jours: int = 14          # au-delà, un humain décide
    plafond_remboursement: float = 50.0   # au-delà, un humain décide

    aujourdhui: str = ""                  # vide = la date du jour ; le banc d'essai fixe la sienne
    resultats: str = "resultats.csv"


reglages = Reglages()
