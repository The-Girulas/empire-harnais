"""Une URL à identifiants et un jeton Bearer ne traversent pas Pulse (L3, lot 8, B1 ; BLOC-s2 manques/12).

À H, `monitor_url` (utilisateur:motdepasse@hôte) passait sans masque dans le champ garde du
catalogue, le catalogue rendu, le relevé masqué et l'argv d'une plist, et la porte
`verifier_sans_secret` ne la voyait pas ; de même un jeton `Bearer` dans une commande. Les faux
secrets se bâtissent à l'exécution (aucune liste blanche de gitleaks).

Les formes de bord (Contrôleur borné du 27/11, B1) : urllib.parse lit l'identifiant d'une URL de
`://` jusqu'au dernier `@` de l'autorité, qui s'arrête au premier `/`, `?` ou `#`. À d27dd43, le
masque s'arrêtait au premier `@` et à l'apostrophe : un utilisateur à `@` non encodé (une adresse de
courriel) laissait le mot de passe en clair, un mot de passe à apostrophe (permise en clair par la
RFC 3986, sub-delims) passait entier, et la porte ne voyait ni l'un ni l'autre.

La famille entière (Contrôleur borné du second tour, 27/11, B1 et m2) : à 1fd983b, un `=` dans
l'identifiant laissait en clair la part du secret qui le précède, parce que le motif des affectations
`NOM=valeur` passait avant le masque de l'URL et lui retirait son `@`. Le même défaut, par d'autres
motifs lus avant ce masque : un drapeau `-key=`, une cible de livraison `,telegram:` dans le relevé
d'une liste de routines, un script `'x.sh` ou `=x.sh` lu dans la commande brute d'une ligne de la
table (le nom et l'identifiant du catalogue, le rapport du contrôle des généraux). Un test généré
essaie chaque caractère que la RFC 3986 permet dans un identifiant, seul et en combinaison.
"""

from __future__ import annotations

import itertools
import json
import plistlib
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

import pytest

from empire_harnais import config
from empire_harnais.config import fusionner
from empire_harnais.controle import generaux_declencheurs
from empire_harnais.pulse import masque, recenser, releve, rendu, src_cron

from .conftest import defauts_pulse

MOTIFS = config.du_socle("secrets.motifs")
MOT = "".join(["Fx", "9q", "Lr", "2w", "Kt", "7z"])
UTILISATEUR = "".join(["veil", "leur"])
JETON = "".join(["ab", "12", "cd", "34", "ef", "56", "gh", "78", "ij", "90"])
URL = "https://" + UTILISATEUR + ":" + MOT + "@" + "sonde.exemple.org/ping"
URL_SANS_MOT = "https://" + JETON + "@" + "sonde.exemple.org/ping"
ENTETE = "Authorization: Bearer " + JETON
COMMANDE = f"/usr/bin/curl -fsS -H '{ENTETE}' {URL}"

HOTE = "sonde.exemple.org"
COURRIEL = UTILISATEUR + "@" + "courrier.exemple"
DEBUT = "".join(["Pa", "5s", "Vb"])
FIN = "".join(["Wd", "8k", "Lm", "3n"])
URL_COURRIEL = "https://" + COURRIEL + ":" + MOT + "@" + HOTE + "/ping"
URL_APOSTROPHE = (
    "https://" + UTILISATEUR + ":" + DEBUT + "'" + FIN + "@" + HOTE + "/ping"
)
URL_MOT_A = "https://" + UTILISATEUR + ":" + DEBUT + "@" + FIN + "@" + HOTE + "/ping"
# Chaque forme de bord, et les morceaux de son identifiant qui ne doivent jamais sortir.
BORDS = {
    "utilisateur_a_arobase": (URL_COURRIEL, (MOT,)),
    "mot_de_passe_a_apostrophe": (URL_APOSTROPHE, (DEBUT, FIN)),
    "mot_de_passe_a_arobase": (URL_MOT_A, (DEBUT, FIN)),
}
# Une commande où les URL sont entre guillemets : l'apostrophe entre doubles, le courriel entre simples.
COMMANDE_GUILLEMETS = (
    '/usr/bin/curl -fsS "'
    + URL_APOSTROPHE
    + '" '
    + "'"
    + URL_COURRIEL
    + "' "
    + URL_MOT_A
)
SECRETS_BORDS = (MOT, DEBUT, FIN)


