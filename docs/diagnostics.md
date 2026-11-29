# Les diagnostics à l'écriture

> **In English.** Diagnostics on write: a cheap, domain-specific check judges each write of a general and returns only the new issues, for three domains (`juriste`, `tresorier` and `eclaireur`). A script rather than a language server, and read-only. The detailed note below is in French; its codes, such as package or requirement numbers, refer to the private project that built the harness. Read in English: [Modules](reference/modules.md) and the [documentation index](index.md).

J3, paquet C6. Ligne de recette : R74. Exigence : EX-188. Un diagnostic bon marché, propre au domaine, juge chaque écriture d'un général et ne rend que les écarts nouveaux. Trois domaines : `juriste`, `tresorier` et `eclaireur`.

Le module : `src/empire_harnais/diagnostics/`. Un script, plutôt qu'un serveur de langage : le LSP de Hermes ne tourne que dans un dépôt git (`website/docs/user-guide/features/lsp.md:23`), et un serveur ajouté est sauté dans un espace non approuvé (`lsp.md:114-116`). Comme le LSP, le module ne garde que les écarts nouveaux par rapport au contenu d'avant l'écriture (`lsp.md:43`).

Lecture seule : le module n'écrit, ne crée ni ne garde aucun fichier, aucun dossier, aucun cache. Il n'importe que la bibliothèque standard, `yaml` et `empire_harnais`, et ne lance aucun sous-processus. Le réseau ne passe que par la sonde, absente par défaut de l'API.

## L'interface

Dans `empire_harnais.diagnostics` :

- `DOMAINES = ("juriste", "tresorier", "eclaireur")`.
- `diagnostiquer(domaine, chemin, texte, *, racine=None, sonde=None, interdits=None)` : tous les avis d'un contenu. Le `texte` reçu est jugé ; `chemin` n'est pas ouvert, il sert au nom du fichier et à la résolution des liens.
- `apres_ecriture(domaine, chemin, avant, *, racine=None, sonde=None, motifs=None, interdits=None)` : les seuls avis nouveaux d'une écriture.
- `zones_interdites(reglages=None)` : les zones que le parcours de la racine évite, `chemins.personnel` et `chemins.banc_cache`, lues dans les réglages, ou à défaut dans le socle. `interdits` les remplace ; à `None`, celles du socle ; `interdits=()` n'en évite aucune (intégration de J3).
- `formater(resultat)` : le texte à joindre au résultat d'un outil, ou `None`.
- `sonde_http(url, delai_s=5.0)` : la sonde par défaut d'une URL.

Un domaine hors de `DOMAINES` lève `ValueError`.

Un avis est un dict à quatre clés exactement :

```json
{"code": "lien_mort", "ligne": 3, "objet": "agents-2026", "message": "aucun fichier « agents-2026 » ni « agents-2026.md » sous /chemin/de/la/racine"}
```

`ligne` part de 1 ; elle vaut 0 pour un avis sur le nom du fichier. `objet` identifie l'écart. `message` le dit en français. Les avis sont triés par `(ligne, code, objet)`.

## Ce que chaque domaine lit

| Domaine | Fichiers lus | Ce qui est jugé |
| --- | --- | --- |
| `juriste` | le texte des `.md` ; le nom de tout fichier dont un dossier parent s'appelle exactement `PIECES` | dates, citations, chronologie, nom d'une pièce, liens vers une note |
| `tresorier` | `.journal`, `.hledger`, `.ledger` | l'équilibre de chaque écriture |
| `eclaireur` | `.md` | liens vers une note, liens locaux, URL |

Tout autre fichier n'est pas concerné : aucun avis.

Dans un `.md`, une ligne qui s'ouvre sur trois accents graves ou trois tildes ouvre un bloc de code ; la suivante de ce genre le ferme. Les lignes de clôture et celles d'entre elles ne sont pas lues. Une clôture jamais fermée n'enferme rien.

## Les codes d'avis

