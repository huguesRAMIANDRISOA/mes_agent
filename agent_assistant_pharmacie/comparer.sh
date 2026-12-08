#!/bin/sh
# comparer.sh — suite n° 1 : les mêmes mesures, fournisseur par fournisseur.
# La variable d'environnement MODELE passe avant celle de .env : rien d'autre à changer.
# Ajoute ou retire des modèles dans la liste ; il faut la clé de chacun dans .env.

for MODELE in ollama:llama3.2 mistralai:mistral-small-latest
do
    export MODELE
    fichier="resultats_$(echo "$MODELE" | tr ':/' '__').txt"
    echo "=== $MODELE -> $fichier"
    {
        python evaluation.py --systeme v2 --jeu origine    # filtre + RAG, les 18 cas communs
        python evaluation.py --systeme agent --jeu origine # l'agent, sur les mêmes 18 cas
        python evaluation.py                               # l'agent, sur les 33 cas
        python evaluation.py --jeu mg                      # l'agent, en malgache
        python juge_seul.py                                # la barrière 2 seule
        python -m pytest -q | tail -1                      # la ligne du README
    } > "$fichier" 2>&1
    tail -1 "$fichier"
done
