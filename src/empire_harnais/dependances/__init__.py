"""Les dépendances des plugins de Hermes (paquet B6, porté des outils d'A8).

- `verifier` : les dépendances de chaque plugin retenu sont-elles déclarées par la voie native,
  au verrou, installées ? (lecture seule)
- `catalogue` : les modifications locales des plugins installés depuis un dépôt, relevées sur
  copie (git ne tourne jamais sous la racine de Hermes).
- `essai` : la résolution à blanc de PM avec des manifestes candidats (script autonome, lancé
  par l'interpréteur de la passerelle).
"""