### Le Juriste

- `date_hors_format` : sur une ligne d'échéance, une date écrite hors de la forme AAAA-MM-JJ. Une ligne d'échéance porte, casse ignorée, `échéance`, `echeance`, `date limite`, `délai`, `delai` ou `au plus tard`. Formes reconnues : `JJ/MM/AAAA`, `JJ.MM.AAAA`, `JJ-MM-AAAA` (jour et mois sur un ou deux chiffres, année sur deux ou quatre), et le jour suivi du mois en lettres, l'année facultative (`15 décembre 2026`, `1er mars 2027`, `fevrier` et `aout` admis sans accent). Hors d'une ligne d'échéance, ces formes sont muettes. L'objet est la date telle qu'écrite.
- `date_impossible` : sur toute ligne, une date AAAA-MM-JJ qui n'existe pas au calendrier (`2026-02-30`, `2026-13-01`).
- `citation_sans_adresse` : une citation de droit sur une ligne sans adresse `http://` ou `https://`.
- `citation_sans_consultation` : une citation sur une ligne sans `consulté le`, `consultée le` ou `consulte le` suivi d'une date AAAA-MM-JJ.
- `chronologie_sans_source` : dans un fichier nommé exactement `CHRONOLOGIE.md`, une entrée sans `source :` suivi d'un texte et sans lien `[[...]]`. Une entrée est un élément de liste (`-`, `*`, `+`) ou une ligne de tableau dont le premier texte est une date AAAA-MM-JJ. L'objet est la ligne sans ses blancs de bord.
- `piece_hors_format` : une pièce qui ne se nomme pas `AAAA-MM-JJ-type-description.ext` (une date qui existe, au moins deux mots de minuscules ou de chiffres séparés par `-`, un point et une extension). Ligne 0, d'objet le nom du fichier.
- `lien_mort` : un lien vers une note introuvable (voir plus bas).

Une citation est l'une des trois formes : `article` ou `art.` suivi d'un numéro, une lettre `L`, `R` ou `D` facultative devant (`article 1240`, `art. L. 1234-5`, `article R4127-1`) ; un pourvoi `n° NN-NN.NNN` ; un identifiant `ECLI:<pays>:<juridiction>:<année>:<numéro>`. Son objet est son texte jusqu'au dernier chiffre du numéro, blancs réduits à un espace. Une citation se juge sur sa ligne : l'adresse et la date de consultation y sont écrites.

### L'Éclaireur

- `lien_mort` : un lien vers une note introuvable ; un lien local `[texte](cible)` ou `![texte](cible)` vers un chemin absent ; une URL que la sonde dit morte.
- `lien_injoignable` : une URL que la sonde n'a pas pu joindre.

Un lien local a pour cible le premier mot entre les parenthèses, sans ses chevrons. Une ancre `#...` ou une cible à schéma (`mailto:`, `ftp:`, `obsidian:`...) n'est pas locale. Sans son fragment ni sa requête, décodée des `%`, la cible se résout depuis le dossier du fichier ; un chemin absolu reste tel quel. Un dossier compte. L'objet est la cible telle qu'écrite.

Une URL commence par `http://` ou `https://` et finit au premier blanc ou à `<`, `>` ou `"` ; ses derniers caractères parmi `. , ; : ! ? ' " ) ]` sont retirés. Sans sonde, aucune URL n'est jugée. Avec une sonde, elle est appelée une fois par URL distincte : `"mort"` donne `lien_mort`, `"injoignable"` donne `lien_injoignable`, `"vivant"` ne donne rien. Une URL écrite une fois donne au plus un avis, même dans un lien. Le Juriste et le Trésorier ne sondent jamais.

### Les liens vers une note, Juriste et Éclaireur

