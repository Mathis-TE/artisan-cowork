"""Devis vocal : le mémo audio d'un commercial devient un devis brouillon.

1. stt.py         un modèle de reconnaissance vocale (Whisper) transcrit l'audio en texte ;
2. extraction.py  un second modèle (LLM) lit la transcription et remplit un pré-devis structuré
                  (références du catalogue, quantités, majorations, zones d'ombre) ;
3. le moteur déterministe (app/engine) chiffre ce pré-devis : le LLM ne fixe jamais un prix.
"""
