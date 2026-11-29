"""Le jugement de chaque site des plugins de l'Empire (X49, R49), lu dans leur code le 30/10.

Clé d'un site (pulse/src_plugins.py, `sites`) : `crochet:<nom>`, `plateforme`, ou
`<fichier>:<fonction>` pour un fil ou une tâche. Les lignes citées sont celles du code installé
sous `~/.hermes/plugins/<dossier>/` ; le paquet mnemosyne est celui de l'environnement de la
passerelle (`~/.hermes/installs/686b8811e75071cf/environments/12572af72812413a8208058d5928c489/`,
`site-packages/mnemosyne/`). Un site absent d'ici sort « inconnu » au catalogue.
"""

from __future__ import annotations

from typing import Any

SOMMEIL_MODELE = (
    "beam.sleep (paquet mnemosyne, core/beam.py:8264) appelle summarize_memories si "
    "llm_available() (:8426, :8439), puis la proposition de mise à jour du modèle de l'utilisateur "
    "(:8474-8484 ; core/model_refresh.py:175, défaut actif :40). Un modèle n'est appelé que par "
    "trois voies : le modèle auxiliaire de Hermes si MNEMOSYNE_LLM_ENABLED (défaut vrai, "
    "core/local_llm.py:23) et MNEMOSYNE_HOST_LLM_ENABLED (défaut faux, :54) valent vrai et qu'un "
    "backend est enregistré (:291-295, :320) ; une API distante si MNEMOSYNE_LLM_BASE_URL est posée "
    "(:36, :559-560, :622) ; un modèle local GGUF (:629), mais ni llama_cpp ni ctransformers n'est "
    "dans l'environnement de la passerelle (find, 30/10). Sinon, un repli sans modèle (AAAK, "
    "core/beam.py:8463). Ces variables se lisent dans l'environnement de la passerelle, à l'import "
    "(local_llm.py:23, 36, 54), pas dans ~/.hermes/mnemosyne/config.yaml ; Pulse ne lit pas cet "
    "environnement, et son .env ne se lit pas (règle commune 3) : appel de modèle non établi"
)

_CROCHET = {
    "court": "crochet-pre_tool_call",
    "cadence": "à chaque appel d'outil d'un tour du profil",
    "appel_modele": "non",
}

