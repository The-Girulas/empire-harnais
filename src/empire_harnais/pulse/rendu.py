"""Rendu Markdown du catalogue, des écarts et du chiffrage, pour le Monarque : phrases courtes,
tableaux."""

from __future__ import annotations

from typing import Any

from empire_harnais.pulse import diagnostics

TITRES = {
    "launchagents": "Les services launchd",
    "crontab": "La crontab",
    "cron_hermes": "Les routines Hermes",
    "scripts": "Les scripts appelés",
    "webhooks": "Les webhooks",
    "kanban": "Le Tableau",
    "passerelle": "La passerelle et le Desktop : tâches internes, plugins activés et messagerie",
}
APPELS = {
    "non": "non",
    "oui": "à chaque tir",
    "si_garde": "si le garde le décide",
    "induit": "par le script",
    "par_chaine": "par la chaîne",
    "a_la_demande": "à la demande",
    "selon_routine": "selon la routine",
    "inconnu": "à qualifier",
    "non_etabli": "non établi",
}


def _cel(x: Any) -> str:
    if x is None or x == "" or x == []:
        return ""
    texte = ", ".join(map(str, x)) if isinstance(x, list) else str(x)
    # `<profile>`, `<masqué>` : échappés pour qu'un rendu Markdown ne les prenne pas pour du HTML
    return texte.replace("|", "\\|").replace("<", "\\<").replace("\n", " ")


def _tableau(entetes: list[str], lignes: list[list[Any]]) -> list[str]:
    sortie = [
        "| " + " | ".join(entetes) + " |",
        "| " + " | ".join("---" for _ in entetes) + " |",
    ]
    sortie += ["| " + " | ".join(_cel(c) for c in ligne) + " |" for ligne in lignes]
    return sortie


def _resume(catalogue: dict[str, Any]) -> list[str]:
    lignes = []
    for cat, r in catalogue["resume"]["par_categorie"].items():
        etats = ", ".join(f"{k} {v}" for k, v in r["par_etat"].items())
        appels = ", ".join(
            f"{APPELS.get(k, k)} {v}" for k, v in r["par_appel_modele"].items()
        )
        lignes.append([TITRES.get(cat, cat), r["total"], etats, appels])
    return _tableau(["Catégorie", "Total", "États", "Appel de modèle"], lignes)


def _changements(ch: dict[str, Any]) -> list[str]:
    h = ch["hermes"]
    sortie = [
        "## Ce qui a changé depuis la base",
        "",
        f"Base : `{ch['base']}`, du {ch.get('date_base') or 'date inconnue'}.",
        f"Hermes : {h['avant'] or '?'} puis {h['apres'] or '?'}"
        + (" (mise à jour)." if h["change"] else "."),
        f"Catégories comparées : {', '.join(ch['categories_comparees'])}.",
    ]
    sortie += [f"Note : {n}" for n in ch.get("notes") or []]
    if ch["categories_non_comparees"]:
        sortie.append(
            f"Non comparées, faute d'identifiant dans la base : {', '.join(ch['categories_non_comparees'])}."
        )
    sortie.append("")
    if not ch["changements"]:
        return sortie + ["Aucun changement.", ""]
    lignes = [
        [
            c["cle"],
            c["type"],
            c.get("avant"),
            c.get("apres"),
            (c.get("note") or {}).get("raison"),
            (c.get("note") or {}).get("source"),
        ]
        for c in ch["changements"]
    ]
    return (
        sortie
        + _tableau(
            ["Clé", "Changement", "Avant", "Après", "Pourquoi", "Source"], lignes
        )
        + [""]
    )


def _appel(d: dict[str, Any]) -> str:
    """« par la chaîne (kanban:dispatcher) », « à chaque tir (modèle) »…"""
    texte = APPELS.get(d["appel_modele"], d["appel_modele"])
    if d["appel_modele"] == "par_chaine" and d.get("chaine"):
        return f"{texte} ({', '.join(d['chaine'])})"
    detail = d.get("modele")
    if d.get("chaine") and d["appel_modele"] != "par_chaine":
        detail = ", ".join(
            filter(None, [detail, "et la chaîne " + ", ".join(d["chaine"])])
        )
    return texte + (f" ({detail})" if detail else "")


def _categorie(cat: str, entrees: list[dict[str, Any]]) -> list[str]:
    lignes = [
        [
            d["id"],
            d.get("profil"),
            d.get("nom"),
            d.get("cadence"),
            d.get("lance"),
            _appel(d),
            d.get("garde"),
            d["etat"],
            d.get("preuve"),
        ]
        for d in entrees
    ]
    entetes = [
        "Identifiant",
        "Profil",
        "Nom",
        "Cadence",
        "Lance",
        "Modèle",
        "Garde",
        "État",
        "Preuve",
    ]
    return [f"## {TITRES.get(cat, cat)}", "", *_tableau(entetes, lignes), ""]


def rendre_catalogue(catalogue: dict[str, Any]) -> str:
    h = catalogue.get("hermes") or {}
    sortie = [
        "# Pulse : les déclencheurs de l'Empire",
        "",
        f"Recensé le {catalogue['genere_le']} par `{catalogue['outil']}`, en lecture seule.",
        f"Hermes {h.get('version') or '?'} (commit {h.get('commit') or '?'}).",
        f"Profils : {', '.join(catalogue['profils'])}. {catalogue['resume']['total']} déclencheurs.",
        "Les secrets ne sortent jamais : seuls les noms de variables figurent ici.",
        "",
        "## Résumé",
        "",
        *_resume(catalogue),
        "",
    ]
    if catalogue["resume"]["a_qualifier"]:
        sortie += [
            "À qualifier : " + ", ".join(catalogue["resume"]["a_qualifier"]) + ".",
            "",
        ]
    if catalogue.get("changements"):
        sortie += _changements(catalogue["changements"])
    for cat in TITRES:
        entrees = [d for d in catalogue["declencheurs"] if d["categorie"] == cat]
        if entrees:
            sortie += _categorie(cat, entrees)
    return "\n".join(sortie)


