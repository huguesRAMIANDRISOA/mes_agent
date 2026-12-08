# Tri des messages, version agent (projet 5 bis)

    ollama pull llama3.2
    pip install -r requirements.txt && cp .env.exemple .env
    python donnees.py && python petit_modele.py
    pytest -q                        # 55 passed avec Ollama ; 53 passed, 2 skipped sans modèle
    python evaluer.py --sans-llm     # la part d'hésitation du petit modèle : le chiffre qui décide
    python evaluer.py                # petit modèle / LLM / cascade, vrais tokens (relève PRIX et PRIX_DATE)
    uvicorn main:app --reload ; streamlit run app.py