Formes : `[[cible]]`, `[[cible|alias]]`, `[[cible#titre]]`, `[[cible#titre|alias]]`, et les mêmes précédées de `!`. La cible est le texte avant `|`, puis avant `#`, sans ses blancs de bord ; vide, elle ne donne rien. Elle est trouvée s'il existe sous la racine un fichier dont le nom, ou le chemin relatif à la racine en `/`, vaut la cible ou la cible suivie de `.md`. Un dossier du même nom ne suffit pas. Le parcours n'entre pas dans un dossier dont le nom commence par un point et ne lit que des noms. Il n'entre pas non plus dans les zones interdites (`chemins.personnel`, `chemins.banc_cache`), même pour lister des noms : une zone se reconnaît par l'identité du dossier, quelle que soit la casse écrite dans les réglages, et une racine placée dans une zone ne liste rien. Une note de ces zones n'est donc jamais trouvée. La racine est `racine` ; à `None`, le dossier du fichier.

### Le Trésorier

- `ecriture_desequilibree` : une écriture dont une devise ne s'équilibre pas. Un seul avis par écriture, à la ligne de l'en-tête ; son message nomme chaque devise en cause et sa somme.
- `montants_manquants` : deux postes ou plus sans montant dans un même groupe, à la ligne de l'en-tête.
- `montant_illisible` : un montant hors du sous-ensemble lu, à la ligne du poste, d'objet la ligne du poste. L'écriture n'est alors pas jugée sur son équilibre.
- `date_impossible` : une date d'en-tête qui n'existe pas au calendrier, d'objet la date telle qu'écrite. Une date secondaire `=<date>` est jugée aussi ; sans année, elle prend celle de la date principale.

L'objet de `ecriture_desequilibree` et de `montants_manquants` est la ligne d'en-tête sans ses blancs de bord.

## Le sous-ensemble de hledger

Le grand livre est un journal hledger. Les règles d'équilibre viennent de `hledger help journal` (hledger 1.52.3), sections « Postings », « Costs » et « Transaction balancing ».

- Une écriture s'ouvre sur une ligne non indentée qui commence par une date `AAAA-MM-JJ`, `AAAA/MM/JJ` ou `AAAA.MM.JJ` (mois et jour sur un ou deux chiffres), éventuellement suivie de `=<date>`, puis d'un blanc ou de la fin de la ligne. Ses postes sont les lignes indentées qui suivent, jusqu'à la première ligne vide ou non indentée. Une ligne de blancs seuls compte comme vide. Une ligne indentée qui commence par `;` est un commentaire.
- Toute autre ligne non indentée (directive, écriture périodique `~`, règle automatique `=`, commentaire) n'ouvre pas d'écriture ; ses lignes indentées ne sont pas jugées.
- Un poste : un statut `*` ou `!` facultatif suivi d'un blanc, le compte, puis deux blancs au moins ou une tabulation et le montant. Le commentaire `; ...` est retiré. L'assertion de solde, à partir du premier `=`, est retirée et n'entre pas dans l'équilibre. Un coût suit le montant : `@ <prix>` ou `@@ <total>`.
- Un montant : un nombre `\d+([.,]\d+)?`, un signe `-` ou `+` facultatif devant le nombre ou devant la devise, une devise facultative devant ou derrière le nombre, collée ou à un blanc (`EUR`, `€`, `$`).
- Un compte entre parenthèses n'entre pas dans l'équilibre. Les postes entre crochets s'équilibrent entre eux, à part des postes réels.
- Dans un groupe, un seul poste sans montant équilibre le groupe. Sinon, pour chaque devise, la somme des montants, chacun converti par son coût (`@ p` : la quantité fois `p` ; `@@ t` : la valeur absolue de `t`, au signe de la quantité). La précision d'une devise est sa plus haute décimale dans le groupe, coûts exclus, ou à défaut celle de ses coûts. La devise est équilibrée si sa somme est, en valeur absolue, sous 0,5 × 10^-précision.

Les limites, dites et non tues :

