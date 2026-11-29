"""Les mots d'une commande Bash tels que le shell les rend (porte du Tableau, W1, R02).

Le chemin de l'API du Tableau passe déguisé si l'on ne lit que le texte brut : bash rend
`kan""ban`, `kan''ban`, `kan\\ban`, `$'\\x6b'anban` et `{kanban,x}` en `kanban`, et développe une
variable posée plus tôt dans la même commande (`[source privée]`). Ce module rend
chaque mot comme bash le rendrait, sans rien exécuter :
- le découpage du garde (A4, `garde.bash.decouper`, qui ôte guillemets et barres inverses
  comme `shlex` en mode POSIX), sur le texte où chaque substitution est masquée par un jeton
  numéroté : `$(…)` et les accents graves, et la substitution de processus `<(…)` et `>(…)`
  (bash(1), Process Substitution) ;
- avant lui, le texte préparé (`portes.rendu_lexique` : `$'…'` décodé, `$NOM` écrit `${NOM}`) ;
- les variables connues de la séance et celles posées dans la commande développées
  (`portes.calcul.Lecteur.developper`), `~` en tête de mot, les accolades ;
- la sortie d'une substitution qui n'est qu'un `printf` ou un `echo` lisibles, sinon son texte ;
- les mots d'un `bash -c '…'` et d'une substitution, rendus à leur tour (profondeur bornée), et
  le code passé à un autre interpréteur (`python3 -c`), rendu pour être lu comme un code.
Un mot qui garde un `$` après tout cela est calculé à l'exécution.

La substitution de processus (seconde reprise de W1b, manque 1). Le découpage du garde lit `<(`
comme un opérateur : `curl -K <(echo "url = …") -X PATCH` y devenait `curl -K`, puis une commande
`echo`, puis une commande `-X PATCH`, et le client perdait sa cible. Bash rend `<(…)` en un chemin
`/dev/fd/N` que le programme lit à l'exécution, n'importe où dans un mot hors guillemets
(`a<(true)b` donne `a/dev/fd/63b`, `2>(cat)` donne `2/dev/fd/63` ; entre guillemets doubles,
c'est du texte : `[source privée]`). Ce chemin n'existe qu'à l'exécution : le mot
est donc calculé, sa sortie inconnue, et les commandes du dedans sont rendues comme celles d'un
`$(…)`.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

from empire_harnais.garde.bash import Simple, decouper, substitutions
from empire_harnais.garde.bash_lexique import (
    fin_accent,
    fin_accolade,
    fin_dollar,
    fin_doubles,
    fin_simple,
    fin_substitution,
)

from .arithmetique import arithmetique
from .calcul import AFFECTATION, OPTION_CODE, Lecteur
from .calcul import _famille as famille_de
from .calcul import _programme as programme_de
from .rendu_lexique import ACCOLADES_MAX, accolades, preparer, sortie_connue

__all__ = [
    "ACCOLADES_MAX", "Mot", "Rendue", "Rendus", "accolades", "masquer_processus",
    "preparer", "rendre", "sortie_connue",
]  # fmt: skip

PROFONDEUR_MAX = 6
DECLARATIONS = frozenset({"export", "declare", "typeset", "local", "readonly"})
JETON = "EMPIRE_SUBSTITUTION_{}"
JETON_LU = re.compile(r"\$\{EMPIRE_SUBSTITUTION_(\d+)\}")


@dataclass(frozen=True)
class Mot:
    texte: str  # le mot rendu ; un `$` y reste là où le shell calculera
    composite: (
        str  # le même, chaque substitution remplacée par sa sortie connue ou son texte
    )
    litteral: str  # le mot sans ses parties calculées
    connu: bool  # aucune partie calculée, ou seulement des sorties connues
    # Un mot tiré des accolades après le premier (`{a,b}` donne `a`, puis `b` à la suite) : il
    # est la valeur de la même option que le premier (`--json '{"a":[1,2]}'`, que le rendu
    # déploie par prudence alors que bash ne déploie pas entre guillemets).
    suite: bool = False

    @property
    def calcule(self) -> bool:
        return "$" in self.texte


@dataclass(frozen=True)
class Rendue:
    """Une commande simple rendue : ses mots, ses redirections (opérateur, cible), ses documents
    en ligne, si elle est un élément de tuyau ou lancée en fond (`garde.bash.Simple.isole`), et
    si sa sortie part dans une substitution (`$(…)`, `<(…)`) plutôt qu'à l'écran."""

    mots: list[Mot]
    redirections: list[tuple[str, Mot]]
    isole: bool
    documents: list[str]
    substituee: bool = False


@dataclass
class Rendus:
    mots: list[Mot] = field(default_factory=list)
    commandes: list[Rendue] = field(default_factory=list)  # chaque commande simple, W1b
    codes: list[str] = field(default_factory=list)  # le code des autres interpréteurs
    bases: list[str] = field(default_factory=list)  # les dossiers de `cd` et `pushd`
    # Les substitutions, numérotées pour toute la commande : leur texte et leur sortie connue.
    textes: dict[int, str] = field(default_factory=dict)
    sorties: dict[int, str | None] = field(default_factory=dict)


# --- le rendu ---


CALCULE = re.compile(r"\$\{[^}]*\}?|\$[A-Za-z0-9_@*#?$!-]?")


@dataclass
class _Contexte:
    env: dict[str, str]
    rendus: Rendus
    profondeur: int
    substituee: bool = False


def _jeton(ctx: _Contexte, interne: str, sortie: str | None) -> str:
    n = len(ctx.rendus.textes)
    ctx.rendus.textes[n] = interne
    ctx.rendus.sorties[n] = sortie
    return "${" + JETON.format(n) + "}"


def _saut(texte: str, i: int) -> int | None:
    """Hors guillemets, la fin d'un bloc que la substitution de processus ne coupe pas : chaîne
    simple, `$(…)`, `${…}`, accents graves (leurs `<(` se rendent avec eux)."""
    if texte[i] == "'":
        return fin_simple(texte, i + 1) + 1
    if texte[i] == '"':
        return fin_doubles(texte, i + 1) + 1
    if texte.startswith("$(", i):
        return fin_dollar(texte, i) + 1
    if texte.startswith("${", i):
        return fin_accolade(texte, i + 2) + 1
    if texte[i] == "`":
        return fin_accent(texte, i + 1) + 1
    return None


def masquer_processus(texte: str, remplacer: Callable[[str], str]) -> str:
    """Chaque `<(…)` et `>(…)` de premier rang, hors guillemets, remplacé par
    `remplacer(<texte du dedans>)`. Partagé avec `portes.scripts`, qui découpe de même."""
    sortie: list[str] = []
    i, n = 0, len(texte)
    while i < n:
        if texte[i] == "\\":
            sortie.append(texte[i : i + 2])
            i += 2
            continue
        saut = _saut(texte, i)
        if saut is not None:
            sortie.append(texte[i:saut])
            i = saut
            continue
        if texte[i] in "<>" and texte.startswith("(", i + 1):
            fin = fin_substitution(texte, i + 2)
            sortie.append(remplacer(texte[i + 2 : fin]))
            i = fin + 1
            continue
        sortie.append(texte[i])
        i += 1
    return "".join(sortie)


def _processus(interne: str, ctx: _Contexte) -> str:
    """Un `<(…)` : ses commandes rendues à part, sa sortie inconnue (un chemin `/dev/fd/N`)."""
    _rendre(interne, dict(ctx.env), ctx.profondeur + 1, ctx.rendus, True)
    return _jeton(ctx, interne, None)


def _masquer(texte: str, ctx: _Contexte) -> str:
    """Chaque substitution de premier rang remplacée par `${EMPIRE_SUBSTITUTION_<n>}`."""
    texte = masquer_processus(texte, lambda interne: _processus(interne, ctx))
    for interne in substitutions(texte):
        for forme in (f"$({interne})", f"`{interne}`", f"$({interne}"):
            if forme in texte:
                remplacant = _jeton(ctx, interne, _sortie(interne, ctx))
                texte = texte.replace(forme, remplacant, 1)
                break
    return texte


def _sortie(interne: str, ctx: _Contexte) -> str | None:
    """Rend la substitution (ses mots s'ajoutent aux rendus) ; sa sortie si elle est connue.
    Elle tourne dans un sous-shell : ses affectations ne remontent pas. `$((…))` arrive ici
    comme `(…)` : son calcul en entiers, s'il est connu."""
    if interne.startswith("(") and interne.endswith(")"):
        return arithmetique(interne[1:-1], ctx.env)
    sous = _rendre(interne, dict(ctx.env), ctx.profondeur + 1, ctx.rendus, True)
    if len(sous) != 1 or not all(m.connu for m in sous[0]):
        return None
    return sortie_connue([m.texte for m in sous[0]])


def _mot(x: str, rendus: Rendus, suite: bool = False) -> Mot:
    composite, connu = x, True
    for m in JETON_LU.finditer(x):
        sortie = rendus.sorties.get(int(m.group(1)))
        connu = connu and sortie is not None
        remplacant = (
            sortie if sortie is not None else rendus.textes.get(int(m.group(1)), "")
        )
        composite = composite.replace(m.group(0), remplacant, 1)
    reste = JETON_LU.sub("", x)
    return Mot(x, composite, CALCULE.sub(" ", x), connu and "$" not in reste, suite)


def _developper(mot: str, ctx: _Contexte, accolader: bool = True) -> list[Mot]:
    texte = Lecteur(ctx.env, lambda _: False).developper(mot)
    maison = ctx.env.get("HOME") or ""
    if maison and (texte == "~" or texte.startswith("~/")):
        texte = maison + texte[1:]
    deployes = accolades(texte) if accolader else [texte]
    return [_mot(x, ctx.rendus, i > 0) for i, x in enumerate(deployes)]


def _affectations(s: Simple, ctx: _Contexte) -> None:
    """Les variables posées par la commande simple valent pour la suite de la commande (une
    affectation n'a pas d'accolades, bash(1), PARAMETERS)."""
    tete = list(s.mots)
    if tete and tete[0] in DECLARATIONS:
        tete = [m for m in tete[1:] if not m.startswith("-")]
    for m in tete:
        if not AFFECTATION.match(m):
            break
        nom, valeur = m.split("=", 1)
        ctx.env[nom] = _developper(valeur, ctx, accolader=False)[0].texte


def _code_interprete(s: Simple, mots: list[str], ctx: _Contexte) -> None:
    """Le code d'un interpréteur : `-c`, une chaîne `<<<` ou un document en ligne. Celui d'un
    shell est rendu à son tour ; celui d'un autre interpréteur est gardé pour être lu."""
    famille = famille_de(mots[0].rsplit("/", 1)[-1]) if mots else None
    if famille is None:
        return
    codes = []
    for i, a in enumerate(mots[1:], 1):
        if a == "--":
            break
        if OPTION_CODE[famille].match(a) and i + 1 < len(mots):
            codes.append(mots[i + 1])
            break
    codes += [c for op, c in s.redirections if op == "<<<"] + list(s.documents)
    for code in codes:
        if famille == "shell":
            _rendre(code, dict(ctx.env), ctx.profondeur + 1, ctx.rendus, ctx.substituee)
        else:
            ctx.rendus.codes.append(code)


def _rendre(
    texte: str,
    env: dict[str, str],
    profondeur: int,
    rendus: Rendus,
    substituee: bool = False,
) -> list[list[Mot]]:
    """Les mots rendus de chaque commande simple de `texte` (ajoutés aussi à `rendus`)."""
    if profondeur > PROFONDEUR_MAX:
        return []
    ctx = _Contexte(env, rendus, profondeur, substituee)
    try:
        simples = decouper(_masquer(preparer(texte), ctx))
    except ValueError:
        return []  # illisible : bash ne le lancera pas non plus
    tous: list[list[Mot]] = []
    for s in simples:
        _affectations(s, ctx)
        propres = [m for brut in s.mots for m in _developper(brut, ctx)]
        cibles = [(op, m) for op, c in s.redirections for m in _developper(c, ctx)]
        mots = propres + [m for _, m in cibles]
        rendus.mots += mots
        rendus.commandes.append(
            Rendue(propres, cibles, s.isole, list(s.documents), substituee)
        )
        tous.append(mots)
        programme = programme_de([m.texte for m in mots])
        _code_interprete(s, programme, ctx)
        if programme[:1] and programme[0] in ("cd", "pushd") and programme[1:2]:
            rendus.bases.append(programme[1])
    return tous


def rendre(texte: str, environ: Mapping[str, str]) -> Rendus:
    """Les mots de la commande `texte` tels que bash les rendrait, sans rien exécuter."""
    rendus = Rendus()
    _rendre(texte, dict(environ), 0, rendus)
    return rendus
