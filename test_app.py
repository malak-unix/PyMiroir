"""Tests hors ligne, sans clé et sans requête à Google."""

import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from analyse import verifier
from assistant_ia import RECENTRAGE, generer


class Tests(unittest.TestCase):
    def test_syntaxe(self):
        self.assertIn("Ligne 1", verifier("def f()\n    pass")[0])

    def test_ruff(self):
        self.assertIn("F401", verifier("import math")[0])
        self.assertEqual(verifier("print(42)"), [])

    def test_sans_execution(self):
        self.assertEqual(verifier("raise ValueError('stop')"), [])

    def test_local(self):
        app = AppTest.from_file("app.py").run()
        app.button[0].click().run()
        self.assertTrue(any("F401" in t.value for t in app.text))
        app.text_area[0].set_value(" ").run()
        app.button[0].click().run()
        self.assertTrue(app.warning)

    @patch("assistant_ia.genai.Client")
    def test_chat(self, client):
        modele = client.return_value.__enter__.return_value.models
        resultat = modele.generate_content.return_value
        resultat.text = '{"explication":"Moyenne","remarques":[],"scenario":"Liste vide","correction":"print(1)"}'
        app = AppTest.from_file("app.py").run()
        app.text_input[0].set_value("factice").run()
        app.button[0].click().run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.code), 2)
        resultat.text = '{"pertinente": true, "texte": "Réponse simulée"}'
        app.chat_input[0].set_value("Pourquoi ?").run()
        self.assertEqual(len(app.chat_message), 2)
        resultat.text = '{"pertinente": false, "texte": "NE PAS AFFICHER"}'
        app.chat_input[0].set_value("Quelle météo demain ?").run()
        self.assertEqual(app.session_state["messages"][-1]["content"], RECENTRAGE)
        resultat.text = '{"pertinente": true, "texte": "Réponse simulée"}'
        app.chat_input[0].set_value("Et ensuite ?").run()
        self.assertNotIn("météo", modele.generate_content.call_args.kwargs["contents"])
        self.assertIn("Pourquoi", modele.generate_content.call_args.kwargs["contents"])
        app.text_area[0].set_value("print(2)").run()
        self.assertFalse(app.chat_message)
        resultat.text = "invalide"
        app.button[0].click().run()
        self.assertTrue(app.error)

    @patch("assistant_ia.genai.Client")
    def test_heure_locale(self, client):
        for question in ["quelle heurs est it ?", "Quelle heure est-il ?"]:
            self.assertEqual(
                generer("", "gemini-3.8-flash", {"question": question}), RECENTRAGE
            )
        client.assert_not_called()

    @patch("assistant_ia.genai.Client")
    def test_reglages(self, client):
        appel = client.return_value.__enter__.return_value.models.generate_content
        appel.return_value.text = '{"pertinente":true,"texte":"Voir la ligne 2."}'
        generer(
            "test",
            "gemini-3.8-flash",
            {"question": "Comment cette fonction calcule-t-elle les heures ?"},
        )
        config = appel.call_args.kwargs["config"]
        self.assertEqual(config["max_output_tokens"], 2048)
        self.assertEqual(config["thinking_config"]["thinking_level"], "LOW")
        appel.return_value.text = '{"explication":"Test","remarques":[],"scenario":"Test","correction":"pass"}'
        generer("test", "gemini-3.8-flash", {"code": "pass"}, revue=True)
        config = appel.call_args.kwargs["config"]
        self.assertEqual(config["max_output_tokens"], 8192)
        self.assertEqual(config["thinking_config"]["thinking_level"], "MEDIUM")
