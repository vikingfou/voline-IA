"""Mémoire de VOLINE, organisée en cinq niveaux.

1. Mémoire immédiate (short_term) : les derniers échanges de la session.
2. Mémoire conversationnelle (contexte du cerveau) : sujet courant,
   questions en attente de réponse, attentes.
3. Mémoire durable (connaissances) : base SQLite, survit aux
   redémarrages. L'utilisateur peut la consulter et la corriger.
4. Mémoire du profil : informations personnelles structurées (prénom,
   pseudonyme, habitation, préférences) avec un statut « confirmé » ou
   « supposé » — une information confirmée n'est jamais remplacée par
   une supposition, seulement par une correction explicite.
5. Mémoire des corrections : historique de ce qui a été corrigé, pour
   apprendre de ses erreurs.

Les conversations sont indexées mot par mot (table index_mots) : la
recherche ne relit jamais toutes les conversations.
"""

import os
import re
import sqlite3
import time
from collections import deque

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "data")
DB_PATH = os.path.join(DATA_DIR, "voline.db")
TAILLE_MEMOIRE_IMMEDIATE = 8

MOT_INDEXABLE = re.compile(r"^[a-zà-ÿ']{3,}$")
MOTS_IGNORES = {
    "les", "des", "une", "son", "ses", "mais", "donc", "pour", "avec",
    "dans", "elle", "vous", "nous", "ils", "elles", "était", "etaient",
    "fait", "faire", "comme", "tout", "tous", "plus", "très", "tres",
    "bien", "sans", "leur", "leurs", "quoi", "est", "sont", "avoir",
    "mais", "chez", "quel", "quelle", "c'est",
}


class Memoire:
    """Point d'entrée unique vers les cinq niveaux de mémoire."""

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
        self.derniere_info = None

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
            """CREATE TABLE IF NOT EXISTS index_mots (
                mot TEXT NOT NULL,
                echange_id INTEGER NOT NULL,
                moment REAL NOT NULL
            )"""
        )
        cur.execute(
            "CREATE INDEX IF NOT EXISTS idx_mots ON index_mots (mot)"
        )
        cur.execute(
            """CREATE TABLE IF NOT EXISTS profil (
                attribut TEXT PRIMARY KEY,
                valeur TEXT NOT NULL,
                statut TEXT NOT NULL DEFAULT 'confirme',
                moment REAL NOT NULL
            )"""
        )
        cur.execute(
            """CREATE TABLE IF NOT EXISTS corrections (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                moment REAL NOT NULL,
                sujet TEXT NOT NULL,
                ancien TEXT,
                nouveau TEXT NOT NULL
            )"""
        )
        self._connexion.commit()

    # ---- Mémoire immédiate -------------------------------------------------

    def ajouter_echange(self, role: str, message: str):
        """Enregistre un échange : mémoire immédiate, historique, index."""
        self.immediate.append({"role": role, "message": message})
        cur = self._connexion.cursor()
        moment = time.time()
        cur.execute(
            "INSERT INTO conversations (moment, role, message) VALUES (?, ?, ?)",
            (moment, role, message),
        )
        echange_id = cur.lastrowid
        if role == "utilisateur":
            for mot in set(re.findall(r"[a-zà-ÿ']+", message.lower())):
                if MOT_INDEXABLE.match(mot) and mot not in MOTS_IGNORES:
                    cur.execute(
                        "INSERT INTO index_mots (mot, echange_id, moment) VALUES (?, ?, ?)",
                        (mot, echange_id, moment),
                    )
        self._connexion.commit()

    def derniers_echanges(self, n: int = TAILLE_MEMOIRE_IMMEDIATE):
        return list(self.immediate)[-n:]

    def rechercher_echanges(self, terme: str, limite: int = 5):
        """Retrouve des échanges passés par un mot-clé, sans tout relire."""
        cur = self._connexion.cursor()
        cur.execute(
            """SELECT c.message FROM conversations c
               JOIN index_mots i ON i.echange_id = c.id
               WHERE i.mot = ? AND c.role = 'utilisateur'
               ORDER BY i.moment DESC LIMIT ?""",
            (terme.lower(), limite),
        )
        return [ligne[0] for ligne in cur.fetchall()]

    def echanges_tous(self, role: str = None, limite: int = 500):
        """Les messages les plus récents, du plus ancien au plus récent.

        Sert à la collecte d'entraînement hors utilisation : relire les
        conversations pour les transformer en exemples d'apprentissage.
        """
        requete = "SELECT message FROM conversations"
        parametres = []
        if role:
            requete += " WHERE role = ?"
            parametres.append(role)
        requete += " ORDER BY id DESC LIMIT ?"
        parametres.append(int(limite))
        lignes = self._connexion.execute(requete, parametres).fetchall()
        return [message for (message,) in reversed(lignes)]

    # ---- Mémoire du profil ---------------------------------------------------

    def profil_retenir(self, attribut: str, valeur: str,
                       statut: str = "confirme", forcer: bool = False) -> bool:
        """Enregistre une information personnelle.

        Une information « confirmée » n'est jamais remplacée par une
        « supposition ». La remplacer exige une correction explicite
        (forcer=True).
        """
        cur = self._connexion.cursor()
        cur.execute("SELECT valeur, statut FROM profil WHERE attribut = ?",
                    (attribut,))
        existant = cur.fetchone()
        if existant:
            if existant[1] == "confirme" and not forcer:
                return False
            cur.execute(
                "INSERT INTO corrections (moment, sujet, ancien, nouveau) VALUES (?, ?, ?, ?)",
                (time.time(), attribut, existant[0], valeur),
            )
        cur.execute(
            """INSERT INTO profil (attribut, valeur, statut, moment)
               VALUES (?, ?, ?, ?)
               ON CONFLICT(attribut) DO UPDATE SET
                 valeur = excluded.valeur, statut = excluded.statut,
                 moment = excluded.moment""",
            (attribut, valeur, statut, time.time()),
        )
        self._connexion.commit()
        return True

    def profil_lire(self, attribut: str):
        cur = self._connexion.cursor()
        cur.execute("SELECT valeur FROM profil WHERE attribut = ?", (attribut,))
        ligne = cur.fetchone()
        return ligne[0] if ligne else None

    def profil_lister(self):
        cur = self._connexion.cursor()
        cur.execute("SELECT attribut, valeur, statut FROM profil ORDER BY moment")
        return cur.fetchall()

    def compter_corrections(self) -> int:
        cur = self._connexion.cursor()
        cur.execute("SELECT COUNT(*) FROM corrections")
        return cur.fetchone()[0]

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
