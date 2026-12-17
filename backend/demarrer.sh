#!/bin/sh
# Démarrage du backend dans le conteneur.
# En local, docker compose charge le graphe avec le service graph-init. Chez un hébergeur sans ce service
# (Railway + AuraDB), CHARGER_GRAPHE=1 le charge ici, une seule fois : --si-necessaire ne fait rien s'il est à jour.
# Un graphe injoignable n'empêche pas l'API de démarrer.
if [ "${CHARGER_GRAPHE:-0}" = "1" ]; then
  python -m app.graph.charger --si-necessaire || echo "Graphe non chargé : l'API démarre quand même."
fi
# HOST=:: sur Railway (réseau privé en IPv6) ; PORT est fourni par l'hébergeur.
exec uvicorn app.main:app --host "${HOST:-0.0.0.0}" --port "${PORT:-8000}"
