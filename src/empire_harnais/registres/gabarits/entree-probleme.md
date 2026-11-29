## P-AAAA-MM-JJ-01 · L'écart, en une phrase

```yaml
id: P-AAAA-MM-JJ-01
titre: L'écart, en une phrase
statut: ouverte                    # ouverte | close
ouverte_le: AAAA-MM-JJ
ouverte_par: celui qui a vu l'écart
incident: null
ecart: Ce qui devait se passer, et ce qui s'est passé.
pourquoi_raisonnable: Ce qui a rendu l'erreur raisonnable pour celui qui l'a commise.
attenuation:                       # contenir : la rustine est permise ici, notée comme telle
  - action: Le geste qui contient le dommage.
    date: AAAA-MM-JJ
causes:                            # au pluriel, chacune sur preuve
  - id: C1
    enonce: La cause, en une phrase.
    preuve: Journal, fichier et ligne, commit.
cas_semblables:
  cherche_le: AAAA-MM-JJ
  ou: Où et comment on a cherché.
  trouves: []                      # chaque cas : {cas: …, sort: …}
corrections:                       # traiter la cause ; une atténuation ne va jamais ici
  - id: K1
    traite: [C1]
    niveau: regle                  # action | regle
    objet: La règle corrigée.
    description: Ce qui change.
    preuve: Commit, essai.
    date: AAAA-MM-JJ
efficacite:
  constatee: false
  constatee_le: null
  observation: Ce qu'on a vu.
  preuve: null
close_le: null
close_par: null
```

Texte libre : le récit, les liens.
