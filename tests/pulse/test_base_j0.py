"""Le changement depuis J0 pour les catégories sans identifiant (X49, R49).

La base est l'inventaire de J0 entier (`[source privée]`), dont le § 6 tient la
mécanique de la passerelle. Ses lignes ci-dessous sont recopiées de ce fichier, réduites aux
colonnes lues (Mécanisme, Fréquence, Ce qu'il réveille) ; le § 3 et le § 4 donnent les scripts.
"""

from __future__ import annotations

from pathlib import Path

from empire_harnais.pulse import base, base_j0

J0 = """# Inventaire J0 · Extension E, Empire Pulse

Relevé du 28 octobre 2026, entre 10 h 55 et 11 h 30. Hermes v0.22.1+683 (bf0203a794).

## 3. Les routines Hermes

### Profil default (Amadeus)

| Id | Routine | Cat. | Cadence | Tirs | Ce qu'il réveille |
| --- | --- | --- | --- | --- | --- |
| 3712ddc75394 | orion-veilleur | T1 | 10 min | 144 | `orion-watcher.py` ; crée une carte si clic |

## 4. La crontab

| Ligne | Commande |
| --- | --- |
| active | `/usr/bin/python3 /home/exemple/mail_watch.py` |

## 6. La mécanique interne de la passerelle

| Mécanisme | Cat. | Fréquence | Ce qu'il réveille | Coût | Source |
| --- | --- | --- | --- | --- | --- |
| Ticker cron | I | 60 s, pour les 4 profils | Les routines du § 3 | x | `cron.md` |
| Ticker du Desktop | I | à chaque tic | S'efface devant la passerelle vivante | x | `passerelle.md` |
| Dispatcher Kanban | I | 60 s | Workers des cartes prêtes ; décomposeur automatique (`auto_decompose: true`, 3 par tic) | x | x |
| Curateur des skills | I | 168 h par profil | Marque des skills | x | x |
| Mémoire mnemosyne | I, A | à chaque session hors routine | « sommeil » après un seuil d'écritures | x | x |
| Adaptateurs de messagerie | I, H | permanents | Un tour de modèle par message entrant | x | `gateway_state.json` |
| Webhooks | aucun | aucun | aucun | Pas de clé `platforms.webhook` | x |
| `BOOT.md` et crochets shell | aucun | aucun | aucun | x | x |

## 7. Les événements humains
"""


def _d(ident, cat, etat="actif", **autres):
    return {"id": ident, "categorie": cat, "etat": etat, **autres}


CATALOGUE = {
    "hermes": {"version": "0.22.5"},
    "declencheurs": [
        _d("kanban:dispatcher", "kanban"),
        _d("kanban:decomposeur", "kanban", "desactive"),
        _d("kanban:notificateur", "kanban"),
        _d("passerelle:cron_ticker", "passerelle"),
        _d("passerelle:desktop_cron_ticker", "passerelle", "inactif"),
        _d("passerelle:Curator tick", "passerelle"),
        _d("passerelle:Paste sweep", "passerelle", preuve="gateway/run.py:4510"),
        _d("passerelle:adaptateur:default:discord", "passerelle"),
        _d("passerelle:adaptateur:juriste:telegram", "passerelle", "deconnecte"),
        _d("passerelle:plugin:default:mnemosyne:sommeil-auto", "passerelle"),
        _d("passerelle:plugin:default:costguard:crochet-pre_tool_call", "passerelle"),
        _d("webhooks:default", "webhooks", "desactive"),
        _d("webhooks:juriste", "webhooks", "desactive"),
        _d(
            "scripts:~/.hermes/scripts/orion-watcher.py",
            "scripts",
            nom="orion-watcher.py",
        ),
        _d("scripts:~/x/board-refresh.py", "scripts", nom="board-refresh.py"),
    ],
}


def _j0(tmp_path: Path) -> dict:
    f = tmp_path / "inventaire-pulse.md"
    f.write_text(J0, encoding="utf-8")
    return base.lire_inventaire_j0(f)


