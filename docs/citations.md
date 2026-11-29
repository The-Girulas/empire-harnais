# La voie légère des citations

> **In English.** The light citation path (`empire citations verifier`): a Markdown registry where each fact carries the exact quote of its source. The tool checks every quote word for word in its source and refuses a fact without a source. Read-only: it writes no file, starts no subprocess and opens no connection. The detailed note below is in French; its codes, such as package or requirement numbers, refer to the private project that built the harness. Read in English: [Modules](reference/modules.md) and the [documentation index](index.md).

J3, paquet C5. Ligne de recette : R48, sa voie légère. Pour le reste de la vie courante, hors des domaines à pièces que tient le moteur cerveau, un registre Markdown du vault où chaque fait porte la citation exacte de sa source. L'outil relit chaque citation, mot pour mot, dans sa source. Un fait sans source est refusé.

Le module : `src/empire_harnais/citations/`. Lecture seule : il n'écrit, ne crée ni ne retire aucun fichier, ne lance aucun sous-processus et n'ouvre aucune connexion.

## Le registre

Un registre du vault, à l'en-tête de `docs/INTERFACES.md`, § 5, avec au moins `registre` et `redacteur`. Puis une entrée par fait : un titre `## <id> · <titre>`, suivi d'un bloc YAML, lu par `empire_harnais.registres.entrees`.

````markdown
---
registre: faits
redacteur: default
relecture: hebdomadaire
lecteurs: [tous]
---

## chaudiere · La révision de la chaudière

```yaml
id: chaudiere
fait: La chaudière a été révisée le 3 octobre 2026.
source: sources/chaudiere.md
citation: a été révisée le 3 octobre 2026 par l’entreprise Durand Chauffage
```
````

Trois champs sont exigés, chacun une chaîne non vide une fois les blancs retirés. Toute autre valeur compte comme absente.

- `fait` : ce qui est affirmé.
- `source` : le chemin d'un fichier local. Un chemin relatif part du dossier du registre, jamais du dossier courant. `~` se développe. Une page web se fige d'abord dans un fichier texte, comme le fait `quote --from` de la skill native.
- `citation` : le passage exact de la source qui porte le fait, trois mots au moins.

