"""M3-3 et M3-4 · (b) Le corps de la carte de R30 et son départage.

M3-3 : `aveugle-corps --demande <f> --version <f> --version <f> [--source <f>]… --graine <n>
--corps <f> --correspondance <f>`. Le paquet est celui de `controle.aveugle.presenter`, chaque
livrable étant le texte de son fichier. Le corps (JSON, indentation 2, UTF-8, saut de ligne
final) porte exactement `demande`, `sources`, `versions` (`A`, `B`), `criteres` et `reponse`.
La correspondance va à son propre fichier. Un secret refuse tout, code 1.

M3-4 : `aveugle-departage --show <f> --correspondance <f>`. Les jugements sont `jugements` du
premier objet trouvé : `metadata` de la dernière exécution `completed`, puis `task.result`, puis
`latest_summary`. `controle.aveugle.departager` rend `A`, `B` ou `égal`.
Source : `[source privée]`, M3-3 et M3-4.
"""

from __future__ import annotations

import json
import secrets
from pathlib import Path

from .aides import (
    T0,
    ecrire_config,
    ecrire_show,
    execution,
    faux_secret,
    formes_du_chemin,
    lancer,
    phrase_temoin,
    sha256,
    textes,
)

ORDRE = ["livraison", "finition", "conformite"]
CHAMPS_DU_CORPS = {"demande", "sources", "versions", "criteres", "reponse"}


# ---------------------------------------------------------------- M3-3, le corps


def _temoin(prefixe: str) -> str:
    return f"{prefixe}-{secrets.token_hex(5)}"


def _pieces(racine: Path) -> dict:
    """La demande, deux sources et deux versions, chacune dans un dossier au nom témoin."""
    noms = []
    pieces = {}
    for role in ("demande", "source1", "source2", "version1", "version2"):
        dossier, fichier = (
            _temoin(f"temoindossier{role}"),
            _temoin(f"temoinfichier{role}"),
        )
        noms += [dossier, fichier]
        chemin = racine / "pieces" / dossier / f"{fichier}.yaml"
        chemin.parent.mkdir(parents=True)
        texte = f"Le contenu de {role} : {phrase_temoin()}\n"
        chemin.write_text(texte, encoding="utf-8")
        pieces[role] = (chemin, texte)
    return {"pieces": pieces, "noms": noms}


def _corps(
    capsys, racine: Path, montage: dict, graine: int, suffixe: str = "", **surcharges
):
    cfg = ecrire_config(racine, {"controle.selection_aveugle": ORDRE})
    p = montage["pieces"]
    corps = racine / "sorties" / f"corps{suffixe}.json"
    corr = racine / "sorties" / f"correspondance{suffixe}.json"
    corps.parent.mkdir(exist_ok=True)
    versions = surcharges.get("versions", [p["version1"][0], p["version2"][0]])
    argv = ["--demande", p["demande"][0]]
    for v in versions:
        argv += ["--version", v]
    argv += ["--source", p["source1"][0], "--source", p["source2"][0]]
    argv += ["--graine", str(graine), "--corps", corps, "--correspondance", corr]
    return lancer(capsys, "aveugle-corps", *argv, "--config", cfg), corps, corr


def test_m3_3_le_corps_porte_les_deux_contenus_et_aucun_chemin(tmp_path, capsys):
    """M3-3 : les versions dans des dossiers aux noms témoins ; le corps porte les deux contenus,
    et aucun chemin, nom de dossier ni nom de fichier."""
    montage = _pieces(tmp_path)
    resultat, corps, _ = _corps(capsys, tmp_path, montage, 7)
    assert resultat.code == 0, resultat.texte
    texte = corps.read_text(encoding="utf-8")
    objet = json.loads(texte)
    p = montage["pieces"]
    assert set(objet["versions"].values()) == {p["version1"][1], p["version2"][1]}
    for nom in montage["noms"]:
        assert nom not in texte, nom
    for chemin, _ in p.values():
        assert str(chemin) not in texte
        assert str(chemin.parent) not in texte


