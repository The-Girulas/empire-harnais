"""Le terminal d'un général, posé par la relève dans `config.yaml` (paquet I, I-12, I-13 ; R20).

`generaux.<profil>.terminal` (empire.yaml) est une table de clés du terminal de Hermes v0.22.5. La
relève l'écrit elle-même sous `terminal:` du `config.yaml` du profil, à l'étape 3, par une écriture
jugée par le garde : jamais par `config set`, que Hermes recopierait dans le `.env`
(hermes_cli/config.py:3510-3513), et jamais dans un `.env`, qu'elle n'ouvre pas. Sur un profil
d'essai, la table lue est celle du profil relevé. Les autres clés de `config.yaml` restent, et une
clé de `terminal:` déjà là que la table ne nomme pas reste aussi. Le retour arrière restaure
`config.yaml` comme le reste.

Pourquoi `config.yaml` suffit : la politique du terminal d'un profil se bâtit du défaut, puis du
`.env`, puis de `config.yaml`, qui l'emporte (tools/terminal_scope.py:114-179).

Les refus, une ligne par motif, toutes préfixées par la clé :
- une table qui n'en est pas une ; une clé inconnue de Hermes (`TERMINAL_CONFIG_ENV_MAP`,
  hermes_cli/config.py:2124-2136, et `DEFAULT_CONFIG["terminal"]`, config_defaults.py:297-390) ;
- une valeur à forme de secret (clé à forme de secret sous la table, ou valeur qui répond à
  `secrets.motifs`), sauf une référence ${VAR} ; jamais la valeur n'est recopiée ;
- tout montage Docker dont l'hôte est `chemins.personnel`, `chemins.banc_cache` ou
  `chemins.hermes`, un chemin dessous ou un ancêtre, lien symbolique résolu (pendant compris), en
  lecture comme en écriture : le registre personnel et la partie cachée du banc ne sont pas
  lisibles par les généraux (R20), et la racine de Hermes, sa config et ses profils ne se
  montent dans aucun conteneur (bloquant 4 du Contrôleur de l'intégration de la vague 2 ; la
  config de Hermes ne s'écrit que par une relève, décision du 18/11). Les voies jugées, toutes
  relues dans le code installé de Hermes v0.22.5 :
  - `docker_volumes` (tools/environments/docker.py:864-874) ;
  - `docker_extra_args`, passés tels quels à `docker run` (docker.py:744-748, :808-812), lus
    comme la CLI de Docker les lit (pflag) : `-vVALEUR`, `-v=VALEUR`, `-tvVALEUR`, `-v VALEUR`,
    `--volume[=]`, `--mount[=]` en CSV (`source`, `src`, `volume-opt=device=`, clés sans casse),
    `--volumes-from` ; une option courte inconnue de `docker run` est un doute ;
  - `cwd` avec `docker_mount_cwd_to_workspace`, monté sur /workspace (tools/terminal_tool.py:744-758,
    docker.py:878-927) ; sans `cwd` relayé (absent, « . », « auto », « cwd » :
    hermes_cli/config.py:2143-2145), Hermes monte le dossier du processus : un doute ;
  - `sandbox_dir`, sous lequel `container_persistent` monte /root et /workspace
    (tools/environments/base.py:187-193, docker.py:907-918) ;
  - `docker_shared_container_key`, qui reprend le conteneur et les montages de son premier
    créateur (docker.py:764-767, tools/terminal_tool.py:529-533) : un doute.
  Le doute refuse : une variable, un chemin relatif, une table illisible ;
- pour le Contrôleur (`profils.controleur`, son essai compris), tout montage d'hôte en écriture
  (arbitrage 4 de l'intégration de la vague 2 ; décision du 18/11, « lecture seule sur les
  pièces ») : un volume ou un `-v` sans `ro`, un `--mount` sans `readonly`, un volume nommé, le
  `cwd` monté sur /workspace (sauf drapeau faux posé par la table), et `container_persistent` qui
  n'est pas posé faux (vrai par défaut, hermes_cli/config_defaults.py:364 ; il monte deux
  dossiers de l'hôte en écriture, docker.py:907-918). Ses outils de fichier tournent dans le
  conteneur (tools/file_tools.py:270-372) : ils ne voient que ces montages.

La création (creation/plan.py) juge et pose la même table par `refus_table` et
`config_profil.avec_terminal` (arbitrage 3).
"""

