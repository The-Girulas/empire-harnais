---
fiche: probleme
redacteur: default                 # le seul profil qui écrit cette fiche
id: P-AAAA-MM-JJ-01
titre: L'écart, en une phrase
statut: ouverte                    # ouverte | close
ouverte_le: AAAA-MM-JJ
ouverte_par: celui qui a vu l'écart
incident: null                     # lien vers le rapport d'incident, s'il y en a un
ecart: Ce qui devait se passer, et ce qui s'est passé.
pourquoi_raisonnable: Ce qui a rendu l'erreur raisonnable pour celui qui l'a commise (sans blâme).
attenuation:                       # contenir : la rustine est permise ici, notée comme telle
  - action: Le geste qui contient le dommage.
    date: AAAA-MM-JJ
    preuve: null
causes:                            # au pluriel, chacune sur preuve
  - id: C1
    enonce: La cause, en une phrase.
    preuve: Journal, fichier et ligne, commit.
cas_semblables:                    # la même cause a-t-elle produit, ou peut-elle produire, le même écart ailleurs ?
  cherche_le: AAAA-MM-JJ
  ou: Où et comment on a cherché.
  trouves: []                      # chaque cas : {cas: …, sort: corrigé par K1 | fiche P-… | sans objet}
corrections:                       # traiter la cause ; une atténuation ne va jamais ici
  - id: K1
    traite: [C1]                   # les causes que cette correction traite
    niveau: regle                  # action (boucle simple) | regle (double boucle)
    objet: La règle corrigée (skill, playbook, outil, porte, SOUL, fiche d'arme).
    description: Ce qui change.
    preuve: Commit, essai.
    date: AAAA-MM-JJ
efficacite:                        # la fiche ne se ferme qu'une fois l'écart vu ne plus revenir
  constatee: false
  constatee_le: null
  observation: Ce qu'on a vu.
  preuve: null
close_le: null
close_par: null                    # Amadeus (default), quand l'efficacité est constatée
---

# P-AAAA-MM-JJ-01 · L'écart, en une phrase

Notes libres. Contrôle avant la clôture : `empire registre controle-probleme <cette fiche>`.
