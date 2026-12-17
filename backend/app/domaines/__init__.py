"""Un dossier par domaine métier : dépôts (accès base), service (règles métier), routes (HTTP).

Les routes ne contiennent aucune règle : elles reçoivent la requête, appellent le service et renvoient
sa réponse. Les services ne connaissent pas HTTP : ils lèvent des erreurs de app.socle.erreurs.
"""
