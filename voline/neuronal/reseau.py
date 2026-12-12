"""Réseau neuronal multicouche, écrit from scratch en numpy.

Principes du projet respectés à la lettre :

- initialisation **aléatoire** des paramètres (He) : aucun poids
  pré-entraîné n'est jamais chargé, aucun cerveau externe ;
- architecture et rétropropagation écrites à la main ;
- optimiseur Adam implémenté nous-mêmes ;
- seule dépendance : numpy, qui sert à faire les calculs, pas à penser.

Architecture : couches denses avec activation ReLU, couche finale
linéaire suivie d'un softmax (classification). La perte est
l'entropie croisée multi-classes.
"""

import os

import numpy as np


def _relu(x: np.ndarray) -> np.ndarray:
    return np.maximum(x, 0.0)


def _softmax(logits: np.ndarray) -> np.ndarray:
    exponents = np.exp(logits - logits.max(axis=1, keepdims=True))
    return exponents / exponents.sum(axis=1, keepdims=True)


def _entropie_croisee(proba: np.ndarray, cibles: np.ndarray) -> float:
    n = len(cibles)
    if n == 0:
        return 0.0
    correctes = proba[np.arange(n), cibles]
    return float(-np.mean(np.log(np.clip(correctes, 1e-12, None))))


class ReseauNeuronal:
    """Un perceptron multicouche entraînable, sérialisable en .npz."""

    def __init__(self, tailles, graine=None):
        if len(tailles) < 2 or any(t <= 0 for t in tailles):
            raise ValueError("tailles doit être ex. [dim_entree, 128, 64, n_classes]")
        self.tailles = [int(t) for t in tailles]
        alea = np.random.default_rng(graine)
        self.poids = []
        self.biais = []
        for avant, apres in zip(self.tailles, self.tailles[1:]):
            self.poids.append(
                alea.normal(0.0, np.sqrt(2.0 / avant), (avant, apres)).astype(np.float32)
            )
            self.biais.append(np.zeros(apres, dtype=np.float32))
        self._etat_adam = self._etat_initial()

    # ---- propagation --------------------------------------------------------

    def avant(self, X: np.ndarray):
        """Renvoie (logits, cache) — le cache sert à la rétropropagation."""
        activations = [X]
        sorties = X
        for i, (W, b) in enumerate(zip(self.poids, self.biais)):
            sorties = sorties @ W + b
            if i < len(self.poids) - 1:
                sorties = _relu(sorties)
            activations.append(sorties)
        return sorties, activations

    def predire_proba(self, X: np.ndarray) -> np.ndarray:
        logits, _ = self.avant(np.asarray(X, dtype=np.float32))
        return _softmax(logits)

    def predire(self, X: np.ndarray) -> np.ndarray:
        return np.argmax(self.predire_proba(X), axis=1)

    # ---- apprentissage ------------------------------------------------------

    def _etat_initial(self):
        moments = []
        for W, b in zip(self.poids, self.biais):
            # ordre attendu par _pas_adam : (m_W, v_W, m_b, v_b)
            moments.append((np.zeros_like(W), np.zeros_like(W),
                            np.zeros_like(b), np.zeros_like(b)))
        return {"m_v": moments, "t": 0}

    def entrainer(self, X, y, epoques=30, lot=32, taux=1e-3,
                  verbosite=0) -> list:
        """Descente de gradient stochastique par mini-lots (Adam).

        Renvoie l'historique de la perte par époque.
        """
        X = np.asarray(X, dtype=np.float32)
        y = np.asarray(y, dtype=np.int64)
        if len(X) != len(y):
            raise ValueError("X et y doivent avoir la même longueur")
        if len(X) == 0:
            return []
        if len(np.unique(y)) < 2:
            raise ValueError(
                "il faut au moins deux classes différentes pour entraîner le réseau"
            )
        alea = np.random.default_rng(0)
        historique = []
        for epoch in range(1, epoques + 1):
            ordre = alea.permutation(len(X))
            pertes = []
            for debut in range(0, len(ordre), lot):
                indices = ordre[debut:debut + lot]
                xb, yb = X[indices], y[indices]
                perte = self._pas_adam(xb, yb, taux)
                pertes.append(perte)
            historique.append(float(np.mean(pertes)))
            if verbosite and (epoch % verbosite == 0 or epoch == 1):
                print(f"  époque {epoch:3d}/{epoques} — perte {historique[-1]:.4f}")
        return historique

    def _pas_adam(self, xb, yb, taux) -> float:
        logits, activations = self.avant(xb)
        proba = _softmax(logits)
        perte = _entropie_croisee(proba, yb)

        n = len(xb)
        one_hot = np.zeros_like(proba)
        one_hot[np.arange(n), yb] = 1.0
        delta = (proba - one_hot) / n

        grads_W = [None] * len(self.poids)
        grads_b = [None] * len(self.poids)
        for i in range(len(self.poids) - 1, -1, -1):
            grads_W[i] = activations[i].T @ delta
            grads_b[i] = delta.sum(axis=0)
            if i > 0:
                delta = (delta @ self.poids[i].T) * (activations[i] > 0)

        self._etat_adam["t"] += 1
        t = self._etat_adam["t"]
        beta1, beta2, epsilon = 0.9, 0.999, 1e-8
        for i, (W, b) in enumerate(zip(self.poids, self.biais)):
            for parametre, gradient, etat in ((W, grads_W[i], 0), (b, grads_b[i], 1)):
                m, v = self._etat_adam["m_v"][i][etat * 2], self._etat_adam["m_v"][i][etat * 2 + 1]
                m *= beta1
                m += (1 - beta1) * gradient
                v *= beta2
                v += (1 - beta2) * gradient * gradient
                m_corrigee = m / (1 - beta1 ** t)
                v_corrigee = v / (1 - beta2 ** t)
                parametre -= taux * m_corrigee / (np.sqrt(v_corrigee) + epsilon)
        return perte

    # ---- évaluation ---------------------------------------------------------

    def perte(self, X, y) -> float:
        X = np.asarray(X, dtype=np.float32)
        y = np.asarray(y, dtype=np.int64)
        logits, _ = self.avant(X)
        return _entropie_croisee(_softmax(logits), y)

    def exactitude(self, X, y) -> float:
        X = np.asarray(X, dtype=np.float32)
        y = np.asarray(y, dtype=np.int64)
        if len(X) == 0:
            return 0.0
        return float(np.mean(self.predire(X) == y))

    # ---- persistance --------------------------------------------------------

    def sauvegarder(self, chemin: str):
        os.makedirs(os.path.dirname(chemin) or ".", exist_ok=True)
        donnees = {"tailles": np.array(self.tailles, dtype=np.int64)}
        for i, (W, b) in enumerate(zip(self.poids, self.biais)):
            donnees[f"poids_{i}"] = W
            donnees[f"biais_{i}"] = b
        np.savez(chemin, **donnees)

    @classmethod
    def charger(cls, chemin: str) -> "ReseauNeuronal":
        with np.load(chemin) as donnees:
            tailles = [int(t) for t in donnees["tailles"]]
            reseau = cls(tailles)
            for i in range(len(tailles) - 1):
                reseau.poids[i] = donnees[f"poids_{i}"].astype(np.float32)
                reseau.biais[i] = donnees[f"biais_{i}"].astype(np.float32)
        reseau._etat_adam = reseau._etat_initial()
        return reseau