- pas de séparateur de milliers (`1 000,00` ou `1.000,00` sont illisibles) ;
- une devise entre guillemets se lit avec ses guillemets, comme une devise de plus : `10 "EUR"` et `-10 "EUR"` s'équilibrent, mais `"EUR"` n'est pas `EUR`, et une écriture qui mêle les deux est dite déséquilibrée (`ecriture_desequilibree`). Seule une devise entre guillemets qui porte un blanc (`10 "US D"`) est illisible (`montant_illisible`) ;
- pas de prix de lot `{...}`, ni de coût virtuel `(@)` : illisibles ;
- pas de bloc `comment ... end comment` : une ligne datée qui y serait ouvre une écriture ;
- pas de règle automatique appliquée, ni de fichier inclus, ni d'assertion de solde vérifiée. Le rapprochement du journal entier reste à `hledger check`.

## Les écarts nouveaux : `apres_ecriture`

`apres_ecriture` lit le fichier `chemin` sur le disque, en UTF-8 (un octet invalide est remplacé), s'il est d'un genre dont le domaine lit le texte ; sinon seul son nom compte. Un fichier absent lève `FileNotFoundError`.

- `avant` est le contenu d'avant l'écriture, ou `None` pour un fichier neuf. À `None`, tous les avis sont nouveaux.
- Sinon, les avis d'`avant` se calculent sans sonde. Ils se comparent par `(code, objet)`, sans la ligne : un écart déplacé n'est pas redit. Pour une clé vue `k` fois avant, ses `k` premières occurrences d'après sont anciennes ; les suivantes sont nouvelles.
- Une URL qui se lit dans `avant` n'est jamais sondée.
- Rien n'est gardé d'un appel à l'autre : chaque appel recalcule les deux côtés. Un écart disparu ne revient pas ; un écart resté n'est pas redit.

Le résultat :

```json
{"domaine": "juriste", "fichier": "/chemin/absolu/DOSSIER.md", "concerne": true, "avis": [...]}
```

`concerne` dit si le domaine lit ce fichier. `avis` porte les seuls avis nouveaux, triés.

Les secrets : l'objet et le message de chaque avis passent le masque des motifs, le paramètre `motifs` (une liste d'expressions régulières) ou, à `None`, ceux du socle (`secrets.motifs`). Une chaîne qui répond à un motif devient `[masqué]`. La comparaison se fait avant le masque. La sonde reçoit l'URL entière.

## Le texte pour le modèle : `formater`

`formater(resultat)` rend `None` si `concerne` est faux ou si `avis` est vide. Sinon une première ligne qui nomme le domaine, le nombre d'avis et le fichier, puis une ligne par avis :

```
Diagnostic juriste : 2 avis nouveaux sur /chemin/absolu/DOSSIER.md
/chemin/absolu/DOSSIER.md:1: date_hors_format : 15/12/2026 : date d'échéance hors de la forme AAAA-MM-JJ
/chemin/absolu/DOSSIER.md:2: lien_mort : absente : aucun fichier « absente » ni « absente.md » sous /chemin/absolu
```

## La sonde : `sonde_http`

`sonde_http(url, delai_s=5.0)` passe par `urllib.request.urlopen`, lue à l'appel, avec `timeout=delai_s`.

- D'abord une requête `HEAD`. Un statut sous 400 : `"vivant"`.
- 404 ou 410 : `"mort"`. 405 ou 501 sur `HEAD` : une seule requête `GET`, jugée par les mêmes règles. Toute autre erreur HTTP : `"injoignable"`.
- Un nom qui ne se résout pas (`socket.gaierror`) : `"mort"`. Toute autre erreur de connexion, un délai dépassé, une réponse mal formée : `"injoignable"`. Aucune ne sort de la fonction.
- Un autre schéma que `http` ou `https` lève `ValueError`, sans réseau.

## La commande

```
empire diagnostics verifier <fichier> --domaine <domaine> [--avant <fichier>] [--racine <dossier>] [--sans-reseau] [--config <empire.yaml>] [--json]
```

