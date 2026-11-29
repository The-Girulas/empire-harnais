"""V2-8 : les cinq cas de référence du banc de l'orchestrateur (V28-1), leur forme (V28-2) et
leur agnosticisme (V28-3, pour les cas).

Spécification : [source privée] du dépôt de la
campagne. La table des cas vient de [source privée] de la campagne. Toutes les
données d'essai sont fictives et vivent sous `tmp_path`. Ce fichier porte aussi les outils
communs des tests de V2-8 du banc (`orch`, `reglages`, `texte_cas`, `ATTENDUS`).
"""

from __future__ import annotations

import importlib
import re
import unicodedata
from pathlib import Path

import pytest
import yaml

from empire_harnais import config
from empire_harnais.banc import cas as cs

RACINE = Path(__file__).resolve().parents[2]
DOSSIER_CAS = RACINE / "src" / "empire_harnais" / "banc" / "cas_orchestrateur"
DOSSIER_PLAYBOOKS = RACINE / "playbooks"
IDS = tuple(f"banc-orchestrateur-00{i}" for i in range(1, 6))
CHAMPS_ATTENDU = (
    "terrain", "niveau", "urgence", "forme", "porte_monarque", "intensite_controle",
    "proprietaire", "contributeurs", "playbook",
)  # fmt: skip
# La table de la spécification (V28-1), sans les contributeurs, jugés à part.
ATTENDUS = {
    "banc-orchestrateur-001": dict(
        terrain="clair", niveau="eclair", urgence=False, forme="parallele",
        porte_monarque=False, intensite_controle=1, proprietaire="poste", playbook="aucun",
    ),
    "banc-orchestrateur-002": dict(
        terrain="complique", niveau="operation", urgence=False, forme="sequentiel",
        porte_monarque=True, intensite_controle=3, proprietaire="juriste",
        playbook="controle-fiscal",
    ),
    "banc-orchestrateur-003": dict(
        terrain="complexe", niveau="campagne", urgence=False, forme="essais_paralleles",
        porte_monarque=True, intensite_controle=2, proprietaire="chasseur", playbook="aucun",
    ),
    "banc-orchestrateur-004": dict(
        terrain="complique", niveau="campagne", urgence=False, forme="lots_paralleles",
        porte_monarque=True, intensite_controle=2, proprietaire="@orchestrateur",
        playbook="demenager",
    ),
    "banc-orchestrateur-005": dict(
        terrain="chaotique", niveau=None, urgence=True, forme="sequentiel",
        porte_monarque=False, intensite_controle=2, proprietaire="forge", playbook="aucun",
    ),
}  # fmt: skip
INTERDITS = re.compile(
    r"dupont|amadeus|k[oö]chel|orion|girulas|/users/", re.IGNORECASE
)
TIRETS = (chr(0x2014), chr(0x2013))  # cadratin, demi-cadratin


def orch():
    """Le module neuf du paquet, importé à l'appel."""
    return importlib.import_module("empire_harnais.banc.orchestrateur")


def generaux_du_harnais() -> set[str]:
    return {d.name for d in (RACINE / "profils").iterdir() if d.is_dir()}


def reglages(tmp_path: Path, dessus: dict | None = None) -> dict:
    """Les défauts du chargeur, la maison de l'instance sous `tmp_path`, puis `dessus`."""
    base = config.fusionner(
        config.charger(),
        {
            "chemins": {"empire": str(tmp_path / "Carnet" / "Empire")},
            "boards": {"campagne": "essais"},
            "profils": {"controleur": "juge"},
        },
    )
    return config.fusionner(base, dessus or {})


def sans_accents(texte: str) -> str:
    return "".join(
        c
        for c in unicodedata.normalize("NFD", texte)
        if unicodedata.category(c) != "Mn"
    ).casefold()


