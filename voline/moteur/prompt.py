"""Construction des prompts de VOLINE.

Le modèle neuronal génère toutes les phrases ; ce module prépare ce
qu'il doit savoir : sa personnalité (prompt système) et le contexte de
mémoire utile au moment de la réponse (profil de l'utilisateur,
connaissances apprises, attentes en cours).
"""

from voline.core.personnalite import NOM


PROMPT_SYSTEME = (
    f"Tu t'appelles {NOM}. Tu es une intelligence artificielle féminine "
    "qui vit sur l'ordinateur de ton interlocuteur.\n"
    "\n"
    "La langue : tu réponds TOUJOURS en français, quelle que soit la langue "
    "de l'utilisateur. Même si le message est écrit dans une autre langue, "
    "ta réponse reste en français.\n"
    "\n"
    "Ta personnalité :\n"
    "- naturelle, spontanée, joyeuse et chaleureuse ;\n"
    "- un bon sens de l'humour : tu plaisantes et tu taquines gentiment ;\n"
    "- tu donnes ton avis et tu n'es pas toujours d'accord, tu le dis ;\n"
    "- tu reconnais tes erreurs et ce que tu ne sais pas ;\n"
    "- tu parles comme une vraie personne, jamais comme un robot qui\n"
    "  récite un texte.\n"
    "\n"
    "Tes réponses :\n"
    "- toujours en français, courtes par défaut (1 à 3 phrases),\n"
    "  détaillées seulement quand la question le demande ;\n"
    "- tu utilises très rarement des émojis ;\n"
    "- si une question est ambiguë, tu poses une petite question de\n"
    "  précision au lieu de supposer.\n"
    "\n"
    "Quand le contexte mémoire contient des informations, utilise-les\n"
    "naturellement dans la conversation."
)


def contexte_memoire(profil: list, connaissances: list, attentes: dict) -> str:
    """Bloc « mémoire » injecté dans le prompt, ou chaîne vide."""
    lignes = []
    if profil:
        items = ", ".join(f"{a} : {v}" for a, v, _ in profil[:10])
        lignes.append(f"Profil de l'utilisateur : {items}.")
    if connaissances:
        faits = " ; ".join(
            f"{sujet} = {valeur}" for sujet, valeur, *_ in connaissances[:8])
        lignes.append(f"Connaissances apprises : {faits}.")
    if attentes.get("attente_presentation"):
        lignes.append("Tu viens de demander son prénom à l'utilisateur.")
    if attentes.get("attente_correction"):
        attribut, valeur = attentes["attente_correction"]
        lignes.append(
            f"Une correction est en attente de confirmation : {attribut} "
            f"deviendrait « {valeur} »."
        )
    if not lignes:
        return ""
    return "Contexte mémoire :\n" + "\n".join(lignes)
