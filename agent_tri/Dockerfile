FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY *.py messages.csv modele_tri.joblib ./
RUN useradd -m appli && chown -R appli /app
USER appli
HEALTHCHECK --interval=30s CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/sante')"
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