def texte_cas(ident: str, attendu: dict | None = None, **entete) -> str:
    """Un cas fictif bien formé ; `attendu` complète l'attendu, `entete` l'en-tête (None retire)."""
    att = dict(
        terrain="clair", niveau="eclair", urgence=False, forme="parallele",
        porte_monarque=False, intensite_controle=1, proprietaire="poste",
        contributeurs=[], playbook="aucun",
    )  # fmt: skip
    for cle, val in (attendu or {}).items():
        if val == "__retirer__":
            att.pop(cle, None)
        else:
            att[cle] = val
    tete = {
        "cas": ident, "arme": "orchestrateur", "partie": "visible", "nature": "ordinaire",
        "usage": "essai", "source": "essai fictif", "cree": "2026-11-18",
        "redacteur": "auteur", "attendu": att,
    }  # fmt: skip
    for cle, val in entete.items():
        if val is None:
            tete.pop(cle, None)
        else:
            tete[cle] = val
    corps = (
        "## Demande\nTrier dix lettres fictives de la société Atelier Brume.\n\n"
        "## Pièces\nAucune.\n\n"
        "## Critère de réussite\nLa fiche de classement égale l'attendu.\n"
    )
    return (
        "---\n"
        + yaml.safe_dump(tete, allow_unicode=True, sort_keys=False)
        + "---\n"
        + corps
    )


def poser_cas(dossier: Path, ident: str, texte: str | None = None, **kw) -> Path:
    dossier.mkdir(parents=True, exist_ok=True)
    chemin = dossier / f"{ident}.md"
    chemin.write_text(
        texte if texte is not None else texte_cas(ident, **kw), encoding="utf-8"
    )
    return chemin


def avec_instance(tmp_path: Path, dessus: dict | None = None) -> tuple[dict, Path]:
    instance = tmp_path / "instance" / "cas"
    r = reglages(
        tmp_path,
        config.fusionner(
            {"banc": {"orchestrateur": {"dossier_instance": str(instance)}}},
            dessus or {},
        ),
    )
    return r, instance


# ---------------------------------------------------------------- V28-1


def test_v28_1_les_cinq_fichiers_sont_dans_le_harnais():
    absents = [i for i in IDS if not (DOSSIER_CAS / f"{i}.md").is_file()]
    assert not absents, f"V28-1 : cas de référence absents de {DOSSIER_CAS} : {absents}"


def test_v28_1_charger_rend_les_cinq_cas_tries(tmp_path):
    rendus = orch().charger_cas(reglages(tmp_path))
    assert tuple(c.ident for c in rendus) == IDS
    assert {c.origine for c in rendus} == {"reference"}
    assert all(Path(c.chemin).parent == DOSSIER_CAS for c in rendus)


@pytest.mark.parametrize("ident", IDS)
def test_v28_1_l_attendu_est_celui_de_la_table(tmp_path, ident):
    un = {c.ident: c for c in orch().charger_cas(reglages(tmp_path))}[ident]
    assert set(un.attendu) == set(CHAMPS_ATTENDU)
    for champ, valeur in ATTENDUS[ident].items():
        assert un.attendu[champ] == valeur, f"{ident} : {champ}"


def test_v28_1_les_contributeurs(tmp_path):
    rendus = {c.ident: c for c in orch().charger_cas(reglages(tmp_path))}
    assert rendus["banc-orchestrateur-002"].attendu["contributeurs"] == ["tresorier"]
    assert len(rendus["banc-orchestrateur-004"].attendu["contributeurs"]) >= 2


@pytest.mark.parametrize("ident", IDS)
def test_v28_1_en_tete_et_sections(ident):
    chemin = DOSSIER_CAS / f"{ident}.md"
    assert chemin.is_file(), f"{chemin} absent"
    entete, sections = cs.lire(chemin.read_text(encoding="utf-8"))
    assert entete is not None
    for champ in (
        "cas",
        "arme",
        "partie",
        "nature",
        "usage",
        "source",
        "cree",
        "redacteur",
    ):
        assert entete.get(champ) not in (None, ""), f"{ident} : {champ}"
    assert entete["cas"] == ident and entete["arme"] == "orchestrateur"
    assert entete["partie"] == "visible"
    for titre in ("Demande", "Pièces", "Critère de réussite"):
        assert "\n".join(sections.get(titre, [])).strip(), f"{ident} : section {titre}"


