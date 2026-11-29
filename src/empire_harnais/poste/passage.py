"""Un passage de la relève ou du compte rendu de la Poste (C13-3 à C13-9).

La relève suit chaque dossier par son curseur (UIDVALIDITY, plus grand UID examiné) et ses
mails en attente. La première lecture d'un dossier, ou la première après un changement
d'UIDVALIDITY, ne prend que les mails de la fenêtre `rattrapage`, jugée à la seconde sur la date
du mail ; le curseur passe alors tout ce qui existe. Par dossier et par passage, au plus
`plafond_passage` mails, les plus anciens d'abord ; le reste attend le passage suivant.

Un mail d'un expéditeur surveillé devient une carte au général de son motif ; il n'est consommé
qu'après la carte et chacune de ses pièces. Un mail du reste est présenté à la Poste ; il n'est
consommé qu'au passage suivant, si la routine de la relève a réussi depuis
(`<foyer>/cron/jobs.json`, `last_status` et `last_run_at`, cron/jobs.py:2337-2348), ou abandonné
après `reveils_max` présentations, dit au compte rendu. La présentation se juge au premier
passage qui la suit, sur le passage de la routine qui l'a portée : une relève qui a passé son
tour entre les deux (son passage muet serait le dernier noté) la fait présenter de nouveau. Les
présentations d'un passage ne sont posées qu'à sa fin : un passage qui casse n'en pose aucune. Les clés consommées sont gardées : un
mail n'est jamais routé deux fois, ni par un changement d'UIDVALIDITY, ni par l'autre script.

Le compte rendu relit la fenêtre de chaque dossier et route les mails surveillés pas encore
consommés, comme la relève ; puis il rend le journal depuis le précédent et le vide.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from empire_harnais.pulse.masque import masquer_motifs

from . import boite as B
from . import cartes as C
from . import cles as K
from . import etat as E
from . import message as M
from . import reglages as R
from . import sortie as S

SEPARATEUR = "\x1f"
JOURNAL_MAX = 2000
RETENUE_S = 30 * 86400
STATUT_REUSSI = "ok"
Lieu = tuple[R.Boite, str, int, int]


@dataclass
class Monde:
    """Ce qu'un passage sait de son profil : réglages, foyer, cartes, clés."""

    reglages: dict[str, Any]
    poste: R.ReglagesPoste
    foyer: Path
    script: Path
    essai: bool
    etat: Path
    tableau: C.Tableau
    valeurs: dict[str, str]
    motifs: list[str]
    maintenant: float

    def propre(self, texte: str) -> str:
        """Le texte sans valeur de clé, ni rien qui ait la forme d'un secret connu."""
        return K.masquer(masquer_motifs(texte, self.motifs), self.valeurs.values())

    @property
    def debut(self) -> float:
        return self.maintenant - self.poste.rattrapage_s


