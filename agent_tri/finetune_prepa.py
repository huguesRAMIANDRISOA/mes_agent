# finetune_prepa.py — préparer le dataset de fine-tuning (chapitre 20, chemin A : par API).
#
# Le format est le même chez OpenAI, Mistral et Hugging Face : un fichier JSONL, une
# conversation par ligne (système, utilisateur, assistant). Le prompt système est celui du
# classifieur par prompt : la comparaison « prompt seul » / « prompt + fine-tuning » est propre.
#
# Ce script n'envoie rien et ne paie rien. Le lancement (commenté en bas) est à toi.

import json

from llm_classifieur import SYSTEME
from petit_modele import charger


def ecrire(fichier, textes, labels):
    """Une ligne JSON par exemple ; la réponse attendue est la catégorie, un seul mot."""
    with open(fichier, "w", encoding="utf-8") as f:
        for texte, label in zip(textes, labels):
            exemple = {"messages": [
                {"role": "system", "content": SYSTEME},
                {"role": "user", "content": texte},
                {"role": "assistant", "content": label},
            ]}
            f.write(json.dumps(exemple, ensure_ascii=False) + "\n")
    print(fichier, ":", len(textes), "exemples")


if __name__ == "__main__":
    X_train, X_test, y_train, y_test = charger()
    # train = les 75 % d'entraînement ; val = les MÊMES 25 % de test que les autres méthodes.
    # Ne mets jamais les messages de test dans l'entraînement.
    ecrire("train.jsonl", X_train, y_train)
    ecrire("val.jsonl", X_test, y_test)
    print(open("train.jsonl", encoding="utf-8").readline()[:200], "…")

    # ---- Lancer l'entraînement (coûte de l'argent ; vérifie la doc à jour du fournisseur) ----
    # from openai import OpenAI
    # client = OpenAI()
    # fichier = client.files.create(file=open("train.jsonl", "rb"), purpose="fine-tune")
    # job = client.fine_tuning.jobs.create(training_file=fichier.id, model="gpt-4.1-mini")
    # print("job :", job.id)   # puis : client.fine_tuning.jobs.retrieve(job.id).fine_tuned_model
    #
    # Quand tu as le nom du modèle, une ligne dans .env suffit, grâce à init_chat_model :
    #   MODELE=openai:ft:gpt-4.1-mini:...
    # puis : python evaluer.py     (la ligne « LLM + prompt (openai:ft:...) » est ton modèle fine-tuné)