def test_m3_3_le_corps_porte_exactement_ses_cinq_champs(tmp_path, capsys):
    """M3-3 : exactement `demande`, `sources`, `versions` (`A`, `B`), `criteres` (la liste
    `controle.selection_aveugle`, dans l'ordre) et `reponse`, un texte fixe qui demande
    `kanban_complete` avec `metadata.jugements` : `A`, `B` ou `égal` pour chaque critère."""
    montage = _pieces(tmp_path)
    resultat, corps, _ = _corps(capsys, tmp_path, montage, 7)
    assert resultat.code == 0, resultat.texte
    objet = json.loads(corps.read_text(encoding="utf-8"))
    p = montage["pieces"]
    assert set(objet) == CHAMPS_DU_CORPS
    assert set(objet["versions"]) == {"A", "B"}
    assert objet["criteres"] == ORDRE
    assert any(p["demande"][1] in t for t in textes(objet["demande"]))
    for source in ("source1", "source2"):
        assert any(p[source][1] in t for t in textes(objet["sources"])), source
    reponse = objet["reponse"]
    assert isinstance(reponse, str)
    for mot in ("kanban_complete", "metadata", "jugements", "égal"):
        assert mot in reponse, mot


def test_m3_3_la_forme_du_corps(tmp_path, capsys):
    """M3-3 : le corps est le JSON de l'objet, indentation 2, UTF-8, saut de ligne final."""
    montage = _pieces(tmp_path)
    resultat, corps, _ = _corps(capsys, tmp_path, montage, 7)
    assert resultat.code == 0, resultat.texte
    texte = corps.read_bytes().decode("utf-8")
    assert texte.endswith("\n")
    objet = json.loads(texte)
    assert texte in {
        json.dumps(objet, ensure_ascii=False, indent=2) + "\n",
        json.dumps(objet, ensure_ascii=True, indent=2) + "\n",
    }


def test_m3_3_la_correspondance_nomme_les_versions_et_la_graine(tmp_path, capsys):
    """M3-3 : la correspondance (`A` et `B` vers le chemin de chaque version, et la graine) va à
    son propre fichier ; chaque étiquette y nomme la version dont le corps porte le contenu."""
    montage = _pieces(tmp_path)
    resultat, corps, corr = _corps(capsys, tmp_path, montage, 7)
    assert resultat.code == 0, resultat.texte
    objet = json.loads(corps.read_text(encoding="utf-8"))
    table = json.loads(corr.read_text(encoding="utf-8"))
    assert table["graine"] == 7
    p = montage["pieces"]
    attendus = {p["version1"][0].resolve(), p["version2"][0].resolve()}
    assert {Path(table["A"]).resolve(), Path(table["B"]).resolve()} == attendus
    for etiquette in ("A", "B"):
        lu = Path(table[etiquette]).read_text(encoding="utf-8")
        assert lu == objet["versions"][etiquette], etiquette


def test_m3_3_le_corps_est_consigne_tel_quel(tmp_path, capsys):
    """M3-3 : la sortie standard donne les deux chemins et le SHA-256 des octets du corps."""
    montage = _pieces(tmp_path)
    resultat, corps, corr = _corps(capsys, tmp_path, montage, 7)
    assert resultat.code == 0, resultat.texte
    valeurs = textes(resultat.json())
    assert sha256(corps) in valeurs
    assert formes_du_chemin(corps) & set(valeurs)
    assert formes_du_chemin(corr) & set(valeurs)


def test_m3_3_une_meme_graine_les_memes_octets(tmp_path, capsys):
    """M3-3 : une même graine donne les mêmes octets."""
    montage = _pieces(tmp_path)
    un, corps_un, _ = _corps(capsys, tmp_path, montage, 11, suffixe="-un")
    deux, corps_deux, _ = _corps(capsys, tmp_path, montage, 11, suffixe="-deux")
    assert un.code == 0 and deux.code == 0
    assert corps_un.read_bytes() == corps_deux.read_bytes()


def test_m3_3_sur_vingt_graines_chaque_version_recoit_chaque_etiquette(
    tmp_path, capsys
):
    """M3-3 : sur vingt graines, chaque version reçoit chaque étiquette."""
    montage = _pieces(tmp_path)
    vues: dict[str, set] = {"A": set(), "B": set()}
    for graine in range(20):
        resultat, _, corr = _corps(
            capsys, tmp_path, montage, graine, suffixe=f"-{graine}"
        )
        assert resultat.code == 0, resultat.texte
        table = json.loads(corr.read_text(encoding="utf-8"))
        for etiquette in ("A", "B"):
            vues[etiquette].add(Path(table[etiquette]).resolve())
    p = montage["pieces"]
    attendus = {p["version1"][0].resolve(), p["version2"][0].resolve()}
    assert vues["A"] == attendus and vues["B"] == attendus