class Passage:
    def __init__(self, monde: Monde, donnees: dict[str, Any], releve: bool):
        self.m = monde
        self.d = donnees
        self.releve = releve
        self.traites: set[str] = set()
        self.presentes: list[S.Presentation] = []
        self._presentations: dict[str, dict[str, Any]] = {}

    # ------------------------------------------------------------ l'état et le journal

    def sauver(self) -> None:
        E.sauver(self.m.etat, self.d)

    def noter(self, sorte: str, **champs: Any) -> None:
        journal = self.d["journal"]
        journal.append({"t": self.m.maintenant, "sorte": sorte, **champs})
        if len(journal) > JOURNAL_MAX:
            surplus = journal[: len(journal) - JOURNAL_MAX + 1]
            perdus = sum(
                int(e.get("nombre", 1)) if e.get("sorte") == "oubli" else 1
                for e in surplus
            )
            del journal[: len(surplus)]
            journal.insert(
                0, {"t": self.m.maintenant, "sorte": "oubli", "nombre": perdus}
            )

    def consommer(self, ident: str) -> None:
        self.d["consommes"][ident] = self.m.maintenant
        self.d["courriers"].pop(ident, None)
        E.retirer_pieces(self.m.etat, ident)

    def _elaguer(self) -> None:
        limite = self.m.debut - RETENUE_S
        consommes = self.d["consommes"]
        for ident in [i for i, t in consommes.items() if float(t) < limite]:
            del consommes[ident]
        courriers = self.d["courriers"]
        for ident, suivi in list(courriers.items()):
            if float(suivi.get("vu_a", self.m.maintenant)) < limite:
                del courriers[ident]
                E.retirer_pieces(self.m.etat, ident)

    # ------------------------------------------------------------ les boîtes

    def jouer(self) -> None:
        if self.releve:
            self._juger()
        for boite in self.m.poste.boites:
            self._boite(boite)
        self._engager()
        self._elaguer()
        self.sauver()

    def _engager(self) -> None:
        """Les présentations de ce passage, posées à sa fin seulement."""
        for ident, suivi in self._presentations.items():
            self.d["courriers"][ident] = suivi
            lieu = {"boite": suivi["boite"], "dossier": suivi["dossier"]}
            self.noter("presente", ident=ident, objet=suivi["objet"], **lieu)
        self._presentations = {}

    def _boite(self, boite: R.Boite) -> None:
        utilisateur, mot = (self.m.valeurs[n] for n in boite.cles())
        try:
            conn = B.ouvrir(boite, utilisateur, mot)
        except B.Panne as e:
            self.noter("panne", boite=boite.nom, motif=e.motif)
            return
        try:
            for dossier in B.dossiers(conn, boite.dossiers_exclus):
                try:
                    self._dossier(conn, boite, dossier)
                except B.Panne as e:
                    motif = f"{e.motif}, dossier {B.lisible(dossier)}"
                    self.noter("panne", boite=boite.nom, motif=motif)
                    if e.fatale:
                        return
        except B.Panne as e:
            self.noter("panne", boite=boite.nom, motif=e.motif)
        finally:
            B.fermer(conn)

    def _dossier(self, conn: Any, boite: R.Boite, dossier: str) -> None:
        uidvalidity, uidnext = B.examiner(conn, dossier)
        if self.releve:
            self._suivre(conn, boite, dossier, uidvalidity, uidnext)
        else:
            self._fenetre(conn, boite, dossier, uidvalidity)

    def _dans_fenetre(self, conn: Any, uids: list[int]) -> list[B.Brut]:
        """Les mails dont la date (en-tête Date, sinon date interne) tombe dans la fenêtre."""
        gardes = []
        for uid, brut in sorted(B.entetes(conn, uids).items()):
            try:
                date = M.lire_entete(brut.entete, brut.interne).date
            except Exception:  # noqa: BLE001 (un en-tête illisible se juge plus loin)
                date = brut.interne
            if date is None or date >= self.m.debut:
                gardes.append(brut)
        return gardes

    # ------------------------------------------------------------ la relève

    def _suivre(
        self, conn: Any, boite: R.Boite, dossier: str, uv: int, uidnext: int | None
    ) -> None:
        cle_d = boite.nom + SEPARATEUR + dossier
        connu = self.d["dossiers"].get(cle_d)
        file: list[tuple[int, bool, B.Brut | None]]
        if not isinstance(connu, dict) or connu.get("uidvalidity") != uv:
            candidats = B.chercher_depuis(conn, self.m.debut)
            curseur = max([(uidnext or 1) - 1, *candidats], default=0)
            file = [(b.uid, True, b) for b in self._dans_fenetre(conn, candidats)]
        else:
            curseur = int(connu.get("curseur", 0))
            attente = sorted({int(u) for u in connu.get("attente", [])})
            neufs = [u for u in B.chercher_apres(conn, curseur) if u not in attente]
            file = [(u, True, None) for u in attente] + [
                (u, False, None) for u in neufs
            ]
        gardes, compte, rang = [], 0, 0
        plafond = self.m.poste.plafond_passage
        while rang < len(file) and compte < plafond:
            lot = file[rang : rang + B.LOT]
            manquants = [u for u, _, b in lot if b is None]
            lus = B.entetes(conn, manquants) if manquants else {}
            for uid, en_attente, brut in lot:
                if compte >= plafond:
                    break
                rang += 1
                brut = brut or lus.get(uid)
                if brut is not None:
                    garder, fait = self._mail(conn, (boite, dossier, uv, uid), brut)
                    compte += fait
                    if garder:
                        gardes.append(uid)
                if not en_attente:
                    curseur = max(curseur, uid)
        gardes += [u for u, en_attente, _ in file[rang:] if en_attente]
        self.d["dossiers"][cle_d] = {
            "uidvalidity": uv,
            "curseur": curseur,
            "attente": sorted(set(gardes)),
        }
        self.sauver()

    def _mail(self, conn: Any, lieu: Lieu, brut: B.Brut) -> tuple[bool, int]:
        """(garder en attente, compté au plafond) pour un mail examiné."""
        boite, dossier, uv, uid = lieu
        try:
            entete = M.lire_entete(brut.entete, brut.interne)
        except Exception:  # noqa: BLE001 (un mail illisible est dit, jamais tu)
            self._illisible(lieu)
            return False, 0
        ident = M.identifiant(boite.nom, entete.message_id, dossier, uv, uid)
        if ident in self.d["consommes"]:
            return False, 0
        if ident in self.traites:
            return True, 0
        self.traites.add(ident)
        expediteur = M.surveille(entete.adresse, self.m.poste.expediteurs)
        if expediteur is not None:
            return not self._router(conn, lieu, ident, entete, expediteur), 1
        return self._reste(conn, lieu, ident, entete)

    def _illisible(self, lieu: Lieu) -> None:
        boite, dossier, _, uid = lieu
        self.noter("illisible", boite=boite.nom, dossier=B.lisible(dossier), uid=uid)

    def _reste(
        self, conn: Any, lieu: Lieu, ident: str, entete: M.Entete
    ) -> tuple[bool, int]:
        boite, dossier, _, uid = lieu
        suivi = self.d["courriers"].get(ident) or {}
        fois = int(suivi.get("presentations", 0))
        lieu_lisible = {"boite": boite.nom, "dossier": B.lisible(dossier)}
        if fois:
            if suivi.get("confirme") is True:
                self.consommer(ident)
                return False, 0
            if fois >= self.m.poste.reveils_max:
                self.noter(
                    "abandon",
                    ident=ident,
                    objet=entete.objet,
                    presentations=fois,
                    **lieu_lisible,
                )
                self.consommer(ident)
                return False, 0
        octets = B.message(conn, uid)
        if octets is None:
            return False, 0
        try:
            contenu = M.lire_contenu(octets)
        except Exception:  # noqa: BLE001
            self._illisible(lieu)
            self.consommer(ident)
            return False, 0
        self.presentes.append(
            S.Presentation(
                cle=M.cle(ident),
                date=entete.date,
                adresse=entete.adresse,
                objet=entete.objet,
                pieces=tuple(nom for nom, _ in contenu.pieces),
                texte=contenu.texte,
                **lieu_lisible,
            )
        )
        self._presentations[ident] = {
            **{k: v for k, v in suivi.items() if k != "confirme"},
            "sorte": "reste",
            "objet": entete.objet,
            "presentations": fois + 1,
            "presente_a": self.m.maintenant,
            "vu_a": self.m.maintenant,
            **lieu_lisible,
        }
        return True, 1

    def _juger(self) -> None:
        """Juge chaque présentation pas encore jugée : réussie si le dernier passage noté de la
        routine a fini après elle, en `ok`, et qu'aucune relève n'a passé son tour depuis."""
        statut, quand = self._dernier_passage()
        sautee = E.lire_sautee(self.m.etat)
        for suivi in self.d["courriers"].values():
            if suivi.get("sorte") != "reste" or "confirme" in suivi:
                continue
            if "presente_a" not in suivi:
                continue
            presente_a = float(suivi["presente_a"])
            apres = quand is not None and quand > presente_a
            sans_saut = sautee is None or sautee <= presente_a
            suivi["confirme"] = apres and sans_saut and statut == STATUT_REUSSI

    def _dernier_passage(self) -> tuple[str | None, float | None]:
        """(last_status, last_run_at) de la routine dont le script est ce script, dans
        `<foyer>/cron/jobs.json` ; (None, None) si rien ne se lit."""
        chemin = self.m.foyer / "cron" / "jobs.json"
        try:
            donnees = json.loads(chemin.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None, None
        jobs = donnees.get("jobs", []) if isinstance(donnees, dict) else donnees
        if isinstance(jobs, dict):
            jobs = list(jobs.values())
        scripts = self.m.foyer / "scripts"
        meilleur: tuple[str | None, float | None] = (None, None)
        for job in jobs if isinstance(jobs, list) else []:
            if not isinstance(job, dict) or not isinstance(job.get("script"), str):
                continue
            brut = Path(job["script"]).expanduser()
            vise = brut if brut.is_absolute() else scripts / brut
            try:
                if vise.resolve() != self.m.script:
                    continue
                quand = datetime.fromisoformat(str(job.get("last_run_at"))).timestamp()
            except (OSError, ValueError, TypeError):
                continue
            if meilleur[1] is None or quand > meilleur[1]:
                meilleur = (job.get("last_status"), quand)
        return meilleur

    # ------------------------------------------------------------ le routage d'un mail surveillé

    def _pieces(
        self, ident: str, contenu: M.Contenu
    ) -> tuple[list[tuple[str, Path]], list[str], str | None]:
        """(nom, fichier) de chaque pièce à joindre, sous l'état ; les pièces trop grandes ; le
        nom de la pièce du texte entier, s'il dépasse `texte_entier_max`."""
        dossier = E.pieces(self.m.etat, ident)
        fichiers, trop = [], []
        for nom, octets in contenu.pieces:
            if len(octets) > C.PIECE_MAX:
                trop.append(nom)
                continue
            fichiers.append((nom, self._poser(dossier, nom, octets)))
        nom_texte = None
        if len(contenu.texte) > self.m.poste.texte_entier_max:
            nom_texte = M.unique(C.TEXTE_ENTIER, {n for n, _ in contenu.pieces})
            texte = self.m.propre(contenu.texte).encode("utf-8")
            fichiers.append((nom_texte, self._poser(dossier, nom_texte, texte)))
        return fichiers, trop, nom_texte

    @staticmethod
    def _poser(dossier: Path, nom: str, octets: bytes) -> Path:
        """Le fichier de la pièce, sous l'état : un nom nu, jamais un chemin."""
        if not nom or nom in (".", "..") or "/" in nom or "\\" in nom:
            raise ValueError("nom de pièce hors de l'état")
        chemin = dossier / nom
        if not chemin.is_file():
            E.ecrire_prive(chemin, octets)
        return chemin

    def _router(
        self,
        conn: Any,
        lieu: Lieu,
        ident: str,
        entete: M.Entete,
        expediteur: R.Expediteur,
    ) -> bool:
        """La carte et ses pièces ; vrai si le mail est consommé."""
        boite, dossier, _, uid = lieu
        octets = B.message(conn, uid)
        if octets is None:
            return False
        try:
            contenu = M.lire_contenu(octets)
        except Exception:  # noqa: BLE001
            self._illisible(lieu)
            self.consommer(ident)
            return True
        general = expediteur.general
        suivi = {
            **(self.d["courriers"].get(ident) or {}),
            "sorte": "surveille",
            "objet": entete.objet,
            "general": general,
            "vu_a": self.m.maintenant,
        }
        self.d["courriers"][ident] = suivi
        fichiers, trop, nom_texte = self._pieces(ident, contenu)
        carte = suivi.get("carte")
        deja: set[str] = set(suivi.get("pieces", []))
        if not carte:
            carte = self._creer(lieu, ident, entete, general, contenu, trop, nom_texte)
            if carte is None:
                return False
            suivi.update(carte=carte, pieces=[])
            self.noter("carte", ident=ident, objet=entete.objet, general=general)
            self.sauver()
        elif any(nom not in deja for nom, _ in fichiers):
            lues = self.m.tableau.pieces(carte)
            if lues is not None:
                deja |= lues & {nom for nom, _ in fichiers}
        manquent = []
        for nom, chemin in fichiers:
            if nom in deja:
                continue
            if self.m.tableau.joindre(carte, chemin, nom):
                deja.add(nom)
                suivi["pieces"] = sorted(deja)
                self.sauver()
            else:
                manquent.append(nom)
        if manquent:
            self.noter(
                "piece",
                ident=ident,
                objet=entete.objet,
                general=general,
                pieces=manquent,
            )
            return False
        self.consommer(ident)
        return True

    def _creer(
        self,
        lieu: Lieu,
        ident: str,
        entete: M.Entete,
        general: str,
        contenu: M.Contenu,
        trop: list[str],
        nom_texte: str | None,
    ) -> str | None:
        boite, dossier, _, _ = lieu
        texte = C.corps(
            identifiant=ident,
            date=S.instant(entete.date),
            adresse=entete.adresse,
            boite=boite.nom,
            dossier=B.lisible(dossier),
            objet=entete.objet,
            pieces=[nom for nom, _ in contenu.pieces],
            texte=contenu.texte,
            maximum=self.m.poste.texte_entier_max,
            trop_grandes=trop,
            nom_texte=nom_texte or C.TEXTE_ENTIER,
        )
        fichier = self.m.etat / E.CORPS / f"{ident}.txt"
        E.ecrire_prive(fichier, self.m.propre(texte).encode("utf-8"))
        try:
            assigne = R.assigne(self.m.reglages, general, self.m.essai)
            carte = self.m.tableau.creer(
                C.titre(self.m.propre(entete.objet)), fichier, assigne, M.cle(ident)
            )
        finally:
            fichier.unlink(missing_ok=True)
        if carte is None:
            self.noter(
                "echec",
                ident=ident,
                objet=entete.objet,
                general=general,
                motif="création refusée, reprise au passage suivant",
            )
            self.sauver()
        return carte

    # ------------------------------------------------------------ le compte rendu

    def _fenetre(self, conn: Any, boite: R.Boite, dossier: str, uv: int) -> None:
        candidats = B.chercher_depuis(conn, self.m.debut)
        for brut in self._dans_fenetre(conn, candidats):
            lieu = (boite, dossier, uv, brut.uid)
            try:
                entete = M.lire_entete(brut.entete, brut.interne)
            except Exception:  # noqa: BLE001
                continue
            ident = M.identifiant(boite.nom, entete.message_id, dossier, uv, brut.uid)
            if ident in self.d["consommes"] or ident in self.traites:
                continue
            expediteur = M.surveille(entete.adresse, self.m.poste.expediteurs)
            if expediteur is None:
                continue
            self.traites.add(ident)
            if not self._router(conn, lieu, ident, entete, expediteur):
                self._remettre(boite, dossier, uv, brut.uid)

    def _remettre(self, boite: R.Boite, dossier: str, uv: int, uid: int) -> None:
        """Un mail que le compte rendu n'a pas fini revient à la relève, en attente."""
        connu = self.d["dossiers"].get(boite.nom + SEPARATEUR + dossier)
        if not isinstance(connu, dict) or connu.get("uidvalidity") != uv:
            return
        attente = {int(u) for u in connu.get("attente", [])}
        if uid <= int(connu.get("curseur", 0)) and uid not in attente:
            connu["attente"] = sorted(attente | {uid})

    def rendre_compte(self) -> str:
        """Le compte rendu du journal depuis le précédent ; le journal est vidé."""
        texte = S.compte_rendu(
            self.d["journal"], self.d.get("dernier_compte_rendu"), self.m.propre
        )
        self.d["journal"] = []
        if texte:
            self.d["dernier_compte_rendu"] = self.m.maintenant
        self.sauver()
        return texte
