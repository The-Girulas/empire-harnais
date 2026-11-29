"""La correction de C5 : `verifier` sans `interdits` refuse les zones des réglages (C5-6).

Tests de l'auteur neuf de la correction, écrits avant elle. Le soldat ne les récrit pas. Ils
sont tirés de la mineure 3 du Contrôleur de C5
(`[source privée]`, clé `mineures`) : sans `interdits`,
`verifier` ne refuse aucune zone, et une source sous `chemins.personnel` ou `chemins.banc_cache`
placée sous la racine se lit.

La correction voulue par le pilote : sans `interdits`, le défaut prend
`zones_interdites(reglages)`, les réglages lus par `config.charger` ($EMPIRE_CONFIG,
./empire.yaml, ~/.config/empire/empire.yaml, sinon le socle). Aucune source sous une zone n'est
lue sans que l'appelant l'ait voulu. Chaque registre, chaque source et chaque `empire.yaml` est
bâti sous `tmp_path` ; aucun test ne lit les réglages de la machine.
"""

from __future__ import annotations

from pathlib import Path

from .montage import (
    CHAUDIERE,
    CITATION_CHAUDIERE,
    CITATION_LOYER,
    LOYER,
    ecrire,
    empire_yaml,
    fait,
    raisons,
    registre,
    verifier,
)


def _lot(base: Path, zone: str) -> Path:
    """`<base>/faits.md` : la chaudière, source sous `<base>/<zone>/`, et le loyer, source hors
    de toute zone. La racine est le dossier du registre : les deux sources sont dessous."""
    ecrire(base / zone / "chaudiere.md", CHAUDIERE)
    ecrire(base / "sources" / "loyer.md", LOYER)
    return registre(
        base / "faits.md",
        [
            fait("chaudiere", f"{zone}/chaudiere.md", CITATION_CHAUDIERE),
            fait("loyer", "sources/loyer.md", CITATION_LOYER),
        ],
    )


def test_c5_6_sans_interdits_le_registre_personnel_est_refuse(tmp_path, monkeypatch):
    monkeypatch.setenv("EMPIRE_CONFIG", str(empire_yaml(tmp_path)))
    faits = _lot(tmp_path, "Prive")

    rapport = verifier(faits)

    assert raisons(rapport) == {"chaudiere": ["source_interdite"], "loyer": []}


def test_c5_6_sans_interdits_le_banc_cache_est_refuse(tmp_path, monkeypatch):
    monkeypatch.setenv("EMPIRE_CONFIG", str(empire_yaml(tmp_path)))
    faits = _lot(tmp_path, "Banc-secret")

    rapport = verifier(faits)

    assert raisons(rapport) == {"chaudiere": ["source_interdite"], "loyer": []}


def test_c5_6_sans_interdits_ni_reglages_les_zones_du_socle(tmp_path, monkeypatch):
    """Sans fichier de réglages, les zones du socle : `~/empire/Prive`, le dossier
    personnel posé sous `tmp_path`."""
    maison = tmp_path / "maison"
    ailleurs = tmp_path / "ailleurs"
    ailleurs.mkdir()
    monkeypatch.delenv("EMPIRE_CONFIG", raising=False)
    monkeypatch.setenv("HOME", str(maison))
    monkeypatch.chdir(ailleurs)
    faits = _lot(maison / "Empire", "Prive")

    rapport = verifier(faits)

    assert raisons(rapport) == {"chaudiere": ["source_interdite"], "loyer": []}