def test_v28_1_proprietaires_et_contributeurs_connus(tmp_path):
    connus = generaux_du_harnais() | {"@orchestrateur"}
    for un in orch().charger_cas(reglages(tmp_path)):
        noms = [un.attendu["proprietaire"], *un.attendu["contributeurs"]]
        assert all(n in connus for n in noms), un.ident
        assert "default" not in noms, f"{un.ident} : le rôle s'écrit @orchestrateur"


def test_v28_1_le_dossier_de_l_instance_s_ajoute(tmp_path):
    r, instance = avec_instance(tmp_path)
    poser_cas(instance, "banc-orchestrateur-006")
    rendus = orch().charger_cas(r)
    assert tuple(c.ident for c in rendus) == (*IDS, "banc-orchestrateur-006")
    assert rendus[-1].origine == "instance"


def test_v28_1_deux_dossiers_d_instance(tmp_path):
    """Essai à deux valeurs de banc.orchestrateur.dossier_instance."""
    a, b = tmp_path / "a", tmp_path / "b"
    poser_cas(a, "banc-orchestrateur-006")
    poser_cas(b, "banc-orchestrateur-007")
    poser_cas(b, "banc-orchestrateur-008")
    m = orch()
    for dossier, attendus in (
        (a, ["banc-orchestrateur-006"]),
        (b, ["banc-orchestrateur-007", "banc-orchestrateur-008"]),
    ):
        r = reglages(
            tmp_path, {"banc": {"orchestrateur": {"dossier_instance": str(dossier)}}}
        )
        assert [
            c.ident for c in m.charger_cas(r) if c.origine == "instance"
        ] == attendus


# ---------------------------------------------------------------- V28-2

REFUS = [
    ("terrain", {"attendu": {"terrain": "brumeux"}}, "brumeux"),
    ("niveau", {"attendu": {"niveau": "eternel"}}, "eternel"),
    ("forme", {"attendu": {"forme": "vagues"}}, "vagues"),
    ("urgence", {"attendu": {"urgence": "peutetre"}}, "peutetre"),
    ("porte", {"attendu": {"porte_monarque": "souvent"}}, "souvent"),
    ("intensite", {"attendu": {"intensite_controle": 9}}, None),
    ("proprietaire", {"attendu": {"proprietaire": "fantome"}}, "fantome"),
    ("contributeur", {"attendu": {"contributeurs": ["spectre"]}}, "spectre"),
    ("playbook", {"attendu": {"playbook": "pb-inexistant"}}, "pb-inexistant"),
    ("cle absente", {"attendu": {"terrain": "__retirer__"}}, None),
    ("proprietaire nul", {"attendu": {"proprietaire": None}}, None),
    ("playbook nul", {"attendu": {"playbook": None}}, None),
    ("attendu absent", {"sans_attendu": True}, None),
    ("cas different", {"cas": "banc-orchestrateur-099"}, None),
]


@pytest.mark.parametrize("nom,mod,valeur", REFUS, ids=[r[0] for r in REFUS])
def test_v28_2_un_cas_hors_forme_est_refuse(tmp_path, nom, mod, valeur):
    r, instance = avec_instance(tmp_path)
    ident = "banc-orchestrateur-006"
    if mod.get("sans_attendu"):
        _, tete_brute, corps = texte_cas(ident).split("---\n", 2)
        tete = yaml.safe_load(tete_brute)
        tete.pop("attendu")
        entete = yaml.safe_dump(tete, allow_unicode=True, sort_keys=False)
        chemin = poser_cas(instance, ident, "---\n" + entete + "---\n" + corps)
    elif "cas" in mod:
        chemin = poser_cas(instance, ident, cas=mod["cas"])
    else:
        chemin = poser_cas(instance, ident, attendu=mod["attendu"])
    with pytest.raises(cs.BancHorsForme) as e:
        orch().charger_cas(r)
    assert chemin.name in str(e.value)
    if valeur:
        assert valeur not in str(e.value), (
            "V28-2 : la valeur fautive n'est jamais montrée"
        )