from __future__ import annotations

import csv
import os
import re
from typing import Any

from empire_harnais import chemins, config
from empire_harnais.garde.reglages import normaliser_profil
from empire_harnais.releve import config_profil, secrets_reglages, secrets_unis
from empire_harnais.releve.operations import (
    Contexte,
    Echec,
    Operation,
    ecriture,
    poser_fichier,
)

# Les clés du terminal que Hermes lit : `TERMINAL_CONFIG_ENV_MAP` (hermes_cli/config.py:2124-2136)
# et `DEFAULT_CONFIG["terminal"]` (hermes_cli/config_defaults.py:297-390), relues dans le code
# installé de Hermes v0.22.5.
CLES_DU_TERMINAL = frozenset(
    {
        "backend", "modal_mode", "degraded_mode", "cwd", "temp_dir", "font_family", "timeout",
        "lifetime_seconds", "daemon_term_grace_seconds", "oneshot_completion_wait_seconds",
        "process_wait_auto_notify", "env_passthrough", "client_env_passthrough",
        "sync_back_max_bytes", "home_mode", "shell_init_files", "auto_source_bashrc",
        "docker_image", "docker_forward_env", "docker_env", "modal_image", "daytona_image",
        "vercel_runtime", "vercel_image", "ssh_host", "ssh_user", "ssh_port", "ssh_key",
        "container_cpu", "container_memory", "container_disk", "container_persistent",
        "docker_volumes", "docker_mount_cwd_to_workspace", "docker_network", "docker_extra_args",
        "docker_shm_size", "docker_run_as_host_user", "docker_snap_compat",
        "docker_persist_across_processes", "docker_shared_container_key", "docker_orphan_reaper",
        "sandbox_dir", "persistent_shell",
    }
)  # fmt: skip
ZONES = (
    ("chemins.personnel", "le registre personnel"),
    ("chemins.banc_cache", "la partie cachée du banc"),
    ("chemins.hermes", "la racine de Hermes"),
)
CLE_CONTROLEUR = "profils.controleur"
# Les options courtes de `docker run` (docker run --help) : celles qui prennent une valeur, puis
# les drapeaux. pflag lit `-tvVALEUR`, `-v=VALEUR` et `-v VALEUR`.
_COURTES_A_VALEUR = frozenset("acehlmpuvw")
_COURTES_DRAPEAUX = frozenset("dPitq")
_LONGUES_MONTAGE = frozenset({"--volume", "--mount", "--volumes-from"})
# Le vrai de Hermes pour un drapeau du terminal (tools/terminal_tool_config.py:246-248).
_VRAI_HERMES = frozenset({"true", "1", "yes"})
# Les `cwd` que Hermes ne relaie pas : il prend alors le dossier du processus.
_CWD_NON_RELAYE = frozenset({"", ".", "auto", "cwd"})
_DOUTE_VARIABLE = "une variable, cible inconnue"
_DOUTE_RELATIF = "un chemin relatif, posé sur le dossier du processus de Hermes"


class _Doute(str):
    """La raison d'un doute : la cible du montage est inconnue, le doute refuse."""


# Un montage : (champ, quoi, hôte développé ou doute).
Montage = tuple[str, str, "str | _Doute"]


def cle_de(nom: str) -> str:
    return f"generaux.{nom}.terminal"


def cle_du_general(ctx: Contexte) -> str:
    return cle_de(ctx.nom_origine)


def table_de(empire: dict[str, Any], nom: str) -> Any:
    """La valeur de `generaux.<nom>.terminal`, `None` si elle n'est pas posée."""
    generaux = config.valeur(empire, "generaux", None)
    entree = generaux.get(nom) if isinstance(generaux, dict) else None
    return entree.get("terminal") if isinstance(entree, dict) else None


def table_posee(ctx: Contexte) -> Any:
    """La valeur de `generaux.<profil relevé>.terminal`, `None` si elle n'est pas posée."""
    return table_de(ctx.empire, ctx.nom_origine)


