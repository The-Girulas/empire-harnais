# L'évaluateur : le coût par appel, les sessions de cron, le budget

> **In English.** The evaluator computes the cost of a model call, the cost of cron sessions, the spending read from the event stream and the state of a budget. It starts neither Hermes nor a model. The detailed note below is in French; its codes, such as package or requirement numbers, refer to the private project that built the harness. Read in English: [Modules](reference/modules.md) and the [documentation index](index.md).

Paquet A4, vague A de J2. Le paquet `empire_harnais.evaluateur` calcule le coût d'un appel de
modèle, celui des sessions de cron, la dépense lue au flux et l'état d'un budget. Rien ne se
lance : ni Hermes, ni appel de modèle.

## En bref

```sh
empire flux couts-cron --db <state.db> [--prix <table.yaml>] [--config <empire.yaml>] [--json]
```

```python
from empire_harnais import evaluateur

table = evaluateur.charger_table()            # la table du module ; ou charger_table(<chemin>)
evaluateur.cout_appel(usage=..., modele="meta/muse-ember", table=table)
evaluateur.sessions_cron("<state.db>", table=table)
evaluateur.depense(fichiers=[...], carte=None)
evaluateur.etat_budget(depense=..., plafond=None, estimation=None, reglages=...)
```

## La formule du coût (A4-8)

C'est la formule de Hermes (`agent/usage_pricing.py:716-734` du Hermes installé) :

```text
cout_usd = ( input_tokens       × prix d'entrée
           + cache_read_tokens  × prix du cache lu
           + cache_write_tokens × prix du cache écrit
           + output_tokens      × prix de sortie ) / 1 000 000
```

Le calcul se fait en décimal, rendu à 8 décimales, en dollars. `reasoning_tokens` ne compte pas
à part. Un modèle absent de la table, ou une catégorie de jetons non nulle sans prix : aucun
coût, jamais zéro, comme Hermes (`:728-731`). Une catégorie nulle n'a pas besoin de prix.

## La table des prix et son option

La table est un YAML. Sous `prix`, chaque modèle, écrit comme le champ `modele` du flux, a ses
prix en dollars par million de jetons : `entree`, `sortie`, `cache_lu`, `cache_ecrit`. Les
autres clés du fichier sont ignorées.

```yaml
prix:
  meta/muse-ember:
    entree: 0.10
    sortie: 0.50
```

La table ne passe par aucune clé d'`empire.yaml` : `modeles.selection` est reportée avec le
choix du modèle (arbitrage A4 du pilote). Elle vit dans un fichier de données du module,
`src/empire_harnais/evaluateur/prix.yaml`, lu par défaut ; il porte `meta/muse-ember` à 0,10 $
par million de jetons en entrée et 0,50 $ en sortie (page d'OpenRouter lue par le pilote le
11/11/2026), sans prix de cache. L'option `--prix <fichier>` de `empire flux couts-cron` la
remplace ; l'observateur du flux prend le même fichier par `Observateur(reglages, prix=...)`.

## Le coût de chaque appel au flux

L'observateur du flux (`flux/crochets.py`, plugin `empire-observateur`) écrit une ligne
`appel_modele` par crochet `post_api_request`. Depuis J2, elle reçoit `cout_usd`, tiré des
seules catégories de `usage` de la charge (`agent/turn_response_intake.py:92` ;
`agent/api_request_hooks.py:35-49`) et du modèle de la ligne. `tokens_entree` et
`tokens_sortie` ne changent pas, aucun champ neuf n'entre au flux, et aucun autre champ de la
charge n'est lu que `model`, `provider`, `usage` et `api_duration`. Un appel d'une session de
cron a son coût comme les autres : le crochet part aussi en cron. Une table illisible : les
lignes s'écrivent sans `cout_usd`, et le journal le dit une fois.

## Les sessions de cron (A4-9)

`evaluateur.sessions_cron` et `empire flux couts-cron` ouvrent une `state.db` en lecture seule
(`mode=ro`). Elles ne lisent dans la table `sessions` que `id`, `source`, `model`,
`input_tokens`, `output_tokens`, `cache_read_tokens` et `cache_write_tokens`
(`hermes_state_common.py:461-499` du Hermes installé), pour les lignes dont `source` vaut `cron`
(`cron/scheduler.py:2531`). Elles rendent, par session, l'identifiant
(`cron_<routine>_<AAAAMMJJ_HHMMSS>`), le modèle, les quatre comptes et le coût par la formule et
la table ci-dessus ; un coût inconnu est absent. Aucune autre table ni colonne n'est lue, jamais
`estimated_cost_usd` ; la base n'est jamais écrite. Une base absente rend le code 2, nomme son
chemin et n'est pas créée. `--json` rend `{"sessions": [...]}`, le total connu et le nombre de
sessions sans coût.

## La dépense et l'état d'un budget (A4-10)

`evaluateur.depense(fichiers=, carte=None)` additionne les `cout_usd` des seules lignes
`appel_modele` de fichiers du flux, filtrées au besoin par `carte`. Les lignes `session` ne
s'ajoutent jamais : elles portent le coût de la session entière, qui serait compté deux fois.
Les lignes `appel_modele` sans `cout_usd` se comptent à part (`appels_sans_cout`), jamais pour
zéro.

`evaluateur.etat_budget(depense=, plafond=None, estimation=None, reglages=)` rend
`{"avertissement", "issue", "exception"}` :

| Champ | Règle | Clé |
| --- | --- | --- |
| `avertissement` | vrai si un plafond existe et que la dépense atteint `budget.avertissement` fois ce plafond | `budget.avertissement` |
| `issue` | au plafond (dépense au moins égale), `rapport_partiel`, jamais une clôture « finie » ; sinon nulle | `budget.au_plafond` |
| `exception` | vrai si une estimation existe et que la dépense passe `budget.facteur_exception` fois l'estimation | `budget.facteur_exception` |

Sans plafond donné, le plafond est `budget.campagne` ; nul, il n'y a ni plafond, ni
avertissement, ni issue. Une dépense, un plafond ou une estimation négatifs, ou qui ne sont pas
des nombres, sont refusés et nommés. `budget.au_plafond` n'admet que `rapport_partiel` : une
autre valeur est refusée, nommée. Le plafond d'une carte n'a pas de clé : il se donne en
argument.

## Les limites

- **Aucun coût sans table ou sans prix.** Un modèle que la table ne prix pas, ou des jetons de
  cache sans prix de cache, ne donnent aucun coût. La table du module ne prix pas le cache de
  Muse Ember : si un appel rend des jetons de cache, il n'a pas de coût.
- **Hermes ne donne pas le coût au crochet.** `post_api_request` ne reçoit que les catégories de
  jetons (`usage` est `asdict(CanonicalUsage)` sans `raw_usage`, `agent/api_request_hooks.py:35-49`) ;
  Hermes estime un coût à chaque appel mais ne l'écrit que dans la `state.db`, par session. Le
  coût du flux est donc celui de la table, pas celui de Hermes.
- **Rien ne se lance sous le bac.** La lecture d'une `state.db` de production se fait dans un
  bloc du Monarque, ou sur une copie ; aucun agent ne lance sqlite sur `~/.hermes`.