- `<fichier>` est jugé par `apres_ecriture`. `--avant` donne le fichier du contenu d'avant, lu en UTF-8 ; sans lui, le fichier est neuf. `--racine` donne la racine des liens ; sans lui, le dossier du fichier.
- La sonde : pour `eclaireur`, `sonde_http` avec son délai par défaut ; avec `--sans-reseau`, aucune.
- `--config` : les réglages d'où viennent les motifs de `secrets.motifs` et les zones que le parcours évite. Sans lui, l'ordre de `config.charger` (`$EMPIRE_CONFIG`, `./empire.yaml`, `~/.config/empire/empire.yaml`). Ni la sortie standard ni la sortie d'erreur, en texte comme en JSON, ne portent une chaîne qui répond à un motif.
- Sans `--json` : le texte de `formater`, ou une ligne qui dit `aucun avis`. Avec `--json` : un seul objet JSON, à cinq clés exactement, `{"code", "domaine", "fichier", "concerne", "avis"}`.

Les codes :

- 0 : aucun avis nouveau, fichier non concerné compris.
- 1 : au moins un avis nouveau.
- 2 : une erreur d'usage, rendue par la fonction avec une ligne sur la sortie d'erreur : domaine inconnu ou absent, fichier absent ou qui n'est pas un fichier, fichier `--avant` absent, `--racine` qui n'est pas un dossier, réglages illisibles.

Trois essais d'écriture fautive, un par domaine, sur des fichiers d'essai :

```
empire diagnostics verifier DOSSIER.md --domaine juriste
empire diagnostics verifier comptabilite.journal --domaine tresorier
empire diagnostics verifier brief.md --domaine eclaireur --sans-reseau
```

## Le branchement à chaque écriture

J3, paquet C11. Le module `src/empire_harnais/diagnostics/crochet.py` porte `Crochet(chemin_config, ctx=None)` : `chemin_config` est l'`empire.yaml` que le plugin `empire` nomme au harnais, `ctx` celui de `register`. Le plugin enregistre ses deux rappels, d'une même instance, après ses quatre autres crochets (`docs/INTERFACES.md`, § 8) :

- `pre_tool_call` : avant l'outil, il lit le contenu d'avant des fichiers de l'écriture et le garde pour l'appel.
- `transform_tool_result` : après l'outil, il prend ce contenu, appelle `apres_ecriture` puis `formater` pour chaque fichier, et joint les textes au résultat de l'outil.

Le diagnostic est un avis joint, jamais un refus. Hermes refuse l'outil quand un rappel de `pre_tool_call` lève ou tarde (`hermes_cli/plugins_dispatch.py:277`, `:290-293`), et saute un rappel de `transform_tool_result` qui lève ou qui tarde (`model_tools.py:849-866`). Les deux rappels ne lèvent donc jamais, et `pre_tool_call` rend toujours `None`. Une panne (réglages illisibles, fichier illisible, diagnostic qui lève) laisse l'écriture passer et le résultat tel quel.

Ce qui est jugé :

- Les outils : `write_file` et `patch` seuls. Pour tout autre outil, les deux rappels rendent `None` sans rien ouvrir, pas même les réglages.
- Le domaine se tire du profil qui écrit (`empire_harnais.irreversible.ecriture.profil_de_l_appel`) : `juriste`, `tresorier` et `eclaireur` donnent le leur. Le même nom suivi de `profils.suffixe_essai` (défaut du socle `-essai`) donne le même domaine : le clone d'essai d'un général se juge comme lui. Tout autre profil, ou un profil illisible : aucun diagnostic, aucun coût, aucun fichier ouvert.
- Les fichiers : `path` pour `write_file` et pour `patch` hors du mode `patch` ; en mode `patch`, chaque en-tête V4A `Update` et `Add`, dans l'ordre du texte. `Delete` et `Move` ne donnent rien. Le chemin est celui que Hermes écrira (`empire_harnais.registres.resolution.Resolveur`) ; un chemin relatif dont la base ne se lit pas n'est pas jugé. Un fichier hors du domaine n'est ni ouvert ni jugé.
- Les zones : `zones_interdites` des réglages du plugin (`chemins.personnel`, `chemins.banc_cache`). Un fichier sous une zone, comparé sur le volume réel (le doute vaut dedans), n'est jamais ouvert ni jugé. Le parcours des liens ne liste rien dans une zone.
- `chemins.hermes` : un fichier écrit dessous, comparé de même sur le volume réel, n'est jamais ouvert ni jugé, ni avant l'écriture ni après (intégration de J3, controleur-c11.json, mineure 1). Ce n'est pas une zone du parcours des liens : celui-ci ne lit que des noms.

