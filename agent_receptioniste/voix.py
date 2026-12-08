# voix.py — ÉTAPE 9
# Rôle : ajouter la voix avec Deepgram. L'agent ne change pas :
#   audio du client --(Deepgram)--> texte --(agent)--> texte --(Deepgram)--> audio
# Importe : parametres.py (2), agent.py (6).
# Lancer : python voix.py question.wav            -> écrit reponse_1.mp3
#          python voix.py question.wav oui.wav    -> une conversation en deux tours

import mimetypes
import sys
import uuid

import httpx

from agent import parler
from parametres import DEEPGRAM_API_KEY, DEEPGRAM_ECOUTE, DEEPGRAM_VOIX

ENTETES = {"Authorization": f"Token {DEEPGRAM_API_KEY}"}


def transcrire(audio, type_audio="audio/wav"):
    """Parole -> texte (Deepgram, modèle nova-3, en français)."""
    reponse = httpx.post(
        "https://api.deepgram.com/v1/listen",
        params={"model": DEEPGRAM_ECOUTE, "language": "fr", "smart_format": "true"},
        headers=ENTETES | {"Content-Type": type_audio},
        content=audio, timeout=60)
    reponse.raise_for_status()  # arrête le programme avec un message clair en cas d'erreur
    return reponse.json()["results"]["channels"][0]["alternatives"][0]["transcript"]


def synthetiser(texte):
    """Texte -> parole. Renvoie un fichier MP3 (en octets)."""
    if DEEPGRAM_VOIX.startswith("aura"):  # ancienne génération (Aura-2) : /v1/speak
        adresse, params = "https://api.deepgram.com/v1/speak", {"model": DEEPGRAM_VOIX,
                                                                "encoding": "mp3"}
    else:                                 # Flux TTS : /v2/speak, MP3 par défaut
        adresse, params = "https://api.deepgram.com/v2/speak", {"model": DEEPGRAM_VOIX}
    reponse = httpx.post(adresse, params=params, headers=ENTETES,
                         json={"text": texte}, timeout=60)
    reponse.raise_for_status()
    return reponse.content


def tour_de_parole(audio, conversation_id, type_audio="audio/wav"):
    """Un tour : écouter, faire répondre l'agent, parler."""
    entendu = transcrire(audio, type_audio).strip()
    if not entendu:  # un silence ne doit JAMAIS être pris pour un « oui »
        reponse = "Je ne vous ai pas entendu. Pouvez-vous répéter ?"
    else:
        reponse = parler(entendu, conversation_id)
    return entendu, reponse, synthetiser(reponse)


if __name__ == "__main__":
    if not DEEPGRAM_API_KEY:
        sys.exit("Ajoutez DEEPGRAM_API_KEY dans le fichier .env")
    conversation_id = str(uuid.uuid4())
    for numero, chemin in enumerate(sys.argv[1:], start=1):
        type_audio = mimetypes.guess_type(chemin)[0] or "audio/wav"  # .wav, .mp3, .ogg...
        with open(chemin, "rb") as fichier:
            entendu, reponse, audio = tour_de_parole(fichier.read(), conversation_id, type_audio)
        with open(f"reponse_{numero}.mp3", "wb") as fichier:
            fichier.write(audio)
        print(f"client (entendu) > {entendu or '(rien)'}")
        print(f"agent             > {reponse}   -> reponse_{numero}.mp3\n")
