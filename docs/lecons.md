# Le registre des leçons (A8)

> **In English.** The lessons registry check. A lesson without a verdict or without a proof is refused, and a mission carries at most a set number of lessons, or a single entry saying there is no lesson. The detailed note below is in French; its codes, such as package or requirement numbers, refer to the private project that built the harness. Read in English: [Ledgers](concepts/ledgers.md) and the [documentation index](index.md).

Le module `src/empire_harnais/lecons/` juge le registre des leçons. Une leçon sans verdict, ou sans preuve, est refusée. Une mission porte au plus un nombre fixé de leçons, ou une seule entrée « pas de leçon ». Sources : `[source privée]` et `[source privée]` de la campagne ; critères A8-1 à A8-5 de la vague A de J2.

Aucun fait de Hermes n'entre ici : le contrôle lit des fichiers Markdown, rien d'autre.

## Le format

Un registre des leçons est un registre de `docs/INTERFACES.md`, § 5. Son en-tête YAML porte `registre`, `redacteur`, `relecture` et `lecteurs`. `registre` vaut `lecons`, ou finit par `-lecons` (par exemple `chantier-lecons`), sur la forme de `registres.probleme.registres` (`[problemes, "*-problemes"]`). Un registre d'un autre nom, `decisions` par exemple, n'est pas jugé comme des leçons.

Chaque entrée suit `src/empire_harnais/registres/entrees.py` : un titre `## <id> · <titre>`, puis un bloc yaml. Elle porte cinq champs.

| Champ | Ce qu'il porte | Règle |
| --- | --- | --- |
| `id` | l'identifiant de l'entrée, unique dans le registre | absent ou vide : refus |
| `mission` | la mission qui a appris | absent ou vide : refus ; comparée à la lettre (`mission-alpha` n'est pas `Mission-alpha`) |
| `lecon` | la leçon, en une phrase, ou exactement `pas de leçon` | absent ou vide : refus |
| `verdict` | l'effet de la leçon | absent, vide, ou hors de `lecons.verdicts` : refus ; comparaison exacte (`Aide` n'est pas `aide`) |
| `preuve` | ce qui montre le verdict : rapport, commande, fichier et ligne | absent ou vide : refus |

Le gabarit d'une entrée : `empire registre gabarit entree-lecon` (`src/empire_harnais/registres/gabarits/entree-lecon.md`).

`pas de leçon`, valeur exacte de `lecon`, est l'entrée sans leçon de sa mission. Elle n'exige ni verdict ni preuve, et ne compte pas au plafond. « Pas de leçon. », avec sa capitale et son point, est une leçon comme une autre : elle exige verdict et preuve. Une mission qui porte à la fois `pas de leçon` et une leçon est refusée, même sous le plafond.

Chaque manque tient sur une ligne. Il nomme l'`id` et le champ (`L-faute : verdict : absent`), ou la mission (`mission « mission-alpha » : 3 leçons, au plus 2 (lecons.max_par_mission)`).

## Les deux clés

Les deux clés se lisent dans `empire.yaml`, sous `lecons:`. Aucune n'a de valeur par défaut dans le code : sans elle, la fonction lève `ReglageRefuse`, dont le texte nomme la clé, et les commandes rendent 2.

| Clé | Type | Ce qu'elle règle |
| --- | --- | --- |
| `lecons.max_par_mission` | entier, 0 ou plus | le plafond des leçons d'une même mission ; `pas de leçon` n'y compte pas |
| `lecons.verdicts` | liste de textes | les verdicts permis ; l'exemple du harnais porte `[aide, nui, sans_effet, confondu]` |

## Les trois voies

Les trois voies jugent les mêmes règles.

1. **La fonction.** `empire_harnais.lecons.verifier_texte(texte, reglages)` rend la liste des manques, une chaîne par ligne. Vide : accepté. Elle juge aussi l'en-tête : un en-tête illisible, ou qui ne nomme pas un registre des leçons, est un manque.
2. **La commande de contrôle.** `empire registre controle-lecons <fichier> [--config F] [--json]`. Codes : 0 accepté, 1 refusé, 2 erreur d'usage (fichier absent, réglages illisibles, une des deux clés absente). Une ligne par manque, comme `controle-probleme`. Avec `--json`, un objet `{"accepte": true|false, "manques": [...]}`.
3. **L'écriture ancrée.** `empire registre ecrire <chemin> --empreinte <E> | --nouveau --auteur <profil> --depuis <source> [--config F]`, ou `empire_harnais.registres.ecrire(chemin, contenu, empreinte_lue, auteur, reglages=...)`. Dans un registre des leçons, seules les entrées ajoutées ou modifiées sont jugées, et la mission de chacune. Une entrée ancienne non touchée ne bloque pas, même fautive. Un refus lève `FicheRefusee`, dont chaque motif nomme l'`id` et le champ, ou la mission ; la commande `registre ecrire` rend 1. Le fichier reste identique octet pour octet ; à la création, il n'est pas créé.

## Ce que le module ne fait pas

Il ne crée pas le registre des leçons du vault (`chemins.empire`), et il ne grave aucune leçon dans un skill : ce geste passe par Hermes. Il juge la forme, pas la justesse d'une leçon ni la vérité d'une preuve.

## Les deux listes (V2-4)

`lecons.listes` (`[procedure, metier]`), `lecons.motifs_dossier` (ni chemin ni identifiant de carte dans une leçon, exigée avec `listes`) et `lecons.remplacement_seul` (`true` : une leçon se remplace, jamais modifiée en place). Absentes, la règle est éteinte et le format d'A8 reste seul.