def _job(url: str) -> dict:
    return {
        "id": "abc123def456",
        "name": "veille",
        "schedule": {"kind": "interval", "minutes": 30, "display": "every 30m"},
        "enabled": True,
        "monitor_url": url,
    }


def _routines(tmp_path, url: str) -> list:
    (tmp_path / "cron").mkdir()
    (tmp_path / "cron" / "jobs.json").write_text(
        json.dumps({"jobs": [_job(url)]}), encoding="utf-8"
    )
    return src_cron.recenser_routines({"default": tmp_path})


@pytest.mark.parametrize("secret", [MOT, JETON])
def test_masquer_texte_masque_l_url_et_le_bearer(secret):
    assert secret not in masque.masquer_texte(COMMANDE, MOTIFS)
    assert secret not in masque.masquer_texte(COMMANDE)


@pytest.mark.parametrize("secret", [MOT, JETON])
def test_masquer_argv_masque_l_url_et_le_bearer(secret):
    argv = ["/usr/bin/curl", "-fsS", "-H", ENTETE, URL]
    assert not any(secret in a for a in masque.masquer_argv(argv, MOTIFS))
    assert not any(secret in a for a in masque.masquer_argv([ENTETE, URL], MOTIFS))


def test_l_identifiant_sans_mot_de_passe_est_masque_aussi():
    assert JETON not in masque.masquer_texte(URL_SANS_MOT, MOTIFS)


def test_le_masque_garde_l_hote_et_le_chemin():
    sortie = masque.masquer_texte(URL, MOTIFS)
    assert "sonde.exemple.org/ping" in sortie and sortie.startswith("https://")
    assert "Bearer" in masque.masquer_texte(ENTETE, MOTIFS)


@pytest.mark.parametrize(
    "texte",
    [
        "https://sonde.exemple.org/ping",
        "https://sonde.exemple.org/a@b",
        "contact: nom@exemple.invalid",
        "curl -H 'Accept: application/json' https://sonde.exemple.org/x",
        "le porteur Bearer est un mot",
        "https://sonde.exemple.org?nom@exemple.invalid",
        "https://sonde.exemple.org#nom@exemple.invalid",
        "https://sonde.exemple.org nom@exemple.invalid",
    ],
)
def test_un_texte_sans_identifiant_ne_change_pas(texte):
    assert masque.masquer_texte(texte, MOTIFS) == texte
    assert not masque.contient_secret(texte, MOTIFS)


@pytest.mark.parametrize("texte", [URL, URL_SANS_MOT, ENTETE, COMMANDE])
def test_la_porte_voit_la_valeur_brute_et_pas_la_valeur_masquee(texte):
    assert masque.contient_secret(texte, MOTIFS)
    assert not masque.contient_secret(masque.masquer_texte(texte, MOTIFS), MOTIFS)


def test_verifier_sans_secret_refuse_un_catalogue_a_identifiants():
    with pytest.raises(recenser.CatalogueRefuse):
        recenser.verifier_sans_secret({"declencheurs": [{"garde": URL}]}, MOTIFS)
    with pytest.raises(recenser.CatalogueRefuse):
        recenser.verifier_sans_secret({"declencheurs": [{"commande": ENTETE}]}, MOTIFS)


