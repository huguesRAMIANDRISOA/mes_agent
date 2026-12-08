# config.py — tous les réglages du projet au même endroit.
#
# Existe-t-il déjà un outil qui fait cela ? Oui, et le projet 6 bis l'avait déjà pris :
# pydantic-settings lit les variables d'environnement puis .env, valide les types, et se
# remplace dans les tests par monkeypatch.setattr(reglages, ...). Rien à changer, des réglages à ajouter.
#
# Le nom du champ est le nom de la variable, sans tenir compte de la casse : modele <- MODELE=...
# ⚠ Ne nomme JAMAIS un champ comme une variable que le système définit déjà : un champ `shell: bool`
#   lirait SHELL=/bin/bash et le programme ne démarrerait plus. D'où `shell_dans_docker`.
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Reglages(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Modèle au format de init_chat_model : "fournisseur:nom". Il doit APPELER CORRECTEMENT LES OUTILS.
    modele: str = "ollama:qwen3:8b"
    modele_relecture: str | None = None   # None = le même modèle relit le diff (piste 3)
    contexte_ollama: int = 16_384         # num_ctx : fenêtre de contexte demandée à Ollama

    # Les plafonds : la facture maximale d'une tâche.
    max_appels_modele: int = 15           # appels au modèle par tâche, relance comprise
    max_ecritures: int = 6                # appels à edit_file (modifier un bloc)
    max_creations: int = 2                # appels à write_file (créer ou réécrire un fichier)
    delai_tests: int = 60                 # secondes avant de couper pytest (boucle infinie)
    max_tours: int = 2                    # vérifications par pytest ; 2 = une seule relance

    # Les pistes du projet 6 bis, chacune derrière un réglage.
    relecture: bool = True                                               # piste 3
    sur_risque: Literal["demander", "garder", "annuler"] = "demander"    # si la relecture voit un risque
    resume_tokens: int = 0                                               # piste 5 ; 0 = pas de résumé
    shell_dans_docker: bool = False                                      # piste 6 ; seul le Dockerfile l'active

    # Traces : serveur Langfuse auto-hébergé (vide = journal CSV seulement), et les deux fichiers écrits.
    langfuse_host: str | None = None
    journal: str = "journal.csv"
    resultats: str = "resultats.csv"


# L'objet est créé une fois, à l'import. Tout le projet fait : from config import reglages
reglages = Reglages()

if __name__ == "__main__":
    print(reglages.model_dump())
