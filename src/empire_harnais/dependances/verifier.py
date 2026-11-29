"""Le vérificateur des dépendances des plugins de Hermes, en lecture seule.

Porté de [source privée]. Il répond à la question : qu'est-ce qui
casserait à la prochaine reconstruction de l'environnement de la passerelle ? Il signale :
- les paquets installés à la main (présents dans l'environnement, absents du verrou) ;
- pour chaque plugin retenu par un foyer (racine ou profil) : dépendances déclarées sans
  marqueur, non installées ou absentes du verrou ; imports tiers introuvables ou installés à la
  main sans déclaration ; liens qui sortent du dossier du plugin ; plugin activé puis désactivé ;
- un fournisseur de mémoire différent de celui attendu (une éviction le vide,
  pm/plugin_eviction.py:107-108).
Bibliothèque standard et PyYAML seulement ; n'écrit rien.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from empire_harnais.dependances import lecture

BLOQUANT, ALERTE = "bloquant", "alerte"


@dataclass(frozen=True)
class Manque:
    gravite: str
    sujet: str
    texte: str


@dataclass(frozen=True)
class Options:
    """Ce que la vérification lit : plugins à limiter, sources des cales, fournisseurs attendus."""

    plugins: tuple[str, ...] = ()
    sources: dict[str, Path] = field(default_factory=dict)
    fournisseurs: dict[str, str] = field(default_factory=dict)


def paquets_hors_verrou(env: lecture.Environnement) -> list[Manque]:
    """Ce que la prochaine reconstruction perdra : installé, mais absent du verrou résolu."""
    return [
        Manque(
            BLOQUANT,
            "environnement",
            f"{nom} {version} installé à la main : absent du verrou, perdu à la prochaine reconstruction",
        )
        for nom, version in sorted(env.installes.items())
        if nom not in env.verrouilles
    ]


def verifier_exigences(sujet: str, maison: bool, exigences, env) -> list[Manque]:
    manques = []
    for exigence in exigences:
        if maison and not exigence.marqueur:
            manques.append(
                Manque(
                    ALERTE, sujet, f"« {exigence.texte} » sans marqueur de plateforme"
                )
            )
        if exigence.nom not in env.installes:
            manques.append(
                Manque(BLOQUANT, sujet, f"{exigence.nom} déclaré mais non installé")
            )
        elif exigence.nom not in env.verrouilles:
            manques.append(
                Manque(BLOQUANT, sujet, f"{exigence.nom} déclaré mais absent du verrou")
            )
    return manques


def _resoudre(module: str, racines: list[Path]) -> list[Path]:
    """Fichiers locaux qui portent `module` (paquet, module, ou espace de noms)."""
    morceaux = module.split(".")
    for racine in racines:
        chemin = racine.joinpath(*morceaux)
        if (chemin / "__init__.py").is_file():
            return [chemin / "__init__.py"]
        if chemin.with_suffix(".py").is_file():
            return [chemin.with_suffix(".py")]
        if chemin.is_dir():
            return sorted(chemin.glob("*.py"))
    return []


def _relatif(fichier: Path, module: str, niveau: int) -> list[Path]:
    base = fichier.parent
    for _ in range(niveau - 1):
        base = base.parent
    return _resoudre(module, [base]) if module else sorted(base.glob("*.py"))


def imports_tiers(
    dossier: Path, sources: list[Path], connus: frozenset[str]
) -> dict[str, bool]:
    """Module tiers -> True s'il est importé au niveau du module quelque part (sinon paresseux).

    Parcourt le plugin, puis, par fermeture, le code local qu'il importe depuis ses sources."""
    racines = [dossier, *sources]
    a_faire, vus, tiers = lecture.fichiers_python(dossier), set(), {}
    while a_faire:
        fichier = a_faire.pop()
        if fichier in vus:
            continue
        vus.add(fichier)
        for module, paresseux, niveau in lecture.imports_de(fichier):
            if niveau:
                a_faire += _relatif(fichier, module, niveau)
                continue
            tete = module.split(".")[0]
            if not tete or tete in connus:
                continue
            locaux = _resoudre(module, racines) or _resoudre(tete, racines)
            if locaux:
                a_faire += locaux
            else:
                tiers[tete] = tiers.get(tete, False) or not paresseux
    return tiers


def verifier_imports(sujet, dossier, sources, exigences, env, connus) -> list[Manque]:
    declares = {e.nom for e in exigences}
    manques = []
    for module, au_chargement in sorted(
        imports_tiers(dossier, sources, connus).items()
    ):
        quand = "au chargement" if au_chargement else "à l'usage"
        dist = env.modules.get(module)
        if dist is None:
            manques.append(
                Manque(
                    BLOQUANT if au_chargement else ALERTE,
                    sujet,
                    f"importe {module} ({quand}) : introuvable dans l'environnement",
                )
            )
        elif dist not in env.verrouilles and dist not in declares:
            manques.append(
                Manque(
                    BLOQUANT,
                    sujet,
                    f"importe {module} ({quand}) : {dist} installé à la main, "
                    "non déclaré, perdu à la prochaine reconstruction",
                )
            )
    return manques