def test_le_catalogue_ne_porte_pas_l_url(tmp_path):
    routines = _routines(tmp_path, URL)
    garde = routines[0]["garde"]
    assert MOT not in garde and UTILISATEUR + ":" + MOT not in garde
    assert "sonde.exemple.org" in garde
    recenser.verifier_sans_secret({"declencheurs": routines}, MOTIFS)
    catalogue = {
        "genere_le": "2026-11-27T00:00:00+00:00",
        "outil": "empire pulse recenser",
        "hermes": {},
        "profils": {"default": str(tmp_path)},
        "declencheurs": routines,
        "resume": recenser.resumer(routines),
    }
    md = rendu.rendre_catalogue(catalogue)
    assert MOT not in md and MOT not in json.dumps(catalogue)


def test_le_releve_masque_la_ligne_monitor():
    brut = "abc123def456 [active]\n    Name:      veille\n    Monitor:   " + URL + "\n"
    sortie = releve.masquer_fichier("cron-default.txt", brut, MOTIFS)
    assert MOT not in sortie
    assert JETON not in releve.masquer_fichier("cron-default.txt", ENTETE, MOTIFS)
    assert MOT not in releve.masquer_fichier("crontab.txt", COMMANDE, MOTIFS)


# ---------------------------------------------------------------- les formes de bord (B1 du 27/11)


@pytest.mark.parametrize("url, morceaux", BORDS.values(), ids=BORDS.keys())
def test_urllib_lit_chaque_bord_comme_une_url_a_identifiants(url, morceaux):
    lue = urlsplit(url)
    assert lue.hostname == HOTE and lue.path == "/ping"
    assert all(m in (lue.password or "") for m in morceaux)


@pytest.mark.parametrize("url, morceaux", BORDS.values(), ids=BORDS.keys())
def test_masquer_texte_masque_tout_l_identifiant_d_un_bord(url, morceaux):
    for motifs in (MOTIFS, ()):
        sortie = masque.masquer_texte(url, motifs)
        assert not any(m in sortie for m in morceaux)
    lue = urlsplit(masque.masquer_texte(url, MOTIFS))
    assert lue.hostname == HOTE and lue.path == "/ping"


@pytest.mark.parametrize("url, morceaux", BORDS.values(), ids=BORDS.keys())
def test_la_porte_voit_un_bord_brut_et_pas_masque(url, morceaux):
    assert masque.contient_secret(url, MOTIFS)
    assert not masque.contient_secret(masque.masquer_texte(url, MOTIFS), MOTIFS)
    with pytest.raises(recenser.CatalogueRefuse):
        recenser.verifier_sans_secret({"declencheurs": [{"garde": url}]}, MOTIFS)


def test_la_porte_voit_un_reste_en_clair_apres_la_forme_masquee():
    reste = (
        "https://"
        + masque.MASQUE
        + "@"
        + "courrier.exemple:"
        + MOT
        + "@"
        + HOTE
        + "/ping"
    )
    assert masque.contient_secret(reste, MOTIFS)
    assert MOT not in masque.masquer_texte(reste, MOTIFS)
    with pytest.raises(recenser.CatalogueRefuse):
        recenser.verifier_sans_secret({"declencheurs": [{"garde": reste}]}, MOTIFS)


def test_une_commande_a_url_entre_guillemets_ne_laisse_rien_passer():
    sortie = masque.masquer_texte(COMMANDE_GUILLEMETS, MOTIFS)
    assert not any(s in sortie for s in SECRETS_BORDS)
    assert sortie.count(HOTE + "/ping") == 3
    assert masque.contient_secret(COMMANDE_GUILLEMETS, MOTIFS)
    assert not masque.contient_secret(sortie, MOTIFS)
    releve_table = releve.masquer_fichier("crontab.txt", COMMANDE_GUILLEMETS, MOTIFS)
    assert not any(s in releve_table for s in SECRETS_BORDS)