JUGES: dict[str, dict[str, dict[str, Any]]] = {
    "mnemosyne": {
        "__init__.py:_maybe_auto_sleep": {
            "court": "sommeil-auto",
            "nom": "sommeil automatique de mnemosyne",
            "cadence": "tous les 10 tours d'une session (__init__.py:1319-1320), si plus de "
            "memory.mnemosyne.sleep_threshold souvenirs de travail (défaut 50, :569, :710-715) "
            "dont au moins un non consolidé plus vieux que la moitié de MNEMOSYNE_WM_TTL_HOURS "
            "(défaut 168 h, paquet mnemosyne, core/beam.py:277 ; :1387, :1393-1396)",
            "lance": "consolidation de la mémoire (beam.sleep_all_sessions ou beam.sleep, :1404), "
            "dans un fil attendu 5 s au plus (:526)",
            "appel_modele": "non_etabli",
            "modele": SOMMEIL_MODELE,
            # memory.mnemosyne.auto_sleep, lu par _read_config_key (:700-706, 837-838). Absente, le
            # plugin prend MNEMOSYNE_AUTO_SLEEP_ENABLED de l'environnement de la passerelle, sinon
            # vrai (:570) : Pulse ne lit pas cet environnement (limite, docs/pulse.md).
            "cle_etat": ("memory", "mnemosyne", "auto_sleep"),
            "defaut_etat": True,
        },
        "__init__.py:on_session_end": {
            "court": "sommeil-fin-de-session",
            "nom": "sommeil de fin de session de mnemosyne",
            "cadence": "à chaque fin de session (on_session_end, __init__.py:2583), sauf budget de "
            "réflexion épuisé (:2592-2595)",
            "lance": "consolidation de la mémoire (beam.sleep, :2605), dans un fil attendu 15 s au "
            "plus (:522)",
            "appel_modele": "non_etabli",
            "modele": SOMMEIL_MODELE,
        },
    },
    "boardstate": {
        "boardstate_sidecar.py:_get_runtime_loop": {
            "court": "boucle-sidecar",
            "nom": "boucle du sidecar Boardstate",
            "cadence": "au premier appel d'un outil boardstate (_get_runtime_loop, appelée en :502)",
            "lance": "un fil qui porte la boucle asyncio du sidecar ; il ne lance rien de lui-même",
            "appel_modele": "non",
        },
        "boardstate_sidecar.py:_spawn_sidecar": {
            "court": "lecture-sidecar",
            "nom": "lecture des sorties du sidecar",
            "cadence": "au lancement du sidecar (_spawn_sidecar, :507)",
            "lance": "lit la sortie du processus sidecar",
            "appel_modele": "non",
        },
        "dashboard/plugin_api.py:sidecar_to_client": {
            "court": "relais-tableau-de-bord",
            "nom": "relais du tableau de bord Boardstate",
            "cadence": "à chaque connexion d'un client au tableau de bord (plugin_api.py:600-610)",
            "lance": "relaie les messages entre le client et le sidecar",
            "appel_modele": "non",
        },
    },
    "costguard": {
        "crochet:pre_tool_call": {
            **_CROCHET,
            "nom": "garde anti-boucle",
            "lance": "juge l'appel (au-delà de son plafond d'appels par session, bloque les outils "
            "d'exploration) ; ne lance rien",
        },
    },
    "freelance": {
        "crochet:pre_tool_call": {
            **_CROCHET,
            "nom": "porte du Chasseur",
            "lance": "juge l'appel (_combined_gate, __init__.py:274) ; ne lance rien",
        },
    },
    "company": {
        "crochet:pre_tool_call": {
            **_CROCHET,
            "nom": "porte company",
            "lance": "juge l'appel (_COMPANY_GATE, __init__.py:90) ; ne lance rien",
        },
    },
    "cerveau": {
        "crochet:pre_tool_call": {
            **_CROCHET,
            "nom": "porte du cerveau juridique",
            "lance": "juge l'appel (gate.pre_tool_call, __init__.py:48) ; ne lance rien",
        },
    },
    "homeassistant": {
        "plateforme": {
            "court": "plateforme",
            "nom": "plateforme Home Assistant",
            "cadence": "au chargement du plugin, si le code installé ne porte pas Home Assistant "
            "(__init__.py:101-105 ; tools/homeassistant_tool.py absent de ~/.hermes/hermes-agent)",
            "lance": "enregistre l'adaptateur homeassistant ; il ne se connecte que si la "
            "plateforme est réglée (voir passerelle:adaptateur:*)",
            "appel_modele": "non",
        },
        "adapter.py:connect": {
            "court": "ecoute",
            "nom": "écoute des événements Home Assistant",
            "cadence": "permanente une fois connecté (connect, adapter.py:127-145)",
            "lance": "un événement retenu devient un message entrant de la plateforme, donc un "
            "tour du profil, comme tout adaptateur (voir passerelle:adaptateur:*)",
            "appel_modele": "a_la_demande",
        },
    },
}

SANS_DECLENCHEUR: dict[str, str] = {
    "cron-bulletin": "register ne fait rien (__init__.py:9-10) ; seul son onglet du tableau de bord lit",
    "flux-empire": "register ne fait rien (__init__.py:1-2) ; seul son onglet du tableau de bord lit",
    "hermes-worker-monitor": "register ne fait rien (__init__.py:9-10) ; onglet du tableau de bord",
    "home-dashboard": "register ne fait rien (__init__.py:9-10) ; onglet du tableau de bord",
    "pocket-watch": "register ne fait rien (__init__.py:11-12) ; onglet du tableau de bord",
    "session-lens": "register n'enregistre rien (__init__.py:9-10) ; son bouton Ask Hermes "
    "ne lance aucun tour lui-même (README.md:52)",
    "deep-research-engine": "des outils seulement (__init__.py:21-39), appelés par un agent",
    "omnivoice-tts": "un fournisseur de synthèse vocale (__init__.py:108), appelé à la demande",
    "pocket-tts": "un fournisseur de synthèse vocale (__init__.py:164), appelé à la demande",
}
