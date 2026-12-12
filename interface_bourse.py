"""Fenêtre bourse de VOLINE — cours en direct et chandeliers OHLC.

Prix en grand, variation, extrêmes du jour, et une vraie grille de
chandeliers japonais (corps + mèches) qui se forme en direct, la
dernière bougie étant mise à jour avec le prix temps réel. Boutons
M1/M5/M15/M30/H1 pour changer d'unité de temps.

Deux sources possibles (config.json, clé `bourse_source`) :
  - « binance » : API publique, sans clé (par défaut) ;
  - « ctrader » : l'API officielle cTrader, après
      python connecter_ctrader.py
    (nécessite pip install ctrader-open-api).

Lecture seule : VOLINE consulte les prix, elle ne passe aucun ordre.
"""

import os
import sys

from voline.bourse.cours import SurveillantCours
from voline.configuration import charger_config, resoudre_chemin

FOND = "#1a1626"
ENCRE = "#f2eee9"
OR = "#e8b04b"
VERT = "#57c785"
ROUGE = "#e0645f"
GRIS = "#8a8595"
UNITES = ["M1", "M5", "M15", "M30", "H1"]


def formater_prix(prix: float) -> str:
    return f"{prix:,.2f}".replace(",", " ")


def dessiner_chandeliers(canvas, bougies: list, largeur: int, hauteur: int):
    """Grille de chandeliers japonais (corps + mèches), la dernière en direct."""
    canvas.delete("tout")
    if len(bougies) < 2:
        return
    bas = min(b["plus_bas"] for b in bougies)
    haut = max(b["plus_haut"] for b in bougies)
    marge = (haut - bas) * 0.05 or 1e-9
    bas, haut = bas - marge, haut + marge
    pas = largeur / len(bougies)
    corps = max(pas * 0.55, 2.0)

    def y(prix):
        return hauteur - 4 - (prix - bas) / (haut - bas) * (hauteur - 8)

    for i, bougie in enumerate(bougies):
        x = i * pas + pas / 2
        couleur = VERT if bougie["cloture"] >= bougie["ouverture"] else ROUGE
        canvas.create_line(x, y(bougie["plus_haut"]), x, y(bougie["plus_bas"]),
                           fill=couleur, width=1, tags="tout")
        haut_corps, bas_corps = sorted((y(bougie["ouverture"]),
                                        y(bougie["cloture"])))
        if haut_corps - bas_corps < 1:
            bas_corps = haut_corps + 1
        canvas.create_rectangle(x - corps / 2, haut_corps, x + corps / 2,
                                bas_corps, fill=couleur, outline=couleur,
                                tags="tout")


def creer_source(config):
    """La source de cours selon config : cTrader si connecté, sinon Binance."""
    symbole = config.get("bourse_symbole", "BTCUSDT")
    intervalle = float(config.get("bourse_intervalle", 5))
    unite = config.get("bourse_unite", "M1")

    if config.get("bourse_source", "binance") == "ctrader":
        try:
            from voline.bourse.ctrader import SourceCtrader, charger_connexion
            connexion = charger_connexion(
                resoudre_chemin(os.path.join("data", "ctrader_jeton.json")))
            return SourceCtrader(connexion, symbole=symbole, unite=unite)
        except FileNotFoundError:
            print("Pas encore de connexion cTrader : lance d'abord "
                  "python connecter_ctrader.py — source Binance utilisée.")
        except ImportError as erreur:
            print(f"cTrader indisponible ({erreur}) : installe "
                  "pip install ctrader-open-api — source Binance utilisée.")
        except Exception as erreur:
            print(f"cTrader indisponible ({erreur}) — source Binance utilisée.")
    return SurveillantCours(symbole, intervalle, unite_bougies=unite)


