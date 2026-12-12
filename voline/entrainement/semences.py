"""Semences de VOLINE : les exemples fondateurs de sa lecture du français.

Chaque intention connue du cerveau y est représentée par plusieurs
formulations : familières, fautives, abrégées. Ces exemples sont
inclus **intégralement** à chaque entraînement hors utilisation : ils
forment la base stable de VOLINE et l'empêchent d'oublier ce qu'elle
sait déjà quand elle apprend de nouvelles conversations.

Les étiquettes correspondent exactement aux intentions de
voline.language.analyseur (INDICES), plus les intentions de repli
(QUESTION, DONNER_INFO, DISCOURS) sur lesquelles le réseau doit
progresse le plus.
"""

SEMENCES = {
    "SALUTATION": [
        "salut", "salu", "slt", "bonjour", "bonjhr", "bonsoir voline",
        "coucou", "yo", "hey salut toi", "hello c'est moi",
        "coucou tu es là ?", "salut comment tu vas",
    ],
    "AUREVOIR": [
        "au revoir", "à demain", "a demain", "bonne nuit", "ciao",
        "je m'en vais", "bye bye", "adieu voline", "je pars là",
        "bon je vais dormir bonne nuit",
    ],
    "MERCI": [
        "merci", "merci beaucoup", "merci bcp", "nickel merci",
        "c'est très gentil merci", "merci pour ton aide",
        "super merci voline", "thanks",
    ],
    "PLEASANTERIE": [
        "raconte une blague", "raconte moi une blague", "une blague !",
        "fais moi rire", "tu connais des blagues", "mdr", "ptdr",
        "dis moi quelque chose de drôle", "tu es drôle aujourd'hui",
    ],
    "CHANGEMENT_SUJET": [
        "passons à autre chose", "on change de sujet", "parlons de foot",
        "parlons d'autre chose", "bref on dira ce qu'on veut",
        "autre chose maintenant", "laisse tomber on parle d'autre chose",
    ],
    "REPRENDRE": [
        "où on en était ?", "ou on en etait", "on reprenait où ?",
        "reprends où on s'est arrêté", "on en était où hier",
        "tu te souviens où on en était",
    ],
    "HEURE_DATE": [
        "quelle heure est-il", "il est quelle heure", "quel jour on est",
        "quelle date aujourd'hui", "on est quel jour",
        "tu sais quelle heure il est",
    ],
    "CALCUL": [
        "combien font 3+4", "calcule 12*8", "combien fait 100 moins 37",
        "combien ça fait 5 fois 6", "45+12", "combien font 9 divisé par 3",
    ],
    "CORRECTION": [
        "c'est faux", "tu te trompes", "non c'est pas ça",
        "je voulais dire autre chose", "en fait c'est plutôt ça",
        "je me suis trompé", "pas ça du tout", "tu dis n'importe quoi",
    ],
    "QUESTION_PROFIL": [
        "comment je m'appelle ?", "quel est mon prénom",
        "tu te souviens de mon prénom ?", "qui suis-je",
        "tu te rappelles de mon nom", "mon prénom c'est quoi déjà",
    ],
    "PSEUDO": [
        "mon pseudo est falco", "mon surnom c'est viking",
        "mon surnom c'est chef", "mon pseudo c'est loup",
        "mon pseudo c'est minette", "mon surnom c'est renard",
    ],
    "PRESENTATION": [
        "je m'appelle antonin", "moi c'est julie", "mon prénom est marie",
        "mon nom c'est dubois", "appelle moi thomas", "moi c'est lucas",
        "je m'appelle sophie", "mon prénom c'est karim",
    ],
    "QUESTION_CAPITALE": [
        "quelle est la capitale de la france",
        "capitale du japon", "c'est quoi la capitale de l'italie",
        "quelle est la capitale de l'allemagne",
    ],
    "QUESTION_LOCALISATION": [
        "où se trouve la tour eiffel", "ou se trouve paris",
        "dans quel pays se trouve lyon", "où est situé le mont blanc",
        "dans quelle région se trouve Nice",
    ],
    "QUESTION_PERSONNE": [
        "qui est napoleon", "qui était victor hugo",
        "qui est emmanuel macron", "qui sont les beatles",
    ],
    "QUESTION_DEF": [
        "c'est quoi une action", "qu'est-ce que l'inflation",
        "que veut dire diversification", "que signifie un ETF",
        "tu sais ce que c'est la bourse",
    ],
    "QUESTION_POURQUOI": [
        "pourquoi le ciel est bleu", "pourquoi la bourse monte",
        "pourquoi il pleut tout le temps", "pourquoi tu demandes ça",
    ],
    "QUESTION_COMMENT": [
        "comment ça marche", "comment tu fonctionnes",
        "comment tu marches exactement", "comment ça marche la bourse",
        "comment tu sais faire tout ça",
    ],
    "HUMEUR_POSITIVE": [
        "je vais bien", "ça va bien", "je suis content aujourd'hui",
        "super bonne journée", "génial tout marche", "je suis heureux",
        "je suis ravie de te parler", "trop bien j'ai gagné",
    ],
    "HUMEUR_NEGATIVE": [
        "je vais pas bien", "je suis fatigué", "jsui fatigue",
        "je suis triste", "je suis déprimé", "je suis stressé",
        "pas le moral aujourd'hui", "journée pourrie",
        "je vais mal je crois", "chui crevé",
        "je suis vidé ce soir", "je sens que je craque",
        "j'en ai marre", "j'en ai marre de tout",
        "journée de fou, j'en peux plus", "je suis au fond du trou",
    ],
    "COMMENT_VA": [
        "ça va", "comment vas-tu", "comment tu vas",
        "comment tu te sens", "ca va voline", "tu vas bien ?",
        "et toi ça va",
    ],
    "ET_TOI": [
        "et toi", "et vous", "et toi tu vas bien", "et toi alors",
    ],
    "COMPLIMENT": [
        "tu es adorable", "tu es la meilleure", "bien joué", "bravo voline",
        "tu es très intelligente", "tu es sympa comme tout",
        "tu es vraiment gentille", "j'adore discuter avec toi",
    ],
    "CRITIQUE": [
        "tu es bête", "tu es nulle", "c'est nul ce que tu dis",
        "tu fais pas l'affaire", "t'es vraiment nul",
    ],
    "OUBLIER": [
        "oublie que je travaille à lyon", "oublie ça",
        "efface ce que tu sais sur le foot", "supprime cette info",
        "oublie tout sur mon pseudo",
    ],
    "APPRENDRE": [
        "retiens que paris est la capitale de la france",
        "apprends que j'aime le foot", "note que je travaille demain",
        "retiens que mon sport préféré est le rugby",
        "apprends que j'ai une réunion lundi",
        "apprends que la banque centrale relève les taux",
        "retiens que je déteste les courgettes",
    ],
    "AFFIRMATION": [
        "oui", "ouais", "ok", "d'accord", "bien sûr", "yep",
        "carrément", "oui tout à fait", "ok je valide",
    ],
    "NEGATION": [
        "non", "nan", "nope", "pas du tout", "jamais",
        "pas cette fois", "je ne crois pas", "certainement pas",
    ],
    "QUESTION": [
        "les taux vont-ils baisser cette année ?",
        "tu penses quoi de tesla ?",
        "c'est risqué le levier ?",
        "je dois vendre maintenant ?",
        "tu en penses quoi toi ?",
        "l'or c'est un bon placement selon toi ?",
        "tu crois que ça va remonter ?",
    ],
    "DONNER_INFO": [
        "je travaille dans la finance",
        "mon livre préféré parle de bourse",
        "j'investis chaque mois un peu d'argent",
        "j'aimerais apprendre le trading",
        "j'ai ouvert un pea l'année dernière",
        "je regarde les cours le matin",
    ],
    "DISCOURS": [
        "hmm intéressant", "je réfléchis", "bof", "peut être",
        "c'est à voir", "tiens tiens", "ah oui quand même",
        "je note ça dans un coin",
    ],
}