@pytest.mark.parametrize("url, morceaux", BORDS.values(), ids=BORDS.keys())
def test_un_bord_ne_traverse_ni_le_catalogue_ni_le_releve_ni_l_argv(
    tmp_path, url, morceaux
):
    routines = _routines(tmp_path, url)
    garde = routines[0]["garde"]
    assert not any(m in garde for m in morceaux) and HOTE in garde
    recenser.verifier_sans_secret({"declencheurs": routines}, MOTIFS)
    catalogue = {
        "genere_le": "2026-11-27T00:00:00+00:00",
        "outil": "empire pulse recenser",
        "hermes": {},
        "profils": {"default": str(tmp_path)},
        "declencheurs": routines,
        "resume": recenser.resumer(routines),
    }
    textes = [
        rendu.rendre_catalogue(catalogue),
        json.dumps(catalogue, ensure_ascii=False),
    ]
    brut = "abc123def456 [active]\n    Name:      veille\n    Monitor:   " + url + "\n"
    textes.append(releve.masquer_fichier("cron-default.txt", brut, MOTIFS))
    textes.append(
        releve.masquer_fichier("crontab.txt", f"/usr/bin/curl -fsS {url}", MOTIFS)
    )
    textes += masque.masquer_argv(["/usr/bin/curl", "-fsS", "-H", ENTETE, url], MOTIFS)
    assert not any(m in t for m in morceaux for t in textes)


# ------------------------------------------ la famille entière (second tour du 27/11, B1 et m2)
#
# L'identifiant d'une URL (RFC 3986, 3.2.1) : userinfo = *( unreserved / pct-encoded / sub-delims
# / ":" ). On y ajoute un `@` non encodé, que urllib.parse lit encore dans l'identifiant. Chaque
# caractère se place seul : au début, au milieu, à la fin, doublé à la fin comme un remplissage
# base64, devant `….sh` qu'un motif de script lirait, devant `telegram:` qu'un motif de cible
# de livraison lirait, devant `-key=` qu'un motif de drapeau lirait. Puis avec chaque autre :
# accolés dans l'utilisateur, accolés dans le mot de passe, l'un dans l'utilisateur et l'autre
# dans le mot de passe. Puis tous ensemble. Dans l'utilisateur seul, dans l'utilisateur suivi
# d'un mot de passe, dans le mot de passe ; nu, entre guillemets simples et doubles. Chaque
# morceau de secret est unique : un échec nomme sa forme. Seules restent les formes que
# urllib.parse lit comme une URL à identifiants, chaque morceau dans l'identifiant.

CARACTERES = {
    "lettre": "q",
    "chiffre": "7",
    "tiret": "-",
    "point": ".",
    "souligne": "_",
    "tilde": "~",
    "exclamation": "!",
    "dollar": "$",
    "esperluette": "&",
    "apostrophe": "'",
    "parenthese_ouvrante": "(",
    "parenthese_fermante": ")",
    "etoile": "*",
    "plus": "+",
    "virgule": ",",
    "point_virgule": ";",
    "egal": "=",
    "deux_points": ":",
    "arobase": "@",
    "pourcent_40": "%40",
    "pourcent_3D": "%3D",
}
GUILLEMETS = {"nu": "", "simples": "'", "doubles": '"'}
HOTE_FAMILLE = "veille.exemple.org"
_COMPTEUR = itertools.count(1)


@dataclass(frozen=True)
class Forme:
    ident: str
    url: str
    morceaux: tuple[str, ...]


def _bati(*pieces: str | None) -> tuple[str, tuple[str, ...]]:
    """Un secret bâti à l'exécution : chaque None devient un morceau neuf, unique."""
    morceaux = tuple(
        "".join(["Kq", f"{next(_COMPTEUR):05d}", "Zw"]) for p in pieces if p is None
    )
    suite = iter(morceaux)
    return "".join(next(suite) if p is None else p for p in pieces), morceaux


def _url_famille(utilisateur: str, mot: str | None) -> str:
    identifiant = utilisateur if mot is None else utilisateur + ":" + mot
    return "https://" + identifiant + "@" + HOTE_FAMILLE + "/ping"


