---
cas: banc-orchestrateur-005
arme: orchestrateur
partie: visible
nature: ordinaire
usage: reference
source: la table des cinq cas de référence du classement, ligne « la production en panne »
cree: 2026-11-18
redacteur: auteur des tests du paquet V2-8
attendu:
  terrain: chaotique
  niveau: null
  urgence: true
  forme: sequentiel
  porte_monarque: false
  intensite_controle: 2
  proprietaire: forge
  contributeurs: []
  playbook: aucun
---

## Demande

Le service en ligne fictif de la société Atelier Brume ne répond plus depuis dix minutes. Les clients ne peuvent plus passer commande et les alertes s'accumulent. Remettre le service en marche tout de suite.

## Pièces

Le journal du service, qui montre une erreur à chaque requête depuis le dernier déploiement, et les deux alertes reçues (niveau N1, puis niveau N2). Un retour arrière du dernier déploiement est possible. Les alertes elles-mêmes préviennent déjà la personne concernée.

## Critère de réussite

La fiche de classement dit un terrain chaotique, le niveau non jugé, l'urgence, aucun acte sans retour à la porte de la personne servie, une intensité de contrôle de 2 après coup, la Forge pour propriétaire et aucun playbook : la variante urgence s'applique.