def lecture_seule_exigee(empire: dict[str, Any], nom: str) -> bool:
    """Le profil relevé ou créé est celui de `profils.controleur` (arbitrage 4)."""
    controleur = config.valeur(empire, CLE_CONTROLEUR, None)
    if not isinstance(controleur, str) or not controleur.strip():
        return False
    return normaliser_profil(controleur) == normaliser_profil(nom)


# ---------------------------------------------------------------- les refus


def _noeuds_secrets(
    table: dict[str, Any], regles: secrets_unis.Regles, motifs: list[re.Pattern[str]]
) -> list[str]:
    """Les clés de la table dont une valeur a forme de secret : un nom sous la clé qui en a la
    forme, ou une chaîne qui répond à `secrets.motifs`. Une référence ${VAR} passe."""
    trouves: list[str] = []
    for cle, valeur in table.items():
        for chemin, nom, v in secrets_unis.noeuds(str(cle), str(cle), valeur):
            if (
                not isinstance(v, str)
                or not v.strip()
                or secrets_reglages.est_reference(v)
            ):
                continue
            nom_secret = chemin != str(cle) and secrets_unis.cle_secrete(
                chemin, nom, regles
            )
            if nom_secret or any(m.search(v) for m in motifs):
                trouves.append(str(cle))
                break
    return trouves


def _motifs_de_valeur(empire: dict[str, Any]) -> list[re.Pattern[str]]:
    brut = config.valeur(empire, "secrets.motifs", config.du_socle("secrets.motifs"))
    sortie = []
    for motif in brut or []:
        try:
            sortie.append(re.compile(str(motif)))
        except re.error:
            continue
    return sortie


def _chemin(texte: str, *, nom_permis: bool) -> str | _Doute | None:
    """Le chemin d'hôte développé d'un texte ; `None` pour un nom de volume (sans chemin) quand
    `nom_permis`, sinon un texte relatif est un doute, comme une variable."""
    texte = texte.strip()
    if not texte:
        return None
    if "$" in texte:
        return _Doute(_DOUTE_VARIABLE)
    if nom_permis and not texte.startswith(("/", "~", ".")):
        return None
    developpe = os.path.expanduser(texte)
    if not os.path.isabs(developpe):
        return _Doute(_DOUTE_RELATIF)
    return developpe


def _hote_de_spec(spec: str) -> str | _Doute | None:
    """L'hôte d'une spécification `hôte:conteneur[:mode]` ; `None` pour un volume nommé ou un
    volume anonyme (sans « : », le seul chemin est celui du conteneur)."""
    if ":" not in spec:
        return None
    return _chemin(spec.split(":", 1)[0], nom_permis=True)


def _zones(empire: dict[str, Any]) -> list[tuple[str, str]]:
    zones = []
    for cle, nom in ZONES:
        valeur = config.valeur(empire, cle, config.du_socle(cle))
        zones.append((os.path.expanduser(str(valeur)), nom))
    return zones


def _zones_montees(hote: str, zones: list[tuple[str, str]]) -> list[str]:
    """Les zones dont `hote` est la place, un chemin dessous ou un ancêtre : sur le volume réel,
    et une seconde fois liens résolus (un lien pendant compris)."""
    hotes = {hote, os.path.realpath(hote)}
    touchees = []
    for zone, nom in zones:
        places = {zone, os.path.realpath(zone)}
        if any(
            chemins.sous(h, z, si_doute=True) or chemins.sous(z, h, si_doute=True)
            for h in hotes
            for z in places
        ):
            touchees.append(nom)
    return touchees


