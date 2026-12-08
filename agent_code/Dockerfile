# Le bac à sable : l'agent tourne dans un conteneur sans droits et ne voit que le dépôt monté sur /travail.
FROM python:3.12-slim

# git : l'agent travaille sur une branche (depot.py). safe.directory : le dépôt monté n'appartient pas
# à l'utilisateur du conteneur, et git refuse alors d'y travailler sans cette ligne (elle n'est lue
# que dans la configuration système ou globale, pas avec « git -c »).
RUN apt-get update && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/* \
    && git config --system --add safe.directory /travail

# /sorties : le seul endroit, avec /travail, où l'utilisateur « agent » peut écrire.
RUN useradd --create-home agent && mkdir /sorties && chown agent /sorties
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY *.py ./
# Le banc d'essai et les tests tournent AUSSI dans le conteneur : il leur faut les tâches.
COPY taches ./taches

# /app appartient à root : le journal et les résultats vont dans /sorties, monté depuis ta machine.
ENV JOURNAL=/sorties/journal.csv RESULTATS=/sorties/resultats.csv PYTHONDONTWRITEBYTECODE=1
# Piste 6 : décommente pour donner un shell à l'agent. Cette variable n'est définie NULLE PART ailleurs,
# et agent.py la refuse en dehors d'un conteneur. Le conteneur devient alors la seule barrière.
# ENV SHELL_DANS_DOCKER=1

USER agent
ENTRYPOINT ["python", "agent.py", "/travail"]
