# --- Étape 1 : build de l'application React ---
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

# --- Étape 2 : service statique par nginx (+ relais /api vers le backend) ---
FROM nginx:1.27-alpine
# Modèle transformé en conf au démarrage (envsubst de l'image officielle, seulement pour les variables définies)
COPY nginx.conf.template /etc/nginx/templates/default.conf.template
COPY --from=build /app/dist /usr/share/nginx/html
# Valeurs pour docker compose : 127.0.0.11 est le DNS interne de Docker
ENV PORT=80 BACKEND_URL=http://backend:8000 RESOLVER=127.0.0.11
EXPOSE 80