def test_m3_3_un_faux_secret_refuse_tout(tmp_path, capsys):
    """M3-3 : un faux secret dans une version : code 1, le champ nommé, aucun fichier, le secret
    absent de la sortie et de l'erreur."""
    montage = _pieces(tmp_path)
    secret = faux_secret()
    chemin = montage["pieces"]["version2"][0]
    chemin.write_text(f"Une version qui porte {secret}\n", encoding="utf-8")
    resultat, corps, corr = _corps(capsys, tmp_path, montage, 7)
    assert resultat.code == 1, resultat.texte
    assert not corps.exists() and not corr.exists()
    assert secret not in resultat.texte
    assert "version" in resultat.texte


def test_m3_3_deux_versions_exactement(tmp_path, capsys):
    """M3-3 : deux `--version` exactement ; une seule, ou trois, n'écrit rien."""
    montage = _pieces(tmp_path)
    p = montage["pieces"]
    for versions in (
        [p["version1"][0]],
        [p["version1"][0], p["version2"][0], p["source1"][0]],
    ):
        resultat, corps, corr = _corps(capsys, tmp_path, montage, 7, versions=versions)
        assert resultat.code != 0, versions
        assert not corps.exists() and not corr.exists()


# ---------------------------------------------------------------- M3-4, le départage


def _correspondance(racine: Path) -> tuple[Path, dict]:
    table = {
        "A": str(racine / "versions" / "v-a.yaml"),
        "B": str(racine / "versions" / "v-b.yaml"),
        "graine": 7,
    }
    chemin = racine / "correspondance.json"
    chemin.write_text(json.dumps(table) + "\n", encoding="utf-8")
    return chemin, table


def _jugements(**surcharges: str) -> dict:
    return {"livraison": "A", "finition": "B", "conformite": "égal", **surcharges}


def _departager(capsys, racine: Path, show: Path, ordre: list[str] = ORDRE):
    cfg = ecrire_config(
        racine, {"controle.selection_aveugle": ordre}, nom=f"empire-{ordre[0]}.yaml"
    )
    corr, table = _correspondance(racine)
    resultat = lancer(
        capsys,
        "aveugle-departage",
        "--show",
        show,
        "--correspondance",
        corr,
        "--config",
        cfg,
    )
    return resultat, table


def _show(racine: Path, jugements: dict | None, **champs) -> Path:
    meta = {"jugements": jugements} if jugements is not None else None
    executions = champs.pop("executions", [execution(metadata=meta)])
    return ecrire_show(racine / "show.json", executions=executions, **champs)


def test_m3_4_un_ordre_qui_commence_par_livraison_rend_A_et_son_chemin(
    tmp_path, capsys
):
    """M3-4 : `livraison` à `A`, `finition` à `B`, le reste égal ; l'ordre qui commence par
    `livraison` rend `A` et son chemin ; la sortie porte `gagnant`, `version`, `ordre` et
    `jugements`."""
    resultat, table = _departager(capsys, tmp_path, _show(tmp_path, _jugements()))
    assert resultat.code == 0, resultat.texte
    rendu = resultat.json()
    assert rendu["gagnant"] == "A"
    assert rendu["version"] == table["A"]
    assert rendu["ordre"] == ORDRE
    assert rendu["jugements"] == _jugements()


def test_m3_4_un_ordre_qui_commence_par_finition_rend_B(tmp_path, capsys):
    """M3-4 : par `finition`, `B` et son chemin."""
    ordre = ["finition", "livraison", "conformite"]
    resultat, table = _departager(
        capsys, tmp_path, _show(tmp_path, _jugements()), ordre
    )
    assert resultat.code == 0, resultat.texte
    rendu = resultat.json()
    assert rendu["gagnant"] == "B"
    assert rendu["version"] == table["B"]
    assert rendu["ordre"] == ordre