Les autres champs (`id`, `date`, `adresse` de la page d'origine...) sont permis et ignorés. Un fait se nomme par son `id`, sinon par le début de son titre.

## La commande

```
empire citations verifier <registre> [--racine <dossier>] [--config <empire.yaml>] [--json]
```

- `--racine` : le dossier sous lequel toute source doit être. Défaut : le dossier du registre. Il se résout comme une source : `~` développé, liens suivis, et, s'il est relatif, depuis le dossier du registre, jamais depuis le dossier courant. `--racine ..` vaut donc le parent du dossier du registre.
- `--config` : les réglages d'où viennent les zones interdites. Sans lui, l'ordre de `config.charger` (`$EMPIRE_CONFIG`, `./empire.yaml`, `~/.config/empire/empire.yaml`).
- `--json` : le rapport, seul document de la sortie standard. Sans `--json` : une ligne par fait refusé, qui nomme le fait, ses raisons et la valeur de sa source, puis une ligne de bilan.

Le rapport, dans l'ordre du fichier :

```json
{"registre": "<le chemin tel que donné>", "faits": 4,
 "verifies": ["chaudiere", "entretien", "loyer"],
 "refuses": [{"fait": "absent", "raisons": ["citation_absente"], "source": "sources/chaudiere.md"}]}
```

`source` vaut la valeur écrite si c'est une chaîne, sinon `null`. Ni le rapport ni les sorties ne portent le texte d'une source, d'un fait ou d'une citation : seulement les noms des faits, les codes, les valeurs de `source` et les nombres.

Les codes :

- 0 : le registre porte au moins un fait, et chacun est vérifié.
- 1 : un fait est refusé, ou le registre ne porte aucun fait (un registre vide ne prouve rien).
- 2 : une erreur d'usage, nommée sur la sortie d'erreur. Un registre introuvable, illisible ou sans en-tête (`registre` et `redacteur`), une racine qui n'est pas un dossier, un `--config` nommé introuvable, des réglages refusés.

## La règle du mot pour mot

Elle vient de la skill native de Hermes `grounded-citations` v1.2.0 : la fonction `quote_in_evidence` de `skills/research/grounded-citations/scripts/sources.py` (lignes 232 à 263 de la version installée). Ses deux motifs sont recopiés tels quels. La skill contrôle une citation une fois, à son attache, et ne garde pas le chemin de la page. Ce module relit chaque citation contre sa source, à chaque vérification.

La clé de comparaison d'un texte, dans cet ordre :

1. la forme NFC d'Unicode (la seule étape ajoutée à la skill : une lettre accentuée composée vaut sa forme décomposée) ;
2. chaque lien `[libellé](cible)` ramené à son libellé ;
3. les marques `*`, `_`, `` ` ``, `~` retirées, et la barre oblique inverse d'un échappement (suivie d'un signe qui n'est ni une lettre, ni un chiffre, ni un blanc) ;
4. toute suite de blancs, retour à la ligne et espace insécable compris, réduite à une espace, sans blanc en tête ni en fin ;
5. la casse repliée (`casefold`), comme la skill.

Une citation est dans sa source si sa clé est non vide et figure dans la clé du texte de la source. Rien d'autre n'est toléré : un mot changé, ajouté, retiré ou déplacé, une apostrophe droite pour une typographique, un guillemet pour un autre donnent `citation_absente`.

Une citation de moins de trois mots (`MOTS_MIN`, le seuil de la skill) est refusée, même présente. Les mots se comptent sur la citation telle qu'écrite, séparés par les blancs.

## Les raisons

Un fait reçoit les raisons de la première étape qui en donne ; les suivantes ne sont pas jouées. Un fait sans raison est vérifié. La liste fermée `RAISONS`, dans l'ordre :

| Étape | Code | Le cas |
| --- | --- | --- |
| la forme | `entree_illisible` | le bloc YAML ne se lit pas comme une table |
| la forme | `sans_fait` | `fait` absent ou vide (avec les deux suivants, plusieurs à la fois) |
| la forme | `sans_source` | `source` absente ou vide : un fait sans source est refusé |
| la forme | `sans_citation` | `citation` absente ou vide |
| la longueur | `citation_courte` | moins de trois mots |
| la source | `source_distante` | la valeur commence par un schéma d'adresse (`https://`, `file://`...) : aucune connexion n'est ouverte |
| la source | `source_interdite` | le chemin résolu est une des trois zones, ou sous elle |
| la source | `source_hors_racine` | le chemin résolu n'est pas sous la racine |
| la source | `source_cachee` | une partie du chemin résolu, sous la racine, commence par un point |
| la source | `source_registre` | la source est le registre lui-même, qui contient toujours ses citations |
| la source | `source_introuvable` | aucun fichier à ce chemin |
| la source | `source_illisible` | pas un fichier ordinaire, ou pas de l'UTF-8 strict |
| la citation | `citation_absente` | la citation n'est pas dans sa source |

À l'étape de la source, seule la première raison qui s'applique est rendue. Le chemin se résout avant d'être jugé : `~` développé, relatif au dossier du registre, liens symboliques suivis. Un lien qui sort de la racine est donc refusé. Les quatre premières raisons de source tombent avant toute lecture : le fichier n'est pas ouvert, qu'il existe ou non. Le fichier s'ouvre sans attente et son type se lit sur le descripteur ouvert : un tube nommé est refusé, `source_illisible`, sans bloquer.

## Les zones interdites

Trois zones des réglages, clés du socle (`docs/INTERFACES.md`, § 4), qu'aucune source ne lit (R20) :

- `chemins.hermes` : la racine de Hermes ;
- `chemins.personnel` : le registre personnel ;
- `chemins.banc_cache` : la partie cachée du banc.

Elles se résolvent comme les sources. Une zone qui existe se reconnaît aussi par l'identité du dossier : sur un disque insensible à la casse, `personnel/note.md` reste sous la zone `Prive`. De même, la source qui nomme le registre par une autre casse ou par un lien dur reste `source_registre`. Le module ne pose aucune clé neuve et n'a pas de `defauts.yaml`.

## Les fonctions

Pour un script, sans passer par la ligne de commande :

- `cle(texte) -> str` : la clé de comparaison.
- `citation_dans(citation, texte) -> bool` : la règle du mot pour mot, sans compter les mots.
- `MOTS_MIN` (3) et `RAISONS`.
- `verifier(registre, *, racine=None, interdits=None) -> dict` : le rapport ci-dessus. `interdits` porte les zones. Sans lui, ce sont les trois zones des réglages de `config.charger` (`$EMPIRE_CONFIG`, `./empire.yaml`, `~/.config/empire/empire.yaml`) ; sans fichier de réglages, celles du socle, qui les refuse donc à défaut. `interdits=()` n'en refuse aucune, par le choix explicite de l'appelant. Lève `ErreurUsage`, une `ValueError`, pour un usage faux ou des réglages illisibles.
- `zones_interdites(reglages)` : les trois zones des réglages chargés, à passer en `interdits`.

```python
from empire_harnais import citations, config

reglages = config.charger()
rapport = citations.verifier(
    "registres/faits.md", interdits=citations.zones_interdites(reglages)
)
```

## Ce que l'outil ne fait pas

- Il ne juge pas si la citation porte bien le fait : c'est un jugement, pas du code. Il prouve seulement que le passage est dans la source.
- Il ne lit pas une source hors texte (PDF, image) : elle se fige d'abord en texte UTF-8.
- Il ne tient pas la voie cerveau de R48 : son contrôle déterministe et son refus d'un fait sans source sont ceux du moteur.

## La revérification après écriture (PI-9 E3, arbitrage 17)

`citations/crochet.py` est un `transform_tool_result` du plugin `empire` (rang 22, `docs/INTERFACES.md` § 8). Après un `write_file` ou un `patch` réussi d'un fichier qui répond à un motif de `citations.registres` (fnmatch sur le chemin absolu, le tilde admis), il lance `citations.verifier` ; si un fait est refusé ou le registre vide, un bilan est joint au résultat sous `citations_empire`, sans texte de source, de fait ni de citation. `citations.registres` vaut `[]` dans l'exemple : la règle est éteinte ; l'instance nomme son dossier de veille. Limite : Hermes garde le premier texte rendu (`model_tools.py:849-866`) ; après un autre crochet qui a déjà rendu, le bilan ne va qu'au journal.
