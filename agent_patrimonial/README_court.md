# Assistant patrimoine, version agent (projet 1 ter)

Sans faux LLM : par défaut, Ollama (gratuit, local, rien ne sort du réseau).

    ollama pull llama3.2
    pip install -r requirements.txt && pip-audit -r requirements.txt
    cp .env.exemple .env
    pytest -q                    # 29 passed avec Ollama ; 12 passed, 17 skipped sans modèle
    pytest -q -k "garde or citation or synthese_sans_produit or promesse or cle_api"   # les 9 tests de sécurité, sans modèle
    python evaluer.py --agent    # 4 versions sur les 15 cas
    CLES_API=cle1 uvicorn main:app --reload ; CLE_API_INTERFACE=cle1 streamlit run app.py
