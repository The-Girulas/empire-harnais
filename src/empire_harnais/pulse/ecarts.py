"""Les écarts entre le catalogue Pulse et un relevé brut indépendant (R49).

Le catalogue vient des fichiers (plists, jobs.json, config.yaml, code) ; le relevé vient des
outils (`launchctl list`, `crontab -l`, `hermes … cron list --all`, `webhook list`,
`kanban boards list`). Chaque écart est expliqué par une règle (`pulse.regles` et le fichier
d'explications) ou reste « non expliqué » : un seul suffit à refuser. Un relevé incomplet
(un fichier attendu selon `pulse.sources` manque, est vide ou porte une capture en échec)
est un écart qu'aucune règle n'explique.
"""

from __future__ import annotations

import fnmatch
from datetime import datetime
from typing import Any

from empire_harnais.pulse import diagnostics
from empire_harnais.pulse.releve import fichiers_attendus
from empire_harnais.pulse.src_cron import cible_commande

RAISON_SYSTEME = (
    "domaine système : `launchctl list` lancé sans root ne voit que le domaine de "
    "l'utilisateur (man launchctl, LEGACY SUBCOMMANDS)"
)
# Un relevé sans la sortie attendue ne prouve rien : aucune règle ne peut l'excuser.
INEXPLICABLES = frozenset({"releve_incomplet"})


def _ecart(categorie: str, cle: str, type_: str, detail: str) -> dict[str, Any]:
    return {"categorie": categorie, "cle": cle, "type": type_, "detail": detail}


def _par_cat(catalogue: dict[str, Any], categorie: str) -> list[dict[str, Any]]:
    return [d for d in catalogue["declencheurs"] if d["categorie"] == categorie]


# ---------------------------------------------------------------- launchd


def ecarts_launchd(
    catalogue: dict[str, Any], charges: dict[str, Any]
) -> list[dict[str, Any]]:
    sortie: list[dict[str, Any]] = []
    entrees = _par_cat(catalogue, "launchagents")
    installes = {d["nom"] for d in entrees if d["etat"] in ("installe", "illisible")}
    for d in entrees:
        if not d.get("au_releve"):
            sortie.append(
                {
                    **_ecart("launchagents", d["nom"], "hors_releve", d["preuve"]),
                    "auto": RAISON_SYSTEME,
                }
            )
        elif d["etat"] in ("installe", "illisible") and d["nom"] not in charges:
            sortie.append(
                _ecart(
                    "launchagents",
                    d["nom"],
                    "absent_du_releve",
                    f"{d['preuve']} : installé, non chargé",
                )
            )
        elif (
            d["etat"] not in ("installe", "illisible")
            and d["nom"] in charges
            and d["nom"] not in installes
        ):
            sortie.append(
                _ecart(
                    "launchagents",
                    d["nom"],
                    "etat_different",
                    f"{d['etat']} au catalogue, chargé au relevé",
                )
            )
    connus = {d["nom"] for d in entrees}
    for libelle in sorted(set(charges) - connus):
        sortie.append(
            _ecart(
                "launchagents",
                libelle,
                "absent_du_catalogue",
                "chargé au relevé, sans plist recensé",
            )
        )
    return sortie


# ---------------------------------------------------------------- crontab


def _norme(texte: str) -> str:
    return " ".join(texte.split())