def _groupes(expliques: list[dict[str, Any]]) -> list[list[Any]]:
    """Les écarts expliqués, regroupés par raison : nombre et quelques exemples."""
    groupes: dict[tuple, list[str]] = {}
    for e in expliques:
        groupes.setdefault(
            (e["categorie"], e["type"], e.get("raison"), e.get("source")), []
        ).append(e["cle"])
    lignes = []
    for (cat, type_, raison, source), cles in sorted(
        groupes.items(), key=lambda x: (x[0][0], x[0][1], str(x[0][2]))
    ):
        exemples = ", ".join(sorted(cles)[:4]) + (
            f" (et {len(cles) - 4} autres)" if len(cles) > 4 else ""
        )
        lignes.append([cat, type_, len(cles), exemples, raison, source])
    return lignes


def rendre_ecarts(rapport: dict[str, Any]) -> str:
    r = rapport["resume"]
    sortie = [
        "# Pulse : écarts entre le catalogue et le relevé",
        "",
        f"Catalogue du {rapport.get('catalogue_du')}. Relevé du {rapport.get('releve_du')}.",
        f"Relevé : {', '.join(rapport.get('sources_du_releve') or [])}.",
        f"{r['total']} écarts, {r['expliques']} expliqués, {r['non_expliques']} non expliqués.",
        "",
        "## Non expliqués",
        "",
    ]
    non = [e for e in rapport["ecarts"] if not e["explique"]]
    if non:
        lignes = [
            [e["categorie"], e["cle"], e["type"], e["detail"]]
            for e in sorted(non, key=lambda e: (e["categorie"], e["cle"]))
        ]
        sortie += _tableau(["Catégorie", "Clé", "Écart", "Détail"], lignes)
    else:
        sortie.append("Aucun.")
    sortie += ["", "## Expliqués, regroupés par raison", ""]
    oui = [e for e in rapport["ecarts"] if e["explique"]]
    sortie += (
        _tableau(
            ["Catégorie", "Écart", "Nombre", "Clés", "Raison", "Source"], _groupes(oui)
        )
        if oui
        else ["Aucun."]
    )
    if "diagnostics" in rapport:  # W2 (R62) : une note, jamais un écart
        sortie += diagnostics.rendre(rapport["diagnostics"])
    return "\n".join(sortie + [""])


def _section(titre: str, entetes: list[str], lignes: list[list[Any]]) -> list[str]:
    return [
        "",
        f"## {titre}",
        "",
        *(_tableau(entetes, lignes) if lignes else ["Aucun."]),
    ]


def _cout(session: dict[str, Any]) -> str:
    return f"{session['cout_usd']:.8f}" if "cout_usd" in session else "inconnu"


def rendre_chiffrage(rapport: dict[str, Any]) -> str:
    """Le chiffrage de Pulse (J3, C4, R50) : les signaux d'abord, puis chaque déclencheur."""
    r = rapport["resume"]
    sortie = [
        "# Pulse : le chiffrage des déclenchements",
        "",
        f"Fenêtre : du {rapport['depuis']} au {rapport['jusqu_a']}, en UTC.",
        f"Seuil du double : {rapport['intervalle_ticker_s']} s.",
        (
            f"{r['tirs']} tirs de cron, coût connu {r['cout_usd']:.8f} $, "
            f"{r['sans_cout']} sans coût."
        ),
        f"{r['signaux']} signaux. {r['non_chiffres']} déclencheurs non chiffrés.",
        "Aucun contenu de session ne figure ici : ni prompt, ni titre, ni message.",
    ]
    sortie += _section(
        "Les signaux",
        ["Type", "Raison", "Déclencheur", "Sessions"],
        [
            [s["type"], s["raison"], s["declencheur"], s["sessions"]]
            for s in rapport["signaux"]
        ],
    )
    chiffres = [d for d in rapport["declencheurs"] if d["chiffre"]]
    sortie += _section(
        "Les déclencheurs chiffrés",
        ["Déclencheur", "Tirs", "Durée (s)", "Entrée", "Sortie", "Cache lu",
         "Cache écrit", "Coût connu ($)", "Sans coût"],
        [
            [d["id"], d["tirs"], d["duree_s"], d["input_tokens"], d["output_tokens"],
             d["cache_read_tokens"], d["cache_write_tokens"], f"{d['cout_usd']:.8f}",
             d["sans_cout"]]
            for d in chiffres
        ],
    )  # fmt: skip
    sortie += _section(
        "Les déclencheurs non chiffrés",
        ["Déclencheur", "Catégorie", "Raison"],
        [
            [d["id"], d["categorie"], d["raison"]]
            for d in rapport["declencheurs"]
            if not d["chiffre"]
        ],
    )
    sortie += _section(
        "Les sessions sans déclencheur",
        ["Session", "Profil", "Routine", "Début", "Coût ($)"],
        [
            [s["id"], s["profil"], s.get("routine"), s.get("debut"), _cout(s)]
            for s in rapport["sessions_sans_declencheur"]
        ],
    )
    if rapport["bases_absentes"]:
        sortie += [
            "",
            "## Les bases absentes",
            "",
            "Aucune session lue pour : " + ", ".join(rapport["bases_absentes"]) + ".",
        ]
    return "\n".join(sortie + [""])