def test_le_paragraphe_6_donne_une_cle_a_chaque_mecanisme(tmp_path):
    e = _j0(tmp_path)["entrees"]
    assert e["kanban:decomposeur"]["etat"] == "actif"
    assert e["kanban:dispatcher"]["etat"] == "actif"
    assert e["passerelle:plugin:mnemosyne"]["etat"] == "actif"
    assert e["passerelle:adaptateurs"]["etat"] == "actif"
    assert e["webhooks:plateforme"]["etat"] == "desactive"
    assert e["scripts:orion-watcher.py"]["categorie"] == "scripts"
    assert e["scripts:mail_watch.py"]["categorie"] == "scripts"
    assert "passerelle:crochets_shell" not in e  # ni à J0 ni au catalogue
    assert set(_j0(tmp_path)["categories"]) == {
        "launchagents", "crontab", "cron_hermes", "kanban", "passerelle", "scripts", "webhooks",
    }  # fmt: skip


def test_chaque_categorie_dit_son_changement(tmp_path):
    ch = base.comparer(_j0(tmp_path), CATALOGUE, [])
    assert ch["categories_non_comparees"] == []
    t = {(c["cle"], c["type"]): c for c in ch["changements"]}
    dec = t[("kanban:decomposeur", "etat_change")]
    assert (dec["avant"], dec["apres"]) == ("actif", "desactive")
    assert ("kanban:notificateur", "apparu") in t
    assert ("passerelle:plugin:costguard", "apparu") in t
    assert ("passerelle:Paste sweep", "apparu") in t
    assert ("scripts:board-refresh.py", "apparu") in t
    assert ("scripts:mail_watch.py", "disparu") in t
    cles = {c["cle"] for c in ch["changements"]}
    for inchange in (
        "kanban:dispatcher", "passerelle:cron_ticker", "passerelle:Curator tick",
        "passerelle:plugin:mnemosyne", "passerelle:adaptateurs", "webhooks:plateforme",
        "scripts:orion-watcher.py",
    ):  # fmt: skip
        assert inchange not in cles, inchange


def test_la_disparition_du_sommeil_est_dite(tmp_path):
    sans = {
        **CATALOGUE,
        "declencheurs": [
            d for d in CATALOGUE["declencheurs"] if "mnemosyne" not in d["id"]
        ],
    }
    t = {
        (c["cle"], c["type"])
        for c in base.comparer(_j0(tmp_path), sans, [])["changements"]
    }
    assert ("passerelle:plugin:mnemosyne", "disparu") in t


def test_une_tache_du_code_non_inventoriee_porte_sa_note(tmp_path):
    ch = base.comparer(_j0(tmp_path), CATALOGUE, [])
    note = next(c for c in ch["changements"] if c["cle"] == "passerelle:Paste sweep")[
        "note"
    ]
    assert (
        "non inventoriée en J0" in note["raison"]
        and note["source"] == "gateway/run.py:4510"
    )


def test_sans_paragraphe_6_les_categories_restent_non_comparees(tmp_path):
    f = tmp_path / "extrait.md"
    f.write_text(J0.split("## 6.")[0], encoding="utf-8")
    b = base.lire_inventaire_j0(f)
    assert set(b["categories"]) == {"launchagents", "crontab", "cron_hermes"}
    assert not [k for k in b["entrees"] if k.startswith(("scripts:", "kanban:"))]


def test_le_decomposeur_de_j0_suit_auto_decompose(tmp_path):
    assert J0.count("`auto_decompose: true`") == 1
    f = tmp_path / "inventaire-pulse.md"
    f.write_text(
        J0.replace("`auto_decompose: true`", "`auto_decompose: false`"),
        encoding="utf-8",
    )
    e = base.lire_inventaire_j0(f)["entrees"]
    assert e["kanban:dispatcher"]["etat"] == "actif"
    assert e["kanban:decomposeur"]["etat"] == "desactive"


def test_la_cle_de_comparaison():
    assert (
        base_j0.cle(
            {"id": "passerelle:adaptateur:juriste:telegram", "categorie": "passerelle"}
        )
        == "passerelle:adaptateurs"
    )
    assert (
        base_j0.cle(
            {
                "id": "passerelle:plugin:chasseur:freelance:crochet-x",
                "categorie": "passerelle",
            }
        )
        == "passerelle:plugin:freelance"
    )
    assert (
        base_j0.cle({"id": "webhooks:juriste:route", "categorie": "webhooks"})
        == "webhooks:plateforme"
    )
    assert (
        base_j0.cle({"id": "scripts:~/a/b.py", "categorie": "scripts", "nom": "b.py"})
        == "scripts:b.py"
    )
    assert (
        base_j0.cle({"id": "kanban:dispatcher", "categorie": "kanban"})
        == "kanban:dispatcher"
    )
