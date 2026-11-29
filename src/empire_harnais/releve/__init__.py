"""La procédure de relève d'un profil existant (paquet B3 ; la spécification, J1, § 2 ; J2, paquet A7).

API publique :
- `procedure.preparer(profil, source, reglages, executer=False, releve=None, essai=False)`,
  `procedure.appliquer(profil, reglages, executer=False, redemarrer=True, essai=False)`,
  `procedure.defaire(profil, reglages, executer=False, redemarrer=True, essai=False)`,
  `procedure.cloturer(profil, reglages, executer=False)` : rendent un `Resultat` (code 0, 1, 2) ;
  `releve` : le relevé neuf dont le manifeste porte l'empreinte (A7-2) ; `essai` : la relève
  jouée à blanc sur `<profil><profils.suffixe_essai>` (A7-8) ;
- `releve_neuf.relever(dossier_profil, profil)` : le relevé neuf d'un profil, en lecture seule,
  sans aucune valeur à forme de secret (A7-1) ; `releve_neuf.differences(attendu, neuf)` ;
- `liste.charger_liste()` : la liste cochée comme données ;
- `manifeste.lire_manifeste(source, secrets, destination=None, *, conditions=True, regles=None)` :
  la mise à jour préparée sous `profils/<nom>/` ; `destination`, le dossier du profil, juge les
  chemins réservés sur son volume (V2, `empire_harnais.chemins`) ;
- `secrets_reglages.cle_secrete(cle)`, `secrets_reglages.secrets_en_clair(cle, valeur)` : la
  règle des réglages à forme de secret de Hermes (seule une référence ${VAR} passe), jugée sur
  la valeur ouverte comme Hermes l'ouvre (`secrets_reglages.ouvrir(valeur)`) ;
  `secrets_unis` : cette règle unie au relevé des secrets du dépôt (A7-7 (b)) ;
- `cles_hermes.poussees(reglages, profil)` : les réglages qu'empire.yaml pousse (A7-10) ;
- `source.liens(source)`, `source.empreinte_source(source)` : la source, sans suivre de lien.
À blanc par défaut : rien n'est écrit sans `executer=True`.
"""
