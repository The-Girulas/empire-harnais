"""M2-2, M2-3 et M2-4 (part signal) : le lanceur du signal de R69, `suivre-signaux.py`.

Lancé sans argument, il lit sous `<dossier d'état>/decision/` les fiches (`fiches/*.yaml`), les
observations (`observations.jsonl`, une ligne `{fiche, signal, valeur}`) et les clés déjà
posées (`posees.json`) ; pour chaque fiche il appelle `decision.suivi.suivre_signaux`. La pose
écrit le corps (le `corps` de la demande, puis la ligne « Niveau d'alerte : <niveau> ») sous
`<dossier d'état>/decision/corps/`, en 0600, puis lance `<commandes.hermes> -p <profil du foyer>
kanban --board <boards.campagne> create <titre> --body-file <corps> --assignee <assigné>
--idempotency-key <clé> --json`. Une clé n'est notée qu'après un code 0. `--dossier` écrit le
chemin de `<dossier d'état>/decision` et ne crée rien. L'assigné : le profil du foyer quand il
vaut `<profils.orchestrateur><profils.suffixe_essai>`, sinon `profils.orchestrateur` (AB2).
Source : criteres.md, M2-2, M2-3, M2-4 ; arbitrages AB2 et AB3.
"""

from __future__ import annotations

import json
from pathlib import Path

import yaml

from .aides import (
    ENTREE_SIGNAUX,
    SCRIPTS,
    SIGNAUX,
    Instance,
    instantane,
    sortie,
)

SEUIL = 17
FICHE = {
    "id": "fiche-m2-0007",
    "palier": "D2",
    "proposant": "default",
    "signaux": [
        {
            "quoi": "retard du fournisseur",
            "seuil": SEUIL,
            "reponse": "basculer vers B",
            "responsable": "general-essai",
        }
    ],
    "criteres_arret": [
        "si l'atelier n'a pas ouvert au 1er février, on arrête",
        "si le coût passe 3000, on revoit",
    ],
}


