"""Interface de PyMiroir"""

import os
import subprocess

import streamlit as st
from google.genai.errors import APIError

from analyse import syntaxe, verifier
from assistant_ia import RECENTRAGE, generer

EXEMPLE = """import math

def moyenne(notes):
    return sum(notes) / len(notes)
"""
st.set_page_config(page_title="PyMiroir", page_icon=":material/code:", layout="wide")
etat = st.session_state


def demander(donnees, revue=False):
    # Les erreurs du fournisseur ne doivent jamais afficher la clé.
    try:
        with st.spinner("Gemini prépare sa réponse…"):
            return generer(cle, modele, donnees, revue)
    except APIError as erreur:
        st.error(f"Gemini ({erreur.code}) — vérifie la clé, le modèle et ton quota.")
    except ValueError:
        st.error("Réponse absente ou mal formée. Réessaie.")
    except Exception:  # noqa: BLE001 — ne jamais exposer les détails du fournisseur
        st.error(
            "Connexion à Gemini impossible. Vérifie le réseau et la configuration."
        )


st.html("""
<style>
.stMainBlockContainer {max-width: 950px; padding-top: 4rem;}
textarea[aria-label="Extrait Python"] {
    font: 15px/1.65 Consolas, monospace; padding: 1.1rem;
}
h1 {letter-spacing: -0.05em;}
.st-key-discussion [data-testid="stChatMessage"] {padding: 0.75rem;}
</style>
""")

titre, reglages = st.columns([4, 1], vertical_alignment="center")
titre.title(":violet[:material/code_blocks:] PyMiroir")
with reglages.popover("Réglages", icon=":material/tune:"):
    cle = os.getenv("GEMINI_API_KEY") or st.text_input("Clé Gemini", type="password")
    modele = st.text_input("Modèle Gemini", "gemini-3.8-flash")
    st.link_button("Obtenir une clé", "https://aistudio.google.com/apikey")
    st.caption(
        "Avec Gemini, Google reçoit le code, les diagnostics et les échanges utiles. Retire les données privées."
    )

outils = st.container(horizontal=True, vertical_alignment="center")
with outils:
    niveau = st.segmented_control(
        "Niveau",
        ["Débutant", "Avancé"],
        default="Débutant",
        required=True,
        label_visibility="collapsed",
    )
    with st.popover("Importer", icon=":material/upload_file:"):
        fichier = st.file_uploader("Fichier Python · 40 Ko maximum", type="py")
if fichier:
    if fichier.size > 40000:
        st.error("Choisis un fichier de moins de 40 Ko.")
        st.stop()
    try:
        code = fichier.getvalue().decode("utf-8-sig")
    except UnicodeDecodeError:
        st.error("Enregistre le fichier en UTF-8.")
        st.stop()
    st.code(code, language="python")
else:
    code = st.text_area(
        "Extrait Python",
        EXEMPLE,
        height=205,
        max_chars=8000,
        label_visibility="collapsed",
    )

# Une nouvelle entrée doit démarrer une nouvelle conversation.
entree = (code, niveau, modele, bool(cle))
if etat.get("entree") != entree or "historique" not in etat:
    etat.entree = entree
    etat.messages = []
    etat.historique = []
    etat.rapport = None
    etat.alertes = None

with st.container(horizontal=True, vertical_alignment="center"):
    lancer = st.button("Analyser", icon=":material/play_arrow:", type="primary")
    st.caption(
        "Gemini · Envoi à Google" if cle else "Local · Active Gemini dans Réglages"
    )

if lancer:
    etat.messages = []
    etat.historique = []
    etat.rapport = None
    etat.alertes = None
    if not code.strip() or len(code) > 8000:
        st.warning("Saisis un extrait non vide de 8 000 caractères maximum.")
        st.stop()
    try:
        etat.alertes = verifier(code)
    except (RuntimeError, subprocess.TimeoutExpired, OSError):
        st.error("Contrôle local indisponible. Vérifie Ruff et relance.")
        st.stop()
    if cle:
        etat.rapport = demander(
            {"code": code, "niveau": niveau, "alertes": etat.alertes}, True
        )

if etat.alertes is None:
    st.stop()
rapport = etat.rapport
if rapport:
    bilan, comparaison, discussion = st.tabs(
        ["Revue", "Code proposé", "Discussion"], key="vues", on_change="rerun"
    )
else:
    bilan = st.container()

with bilan:
    if rapport:
        st.markdown(rapport.explication)
    nombre = len(etat.alertes)
    with st.expander(
        f"Contrôles locaux · {nombre} alerte" + ("s" if nombre != 1 else ""),
        expanded=not rapport,
    ):
        for alerte in etat.alertes:
            st.text(alerte)
        if not nombre:
            st.caption("Aucune alerte détectée.")
    if not rapport:
        st.stop()
    with st.expander(f"Observations de Gemini · {len(rapport.remarques)}"):
        for remarque in rapport.remarques:
            st.markdown("- " + remarque)
        if not rapport.remarques:
            st.caption("Aucune remarque supplémentaire.")
    with st.expander("Scénario à tester"):
        st.markdown(rapport.scenario)
        st.caption("Exemple généré, non exécuté.")

with comparaison:
    avant, apres = st.columns(2)
    avant.caption("Original")
    avant.code(code, language="python", wrap_lines=True)
    apres.caption("Suggestion de Gemini")
    apres.code(rapport.correction, language="python", wrap_lines=True)
    erreur = syntaxe(rapport.correction)
    if erreur:
        st.warning("Proposition invalide — " + erreur)
    else:
        st.caption("Syntaxe vérifiée · comportement à tester")

with discussion, st.container(key="discussion"):
    for message in etat.messages:
        bulle = st.chat_message(message["role"])
        if message["role"] == "assistant":
            bulle.markdown(message["content"])
        else:
            bulle.text(message["content"])
    question = st.chat_input("Une question sur ce code ?", max_chars=1000)

if question:
    contexte = {
        "code": code,
        "niveau": niveau,
        "revue": rapport.model_dump(),
        "alertes": etat.alertes,
        "historique": etat.historique[-6:],
        "question": question,
    }
    reponse = demander(contexte)
    if reponse:
        etat.messages.append({"role": "user", "content": question})
        etat.messages.append({"role": "assistant", "content": reponse})
        # Les refus restent visibles mais ne remplacent pas les échanges utiles.
        if reponse != RECENTRAGE:
            etat.historique.extend(etat.messages[-2:])
        st.rerun()

with discussion, st.popover("Signaler", icon=":material/flag:"):
    note = st.text_area("Décris le problème sans données privées")
    st.download_button("Télécharger le signalement", note, "signalement.txt")
    st.caption("Transmets ce fichier au binôme. Aucun envoi automatique.")