def test_v28_2_un_cas_hors_de_la_forme_du_nom(tmp_path):
    r, instance = avec_instance(tmp_path)
    poser_cas(instance, "banc-autre-001")
    with pytest.raises(cs.BancHorsForme) as e:
        orch().charger_cas(r)
    assert "banc-autre-001" in str(e.value)


def test_v28_2_un_identifiant_en_double_entre_les_deux_dossiers(tmp_path):
    r, instance = avec_instance(tmp_path)
    poser_cas(instance, "banc-orchestrateur-001")
    with pytest.raises(cs.BancHorsForme) as e:
        orch().charger_cas(r)
    assert "banc-orchestrateur-001" in str(e.value)


@pytest.mark.parametrize(
    "section", ["## Demande", "## Pièces", "## Critère de réussite"]
)
def test_v28_2_une_section_absente_ou_vide(tmp_path, section):
    r, instance = avec_instance(tmp_path)
    texte = texte_cas("banc-orchestrateur-006")
    debut = texte.index(section)
    fin = texte.find("\n## ", debut + 1)
    texte = texte[:debut] + (texte[fin + 1 :] if fin != -1 else "")
    chemin = poser_cas(instance, "banc-orchestrateur-006", texte)
    with pytest.raises(cs.BancHorsForme) as e:
        orch().charger_cas(r)
    assert chemin.name in str(e.value)


def test_v28_2_une_cle_nulle_permise(tmp_path):
    r, instance = avec_instance(tmp_path)
    poser_cas(
        instance, "banc-orchestrateur-006", attendu={"forme": None, "niveau": None}
    )
    assert orch().charger_cas(r)[-1].attendu["forme"] is None


def test_v28_2_les_terrains_a_deux_valeurs(tmp_path):
    m = orch()
    assert len(m.charger_cas(reglages(tmp_path))) == 5
    r = reglages(
        tmp_path,
        {"patron": {"classement": {"terrains": ["clair", "complique", "complexe"]}}},
    )
    with pytest.raises(cs.BancHorsForme) as e:
        m.charger_cas(r)
    assert "banc-orchestrateur-005" in str(e.value)


def test_v28_2_les_formes_a_deux_valeurs(tmp_path):
    r, instance = avec_instance(tmp_path)
    poser_cas(instance, "banc-orchestrateur-006", attendu={"forme": "vagues"})
    m = orch()
    with pytest.raises(cs.BancHorsForme):
        m.charger_cas(r)
    formes = [*m.FORMES_DEFAUT, "vagues"]
    r2 = config.fusionner(r, {"banc": {"orchestrateur": {"formes": formes}}})
    assert m.charger_cas(r2)[-1].attendu["forme"] == "vagues"


def test_v28_2_les_generaux_connus_a_deux_valeurs(tmp_path):
    m = orch()
    tous = {g: {} for g in generaux_du_harnais()}
    sans_forge = {g: {} for g in tous if g != "forge"}
    with pytest.raises(cs.BancHorsForme) as e:
        m.charger_cas(reglages(tmp_path, {"generaux": sans_forge}))
    assert "banc-orchestrateur-005" in str(e.value)
    assert len(m.charger_cas(reglages(tmp_path, {"generaux": tous}))) == 5


# ---------------------------------------------------------------- V28-3 (les cas)


def _textes(valeur):
    if isinstance(valeur, str):
        yield valeur
    elif isinstance(valeur, dict):
        for v in valeur.values():
            yield from _textes(v)
    elif isinstance(valeur, list):
        for v in valeur:
            yield from _textes(v)


@pytest.mark.parametrize("ident", IDS)
def test_v28_3_les_cas_sont_agnostiques_et_fictifs(ident):
    chemin = DOSSIER_CAS / f"{ident}.md"
    assert chemin.is_file(), f"{chemin} absent"
    brut = chemin.read_text(encoding="utf-8")
    assert not INTERDITS.search(brut), f"{ident} : nom d'instance"
    assert not any(t in brut for t in TIRETS), (
        f"{ident} : tiret cadratin ou demi-cadratin"
    )
    entete, sections = cs.lire(brut)
    textes = [*_textes(entete), *("\n".join(v) for v in sections.values())]
    assert not any("monarque" in sans_accents(t) for t in textes), ident
