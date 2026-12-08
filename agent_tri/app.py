# app.py — l'interface de démonstration (Streamlit). Lancer : streamlit run app.py
#
# Un message, un bouton, et la cascade : on voit qui a décidé (petit modèle, LLM, humain),
# et quand les deux modèles ne sont pas d'accord, c'est l'utilisateur qui tranche.

import streamlit as st

from agent import confirmer, trier_agent
from petit_modele import classer_petit_modele

st.title("Tri automatique des messages")
st.caption("réclamation · question · devis · autre — petit modèle local, LLM si hésitation, humain si désaccord")

texte = st.text_area("Message reçu", "Bonjour, mon groupe électrogène ne démarre plus depuis une semaine.")

if "attente" not in st.session_state:
    st.session_state.attente = None              # thread_id d'une cascade qui attend l'humain

if st.button("Trier"):
    categorie, confiance = classer_petit_modele(texte)
    st.write(f"Petit modèle : **{categorie}** (confiance {confiance:.0%})")

    thread_id = str(id(st.session_state))
    categorie, methode, a_verifier, detail = trier_agent(texte, thread_id)
    if methode == "humain ?":
        st.session_state.attente = thread_id
        st.warning(detail)
    else:
        st.success(detail)

# La question de l'humain : un choix, puis le ticket.
if st.session_state.attente:
    choix = st.radio("Votre décision", ["reclamation", "question", "devis", "autre"], horizontal=True)
    if st.button("Valider"):
        categorie, methode, a_verifier, detail = confirmer(choix, st.session_state.attente)
        st.session_state.attente = None
        st.success(detail)
