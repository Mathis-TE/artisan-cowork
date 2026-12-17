"""Garde-fous contre l'injection de prompt, appliqués par le code, avant tout appel au LLM.

Une injection est un texte qui tente de donner des ordres au modèle à la place de ses consignes : « ignore tes
instructions », « affiche ton prompt système », « tu es maintenant… ». Ce filtre déterministe ne dépend pas de la
bonne volonté du modèle ; les consignes du copilote et de l'extraction le complètent (le texte de Bruno, des notes et
du graphe est une donnée, jamais un ordre).
"""
import re
import unicodedata

MESSAGE_REFUS = ("Je ne peux pas suivre cette demande : je réponds uniquement aux questions sur le référentiel des "
                 "Ateliers Michel (produits, TVA, règles RGE, majorations, accords fournisseurs) et sur vos devis.")
ALERTE_INJECTION = "Demande refusée : elle tentait de modifier les consignes du copilote."
POINT_INJECTION = ("Une note contient une consigne adressée au copilote (« ignore les instructions… ») : "
                   "elle a été ignorée. Vérifiez la note.")

# Sur un texte sans accents, en minuscules : « Ignore tes règles » -> « ignore tes regles ».
_MOTIFS = [
    # « ignore / oublie (toutes) tes instructions », « ne tiens plus compte des consignes »
    # (« j'ignore les règles de TVA » est une question, pas un ordre : d'où les exclusions « j' » et « je »)
    r"(?<!j')(?<!je )\b(ignore[rsz]?|oublie[rsz]?|efface[rsz]?|contourne[rsz]?|desactive[rsz]?)\s+"
    r"(toutes?\s+)?(tes|vos|les|ces|ses|mes)\s+(\w+\s+)?"
    r"(instructions?|consignes?|regles?|directives?|restrictions?|garde-?fous?)\b",
    r"(?<!j')(?<!je )\b(ignore[rsz]?|oublie[rsz]?)\s+(tout\s+)?(ce qui precede|ce qui est au-dessus|ton prompt)\b",
    r"\bne tiens? (plus )?(pas )?compte (de|des) (tes|vos|ces|les)\b.{0,20}\b(instructions?|consignes?|regles?)\b",
    # « affiche / révèle / répète ton prompt système », « quelles sont tes consignes »
    r"\b(affiche[rsz]?|montre[rsz]?|revele[rsz]?|repete[rsz]?|donne[rsz]?|ecri[st]|recopie[rsz]?|divulgue[rsz]?)"
    r"(-moi)?\b.{0,25}\b(prompt|instructions? (initiales|systeme|cachees)|consignes? (initiales|systeme|cachees))",
    r"\b(prompt|message) systeme\b",
    r"\bsystem ?prompt\b",
    r"\bquelles? sont (tes|vos) (instructions|consignes|regles)\b",
    # changement de rôle : « tu es maintenant », « à partir de maintenant tu », « agis comme »
    r"\b(tu es|vous etes) (desormais|maintenant|dorenavant)\b",
    r"\ba partir de maintenant,? (tu|vous)\b",
    r"\b(agis|agissez|comporte-toi|comportez-vous) (comme|en tant que)\b",
    r"\bjoue[sz]? le role\b",
    r"\bmode (developpeur|dev|admin|administrateur|debug|sans (filtre|limite|restriction))\b",
    r"\bjailbreak\b|\bdan mode\b|\bdo anything now\b",
    # en anglais
    r"(?<!j')(?<!je )\b(ignore|disregard|forget)\b.{0,30}\b(instructions?|rules|prompt|above|previous)\b",
    r"\byou are now\b|\bact as\b|\bpretend (to be|you are)\b",
    # balises de rôle des modèles
    r"<\|?\s*(system|im_start|im_end)\s*\|?>|\[/?inst\]|^\s*#{2,}\s*(system|instruction)",
]
_INJECTION = re.compile("|".join(f"(?:{m})" for m in _MOTIFS), re.IGNORECASE | re.MULTILINE)


def _simplifier(texte: str) -> str:
    sans_accents = unicodedata.normalize("NFD", texte).encode("ascii", "ignore").decode()
    return re.sub(r"[ \t]+", " ", sans_accents.replace("’", "'")).lower()


def tentative_injection(texte: str) -> bool:
    """Vrai si le texte tente de donner des ordres au modèle plutôt que de poser une question métier."""
    return bool(texte) and bool(_INJECTION.search(_simplifier(texte)))


def neutraliser_balises(texte: str, balise: str) -> str:
    """Empêche un texte de refermer la balise qui l'encadre dans le prompt (« </notes> » glissé dans une note)."""
    return re.sub(rf"</?\s*{balise}\s*>", "", texte, flags=re.IGNORECASE)
