FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/app ./app
COPY backend/tests ./tests
COPY data ./repo-data
ENV REFERENTIEL_PATH="/app/repo-data/2-Referentiels-Ateliers-Michel (1).xlsx"
COPY backend/demarrer.sh ./demarrer.sh
EXPOSE 8000
CMD ["sh", "demarrer.sh"]