def _options_de_montage(textes: list[str]) -> list[tuple[str, str | None]]:
    """(option, valeur) de chaque option de `docker run` qui monte, lue comme pflag la lit ;
    une option courte inconnue rend (option, None) : un doute."""
    sortie: list[tuple[str, str | None]] = []
    i = 0
    while i < len(textes):
        texte = textes[i]
        i += 1
        if texte.startswith("--"):
            nom, egal, valeur = texte.partition("=")
            if nom not in _LONGUES_MONTAGE:
                continue
            if not egal and i < len(textes):
                valeur = textes[i]
                i += 1
            sortie.append((nom, valeur))
            continue
        reste = texte[1:] if texte.startswith("-") else ""
        while reste:
            lettre, reste = reste[0], reste[1:]
            if lettre in _COURTES_DRAPEAUX:
                continue
            if lettre not in _COURTES_A_VALEUR:
                sortie.append((f"-{lettre}", None))
                break
            if reste.startswith("="):
                valeur = reste[1:]
            elif reste:
                valeur = reste
            elif i < len(textes):
                valeur = textes[i]
                i += 1
            else:
                valeur = ""
            if lettre == "v":
                sortie.append(("-v", valeur))
            break
    return sortie


def _hotes_de_mount(valeur: str) -> list[str | _Doute]:
    """Les hôtes d'un `--mount` en CSV : `source`, `src`, `volume-opt=device=`, clés sans casse."""
    try:
        champs = next(csv.reader([valeur]), [])
    except csv.Error:
        return [_Doute("un --mount illisible en CSV")]
    hotes: list[str | _Doute] = []
    for champ in champs:
        cle, _, val = champ.partition("=")
        cle = cle.strip().lower()
        if cle == "volume-opt":
            sous_cle, _, val = val.partition("=")
            cle = "device" if sous_cle.strip().lower() == "device" else ""
        if cle in {"source", "src", "device"}:
            hote = _chemin(val, nom_permis=True)
            if hote is not None:
                hotes.append(hote)
    return hotes


def _montages_extra(extra: Any) -> list[Montage]:
    champ = "docker_extra_args"
    if extra is None:
        return []
    if not isinstance(extra, list):
        return [(champ, "la valeur", _Doute("une liste de textes est attendue"))]
    textes = [a for a in extra if isinstance(a, str)]  # Hermes ignore les autres
    montages: list[Montage] = []
    for rang, (option, valeur) in enumerate(_options_de_montage(textes), start=1):
        quoi = f"l'option {rang} ({option})"
        if valeur is None:
            montages.append(
                (champ, quoi, _Doute("option courte inconnue de docker run"))
            )
        elif option == "--volumes-from":
            doute = _Doute(
                "les volumes d'un autre conteneur, que la préparation ne voit pas"
            )
            montages.append((champ, quoi, doute))
        elif option == "--mount":
            montages += [(champ, quoi, h) for h in _hotes_de_mount(valeur)]
        elif (hote := _hote_de_spec(valeur)) is not None:
            montages.append((champ, quoi, hote))
    return montages


def _montages_cwd(table: dict[str, Any]) -> list[Montage]:
    """Le `cwd` monté sur /workspace. Le drapeau peut venir d'ailleurs que de la table : un `cwd`
    dans une zone est refusé sans lui ; seul un drapeau faux posé par la table lève le doute."""
    cle_drapeau = "docker_mount_cwd_to_workspace"
    drapeau = str(table.get(cle_drapeau)).strip().lower() in _VRAI_HERMES
    faux_pose = cle_drapeau in table and not drapeau
    cwd = table.get("cwd")
    if cwd is not None and str(cwd).strip() not in _CWD_NON_RELAYE:
        hote = _chemin(str(cwd), nom_permis=False)
        if hote is None or (isinstance(hote, _Doute) and faux_pose):
            return []
        return [("cwd", "le dossier de travail", hote)]
    if drapeau:
        doute = _Doute(
            "cwd absent ou non relayé (« . », « auto », « cwd ») : Hermes monte le dossier "
            "du processus"
        )
        return [(cle_drapeau, "le dossier monté sur /workspace", doute)]
    return []