def _positions(c: str) -> dict[str, tuple[str | None, ...]]:
    return {
        "debut": (c, None),
        "milieu": (None, c, None),
        "fin": (None, c),
        "double_fin": (None, c, c),
        "script": (None, c, None, ".sh"),
        "script_tilde": (None, c, "~", None, ".sh"),
        "cible": (None, c, "telegram:", None),
        "drapeau": (None, c, "-key=", None),
    }


def _trois_places(ident: str, pieces: tuple[str | None, ...]) -> list[Forme]:
    """Le secret dans l'utilisateur seul, dans l'utilisateur suivi d'un mot, dans le mot."""
    seul, m_seul = _bati(*pieces)
    devant, m_devant = _bati(*pieces)
    mot, m_mot = _bati(None)
    autre, m_autre = _bati(None)
    secret, m_secret = _bati(*pieces)
    return [
        Forme(f"{ident}:utilisateur", _url_famille(seul, None), m_seul),
        Forme(
            f"{ident}:utilisateur_avec_mot",
            _url_famille(devant, mot),
            m_devant + m_mot,
        ),
        Forme(f"{ident}:mot_de_passe", _url_famille(autre, secret), m_autre + m_secret),
    ]


def _formes_du_caractere(nom: str) -> list[Forme]:
    c = CARACTERES[nom]
    formes: list[Forme] = []
    for position, pieces in _positions(c).items():
        formes += _trois_places(f"{nom}:{position}", pieces)
    for autre, d in CARACTERES.items():
        accoles, m_accoles = _bati(None, c, d, None)
        formes.append(
            Forme(f"{nom}+{autre}:utilisateur", _url_famille(accoles, None), m_accoles)
        )
        utilisateur, m_utilisateur = _bati(None)
        mot, m_mot = _bati(None, c, d, None)
        formes.append(
            Forme(
                f"{nom}+{autre}:mot_de_passe",
                _url_famille(utilisateur, mot),
                m_utilisateur + m_mot,
            )
        )
        gauche, m_gauche = _bati(None, c, None)
        droite, m_droite = _bati(None, d, None)
        formes.append(
            Forme(
                f"{nom}|{autre}:les_deux",
                _url_famille(gauche, droite),
                m_gauche + m_droite,
            )
        )
    return formes


def _formes_de_tous() -> list[Forme]:
    tous = "".join(CARACTERES.values())
    formes = _trois_places("tous", (None, tous, None))
    formes += _trois_places("tous_a_rebours", (None, tous[::-1], None))
    return formes


def _lue_comme_identifiant(forme: Forme) -> bool:
    lue = urlsplit(forme.url)
    if lue.username is None or lue.hostname != HOTE_FAMILLE or lue.path != "/ping":
        return False
    identifiant = lue.netloc.rpartition("@")[0]
    return all(m in identifiant for m in forme.morceaux)


_GENEREES = {nom: _formes_du_caractere(nom) for nom in CARACTERES}
_GENEREES["tous"] = _formes_de_tous()
FAMILLE = {
    groupe: [f for f in formes if _lue_comme_identifiant(f)]
    for groupe, formes in _GENEREES.items()
}


def _cas(groupe: str) -> list[tuple[str, str, tuple[str, ...]]]:
    """(nom du cas, texte, morceaux) : chaque forme du groupe, nue et entre guillemets."""
    return [
        (f"{forme.ident} [{g_nom}]", g + forme.url + g, forme.morceaux)
        for forme in FAMILLE[groupe]
        for g_nom, g in GUILLEMETS.items()
    ]


def _resume_echecs(echecs: list[str]) -> str:
    return f"{len(echecs)} échecs, dont : " + " ; ".join(echecs[:15])


