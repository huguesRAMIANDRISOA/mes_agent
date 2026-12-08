# back_office.py — ÉTAPE 8
# Rôle : une page web pour le gérant (Streamlit). Il modifie l'agent, les horaires,
#        la FAQ, et consulte les rendez-vous et les tickets. Sans toucher au code.
# Importe : parametres.py (2), base_de_donnees.py (3).
# Lancer : streamlit run back_office.py   -> s'ouvre dans le navigateur

import streamlit as st

import base_de_donnees as bdd
from parametres import JOURS, enregistrer_entreprise, lire_entreprise

st.set_page_config(page_title="Back office - Réception", layout="wide")
infos = lire_entreprise()
st.title(f"Back office — {infos['entreprise']['nom']}")

onglet_rdv, onglet_tickets, onglet_reglages, onglet_faq = st.tabs(
    ["Rendez-vous", "Tickets", "Entreprise et agent", "FAQ"])

# ---- Onglet 1 : les rendez-vous à venir ----
with onglet_rdv:
    rdv = bdd.rdv_a_venir()
    if rdv:
        st.dataframe(rdv)
    else:
        st.info("Aucun rendez-vous à venir.")

# ---- Onglet 2 : les tickets (ce que l'agent a transmis à un humain) ----
with onglet_tickets:
    tickets = bdd.tickets_ouverts()
    if not tickets:
        st.info("Aucun ticket ouvert.")
    for ticket in tickets:
        colonne_texte, colonne_bouton = st.columns([5, 1])
        texte = f"**T-{ticket['id']}** ({ticket['cree_le']}) — {ticket['demande']}"
        if ticket["telephone"]:
            texte += f" — rappeler le {ticket['telephone']}"
        colonne_texte.write(texte)
        if colonne_bouton.button("Traité", key=f"ticket_{ticket['id']}"):
            bdd.marquer_ticket_traite(ticket["id"])
            st.rerun()

# ---- Onglet 3 : l'entreprise, l'agent, les horaires ----
with onglet_reglages:
    with st.form("reglages"):
        e = infos["entreprise"]
        e["nom"] = st.text_input("Nom de l'entreprise", e["nom"])
        e["activite"] = st.text_input("Activité", e["activite"])
        e["adresse"] = st.text_input("Adresse", e["adresse"])
        e["telephone"] = st.text_input("Téléphone", e["telephone"])
        infos["agent"]["nom"] = st.text_input("Nom de l'agent", infos["agent"]["nom"])
        infos["agent"]["ton"] = st.text_area("Ton de l'agent", infos["agent"]["ton"])
        infos["duree_rdv_minutes"] = st.number_input(
            "Durée d'un rendez-vous (minutes)", 10, 240, infos["duree_rdv_minutes"], step=5)
        st.caption("Horaires : plages séparées par une virgule, ex. 08:30-12:00, 14:00-18:00. "
                   "Laisser vide = fermé.")
        for jour in JOURS:
            texte = st.text_input(jour.capitalize(), ", ".join(infos["horaires"][jour]),
                                  key=f"horaires_{jour}")
            infos["horaires"][jour] = [p.strip() for p in texte.split(",") if p.strip()]
        if st.form_submit_button("Enregistrer"):
            erreurs = enregistrer_entreprise(infos)
            if erreurs:
                st.error("\n".join(erreurs))
            else:
                st.success("Enregistré. Le prochain message du client en tiendra compte.")

# ---- Onglet 4 : la FAQ (un tableau modifiable) ----
with onglet_faq:
    st.caption("Ajoutez une ligne en bas du tableau. "
               "Sélectionnez une ligne puis Suppr pour l'effacer.")
    nouvelle_faq = st.data_editor(infos["faq"], num_rows="dynamic")
    if st.button("Enregistrer la FAQ"):
        infos["faq"] = [ligne for ligne in nouvelle_faq
                        if ligne.get("question") and ligne.get("reponse")]
        erreurs = enregistrer_entreprise(infos)
        if erreurs:
            st.error("\n".join(erreurs))
        else:
            st.success("FAQ enregistrée.")
