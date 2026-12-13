"""Contrôles locaux. Le programme soumis n'est jamais lancé."""

import json
import subprocess
import sys


def syntaxe(code):
    # compile vérifie le code sans l'exécuter.
    try:
        compile(code, "<extrait>", "exec")
    except SyntaxError as erreur:
        return f"Ligne {erreur.lineno} — {erreur.msg}"
    except (ValueError, RecursionError, OverflowError):
        return "Extrait invalide ou trop complexe."
    return ""


def verifier(code):
    erreur = syntaxe(code)
    if erreur:
        return [erreur]

    # Le tiret final indique à Ruff de lire le texte fourni sur son entrée standard.
    commande = [
        sys.executable,
        "-m",
        "ruff",
        "check",
        "--isolated",
        "--select=E4,E7,E9,F",
        "--output-format=json",
        "-",
    ]
    resultat = subprocess.run(
        commande,
        check=False,
        input=code,
        capture_output=True,
        encoding="utf-8",
        timeout=10,
    )
    if resultat.returncode not in (0, 1):
        raise RuntimeError("Ruff indisponible. Vérifie l’installation des dépendances.")
    alertes = []
    for probleme in json.loads(resultat.stdout):
        ligne = probleme["location"]["row"]
        alertes.append(f"Ligne {ligne} · {probleme['code']} — {probleme['message']}")
    return alertes
