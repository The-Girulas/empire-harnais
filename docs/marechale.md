# La Maréchale (`empire_harnais.marechale`)

> **In English.** The orchestrator's module. It renders the SOUL of the `default` profile, the orchestrator, from a template that carries no proper name, checks it, reads the index of its skills and tracks the approval rate of feedback. The detailed note below is in French; its codes, such as package or requirement numbers, refer to the private project that built the harness. Read in English: [Overview](concepts/overview.md) and the [documentation index](index.md).

Le module rend la SOUL du profil `default` (la Maréchale) d'un gabarit, la juge, lit l'index de ses skills et suit le taux d'approbation des retours. Le gabarit est `src/empire_harnais/marechale/gabarit.md` : il ne porte aucun nom propre, le nom du décideur vient de `monarque`. La SOUL livrée est `profils/default/SOUL.md`, rendue avec `empire.yaml` du harnais ; sa description est `profils/default/description.md`, son skill `profils/default/skills/empire/marechale/`.

## La commande

`python -m empire_harnais.marechale <sous-commande>`, ou `main(argv)` du module, qui rend le code.

| Sous-commande | Ce qu'elle fait |
| --- | --- |
| `rendre --config <empire.yaml> [--sortie <fichier>]` | Lit les réglages par `config.charger`, remplit le gabarit, juge la SOUL rendue comme `verifier`, puis l'écrit sur la sortie standard ou dans `--sortie`. Un refus n'écrit aucun fichier. |
| `verifier --config <empire.yaml> --soul <fichier>` | Juge une SOUL sous ces réglages. Un refus écrit chaque motif sur sa propre ligne de la sortie d'erreur. |
| `skills --soul <fichier>` | Écrit les noms de l'index des skills, un par ligne, dans leur ordre, et rien d'autre. Il ne lit que la section `## L'index de mes skills`. |

## Les codes

- **0** : accepté.
- **1** : refusé. Une clé exigée manque, ou la SOUL a un motif de refus.
- **2** : erreur d'usage. Sous-commande absente ou inconnue, option requise absente, fichier nommé introuvable, réglages invalides.

## La mesure de la page

Une page vaut `MOTS_PAR_PAGE = 500` mots, une constante du module. Un mot est une suite que sépare `str.split()`. La SOUL tient sous `500 × organisation.contexte_soul_pages` mots : au-delà, refus, motif « page », avec le compte ; tout juste égal, accepté. La SOUL livrée tient une page, au compte de `str.split()` comme à celui de `LC_ALL=C wc -w`.

## Les motifs de `verifier`

Chaque motif commence par son nom.

- **section** : le titre de niveau 1 en tête, puis les huit titres de niveau 2 dans l'ordre (`Mon rôle`, `Ce que je ne fais jamais`, `Mes outils`, `Le classement`, `Le routage des cartes`, `La règle de la Maréchale`, `Les niveaux d'alerte`, `L'index de mes skills`). Le titre absent ou hors de son ordre est nommé.
- **page** : le compte au-delà de la page.
- **contenu** : un mot ou une expression exigée absente de sa section, nommée ; `decompose` dans `Le classement` ; le nombre de `organisation.marechale_seuil` absent de `La règle de la Maréchale`.
- **noyau** : un élément de `organisation.outils_noyau` absent de l'élément de liste qui commence par « Le noyau », nommé.
- **plafond d'outils** : plus d'éléments de liste dans `Mes outils` que `organisation.outils_permanents_max`, avec le compte. Un élément est un ensemble d'outils, pas un outil de Hermes.
- **outil interdit** : un élément de `Mes outils` qui nomme `execute_code`, `code_execution`, `browser` ou `navigateur`. Le terminal local est permis, et exigé par l'élément « Le terminal, local. » (décision du 18/11, « Amadeus maîtresse du Mac »).
- **contenu, le navigateur et l'exécution de code** : une ligne de `Mes outils` hors liste dit le navigateur « à la demande » (il se charge par le pont `tool_search` et ne compte pas parmi les ensembles permanents), et une autre dit l'exécution de code coupée (décision du 19/11, « Navigateur à la demande »). L'une ou l'autre absente est refusée.

## Les clés que le rendu exige

Le rendu lit ces onze clés et n'a de valeur par défaut pour aucune. Une clé absente des réglages chargés, ou nulle, donne le code 1 et son nom pointé à la sortie d'erreur ; seule `boards.campagne` admet `null`, qui veut dire « aucune campagne en cours ».

| Clé | Ce qu'elle change dans la SOUL |
| --- | --- |
| `organisation.contexte_soul_pages` | la borne de la page |
| `organisation.outils_noyau` | l'élément « Le noyau » de `Mes outils` |
| `organisation.outils_permanents_max` | le plafond des éléments de `Mes outils` |
| `boards.campagne` | le board des cartes de la campagne, ou aucune campagne |
| `organisation.salons` | les bornes d'une délibération entre Bots |
| `organisation.resume_soldat_tokens` | les bornes du résumé de passation |
| `organisation.sorties_synthese` | les lignes de la synthèse, et le pointeur vers l'artefact |
| `organisation.marechale_seuil` | le seuil de la règle de la Maréchale |
| `alertes.discord` | les niveaux livrés sur Discord, par la Vigie |
| `alertes.briefing` | les niveaux du briefing |
| `alertes.registre` | les niveaux du registre |

