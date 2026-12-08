FROM python:3.12-slim
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY *.py *.json guide_pharmacie.md ./

# Pas root : un paquet compromis ne l'est pas non plus.
# (Dans un Dockerfile, un commentaire doit être seul sur sa ligne.)
RUN useradd -m appli && chown -R appli /app
USER appli

HEALTHCHECK --interval=30s CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/sante')"

# Une seule instance : MemorySaver garde les confirmations en mémoire du processus.
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
