"""Première connexion de VOLINE à cTrader — à lancer une seule fois.

Ce que le script fait :
  1. ouvre la page d'autorisation cTrader dans ton navigateur ;
  2. tu te connectes avec ton compte cTrader et tu autorises VOLINE ;
  3. tu recopies le « code » de l'adresse du navigateur ici ;
  4. le jeton est enregistré localement (data/ctrader_jeton.json) ;
  5. la liste de tes comptes s'affiche, tu choisis celui à suivre.

Ensuite, dans config.json :  "bourse_source": "ctrader"

Lancement :
    python connecter_ctrader.py
"""

import sys
import webbrowser

from voline.bourse.ctrader import (
    echanger_code, lister_comptes, sauver_connexion, url_autorisation)
from voline.configuration import charger_config, resoudre_chemin


def principal():
    config = charger_config()
    client_id = config.get("ctrader_client_id", "")
    client_secret = config.get("ctrader_secret", "")
    redirect_uri = config.get("ctrader_redirect", "http://localhost:8080/")
    compte_type = config.get("ctrader_compte", "demo")

    if not client_id or not client_secret:
        print("Première étape : crée ton application sur https://openapi.ctrader.com")
        print("  (même login que ton compte cTrader) : bouton « Create app ».")
        print("Puis dans ton application : « Add new token url » ou « Add redirect urls »")
        print(f"  et ajoute exactement :  {redirect_uri}\n")
        client_id = input("Colle ton client id : ").strip()
        client_secret = input("Colle ton client secret : ").strip()
        if not client_id or not client_secret:
            print("Il faut les deux ; relance quand tu les as.")
            return 1

    lien = url_autorisation(client_id, redirect_uri)
    print("\nOuverture du navigateur pour autoriser VOLINE...")
    print("(si rien ne s'ouvre, copie-colle ce lien) :\n")
    print(lien, "\n")
    try:
        webbrowser.open(lien)
    except Exception:
        pass

    print("Connecte-toi avec ton compte cTrader et clique « Allow ».")
    print(f"Le navigateur ira alors sur {redirect_uri}?code=XXXX")
    print("(la page affichera une erreur, c'est normal).")
    code = input("\nColle la valeur du code : ").strip()
    if not code:
        print("Pas de code, pas de jeton ; relance.")
        return 1

    try:
        jeton = echanger_code(client_id, client_secret, code, redirect_uri)
    except Exception as erreur:
        print(f"Échange du code impossible : {erreur}")
        return 1
    if "accessToken" not in jeton:
        print(f"Réponse inattendue de cTrader : {jeton}")
        return 1
    print("Jeton obtenu ✓")

    connexion = {"client_id": client_id, "client_secret": client_secret,
                 "access_token": jeton["accessToken"],
                 "refresh_token": jeton.get("refreshToken", ""),
                 "compte_type": compte_type}
    print("\nLecture de tes comptes cTrader...")
    try:
        comptes = lister_comptes(connexion)
    except Exception as erreur:
        print(f"Impossible de lister les comptes : {erreur}")
        sauver_connexion(resoudre_chemin("data/ctrader_jeton.json"), connexion)
        print("Jeton sauvegardé quand même ; renseigne plus tard "
              "« account_id » dans data/ctrader_jeton.json.")
        return 1
    if not comptes:
        print("Aucun compte trouvé sur ce jeton.")
        return 1
    for i, compte in enumerate(comptes):
        genre = "réel" if compte["live"] else "démo"
        print(f"  [{i}] {compte['id']} ({genre})")
    choix = input("Numéro du compte à suivre (entrée = 0) : ").strip()
    index = int(choix) if choix.isdigit() and int(choix) < len(comptes) else 0
    connexion["account_id"] = comptes[index]["id"]

    chemin = resoudre_chemin("data/ctrader_jeton.json")
    sauver_connexion(chemin, connexion)
    print(f"\nConnexion sauvegardée : {chemin}")
    print("Dernière étape : dans config.json, mets  \"bourse_source\": \"ctrader\"")
    print("puis lance :  python interface_bourse.py")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