Le contenu d'avant se lit au `pre_tool_call`, en UTF-8, un octet invalide remplacé, pour un fichier dont le domaine lit le texte. Un fichier absent : `None`, un fichier neuf. Une pièce du Juriste hors `.md` n'est pas ouverte : seul son nom compte. Un fichier illisible ou un dossier n'a aucun avis. `OCTETS_MAX` (1 048 576 octets) borne la lecture : un fichier lu sur son texte plus gros, avant ou après l'écriture, n'est pas ouvert et n'a aucun avis.

L'appariement : le contenu d'avant se garde sous la clé `(session_id, tool_call_id)` de l'appel, que portent les deux rappels (`model_tools.py:643-653`). `transform_tool_result` le prend et le retire. Sans contenu gardé sous sa clé (aucun `pre_tool_call` vu, clé déjà prise, `tool_call_id` vide), rien n'est joint. Un appel refusé par un autre crochet n'a jamais son `transform_tool_result` (`model_tools.py:942-960`) : au plus `ATTENTE_MAX` appels (32) attendent, et au-delà le plus ancien est oublié. Les deux rappels tournent sur des fils de Hermes : l'attente est gardée par un verrou.

L'avis joint, si l'outil rend `status` `ok` et un résultat qui se lit comme un objet JSON :

- La racine des liens est le plus proche dossier qui porte un dossier `.obsidian`, du dossier du fichier jusqu'à la racine du volume : un lien `[[...]]` vise le coffre entier. Sans lui, le dossier du fichier.
- Les motifs du masque sont `secrets.motifs` des réglages du plugin.
- Aucune URL n'est sondée : le rappel est borné par un délai, et une sonde lente ferait perdre tous les avis. `empire diagnostics verifier` garde sa sonde.
- Si au moins un fichier a son texte, le rappel rend l'objet JSON du résultat, toutes ses clés gardées, plus la clé `diagnostics_empire` : les textes de `formater` joints par une ligne vide. C'est la forme de Hermes pour ses propres diagnostics, `lsp_diagnostics` (`tools/file_operations_common.py:50-53`).
- Sinon, rien n'est joint : le résultat de l'outil reste tel quel. Une écriture qui n'ajoute aucun écart nouveau ne joint rien.

Le crochet n'écrit rien : ni fichier, ni dossier, ni ligne au flux. Il n'ouvre que l'`empire.yaml` du plugin et les fichiers de l'écriture jugée.

En panne : le plugin en panne, ou le diagnostic seul (son module ne s'importe pas, `Crochet` lève), enregistre les deux rappels de `PanneDiagnostic`, qui rendent `None` pour tout outil sans ouvrir de fichier. La panne du diagnostic ne met aucun autre crochet en panne.

## Hors du module

- L'enregistrement de la commande dans `MODULES` de `cli.py` et sa ligne au § 1 de `docs/INTERFACES.md` : à l'intégration.
- La preuve de R74 : trois essais d'écriture fautive, un par général, dans le vrai Hermes (le Juriste à B3, le Trésorier et l'Éclaireur à B4).
- Une sonde des URL à l'écriture, si elle est retenue.