def _pret(tmp_path, monkeypatch, valeur, profil="default-essai", reglages=None):
    """L'instance, le lanceur copié, une fiche et une observation sous le dossier d'état."""
    instance = Instance(tmp_path, profil, reglages)
    instance.copier(SIGNAUX)
    decision = instance.etat(monkeypatch) / "decision"
    (decision / "fiches").mkdir(parents=True)
    (decision / "fiches" / f"{FICHE['id']}.yaml").write_text(
        yaml.safe_dump(FICHE, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    observation = {
        "fiche": FICHE["id"],
        "signal": FICHE["signaux"][0]["quoi"],
        "valeur": valeur,
    }
    (decision / "observations.jsonl").write_text(
        json.dumps(observation, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return instance, decision


def _demande(instance, valeur) -> dict:
    """La demande que forme `decision.suivi.suivre_signaux` sur les mêmes réglages."""
    from empire_harnais.decision.suivi import suivre_signaux

    demandes = []
    suivre_signaux(
        FICHE,
        [{"signal": FICHE["signaux"][0]["quoi"], "valeur": valeur}],
        instance.reglages(),
        poser=demandes.append,
    )
    assert len(demandes) == 1
    return demandes[0]


def _octets(chemin: Path) -> bytes | None:
    return chemin.read_bytes() if chemin.exists() else None


# ---------------------------------------------------------------- M2-2, les pièces


def test_m2_2_le_script_s_appelle_suivre_signaux_jamais_signal():
    """M2-2 : `profils/default/scripts/decision/suivre-signaux.py` existe ; aucun `signal.py`
    dans son dossier (il masquerait le module `signal` que `subprocess` importe)."""
    script = SCRIPTS / SIGNAUX
    assert script.is_file(), f"lanceur absent : {script}"
    assert not (script.parent / "signal.py").exists()


def test_m2_2_l_entree_decision_signaux_se_charge_par_decision_depuis():
    """M2-2 : `profils/default/routines/decision/decision-signaux.yaml` est une décision
    « ajouter » acceptée par `Decision.depuis` : `nom: decision-signaux`, `schedule: every 1h`,
    `script: decision/suivre-signaux.py`, `no_agent: true`, `deliver: local`,
    `reprendre: false` ; ni `prompt`, ni `skills`, ni `model`."""
    from empire_harnais.releve.manifeste import Decision

    assert ENTREE_SIGNAUX.is_file(), f"entrée absente : {ENTREE_SIGNAUX}"
    brut = yaml.safe_load(ENTREE_SIGNAUX.read_text(encoding="utf-8"))
    assert isinstance(brut, dict)
    attendu = {
        "decision": "ajouter",
        "nom": "decision-signaux",
        "schedule": "every 1h",
        "script": "decision/suivre-signaux.py",
        "no_agent": True,
        "deliver": "local",
        "reprendre": False,
    }
    assert {k: brut.get(k) for k in attendu} == attendu
    assert not {"prompt", "skills", "model"} & set(brut)
    decision = Decision.depuis(brut)
    assert decision.decision == "ajouter"
    assert decision.reprendre is False
    assert (SCRIPTS / brut["script"]).is_file()


# ---------------------------------------------------------------- M2-2, le passage


def test_m2_2_sous_le_seuil_aucune_commande_et_une_sortie_vide(tmp_path, monkeypatch):
    """M2-2 : une valeur sous le seuil (16 pour 17) : code 0, sortie vide, aucun argv."""
    instance, _ = _pret(tmp_path, monkeypatch, SEUIL - 1)
    proc = instance.lancer(SIGNAUX)
    assert proc.returncode == 0, sortie(proc)
    assert proc.stdout.strip() == ""
    assert instance.appels() == []


def test_m2_2_au_seuil_une_carte_aux_champs_dits(tmp_path, monkeypatch):
    """M2-2 : au seuil : un seul argv, `<faux> -p default-essai kanban --board chantier create
    <titre> --body-file <corps> --assignee default-essai --idempotency-key <clé> --json`, le
    titre et la clé de la demande ; le corps est sous `<dossier d'état>/decision/corps/`, en
    0600 ; il porte le `corps` de la demande, puis la ligne « Niveau d'alerte : <niveau> ».
    Les options après le titre se lisent par leur nom, chacune une fois : une option de plus
    (`--initial-status`, M2-9 de criteres-ter.md) ne rend pas ce test rouge."""
    instance, decision = _pret(tmp_path, monkeypatch, SEUIL)
    demande = _demande(instance, SEUIL)
    proc = instance.lancer(SIGNAUX)
    assert proc.returncode == 0, sortie(proc)
    appels = instance.appels()
    assert len(appels) == 1, appels
    argv = appels[0]["argv"]
    tete = ["-p", "default-essai", "kanban", "--board", "chantier", "create"]
    assert argv[:7] == [*tete, demande["titre"]], argv
    options = argv[7:]
    for nom in ("--body-file", "--assignee", "--idempotency-key", "--json"):
        assert options.count(nom) == 1, f"{nom} attendu une fois : {argv}"

    def apres(nom):
        return options[options.index(nom) + 1]

    assert apres("--assignee") == "default-essai"
    assert apres("--idempotency-key") == demande["cle"]
    corps = Path(apres("--body-file"))
    assert corps.resolve().is_relative_to((decision / "corps").resolve()), corps
    assert appels[0]["mode"] == 0o600, oct(appels[0]["mode"] or 0)
    texte = appels[0]["corps"]
    assert texte.startswith(demande["corps"]), texte
    reste = texte[len(demande["corps"]) :]
    assert reste.strip() == f"Niveau d'alerte : {demande['niveau']}", reste
    attendus = [FICHE["id"], str(SEUIL), *FICHE["criteres_arret"]]
    assert [a for a in attendus if a not in texte] == []
    assert demande["niveau"] == "N3"


def test_m2_2_au_dessus_du_seuil_le_corps_porte_le_seuil_et_la_valeur(
    tmp_path, monkeypatch
):
    """M2-2 : une valeur de 23 pour un seuil de 17 : le corps porte le seuil et la valeur."""
    instance, _ = _pret(tmp_path, monkeypatch, 23)
    proc = instance.lancer(SIGNAUX)
    assert proc.returncode == 0, sortie(proc)
    appels = instance.appels()
    assert len(appels) == 1, appels
    texte = appels[0]["corps"]
    assert "17" in texte and "23" in texte, texte


def test_m2_2_un_second_passage_ne_relance_pas(tmp_path, monkeypatch):
    """M2-2 : la clé est notée dans `posees.json` après le code 0 ; un second passage ne lance
    aucun argv."""
    instance, decision = _pret(tmp_path, monkeypatch, SEUIL)
    demande = _demande(instance, SEUIL)
    premier = instance.lancer(SIGNAUX)
    assert premier.returncode == 0, sortie(premier)
    assert demande["cle"] in (decision / "posees.json").read_text(encoding="utf-8")
    second = instance.lancer(SIGNAUX)
    assert second.returncode == 0, sortie(second)
    assert len(instance.appels()) == 1, instance.appels()


def test_m2_2_un_echec_de_hermes_ne_note_pas_la_cle_et_le_passage_suivant_relance(
    tmp_path, monkeypatch
):
    """M2-2 : un faux `hermes` qui échoue : code 1, `posees.json` inchangé ; le passage suivant,
    `hermes` rétabli, relance la même clé et la note."""
    instance, decision = _pret(tmp_path, monkeypatch, SEUIL)
    demande = _demande(instance, SEUIL)
    posees = decision / "posees.json"
    avant = _octets(posees)
    instance.echec.write_text("1\n", encoding="utf-8")
    proc = instance.lancer(SIGNAUX)
    assert proc.returncode == 1, sortie(proc)
    assert _octets(posees) == avant
    instance.echec.unlink()
    suivant = instance.lancer(SIGNAUX)
    assert suivant.returncode == 0, sortie(suivant)
    appels = instance.appels()
    assert len(appels) == 2, appels
    cle = appels[1]["argv"][appels[1]["argv"].index("--idempotency-key") + 1]
    assert cle == demande["cle"]
    assert demande["cle"] in posees.read_text(encoding="utf-8")


def test_m2_2_l_option_dossier_ecrit_le_chemin_et_ne_cree_rien(tmp_path, monkeypatch):
    """M2-2 : `--dossier`, seule : code 0, le chemin de `<dossier d'état>/decision` sur la
    sortie, et l'arbre de `tmp_path` est le même avant et après."""
    instance = Instance(tmp_path)
    instance.copier(SIGNAUX)
    attendu = instance.etat(monkeypatch) / "decision"
    avant = instantane(instance.racine)
    proc = instance.lancer(SIGNAUX, "--dossier")
    assert proc.returncode == 0, sortie(proc)
    assert Path(proc.stdout.strip()).resolve() == attendu.resolve(), proc.stdout
    assert instantane(instance.racine) == avant


# ---------------------------------------------------------------- M2-3, l'assigné


def test_m2_3_foyer_essai_de_l_orchestrateur_la_carte_va_au_foyer(
    tmp_path, monkeypatch
):
    """M2-3 : foyer `default-essai`, `profils.orchestrateur: default`,
    `profils.suffixe_essai: -essai` : `--assignee default-essai`."""
    instance, _ = _pret(tmp_path, monkeypatch, SEUIL)
    proc = instance.lancer(SIGNAUX)
    assert proc.returncode == 0, sortie(proc)
    argv = instance.appels()[0]["argv"]
    assert argv[argv.index("--assignee") + 1] == "default-essai"


def test_m2_3_foyer_default_la_carte_va_a_l_orchestrateur(tmp_path, monkeypatch):
    """M2-3 : foyer `default` : `-p default`, `--assignee default`."""
    instance, _ = _pret(tmp_path, monkeypatch, SEUIL, profil="default")
    proc = instance.lancer(SIGNAUX)
    assert proc.returncode == 0, sortie(proc)
    appels = instance.appels()
    assert len(appels) == 1, appels
    argv = appels[0]["argv"]
    assert argv[:2] == ["-p", "default"]
    assert argv[argv.index("--assignee") + 1] == "default"


# ---------------------------------------------------------------- M2-4, part signal


def test_m2_3_et_m2_4_foyer_chasseur_essai_l_assigne_reste_default_et_le_lanceur_refuse(
    tmp_path, monkeypatch
):
    """M2-3 et M2-4 : foyer `chasseur-essai`, signal franchi : l'assigné reste `default`, en
    service ; refus avant toute commande, code 1 ; la ligne nomme `chasseur-essai`, `default`
    et `garde.profils_en_service` ; aucun argv, ni corps, ni clé posée : l'arbre est le même."""
    instance, _ = _pret(tmp_path, monkeypatch, SEUIL, profil="chasseur-essai")
    avant = instantane(instance.racine)
    proc = instance.lancer(SIGNAUX)
    assert proc.returncode == 1, sortie(proc)
    texte = sortie(proc)
    for mot in ("chasseur-essai", "default", "garde.profils_en_service"):
        assert mot in texte, f"{mot!r} absent du refus : {texte}"
    assert instance.appels() == []
    assert instantane(instance.racine) == avant


def test_m2_4_signal_sur_un_board_de_production_code_2(tmp_path, monkeypatch):
    """M2-4 : `boards.campagne: default` avec `boards.production: [default]`, signal franchi :
    code 2, le board nommé, aucun argv, rien d'écrit."""
    instance, _ = _pret(
        tmp_path,
        monkeypatch,
        SEUIL,
        reglages={"boards.campagne": "default", "boards.production": ["default"]},
    )
    avant = instantane(instance.racine)
    proc = instance.lancer(SIGNAUX)
    assert proc.returncode == 2, sortie(proc)
    for mot in ("boards.campagne", "boards.production"):
        assert mot in sortie(proc), f"{mot!r} absent du refus : {sortie(proc)}"
    assert instance.appels() == []
    assert instantane(instance.racine) == avant


def test_m2_4_signal_sur_un_board_nul_code_2(tmp_path, monkeypatch):
    """M2-4 : `boards.campagne` nul, signal franchi : code 2, `boards.campagne` nommé, aucun
    argv, rien d'écrit."""
    instance, _ = _pret(
        tmp_path, monkeypatch, SEUIL, reglages={"boards.campagne": None}
    )
    avant = instantane(instance.racine)
    proc = instance.lancer(SIGNAUX)
    assert proc.returncode == 2, sortie(proc)
    assert "boards.campagne" in sortie(proc), sortie(proc)
    assert instance.appels() == []
    assert instantane(instance.racine) == avant