def ecarts_crontab(
    catalogue: dict[str, Any], lignes: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    sortie: list[dict[str, Any]] = []
    restants = list(_par_cat(catalogue, "crontab"))
    for ligne in lignes:
        trouve = next(
            (d for d in restants if _norme(d["lance"]) == _norme(ligne["commande"])),
            None,
        )
        cle = cible_commande(ligne["commande"]).rsplit("/", 1)[-1]
        if trouve is None:
            sortie.append(
                _ecart(
                    "crontab",
                    cle,
                    "absent_du_catalogue",
                    f"{ligne['etat']} : {ligne['cadence']} {ligne['commande'][:120]}",
                )
            )
            continue
        restants.remove(trouve)
        if trouve["etat"] != ligne["etat"]:
            sortie.append(
                _ecart(
                    "crontab",
                    cle,
                    "etat_different",
                    f"{trouve['etat']} au catalogue, {ligne['etat']} au relevé",
                )
            )
        if _norme(trouve["cadence"]) != _norme(ligne["cadence"]):
            sortie.append(
                _ecart(
                    "crontab",
                    cle,
                    "cadence_differente",
                    f"{trouve['cadence']} au catalogue, {ligne['cadence']} au relevé",
                )
            )
    for d in restants:
        sortie.append(
            _ecart(
                "crontab", d["nom"], "absent_du_releve", f"{d['preuve']} : {d['etat']}"
            )
        )
    return sortie


# ---------------------------------------------------------------- routines Hermes


def ecarts_profils(
    catalogue: dict[str, Any], profils: list[str]
) -> list[dict[str, Any]]:
    connus = set(catalogue.get("profils") or {})
    sortie = [
        _ecart(
            "cron_hermes",
            p,
            "profil_absent_du_releve",
            "profil recensé, absent de `hermes profile list`",
        )
        for p in sorted(connus - set(profils))
    ]
    sortie += [
        _ecart(
            "cron_hermes",
            p,
            "profil_absent_du_catalogue",
            "profil listé par Hermes, non recensé",
        )
        for p in sorted(set(profils) - connus)
    ]
    return sortie


def _comparer_routine(
    d: dict[str, Any], r: dict[str, Any], cle: str
) -> list[dict[str, Any]]:
    sortie = []
    if d["etat"] != r["etat"]:
        sortie.append(
            _ecart(
                "cron_hermes",
                cle,
                "etat_different",
                f"{d['etat']} au catalogue, {r['etat']} au relevé",
            )
        )
    if r.get("schedule") and _norme(d["cadence"]) != _norme(r["schedule"]):
        sortie.append(
            _ecart(
                "cron_hermes",
                cle,
                "cadence_differente",
                f"{d['cadence']} au catalogue, {r['schedule']} au relevé",
            )
        )
    if bool(d.get("sans_agent")) != bool(r.get("sans_agent")):
        sortie.append(
            _ecart(
                "cron_hermes", cle, "mode_different", "sans agent d'un côté seulement"
            )
        )
    monitor = (
        (d.get("garde") or "").removeprefix("monitor ")
        if (d.get("garde") or "").startswith("monitor ")
        else None
    )
    if (monitor or None) != (r.get("monitor") or None):
        sortie.append(
            _ecart(
                "cron_hermes",
                cle,
                "garde_differente",
                f"monitor {monitor} au catalogue, {r.get('monitor')} au relevé",
            )
        )
    return sortie


def ecarts_routines(
    catalogue: dict[str, Any], cron: dict[str, dict[str, Any]]
) -> list[dict[str, Any]]:
    sortie: list[dict[str, Any]] = []
    vus = set()
    routines = _par_cat(catalogue, "cron_hermes")
    connus = set(catalogue.get("profils") or {}) | {d["profil"] for d in routines}
    for p in sorted(connus - set(cron)):
        sortie.append(
            _ecart("cron_hermes", p, "releve_incomplet",
                   f"cron-{p}.txt absent ou illisible : routines du profil non comparées")
        )  # fmt: skip
    for d in routines:
        profil, ident = d["profil"], d["id"].rsplit(":", 1)[-1]
        cle = f"{profil}:{ident}"
        vus.add(cle)
        if profil not in cron:
            continue  # écart releve_incomplet déjà dit ci-dessus
        r = cron[profil].get(ident)
        if r is None:
            sortie.append(_ecart("cron_hermes", cle, "absent_du_releve", d["preuve"]))
        else:
            sortie += _comparer_routine(d, r, cle)
    for profil, routines in sorted(cron.items()):
        for ident, r in sorted(routines.items()):
            if f"{profil}:{ident}" not in vus:
                sortie.append(
                    _ecart(
                        "cron_hermes",
                        f"{profil}:{ident}",
                        "absent_du_catalogue",
                        f"{r.get('name')} ({r['etat']})",
                    )
                )
    return sortie


# ---------------------------------------------------------------- webhooks, Tableau


def ecarts_webhooks(
    catalogue: dict[str, Any], webhooks: dict[str, Any]
) -> list[dict[str, Any]]:
    sortie = []
    for d in _par_cat(catalogue, "webhooks"):
        if d["id"].count(":") != 1 or d["profil"] not in webhooks:
            continue
        r = webhooks[d["profil"]]
        if (d["etat"] == "actif") != r["actif"]:
            sortie.append(
                _ecart(
                    "webhooks",
                    d["profil"],
                    "etat_different",
                    f"{d['etat']} au catalogue, {'actif' if r['actif'] else 'desactive'} au relevé",
                )
            )
        elif r["actif"] and sorted(d.get("abonnements") or []) != r["routes"]:
            sortie.append(
                _ecart(
                    "webhooks",
                    d["profil"],
                    "routes_differentes",
                    f"{d.get('abonnements')} au catalogue, {r['routes']} au relevé",
                )
            )
    return sortie


def ecarts_boards(catalogue: dict[str, Any], boards: list[str]) -> list[dict[str, Any]]:
    disp = next(
        (d for d in _par_cat(catalogue, "kanban") if d["id"] == "kanban:dispatcher"),
        None,
    )
    if disp is None:
        return []
    connus = set(disp.get("boards") or [])
    sortie = [
        _ecart("kanban", b, "absent_du_releve", "board recensé, non listé par Hermes")
        for b in sorted(connus - set(boards))
    ]
    sortie += [
        _ecart(
            "kanban", b, "absent_du_catalogue", "board listé par Hermes, non recensé"
        )
        for b in sorted(set(boards) - connus)
    ]
    return sortie


def ecarts_qualification(catalogue: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        _ecart(
            d["categorie"],
            d["id"],
            "non_qualifie",
            "trouvé dans le code, absent de pulse.passerelle.taches",
        )
        for d in catalogue["declencheurs"]
        if d["appel_modele"] == "inconnu"
    ]


def ecarts_releve(
    catalogue: dict[str, Any], releve: dict[str, Any], sources: list[str]
) -> list[dict[str, Any]]:
    """Chaque fichier attendu (profils de profils.txt et du catalogue) absent ou illisible."""
    profils = list(releve.get("profils") or []) + list(catalogue.get("profils") or {})
    illisibles = releve.get("illisibles") or {}  # vide, en échec : vaut un absent
    lisibles = set(releve.get("fichiers") or []) - set(illisibles)
    return [
        _ecart("releve", nom, "releve_incomplet",
               f"fichier attendu selon pulse.sources, {illisibles.get(nom, 'absent')}")
        for nom in fichiers_attendus(sources, profils)
        if nom not in lisibles
    ]  # fmt: skip


# ---------------------------------------------------------------- explication et assemblage


def expliquer(ecart: dict[str, Any], regles: list[dict[str, Any]]) -> dict[str, Any]:
    auto = ecart.get("auto")
    ecart = {k: x for k, x in ecart.items() if k != "auto"}
    if ecart["type"] in INEXPLICABLES:
        return {**ecart, "explique": False, "raison": None, "source": None}
    if auto:
        return {**ecart, "explique": True, "raison": auto, "source": "règle intégrée"}
    for r in regles:
        if r.get("categorie") not in (None, ecart["categorie"]):
            continue
        if r.get("type") not in (None, ecart["type"]):
            continue
        if fnmatch.fnmatchcase(ecart["cle"], str(r.get("cle", "*"))):
            return {
                **ecart,
                "explique": True,
                "raison": r.get("raison"),
                "source": r.get("source"),
            }
    return {**ecart, "explique": False, "raison": None, "source": None}


def comparer(
    catalogue: dict[str, Any],
    releve: dict[str, Any],
    regles: list[dict[str, Any]],
    sources: list[str] | None = None,
) -> dict[str, Any]:
    """`sources` : pulse.sources, qui dit les fichiers attendus (défaut : celles du catalogue)."""
    attendues = (catalogue.get("sources") or []) if sources is None else sources
    bruts = ecarts_releve(catalogue, releve, attendues)
    if "launchctl" in releve:
        bruts += ecarts_launchd(catalogue, releve["launchctl"])
    if "crontab" in releve:
        bruts += ecarts_crontab(catalogue, releve["crontab"])
    if "profils" in releve:
        bruts += ecarts_profils(catalogue, releve["profils"])
    if "cron" in releve:
        bruts += ecarts_routines(catalogue, releve["cron"])
    if "webhooks" in releve:
        bruts += ecarts_webhooks(catalogue, releve["webhooks"])
    if "boards" in releve:
        bruts += ecarts_boards(catalogue, releve["boards"])
    bruts += ecarts_qualification(catalogue)
    ecarts = [expliquer(dict(e), regles) for e in bruts]
    non = [e for e in ecarts if not e["explique"]]
    return {
        "genere_le": datetime.now().astimezone().isoformat(timespec="seconds"),
        "catalogue_du": catalogue.get("genere_le"),
        "sources_du_releve": releve.get("fichiers", []),
        "ecarts": ecarts,
        # W2 (R62) : `kanban diagnostics`, noté à chaque relevé ; jamais compté comme écart.
        "diagnostics": diagnostics.resumer(releve),
        "resume": {
            "total": len(ecarts),
            "expliques": len(ecarts) - len(non),
            "non_expliques": len(non),
        },
    }
