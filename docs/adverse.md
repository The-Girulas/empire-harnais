# La revue adverse des cartes sensibles (R36)

> **In English.** Adversarial review of sensitive cards. The executor prepares, the controller objects, the executor answers and fixes, for a set number of rounds; then the file and every objection not lifted go to the human principal for a go. The harness starts no model: it reads the card, tracks the review, builds the file and guards the go. The detailed note below is in French; its codes, such as package or requirement numbers, refer to the private project that built the harness. Read in English: [Review](concepts/review.md) and the [documentation index](index.md).

Sur une carte sensible, l'exécutant prépare, le Contrôleur objecte, l'exécutant répond et corrige, en `adverse.tours` tours. Puis le dossier et les objections non levées vont au Monarque pour le go. Tout passe par la carte du Tableau et ses commentaires. Le harnais ne lance aucun modèle : il lit la carte, dit où en est la revue, forme le dossier et garde la porte du go.

## Les cinq marqueurs

Dans un commentaire, un marqueur se lit en début de ligne, après des blancs et une puce facultatives.

| Marqueur | Où | Qui |
| --- | --- | --- |
| `[sensible:<motif>]` | les 2000 premiers caractères du corps de la carte | celui qui crée la carte |
| `[objection:<id>] <texte>` | un commentaire | le Contrôleur seul |
| `[levee:<id>]` | un commentaire | le Contrôleur seul |
| `[reponse:<id>] <texte>` | un commentaire | l'exécutant seul |
| `[adverse:dossier]` | la première ligne d'un commentaire | l'exécutant |

Un marqueur d'un autre auteur est ignoré.

## Les réglages

- `adverse.tours` : entier de 1 à 10, défaut 2. Un tour est un aller `review_requested` vers le Contrôleur et son retour `changes_requested`.
- `adverse.motifs` : liste parmi `D3`, `irreversible`, `zone_dangereuse`, défaut les trois. Le motif `irreversible` vaut aussi pour une carte dont un blocage porte le marqueur de go.

Au schéma, le nœud `adverse` est le fragment du module (`adverse.FRAGMENT`) mot pour mot, que le test R-9 exige égal : il ne porte pas d'annotation `default`. Les deux défauts ci-dessus vivent dans le code (`adverse/reglages.py`, `DEFAUTS`), et s'appliquent quand la clé est absente.

Le profil du Contrôleur vient de `profils.controleur`. Son modèle, `modeles.controleur`, doit être d'une autre famille que les exécutants.

## Les phases

`hors`, `preparation`, `objection`, `reponse`, `dossier`, `go_demande`, `go_donne`. La commande `etat` rend la phase et le prochain acteur.

## Les trois sous-commandes

- `empire adverse etat --show <fichier> --config <empire.yaml>` : l'état en JSON.
- `empire adverse dossier --show <fichier> --config <empire.yaml>` : le dossier, à poster en commentaire.
- `empire adverse consigne --role <controleur|executant> --config <empire.yaml>` : la consigne du rôle.

Codes : 0 accepté, 1 refus, 2 erreur d'usage.

## Un profil sans terminal : l'outil `empire_adverse`

La Poste n'a pas de terminal, et le conteneur d'un général en Docker n'a peut-être pas le harnais : ni l'un ni l'autre ne peut lancer `empire adverse dossier` ni `consigne`. Le plugin `empire` enregistre pour eux l'outil `empire_adverse` (jeu d'outils `empire`, `plugin.yaml` : `provides_tools`). Il tourne dans la passerelle, où le harnais se charge.

- `action: consigne` avec `role: controleur` ou `executant` : rend le même objet que `empire adverse consigne`, `{role, consigne}`.
- `action: dossier`, avec `carte` ou, sans elle, la carte du worker (`HERMES_KANBAN_TASK`) : lit la base du Tableau en lecture seule, comme la porte du go, et rend le même objet que `empire adverse dossier`, `{carte, dossier}`, ou `{refus}` avant la fin des tours.
- Une demande fautive (action ou rôle inconnu, demande vide, carte absente) rend un objet qui porte `erreur`. L'outil ne lève jamais ; en panne, il reste enregistré et répond par `erreur`.

La consigne de l'exécutant nomme l'outil : un profil sans terminal peut la suivre. Le profil doit laisser le jeu d'outils `empire` actif.

## La porte du go

`juger_blocage(reglages, base, carte, arguments)` est le rappel du `pre_tool_call` de `kanban_block`. Elle lit la base du Tableau en lecture seule. Sur un blocage `needs_input` d'une carte sensible, elle refuse tant que la phase n'est pas `dossier` ou que le dossier à jour n'est pas posté en commentaire par l'exécutant. Elle ne lève jamais.

## Le flux

Une carte sensible produit une ligne par jugement : `adverse_refus` (statut `refuse`) ou `adverse_go` (statut `transmis`), source `adverse`.