def _montages(table: dict[str, Any]) -> tuple[list[str], list[Montage]]:
    """Les formes illisibles, puis tous les montages que la table demande à Hermes."""
    illisibles: list[str] = []
    volumes = table.get("docker_volumes")
    if volumes is not None and (
        not isinstance(volumes, list) or not all(isinstance(v, str) for v in volumes)
    ):
        illisibles.append(
            "docker_volumes : une liste de textes « hôte:conteneur[:mode] » attendue"
        )
        volumes = []
    montages: list[Montage] = []
    for rang, spec in enumerate(volumes or [], start=1):
        if (hote := _hote_de_spec(spec)) is not None:
            montages.append(("docker_volumes", f"le volume {rang}", hote))
    montages += _montages_extra(table.get("docker_extra_args"))
    montages += _montages_cwd(table)
    bac = table.get("sandbox_dir")
    if bac is not None and (hote := _chemin(str(bac), nom_permis=False)) is not None:
        montages.append(("sandbox_dir", "le dossier des bacs persistants", hote))
    partage = table.get("docker_shared_container_key")
    if partage is not None and str(partage).strip():
        doute = _Doute(
            "le conteneur partagé garde les montages de son premier créateur"
        )
        montages.append(("docker_shared_container_key", "la clé", doute))
    return illisibles, montages


def _refus_volumes(
    cle: str, table: dict[str, Any], zones: list[tuple[str, str]]
) -> list[str]:
    illisibles, montages = _montages(table)
    refus = [f"{cle} : {x}" for x in illisibles]
    tous = ", ".join(nom for _, nom in zones)
    for champ, quoi, hote in montages:
        if isinstance(hote, _Doute):
            refus.append(
                f"{cle} : {champ} : {quoi} : {hote} ; le doute refuse, la cible pourrait "
                f"être {tous} (R20)"
            )
            continue
        for nom in _zones_montees(hote, zones):
            refus.append(
                f"{cle} : {champ} : {quoi} monte {nom} (l'hôte est la zone, dessous ou un "
                "ancêtre, liens résolus) ; les généraux ne la lisent pas (R20)"
            )
    return refus


# ---------------------------------------------------------------- la lecture seule (arbitrage 4)

_MOTIF_LECTURE_SEULE = (
    "monté en écriture ; le Contrôleur (profils.controleur) ne monte ses pièces qu'en lecture "
    "seule (décision du 18/11)"
)


def _spec_en_lecture(spec: str) -> bool:
    """`hôte:conteneur:ro` (ou `ro,z`, `readonly`) : le troisième champ porte `ro`."""
    parties = spec.split(":")
    options = parties[2].split(",") if len(parties) >= 3 else []
    return any(o.strip().lower() in {"ro", "readonly"} for o in options)


def _mount_en_lecture(valeur: str) -> bool:
    """Un `--mount` en CSV : `readonly` ou `ro`, sans valeur ou vrai ; un tmpfs ne monte rien de
    l'hôte."""
    try:
        champs = next(csv.reader([valeur]), [])
    except csv.Error:
        return False
    lu: dict[str, str | None] = {}
    for champ in champs:
        cle, egal, val = champ.partition("=")
        lu[cle.strip().lower()] = val.strip().lower() if egal else None
    if lu.get("type") == "tmpfs":
        return True
    for cle in ("readonly", "ro"):
        if cle in lu:
            return lu[cle] is None or lu[cle] in {"true", "1"}
    return False


def _ecritures_extra(extra: Any) -> list[str]:
    if not isinstance(extra, list):
        return []
    textes = [a for a in extra if isinstance(a, str)]
    trouves = []
    for rang, (option, valeur) in enumerate(_options_de_montage(textes), start=1):
        if valeur is None or option == "--volumes-from":
            continue  # déjà refusés pour tout général (un doute)
        if option == "--mount":
            en_lecture = _mount_en_lecture(valeur)
        else:
            en_lecture = ":" not in valeur or _spec_en_lecture(valeur)
        if not en_lecture:
            trouves.append(f"docker_extra_args : l'option {rang} ({option})")
    return trouves


