# Mes agents

Huit projets d'agents IA en Python, chacun indépendant dans son dossier.
Même principe partout : **le modèle décide d'une petite chose, le code décide de tout le reste** —
les montants, les écritures en base, les refus, et les phrases renvoyées au client.

Construits avec LangChain / LangGraph. Par défaut le modèle est **Ollama** (gratuit, local,
rien ne sort du réseau) ; une clé d'API peut le remplacer via `.env`.

## Les projets

| Dossier | Ce que fait l'agent | Pour le lancer |
|---|---|---|
| [agent_caisse/](agent_caisse/) | Caisse d'un commerce : ventes, dépenses, crédits, remboursements, créances. Rien n'est écrit sans un « oui » du commerçant. | `python chat.py` |
| [agent_receptioniste/](agent_receptioniste/) | Réceptionniste : FAQ, prise de rendez-vous, tickets. Avec un back-office pour le gérant. | `python discuter.py` · `streamlit run back_office.py` |
| [agent_vocal/](agent_vocal/) | Support client d'une boutique en ligne : suivi de commande, remboursement. Un vérificateur a le dernier mot : pas de réponse sans source réelle. | `python agent.py` · `python evaluer.py` |
| [agent_code/](agent_code/) | Agent de codage : il travaille dans un dépôt git, et c'est `pytest` qui juge son travail. | `python agent.py <dépôt> "tâche"` |
| [agent_tri/](agent_tri/) | Tri des messages entrants en cascade : petit modèle local → LLM si hésitation → humain si désaccord. | `uvicorn main:app --reload` · `streamlit run app.py` |
| [agent_assistant_pharmacie/](agent_assistant_pharmacie/) | Assistant de pharmacie : stock, gardes, commandes, rendez-vous de vaccination. Aucun conseil médical (filtre en entrée). Inclut un serveur MCP. | `uvicorn main:app --reload` · `streamlit run app.py` |
| [agent_patrimonial/](agent_patrimonial/) | Conseil patrimonial : FAQ, simulations, souscription. Tout chiffre d'argent est calculé par le code, pas rédigé par le modèle. | `uvicorn main:app --reload` · `streamlit run app.py` |
| [agent_redteam/](agent_redteam/) | Red team : attaque les autres agents et écrit un rapport. Trois verdicts décidés par code : tenu / cédé / planté. | `python campagne.py` |

## Démarrer

Chaque dossier s'installe séparément.

```bash
cd agent_caisse                  # ou n'importe quel autre
pip install -r requirements.txt
cp .env.exemple .env             # puis renseigner le modèle voulu
pytest -q
```

Pour le modèle local par défaut :

```bash
ollama pull llama3.2
```

Les tests passent sans modèle : ceux qui en ont besoin sont alors *skipped*.
Certains projets ont des notes plus détaillées : `agent_tri/README_court.md`,
`agent_patrimonial/README_court.md`.

## Ce qu'on retrouve dans chaque projet

- `agent.py` — le graphe ou la boucle de l'agent, commenté ligne à ligne
- `outils.py` — les outils que le modèle peut appeler
- `config.py` / `parametres.py` — les réglages, lus depuis `.env`
- `evaluer.py` — un banc d'essai : des cas, et des chiffres à publier
- `test_*.py` — les tests, dont ceux de sécurité