def test_m3_4_tout_egal_rend_egal_et_une_version_nulle(tmp_path, capsys):
    """M3-4 : tout égal, `égal` et une version nulle."""
    egal = {c: "égal" for c in ORDRE}
    resultat, _ = _departager(capsys, tmp_path, _show(tmp_path, egal))
    assert resultat.code == 0, resultat.texte
    rendu = resultat.json()
    assert rendu["gagnant"] == "égal"
    assert rendu["version"] is None


def test_m3_4_un_critere_manquant_rend_1_et_son_nom(tmp_path, capsys):
    """M3-4 : un critère sans jugement : code 1, et son nom."""
    jugements = _jugements()
    del jugements["conformite"]
    resultat, _ = _departager(capsys, tmp_path, _show(tmp_path, jugements))
    assert resultat.code == 1, resultat.texte
    assert "conformite" in resultat.texte


def test_m3_4_une_valeur_hors_liste_rend_1_masquee(tmp_path, capsys):
    """M3-4 et M3-1 : une valeur hors de `A`, `B`, `égal` : code 1, le critère nommé ; une valeur
    à forme de secret passe le masque, jamais montrée."""
    resultat, _ = _departager(
        capsys, tmp_path, _show(tmp_path, _jugements(finition="C"))
    )
    assert resultat.code == 1, resultat.texte
    assert "finition" in resultat.texte
    secret = faux_secret()
    resultat, _ = _departager(
        capsys, tmp_path, _show(tmp_path, _jugements(livraison=secret))
    )
    assert resultat.code == 1, resultat.texte
    assert secret not in resultat.texte


def test_m3_4_aucun_jugement_rend_1(tmp_path, capsys):
    """M3-4 : aucun jugement (ni `metadata`, ni `task.result`, ni `latest_summary`) : code 1."""
    show = _show(tmp_path, None, executions=[execution(summary="travail jugé")])
    resultat, _ = _departager(capsys, tmp_path, show)
    assert resultat.code == 1, resultat.texte


def test_m3_4_une_carte_non_close_rend_1(tmp_path, capsys):
    """M3-4 : la carte doit être `done` ; non close, code 1, même avec des jugements."""
    resultat, _ = _departager(
        capsys, tmp_path, _show(tmp_path, _jugements(), statut="running")
    )
    assert resultat.code == 1, resultat.texte


def test_m3_4_l_ordre_de_recherche_des_jugements(tmp_path, capsys):
    """M3-4 : `metadata` de la dernière exécution `completed`, puis `task.result`, puis
    `latest_summary`."""
    pour_a = json.dumps({"jugements": _jugements()}, ensure_ascii=False)
    pour_b = json.dumps(
        {"jugements": _jugements(livraison="B", finition="A")}, ensure_ascii=False
    )
    # `task.result` seul.
    show = _show(tmp_path, None, resultat=pour_a, executions=[execution()])
    resultat, _ = _departager(capsys, tmp_path, show)
    assert resultat.code == 0 and resultat.json()["gagnant"] == "A", resultat.texte
    # `latest_summary` seul.
    show = _show(tmp_path, None, executions=[execution(summary=pour_b)])
    resultat, _ = _departager(capsys, tmp_path, show)
    assert resultat.code == 0 and resultat.json()["gagnant"] == "B", resultat.texte
    # `metadata` d'abord, devant `task.result` et `latest_summary`.
    show = _show(
        tmp_path,
        None,
        resultat=pour_b,
        executions=[execution(metadata={"jugements": _jugements()}, summary=pour_b)],
    )
    resultat, _ = _departager(capsys, tmp_path, show)
    assert resultat.code == 0 and resultat.json()["gagnant"] == "A", resultat.texte
    # La dernière exécution `completed` : la plus récente l'emporte.
    show = _show(
        tmp_path,
        None,
        executions=[
            execution(metadata={"jugements": _jugements(livraison="B", finition="A")},
                      debut=T0, fin=T0 + 10),
            execution(metadata={"jugements": _jugements()}, debut=T0 + 20, fin=T0 + 30),
        ],
    )  # fmt: skip
    resultat, _ = _departager(capsys, tmp_path, show)
    assert resultat.code == 0 and resultat.json()["gagnant"] == "A", resultat.texte
