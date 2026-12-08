# app.py — l'interface de démonstration (Streamlit, mode chat). Lancer : streamlit run app.py
#
#   - si une commande ou un rendez-vous attend, le prochain message est lu comme oui / non ;
#   - un bouton « nouvelle conversation », parce que l'historique est LU par le filtre :
#     le client doit pouvoir le remettre à zéro.

import uuid

import streamlit as st

from agent import confirmer, repondre_agent
from rag import chunks

st.title("Assistant de la pharmacie")
st.caption("Questions pratiques, stock, pharmacies de garde, commandes, rendez-vous de "
           "vaccination. Aucun conseil médical.")

# L'historique vit dans la session du navigateur : jamais côté serveur.
if "historique" not in st.session_state or st.button("Nouvelle conversation"):
    st.session_state.historique = []
    st.session_state.attente = False          # True si le graphe attend « oui / non »
    # Un identifiant tiré au hasard PAR session : deux visiteurs n'ont jamais le même fil.
    st.session_state.fil = uuid.uuid4().hex

# Réaffiche la conversation à chaque rechargement de la page.
for message in st.session_state.historique:
    with st.chat_message(message["role"]):
        st.write(message["texte"])

if question := st.chat_input("Votre question"):
    st.session_state.historique.append({"role": "user", "texte": question})
    with st.chat_message("user"):
        st.write(question)

    if st.session_state.attente:
        # Une écriture attend oui / non : on reprend le graphe là où il s'est arrêté.
        oui = question.strip().lower().startswith("oui")
        texte, ids, latence, barriere = confirmer(oui, st.session_state.fil)
    else:
        # Les 2 derniers échanges (textes seulement) sont donnés au filtre.
        contexte = [m["texte"] for m in st.session_state.historique[-5:-1]]
        texte, ids, latence, barriere = repondre_agent(question, contexte, st.session_state.fil)
    st.session_state.attente = barriere == "confirmation"

    with st.chat_message("assistant"):
        if barriere in ("mots-clés", "llm"):
            st.error(texte)                                    # refus : rouge, avec la barrière
            st.caption(f"Question médicale détectée par : {barriere}")
        elif barriere == "confirmation":
            st.warning(texte)                                  # question au client : orange
        else:
            st.success(texte)                                  # réponse : verte, avec ses sources
            for i in ids:
                with st.expander(f"source {chunks[i]['id']} : {chunks[i]['titre']}"):
                    st.write(chunks[i]["texte"])
    st.session_state.historique.append({"role": "assistant", "texte": texte})