`verifier` lit quatre de ces clés : `organisation.contexte_soul_pages`, `organisation.outils_noyau`, `organisation.outils_permanents_max` et `organisation.marechale_seuil`.

## Le taux d'approbation

`taux_approbation(retours)` prend une liste de tables `{type, approuve}`, `type` un texte non vide, `approuve` un booléen. Elle rend `{type: {nombre, approuves, taux}}` ; une liste vide rend `{}`. Un retour refusé lève `ValueError`, dont le message nomme son rang, compté à partir de 1. Le passage en simple notification de ce qui est toujours approuvé attend sa borne, `long_cours.retours_conversion_notification`, en J4.

## Le rendu pour l'instance

`rendre` sur un fichier d'instance n'est accepté que si ce fichier porte les treize clés. Le rendu de l'instance se fait au contrat de B1, avec le fichier d'instance de J2 nommé par `--config`.

## Les jetons de l'instance

Paquet I de la construction (R17, R20, R39). Un texte de profil (SOUL, skill, description) ne nomme jamais la personne que sert l'Empire : il écrit `{{appel}}`, le titre par lequel le général l'appelle, et `{{nom}}`, son nom. Les valeurs viennent d'`empire.yaml` :

| Clé | Défaut | Rôle |
| --- | --- | --- |
| `principal.nom` | `null` | la valeur de `{{nom}}` ; un texte qui l'emploie est refusé sans elle |
| `principal.titre` | `null` | la valeur de `{{appel}}` quand le général n'a pas le sien |
| `generaux.<profil>.appel` | `null` | l'appel propre d'un général ; texte non vide, il l'emporte sur le titre |

Un jeton est `{{` suivi d'un nom en minuscules `[a-z_]+` puis `}}`, sans blanc. Le rendu se fait en une passe : une valeur n'est jamais relue. Un jeton inconnu donne le motif `jeton inconnu : {{<nom>}}` ; une valeur absente, nulle ou vide donne `clé absente des réglages : <clé>`. Un texte sans jeton revient octet pour octet.

La grammaire : `de` suivi d'une valeur qui commence par `le ` donne `du `, par `les ` donne `des `, par une voyelle donne `d'` collé à la valeur ; `à` suivi de `le ` donne `au `, de `les ` donne `aux `. Un jeton en tête de phrase (début de ligne, après un `- ` de début de ligne, après `. `) prend une majuscule.

### La commande `profil`

```sh
python -m empire_harnais.marechale profil --config <empire.yaml> --general <profil> \
  --source <dossier> --sortie <dossier>
```

Rend l'arbre `--source` dans `--sortie` : chaque `.md` est rendu, tout autre fichier est copié octet pour octet. Un motif refuse tout et rien n'est écrit : un jeton refusé (motif préfixé du chemin relatif), une sortie qui existe et n'est pas vide, un lien symbolique de la source, un `SOUL.md` rendu au-delà de `organisation.contexte_soul_pages` pages (une page si la clé manque ; `MOTS_PAR_PAGE` mots par page, mesurés par `str.split()`). Codes : 0 accepté, 1 refusé (un motif par ligne d'erreur), 2 erreur d'usage. La source d'une relève est l'arbre rendu par `profil`.

### La commande `contraintes` et `contraintes_dures.md`

La référence des sept Contraintes Dures est `src/empire_harnais/marechale/contraintes_dures.md`, la seule du harnais ; sa première ligne porte `{{appel}}`. Chaque SOUL la recopie sous le titre exact `## Les Contraintes Dures`, rendue pour son général.

```sh
python -m empire_harnais.marechale contraintes --config <empire.yaml> [--profil <nom>]... [--json]
```

Le contrôle compare la section ligne à ligne, octet pour octet : section absente, en double, autre nombre de lignes que sept, ou une ligne différente (un mot, une ponctuation, une apostrophe typographique, une espace finale, deux lignes permutées), nommée par son rang. Sans `--profil`, il juge `profils.orchestrateur` et les clés de `generaux`, triés ; `default` est la racine de `chemins.hermes`. Lecture seule. Le rapport porte `reference_sha256`, une entrée `{profil, soul, ecarts, tient}` par profil, `tenus` et `non_tenus`. Codes : 0 si tout tient, 1 sinon, 2 erreur d'usage.

### Les jetons de domaine (PI-7)

Une liste fermée, `instance.JETONS_DE_DOMAINE`, admet des jetons propres à un général, lus sous `generaux.<profil>.<jeton>` : `{{seuil_alerte}}` (V2-7, le seuil de revue du Trésorier), `{{alerte_delai_fatal}}` (PI-8, l'avance d'alerte d'un délai fatal du Juriste, `7j` dans l'exemple) et `{{veille_horaire}}` (PI-9, X4, le jour de la veille de l'Éclaireur, qui remplace `organisation.eclaireur_veille`). Un nombre se rend tel quel, un texte rogné ; une valeur absente ou nulle refuse le rendu, comme pour `{{appel}}`. Un jeton hors de la liste reste un jeton inconnu.