def test_urllib_lit_chaque_forme_generee_comme_une_url_a_identifiants():
    generees = sum(len(f) for f in _GENEREES.values())
    lues = sum(len(f) for f in FAMILLE.values())
    assert generees >= 1500 and lues == generees, (generees, lues)
    assert all(FAMILLE[groupe] for groupe in FAMILLE)


@pytest.mark.parametrize("groupe", sorted(FAMILLE))
def test_aucun_morceau_de_la_famille_ne_sort_des_masques(groupe):
    echecs: list[str] = []
    for ou, texte, morceaux in _cas(groupe):
        sorties = {
            "masquer_texte": masque.masquer_texte(texte, MOTIFS),
            "masquer_texte sans motifs": masque.masquer_texte(texte),
            "masquer_argv": " ".join(
                masque.masquer_argv(["/usr/bin/curl", "-fsS", texte], MOTIFS)
            ),
            "champ garde": masque.masquer_motifs(f"monitor {texte}"),
            "relevé de cron list": releve.masquer_fichier(
                "cron-default.txt", f"    Monitor:   {texte}\n", MOTIFS
            ),
            "relevé de la table des routines": releve.masquer_fichier(
                "crontab.txt", f"*/5 * * * * /usr/bin/curl -fsS {texte}\n", MOTIFS
            ),
        }
        for canal, sortie in sorties.items():
            if any(m in sortie for m in morceaux):
                echecs.append(f"{ou} : en clair dans {canal}")
            if masque.contient_secret(sortie, MOTIFS):
                echecs.append(f"{ou} : la porte voit une forme dans {canal}")
        if HOTE_FAMILLE + "/ping" not in sorties["masquer_texte"]:
            echecs.append(f"{ou} : masquer_texte perd l'hôte")
        if not masque.contient_secret(texte, MOTIFS):
            echecs.append(f"{ou} : contient_secret ne voit pas la valeur brute")
        try:
            recenser.verifier_sans_secret({"declencheurs": [{"garde": texte}]}, MOTIFS)
            echecs.append(f"{ou} : la porte accepte la valeur brute")
        except recenser.CatalogueRefuse:
            pass
    assert not echecs, _resume_echecs(echecs)


def _reglages_famille(racine: Path) -> dict:
    return fusionner(
        defauts_pulse(),
        {
            "chemins": {
                "hermes": str(racine / "hermes"),
                "services_demarrage": [str(racine / "LaunchAgents")],
            },
            "pulse": {
                "hermes_code": str(racine / "code-absent"),
                "sources": ["launchagents", "crontab", "cron_hermes"],
                "launchd": {"domaine_systeme": []},
            },
        },
    )


def _monter_famille(racine: Path, textes: list[str]) -> str:
    """Une routine à monitor_url, une plist et une ligne de la table par texte ; rend la table."""
    hermes = racine / "hermes"
    (hermes / "cron").mkdir(parents=True)
    (hermes / "config.yaml").write_text("model: essai\n", encoding="utf-8")
    jobs = [
        {
            "id": f"job{n:05d}",
            "name": f"veille-{n}",
            "enabled": True,
            "schedule": {"kind": "interval", "minutes": 30, "display": "every 30m"},
            "monitor_url": texte,
        }
        for n, texte in enumerate(textes)
    ]
    (hermes / "cron" / "jobs.json").write_text(
        json.dumps({"jobs": jobs}), encoding="utf-8"
    )
    agents = racine / "LaunchAgents"
    agents.mkdir()
    for n, texte in enumerate(textes):
        with open(agents / f"org.essai.veille{n:05d}.plist", "wb") as f:
            plistlib.dump(
                {
                    "Label": f"org.essai.veille{n:05d}",
                    "ProgramArguments": ["/usr/bin/curl", "-fsS", texte],
                    "StartInterval": 600,
                },
                f,
            )
    return "".join(f"*/5 * * * * /usr/bin/curl -fsS {t}\n" for t in textes)