def _refus_lecture_seule(cle: str, table: dict[str, Any]) -> list[str]:
    """Pour le Contrôleur : chaque montage d'hôte en écriture que la table demande à Hermes."""
    trouves: list[str] = []
    volumes = table.get("docker_volumes")
    for rang, spec in enumerate(volumes if isinstance(volumes, list) else [], start=1):
        if isinstance(spec, str) and ":" in spec and not _spec_en_lecture(spec):
            trouves.append(f"docker_volumes : le volume {rang}")
    trouves += _ecritures_extra(table.get("docker_extra_args"))
    drapeau_cle = "docker_mount_cwd_to_workspace"
    drapeau = str(table.get(drapeau_cle)).strip().lower() in _VRAI_HERMES
    faux_pose = drapeau_cle in table and not drapeau
    cwd = table.get("cwd")
    relaye = cwd is not None and str(cwd).strip() not in _CWD_NON_RELAYE
    if drapeau or (relaye and not faux_pose):
        trouves.append("cwd : le dossier de travail sur /workspace")
    persistant = table.get("container_persistent")
    if "container_persistent" not in table or (
        str(persistant).strip().lower() in _VRAI_HERMES
    ):
        trouves.append(
            "container_persistent : non posé faux (vrai par défaut, "
            "hermes_cli/config_defaults.py:364), /root et /workspace sur l'hôte"
        )
    return [f"{cle} : {x} : {_MOTIF_LECTURE_SEULE}" for x in trouves]


# ---------------------------------------------------------------- les refus, l'ensemble


def refus_table(
    nom: str,
    table: Any,
    empire: dict[str, Any],
    regles: secrets_unis.Regles,
    profil: str = "",
) -> list[str]:
    """Les motifs de refus de `generaux.<nom>.terminal` ; vide si elle n'est pas posée ou si elle
    est saine. `nom` est le général dont la table se lit ; `profil`, le profil qui la reçoit (son
    essai, ou lui-même). Partagé par la relève et par la création."""
    if table is None:
        return []
    cle = cle_de(nom)
    if not isinstance(table, dict):
        return [f"{cle} : une table de clés du terminal de Hermes est attendue"]
    manques = [
        f"{cle} : clé inconnue du terminal de Hermes : {c}"
        for c in table
        if str(c) not in CLES_DU_TERMINAL
    ]
    manques += [
        f"{cle} : {c} : valeur à forme de secret, jamais recopiée ; une référence ${{VAR}} "
        "ou le .env du profil, geste du pilote"
        for c in _noeuds_secrets(table, regles, _motifs_de_valeur(empire))
    ]
    manques += _refus_volumes(cle, table, _zones(empire))
    if lecture_seule_exigee(empire, nom) or lecture_seule_exigee(empire, profil or nom):
        manques += _refus_lecture_seule(cle, table)
    return manques


def refus(ctx: Contexte) -> list[str]:
    """Les motifs de refus de la table posée ; vide si elle n'est pas posée ou si elle est saine."""
    return refus_table(
        ctx.nom_origine,
        table_posee(ctx),
        ctx.empire,
        ctx.R.regles_secrets,
        getattr(ctx, "profil", ""),
    )


# ---------------------------------------------------------------- la pose


def _fusionner(existant: bytes | None, table: dict[str, Any]) -> bytes:
    """Le `config.yaml` d'avant, avec `terminal:` fusionné : les clés de la table l'emportent, les
    autres clés (du terminal et du fichier) restent."""
    try:
        donnees = config_profil.charger(existant)
    except config_profil.ConfigIllisible as e:
        raise Echec(str(e)) from None
    return config_profil.octets(config_profil.avec_terminal(donnees, table))


def operations(ctx: Contexte) -> list[Operation]:
    """L'opération de l'étape 3 qui pose la table sous `terminal:` de `config.yaml`."""
    table = table_posee(ctx)
    if not isinstance(table, dict) or not table or refus(ctx):
        return []
    cible = ctx.dossier_profil / "config.yaml"

    def faire() -> str:
        try:
            existant = cible.read_bytes()
            mode = cible.stat().st_mode & 0o777
        except FileNotFoundError:
            existant, mode = None, 0o600
        poser_fichier(ctx, cible, _fusionner(existant, table), mode)
        return f"{len(table)} clé(s) sous terminal"

    titre = (
        f"config.yaml de {ctx.profil} : terminal ({', '.join(map(str, table))}) posé "
        f"depuis {cle_du_general(ctx)}, jamais par config set ni dans un .env"
    )
    return [Operation(3, "reglages", titre, (ecriture(cible),), faire)]
