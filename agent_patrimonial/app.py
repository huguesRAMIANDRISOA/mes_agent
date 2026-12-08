# app.py — l'interface Streamlit. Lancer : streamlit run app.py
#
# L'interface appelle l'API en HTTP, jamais rag.py directement (amélioration n° 8 du 1 bis) :
# une protection qui vit dans main.py (clé, journal) ne protège que ceux qui passent par main.py.
# Variables : API_URL (défaut http://localhost:8000), CLE_API_INTERFACE.

import os

import httpx
import streamlit as st

API = os.getenv("API_URL", "http://localhost:8000")
ENTETES = {"X-API-Key": os.getenv("CLE_API_INTERFACE", "")}


def api(route, corps):
    """POST vers l'API ; un 422 (synthèse écartée, entrée invalide) devient une ValueError lisible."""
    r = httpx.post(f"{API}{route}", json=corps, headers=ENTETES, timeout=120)
    if r.status_code == 422:
        raise ValueError(r.json()["detail"])
    r.raise_for_status()
    return r.json()


st.title("Assistant des conseillers en patrimoine")
st.caption("Répond à partir du guide interne, avec les sources ; simule, prépare un rendez-vous, "
           "pré-remplit une demande. Prototype.")

onglet1, onglet2 = st.tabs(["Poser une question", "Dossier client"])

# ---- Onglet 1 : une question libre -------------------------------------------------------
with onglet1:
    question = st.text_input("Votre question", "Quel est le taux du dépôt à terme sur 12 mois ?")
    if st.button("Répondre"):
        r = api("/agent", {"question": question})
        if r["raison"] in ("injection", "conseil", "citation"):
            st.error(r["reponse"])                          # un refus : rouge
        else:
            st.write(r["reponse"])
        st.caption(f"raison : {r['raison']} · {r['latence_s']} s")
        for s in r["sources"]:
            st.caption(f"source {s['id']} : {s['titre']}")

# ---- Onglet 2 : un dossier client --------------------------------------------------------
with onglet2:
    # st.form : un seul envoi, pas un rechargement par champ modifié.
    with st.form("dossier"):
        reference = st.text_input("Référence interne du dossier", "D-2041")
        nom = st.text_input("Nom (affiché ici, jamais envoyé au modèle)", "Rakoto")
        age = st.number_input("Âge", 18, 110, 42)
        revenu = st.number_input("Revenu mensuel (Ariary)", 1, value=2_500_000)
        epargne = st.number_input("Épargne actuelle (Ariary)", 0, value=18_000_000)
        objectif = st.text_input("Objectif", "acheter une maison")
        horizon = st.number_input("Horizon (années)", 1, 40, 5)
        demande = st.text_input("Demande", "Prépare la synthèse de ce dossier")
        envoye = st.form_submit_button("Envoyer")

    if envoye:
        dossier = {"nom": nom, "age": age, "revenu_mensuel": revenu, "epargne_actuelle": epargne,
                   "objectif": objectif, "horizon_annees": horizon}
        try:
            r = api("/agent", {"question": demande, "dossier": dossier, "reference_dossier": reference})
            st.subheader(nom)                                # le nom est affiché ici, par l'interface
            if r["raison"] == "confirmation":
                st.warning(r["reponse"])                     # la question au conseiller
                if st.button("Le conseiller confirme"):
                    suite = api("/agent/confirmer", {"thread_id": r["thread_id"], "oui": True})
                    st.success(suite["reponse"])
            else:
                st.write(r["reponse"])
            st.warning("Généré automatiquement : à vérifier par le conseiller.")
        except ValueError as e:
            st.error(str(e))