def lancer():
    config = charger_config()
    intervalle = float(config.get("bourse_intervalle", 5))
    unite = config.get("bourse_unite", "M1")

    try:
        import tkinter as tk
    except ImportError:
        print("Tkinter est manquant : réinstalle Python depuis python.org")
        print("en cochant « tcl/tk and IDLE », puis relance.")
        return 1

    fenetre = tk.Tk()
    fenetre.title("VOLINE — Bourse")
    fenetre.configure(bg=FOND)
    fenetre.geometry("680x520")

    titre = tk.Label(fenetre, text="VOLINE", font=("Segoe UI", 12, "bold"),
                     fg=OR, bg=FOND)
    titre.pack(pady=(10, 0))
    etiquette_symbole = tk.Label(fenetre, text=config.get("bourse_symbole", ""),
                                 font=("Segoe UI", 11), fg=GRIS, bg=FOND)
    etiquette_symbole.pack()

    etiquette_prix = tk.Label(fenetre, text="…", font=("Segoe UI", 32, "bold"),
                              fg=ENCRE, bg=FOND)
    etiquette_prix.pack(pady=(6, 0))

    etiquette_variation = tk.Label(fenetre, text="", font=("Segoe UI", 12),
                                   fg=GRIS, bg=FOND)
    etiquette_variation.pack()

    etiquette_extremes = tk.Label(fenetre, text="", font=("Segoe UI", 9),
                                  fg=GRIS, bg=FOND)
    etiquette_extremes.pack()

    etiquette_ohlc = tk.Label(fenetre, text="", font=("Consolas", 9),
                              fg=ENCRE, bg=FOND)
    etiquette_ohlc.pack(pady=(6, 0))

    canvas = tk.Canvas(fenetre, width=640, height=230, bg=FOND,
                       highlightthickness=0)
    canvas.pack(pady=(6, 4))

    ligne_boutons = tk.Frame(fenetre, bg=FOND)
    ligne_boutons.pack()
    boutons = {}

    etiquette_etat = tk.Label(fenetre, text="Connexion aux cours…",
                              font=("Segoe UI", 9), fg=GRIS, bg=FOND)
    etiquette_etat.pack(side="bottom", pady=6)

    source = creer_source(config)

    def choisir_unite(u):
        source.changer_unite(u)
        for cle, bouton in boutons.items():
            bouton.config(fg=OR if cle == u else GRIS)

    for u in UNITES:
        bouton = tk.Button(ligne_boutons, text=u,
                           command=lambda u=u: choisir_unite(u),
                           font=("Segoe UI", 9, "bold"), bg=FOND, fg=GRIS,
                           activebackground=FOND, activeforeground=OR,
                           relief="flat", cursor="hand2")
        bouton.pack(side="left", padx=6)
        boutons[u] = bouton
    boutons[unite if unite in boutons else "M1"].config(fg=OR)

    def rafraichir():
        ticker = source.dernier()
        bougies = source.bougies()
        if ticker is not None:
            etiquette_prix.config(text=f"{formater_prix(ticker['prix'])} $")
            variation = ticker.get("variation_pct", 0.0)
            signe = "+" if variation >= 0 else ""
            libelle = "sur 24 h" if isinstance(source, SurveillantCours) \
                else f"sur {len(bougies)} bougies"
            etiquette_variation.config(
                text=f"{signe}{variation:.2f} % {libelle}",
                fg=VERT if variation >= 0 else ROUGE)
            if isinstance(source, SurveillantCours):
                etiquette_extremes.config(
                    text=f"plus haut {formater_prix(ticker['plus_haut'])} $   ·   "
                         f"plus bas {formater_prix(ticker['plus_bas'])} $")
            if bougies:
                b = bougies[-1]
                etiquette_ohlc.config(
                    text=f"O {formater_prix(b['ouverture'])}  "
                         f"H {formater_prix(b['plus_haut'])}  "
                         f"L {formater_prix(b['plus_bas'])}  "
                         f"C {formater_prix(b['cloture'])}")
                dessiner_chandeliers(canvas, bougies, 640, 230)
            nom_source = "publique Binance" if isinstance(source, SurveillantCours) \
                else "cTrader"
            etiquette_etat.config(
                text=f"Source {nom_source} · lecture seule · "
                     f"rafraîchi toutes les {intervalle:.0f} s",
                fg=GRIS)
        else:
            etiquette_etat.config(
                text=f"En attente des cours… ({source.erreur() or 'réseau'})",
                fg=ROUGE)
        fenetre.after(int(intervalle * 1000), rafraichir)

    def fermer():
        source.arreter()
        fenetre.destroy()

    fenetre.protocol("WM_DELETE_WINDOW", fermer)
    rafraichir()
    fenetre.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(lancer())
