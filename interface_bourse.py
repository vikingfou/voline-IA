"""Fenêtre bourse de VOLINE — première version, volontairement simple.

Un prix en grand, sa variation sur 24 h, les extrêmes du jour et une
courbe des derniers cours. Les prix arrivent en tâche de fond ; la
fenêtre ne se fige jamais.

Lancement :
    python interface_bourse.py

Le cTrader officiel branchera cette même fenêtre à l'étape suivante
(voir config.json, clé source_bourse).
"""

import sys

from voline.bourse.cours import SurveillantCours
from voline.configuration import charger_config

FOND = "#1a1626"
ENCRE = "#f2eee9"
OR = "#e8b04b"
VERT = "#57c785"
ROUGE = "#e0645f"
GRIS = "#8a8595"


def formater_prix(prix: float) -> str:
    return f"{prix:,.2f}".replace(",", " ")


def dessiner_courbe(canvas, valeurs: list, largeur: int, hauteur: int,
                    couleur: str):
    """Petite courbe des derniers cours, recalculée à chaque rafraîchissement."""
    canvas.delete("tout")
    if len(valeurs) < 2:
        return
    bas, haut = min(valeurs), max(valeurs)
    if haut - bas < 1e-9:
        haut = bas + 1e-9
    etape_x = largeur / (len(valeurs) - 1)
    points = []
    for i, valeur in enumerate(valeurs):
        x = i * etape_x
        y = hauteur - 6 - (valeur - bas) / (haut - bas) * (hauteur - 12)
        points.extend((x, y))
    canvas.create_line(*points, fill=couleur, width=2, smooth=True,
                       tags="tout")


def lancer():
    config = charger_config()
    symbole = config.get("bourse_symbole", "BTCUSDT")
    intervalle = float(config.get("bourse_intervalle", 10))

    try:
        import tkinter as tk
    except ImportError:
        print("Tkinter est manquant : réinstalle Python depuis python.org")
        print("en cochant « tcl/tk and IDLE », puis relance.")
        return 1

    fenetre = tk.Tk()
    fenetre.title("VOLINE — Bourse")
    fenetre.configure(bg=FOND)
    fenetre.geometry("520x420")

    titre = tk.Label(fenetre, text="VOLINE", font=("Segoe UI", 12, "bold"),
                     fg=OR, bg=FOND)
    titre.pack(pady=(14, 0))
    etiquette_symbole = tk.Label(fenetre, text=symbole,
                                 font=("Segoe UI", 11), fg=GRIS, bg=FOND)
    etiquette_symbole.pack()

    etiquette_prix = tk.Label(fenetre, text="…", font=("Segoe UI", 34, "bold"),
                              fg=ENCRE, bg=FOND)
    etiquette_prix.pack(pady=(8, 0))

    etiquette_variation = tk.Label(fenetre, text="",
                                   font=("Segoe UI", 13), fg=GRIS, bg=FOND)
    etiquette_variation.pack()

    etiquette_extremes = tk.Label(fenetre, text="", font=("Segoe UI", 9),
                                  fg=GRIS, bg=FOND)
    etiquette_extremes.pack()

    canvas = tk.Canvas(fenetre, width=480, height=110, bg=FOND,
                       highlightthickness=0)
    canvas.pack(pady=(12, 4))

    etiquette_etat = tk.Label(fenetre, text="Connexion aux cours…",
                              font=("Segoe UI", 9), fg=GRIS, bg=FOND)
    etiquette_etat.pack(side="bottom", pady=8)

    surveillant = SurveillantCours(symbole, intervalle)
    surveillant.actif.set()
    surveillant.start()

    def rafraichir():
        ticker = surveillant.dernier()
        if ticker is not None:
            etiquette_prix.config(text=f"{formater_prix(ticker['prix'])} $")
            variation = ticker["variation_pct"]
            signe = "+" if variation >= 0 else ""
            etiquette_variation.config(
                text=f"{signe}{variation:.2f} % sur 24 h",
                fg=VERT if variation >= 0 else ROUGE)
            etiquette_extremes.config(
                text=f"plus haut {formater_prix(ticker['plus_haut'])} $   ·   "
                     f"plus bas {formater_prix(ticker['plus_bas'])} $")
            dessiner_courbe(canvas, surveillant.historique(), 480, 110,
                            VERT if variation >= 0 else ROUGE)
            etiquette_etat.config(
                text=f"Source publique Binance · rafraîchi toutes les "
                     f"{intervalle:.0f} s · cTrader à l'étape suivante",
                fg=GRIS)
        else:
            etiquette_etat.config(
                text=f"En attente des cours… ({surveillant.erreur() or 'réseau'})",
                fg=ROUGE)
        fenetre.after(int(intervalle * 1000), rafraichir)

    def fermer():
        surveillant.arreter()
        fenetre.destroy()

    fenetre.protocol("WM_DELETE_WINDOW", fermer)
    rafraichir()
    fenetre.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(lancer())