def verifier_liens(sujet: str, dossier: Path) -> list[Manque]:
    """Les liens du dossier qui pointent dehors : le plugin dépend alors d'un autre arbre."""
    dehors, casses = {}, []
    for enfant in sorted(dossier.iterdir()):
        if not enfant.is_symlink():
            continue
        cible = enfant.resolve()
        if not cible.exists():
            casses.append(enfant.name)
        elif not cible.is_relative_to(dossier.resolve()):
            dehors.setdefault(str(cible.parent), []).append(enfant.name)
    manques = [Manque(BLOQUANT, sujet, f"lien cassé : {nom}") for nom in casses]
    manques += [
        Manque(
            ALERTE,
            sujet,
            f"{len(noms)} liens vers {parent} : le code du plugin vit hors de son dossier",
        )
        for parent, noms in dehors.items()
    ]
    return manques


@dataclass(frozen=True)
class _Contexte:
    hermes: Path
    env: lecture.Environnement
    options: Options
    connus: frozenset[str]


def verifier_plugin(foyer: Path, nom: str, ctx: _Contexte) -> list[Manque]:
    sujet = f"{lecture.nom_du_foyer(foyer, ctx.hermes)}:{nom}"
    dossier = foyer / "plugins" / nom
    if not dossier.is_dir():
        if (ctx.hermes / "hermes-agent" / "plugins" / nom).is_dir():
            return []  # plugin livré avec Hermes : ses dépendances sont celles de Hermes
        return [Manque(ALERTE, sujet, "activé mais introuvable")]
    _source, exigences = lecture.lire_declaration(dossier)
    maison = lecture.origine(dossier) == "maison"
    extra = [ctx.options.sources[nom]] if nom in ctx.options.sources else []
    return (
        verifier_exigences(sujet, maison, exigences, ctx.env)
        + verifier_imports(sujet, dossier, extra, exigences, ctx.env, ctx.connus)
        + verifier_liens(sujet, dossier)
    )


def verifier_foyer(selection: lecture.Selection, ctx: _Contexte) -> list[Manque]:
    sujet = lecture.nom_du_foyer(selection.foyer, ctx.hermes)
    manques = [
        Manque(
            BLOQUANT,
            f"{sujet}:{nom}",
            "activé mais aussi dans plugins.disabled (désactivé par Hermes ?)",
        )
        for nom in selection.actives
        if nom in selection.desactives
    ]
    for nom in lecture.plugins_retenus(selection):
        if not ctx.options.plugins or nom in ctx.options.plugins:
            manques += verifier_plugin(selection.foyer, nom, ctx)
    return manques


def verifier_fournisseurs(
    selections, hermes: Path, attendus: dict[str, str]
) -> list[Manque]:
    """memory.provider attendu par foyer : une éviction le remet à vide."""
    par_nom = {lecture.nom_du_foyer(s.foyer, hermes): s for s in selections}
    manques = []
    for foyer, attendu in sorted(attendus.items()):
        selection = par_nom.get(foyer)
        trouve = selection.fournisseur if selection else None
        if trouve != attendu:
            manques.append(
                Manque(
                    BLOQUANT,
                    foyer,
                    f"memory.provider vaut {trouve!r}, attendu {attendu!r}",
                )
            )
    return manques


def verifier(hermes: Path, options: Options) -> list[Manque]:
    """Tous les manques de l'installation `hermes` ; lève OSError ou ValueError si illisible."""
    env = lecture.lire_environnement(hermes)
    connus = lecture.bibliotheque_standard() | lecture.modules_hermes(
        hermes / "hermes-agent"
    )
    ctx = _Contexte(hermes, env, options, frozenset(connus))
    selections = [lecture.lire_selection(f) for f in lecture.foyers(hermes)]
    manques = [] if options.plugins else paquets_hors_verrou(env)
    for selection in selections:
        manques += verifier_foyer(selection, ctx)
    return manques + verifier_fournisseurs(selections, hermes, options.fournisseurs)


def refuse(manques: list[Manque], strict: bool) -> bool:
    """Un manque bloquant refuse ; avec `strict`, une alerte suffit."""
    return any(m.gravite == BLOQUANT or strict for m in manques)


def en_lignes(manques: list[Manque]) -> list[str]:
    """Une ligne par manque, puis le résumé."""
    bloquants = sum(m.gravite == BLOQUANT for m in manques)
    return [f"[{m.gravite}] {m.sujet} : {m.texte}" for m in manques] + [
        f"{bloquants} manque(s) bloquant(s), {len(manques) - bloquants} alerte(s)."
    ]