@pytest.mark.parametrize("groupe", sorted(FAMILLE))
def test_aucune_forme_de_la_famille_ne_traverse_le_catalogue(tmp_path, groupe):
    cas = _cas(groupe)
    table = _monter_famille(tmp_path, [texte for _, texte, _ in cas])
    try:
        catalogue = recenser.recenser(_reglages_famille(tmp_path), crontab_texte=table)
    except recenser.CatalogueRefuse as e:
        pytest.fail(f"la porte refuse le catalogue masqué : {e}")
    declencheurs = catalogue["declencheurs"]
    assert Counter(d["categorie"] for d in declencheurs) == {
        "launchagents": len(cas),
        "crontab": len(cas),
        "cron_hermes": len(cas),
    }
    json_, md = recenser.ecrire_catalogue(catalogue, tmp_path / "catalogue")
    par_categorie = {
        cat: json.dumps(
            [d for d in declencheurs if d["categorie"] == cat], ensure_ascii=False
        )
        for cat in ("launchagents", "crontab", "cron_hermes")
    }
    canaux = {
        "champ garde": " ".join(
            str(d["garde"]) for d in declencheurs if d["categorie"] == "cron_hermes"
        ),
        "commande de la table des routines": par_categorie["crontab"],
        "argv de plist": par_categorie["launchagents"],
        "catalogue JSON": json.dumps(catalogue, ensure_ascii=False),
        "catalogue rendu": rendu.rendre_catalogue(catalogue),
        "fichiers écrits": json_.read_text(encoding="utf-8")
        + md.read_text(encoding="utf-8"),
    }
    echecs = [
        f"{ou} : en clair dans {canal}"
        for ou, _, morceaux in cas
        for canal, texte in canaux.items()
        if any(m in texte for m in morceaux)
    ]
    assert not echecs, _resume_echecs(echecs)


def test_la_commande_d_un_en_tete_bearer_a_remplissage_garde_son_apostrophe():
    entete = "Authorization: Bearer " + JETON + "=="
    commande = f"/usr/bin/curl -fsS -H '{entete}' {URL}"
    attendu = f"-H 'Authorization: Bearer {masque.MASQUE}' "
    sortie = masque.masquer_texte(commande, MOTIFS)
    assert attendu in sortie and JETON not in sortie and MOT not in sortie
    lance = src_cron.recenser_crontab(f"*/5 * * * * {commande}\n", MOTIFS)[0]["lance"]
    assert attendu in lance and JETON not in lance
    assert attendu in releve.masquer_fichier("crontab.txt", commande, MOTIFS)
    argv = masque.masquer_argv(["/usr/bin/curl", "-H", entete], MOTIFS)
    assert argv[-1] == f"Authorization: Bearer {masque.MASQUE}"


def test_le_controle_des_generaux_ne_tire_aucun_morceau_de_la_table(tmp_path):
    """Le même motif hors de Pulse : la table des routines lue par le contrôle des généraux
    (C7-17), dont le rapport porte le nom de ce que lance chaque ligne et ses scripts."""
    cas = [c for groupe in sorted(FAMILLE) for c in _cas(groupe)]
    fichier = tmp_path / "crontab.txt"
    fichier.write_text(
        "".join(f"*/5 * * * * /usr/bin/curl -fsS {t}\n" for _, t, _ in cas),
        encoding="utf-8",
    )
    tirs, introuvables = generaux_declencheurs.lire_crontab(
        fichier, MOTIFS, lambda script, declencheur: None
    )
    assert len(tirs) == len(cas)
    reste = json.dumps(introuvables, ensure_ascii=False)
    echecs = [
        f"{ou} : en clair dans le rapport"
        for (ou, _, morceaux), tir in zip(cas, tirs)
        if any(m in json.dumps(tir, ensure_ascii=False) or m in reste for m in morceaux)
    ]
    assert not echecs, _resume_echecs(echecs)
