"""Seleciona palavras do OCR com confiança suficiente para apresentação ao usuário."""
import math


def recognized_text(words, minimum_confidence=80):
    accepted = []
    for word in words or []:
        text = str(word.get('text', '')).strip()
        try:
            confidence = float(word.get('confidence', -1))
        except (ValueError, TypeError):
            continue
        characters = sum(character.isalnum() for character in text)
        if not math.isfinite(confidence) or confidence < minimum_confidence:
            continue
        if not characters or characters < len(text)/2:
            continue
        if characters == 1 and not any(character.isdigit() for character in text):
            continue
        accepted.append(text)
    return ' '.join(accepted)
