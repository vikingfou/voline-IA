"""Mémoire de VOLINE, organisée en trois niveaux.

1. Mémoire immédiate (short_term) : les derniers échanges de la session.
2. Mémoire conversationnelle (contexte) : résumé de la discussion en cours,
   dernier sujet, dernier inconnu posé à l'utilisateur (pour les questions
   de suivi comme « et toi ? »).
3. Mémoire durable (long_term) : base SQLite dans data/voline.db — survit
   à la fermeture du programme. L'utilisateur peut la consulter et la
   corriger via les commandes /memoire et /oublier.

Connaissances stockées avec une confiance : les faits appris de
l'utilisateur (confiance 1.0) comptent plus que les hypothèses de VOLINE
(confiance 0.5) qui devront être vérifiées.
"""

import os
import sqlite3
import time
from collections import deque

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "data")
DB_PATH = os.path.join(DATA_DIR, "voline.db")
TAILLE_MEMOIRE_IMMEDIATE = 8


class Memoire:
    """Point d'entrée unique vers les trois niveaux de mémoire."""

    def __init__(self, db_path: str = DB_PATH):
        os.makedirs(DATA_DIR, exist_ok=True)
        self.db_path = db_path
        self._connexion = sqlite3.connect(db_path)
        self._creer_tables()

        self.immediate = deque(maxlen=TAILLE_MEMOIRE_IMMEDIATE)
        self.sujet_courant = None
        self.derniere_question = None
        self.attente_apprentissage = None
        self.attente_presentation = False

    def _creer_tables(self):
        cur = self._connexion.cursor()
        cur.execute(
            """CREATE TABLE IF NOT EXISTS connaissances (
                sujet TEXT PRIMARY KEY,
                valeur TEXT NOT NULL,
                source TEXT NOT NULL,
                confiance REAL NOT NULL DEFAULT 1.0,
                appris_le REAL NOT NULL
            )"""
        )
        cur.execute(
            """CREATE TABLE IF NOT EXISTS conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                moment REAL NOT NULL,
                role TEXT NOT NULL,
                message TEXT NOT NULL
            )"""
        )
        cur.execute(
            """CREATE TABLE IF NOT EXISTS preferences (
                cle TEXT PRIMARY KEY,
                valeur TEXT NOT NULL
            )"""
        )
        self._connexion.commit()

    # ---- Mémoire immédiate -------------------------------------------------

    def ajouter_echange(self, role: str, message: str):
        """Enregistre un échange dans la mémoire immédiate et l'historique."""
        self.immediate.append({"role": role, "message": message})
        cur = self._connexion.cursor()
        cur.execute(
            "INSERT INTO conversations (moment, role, message) VALUES (?, ?, ?)",
            (time.time(), role, message),
        )
        self._connexion.commit()

    def derniers_echanges(self, n: int = TAILLE_MEMOIRE_IMMEDIATE):
        return list(self.immediate)[-n:]

    # ---- Mémoire durable : connaissances -----------------------------------

    def retenir(self, sujet: str, valeur: str, source: str = "utilisateur",
                confiance: float = 1.0):
        """Stocke ou met à jour une connaissance durable."""
        cur = self._connexion.cursor()
        cur.execute(
            """INSERT INTO connaissances (sujet, valeur, source, confiance, appris_le)
               VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(sujet) DO UPDATE SET
                 valeur = excluded.valeur,
                 source = excluded.source,
                 confiance = excluded.confiance,
                 appris_le = excluded.appris_le""",
            (sujet.lower().strip(), valeur.strip(), source, confiance, time.time()),
        )
        self._connexion.commit()

    def connaitre(self, sujet: str):
        """Retourne la valeur d'une connaissance, ou None."""
        cur = self._connexion.cursor()
        cur.execute(
            "SELECT valeur FROM connaissances WHERE sujet = ?",
            (sujet.lower().strip(),),
        )
        ligne = cur.fetchone()
        return ligne[0] if ligne else None

    def rechercher(self, terme: str):
        """Recherche partielle dans les connaissances."""
        cur = self._connexion.cursor()
        cur.execute(
            "SELECT sujet, valeur FROM connaissances WHERE sujet LIKE ? OR valeur LIKE ?",
            (f"%{terme.lower().strip()}%", f"%{terme.lower().strip()}%"),
        )
        return cur.fetchall()

    def oublier(self, sujet: str) -> bool:
        cur = self._connexion.cursor()
        cur.execute("DELETE FROM connaissances WHERE sujet = ?", (sujet.lower().strip(),))
        self._connexion.commit()
        return cur.rowcount > 0

    def lister_connaissances(self):
        cur = self._connexion.cursor()
        cur.execute(
            "SELECT sujet, valeur, confiance FROM connaissances ORDER BY appris_le DESC"
        )
        return cur.fetchall()

    # ---- Mémoire durable : conversations -----------------------------------

    def compter_echanges(self) -> int:
        cur = self._connexion.cursor()
        cur.execute("SELECT COUNT(*) FROM conversations WHERE role = 'utilisateur'")
        return cur.fetchone()[0]

    def fermer(self):
        self._connexion.close()
