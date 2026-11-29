"""Le vocabulaire des commandes `hermes` : les seuls mots que le journal du garde garde.

Relevé en lecture seule dans les aides de la v0.22.5 installée, le 28 octobre 2026 :
- les commandes de premier niveau et leurs alias, dans `hermes --help` ;
- pour chacune, le premier ensemble `{...}` de la section « positional arguments » de
  `hermes <commande> --help` (sous-commandes et leurs alias), puis de
  `hermes kanban boards --help`.
Le relevé brut est enregistré dans `tests/garde/donnees/hermes_aides_v0.22.5.txt` et un test
compare ce module à lui. Une commande sans sous-commande a un vocabulaire vide : ses
positionnels sont libres (un prompt, un message, un chemin) et deviennent « ? ».

Les noms suivent la forme de Hermes : profil `^[a-z0-9][a-z0-9_-]{0,63}$`
(`hermes_cli/main.py:431`), board de même forme après `strip().lower()`
(`hermes_cli/kanban_db.py:373-386`).
"""

from __future__ import annotations

import re

INCONNU = "?"
NOM = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")


def _liste(texte: str) -> frozenset[str]:
    return frozenset(a for a in texte.split(",") if a)


# `hermes <commande> --help`, section « positional arguments » (relevé brut, tel quel).
_RELEVE = {
    "chat": "",
    "model": "",
    "moa": "list,ls,configure,config,delete,rm",
    "fallback": "list,ls,add,remove,rm,clear",
    "worktree": "list,ls,audit,prune,restore",
    "browser": "close-profile",
    "secrets": "bitwarden,bw,onepassword,op,1password",
    "egress": "install,setup,start,stop,restart,reload,status,disable,config",
    "migrate": "xai,relay",
    "codex-runtime": "migrate",
    "gateway": "run,ensure,start,stop,restart,status,install,uninstall,list,setup,"
    "migrate-legacy,migrate,enroll",
    "proxy": "start,status,providers",
    "lsp": "status,list,install,install-all,restart,which",
    "setup": "model,tts,terminal,gateway,tools,telemetry,agent",
    "whatsapp": "",
    "whatsapp-cloud": "",
    "slack": "manifest",
    "send": "",
    "logout": "",
    "auth": "add,list,remove,reset,priority,refresh,status,logout,upgrade",
    "status": "",
    "pause": "",
    "resume": "",
    "cron": "list,create,add,edit,pause,resume,run,remove,rm,delete,status,runs,history,"
    "incidents,notepad,doctor,tick",
    "webhook": "subscribe,add,list,ls,remove,rm,test",
    "peer": "add,set,list,ls,remove,rm,dm,run,status,stop",
    "portal": "login,info,status,open,tools",
    "kanban": "init,boards,create,swarm,list,ls,show,assign,set-model,reclaim,reassign,"
    "diagnostics,diag,link,unlink,claim,comment,attach,attachments,attach-rm,complete,"
    "edit,block,schedule,unblock,request-review,request-changes,reopen-review,promote,"
    "archive,tail,dispatch,daemon,watch,stats,notify-subscribe,notify-list,"
    "notify-unsubscribe,log,runs,heartbeat,assignees,context,specify,decompose,gc,repair",
    "project": "create,list,ls,show,add-folder,remove-folder,rename,set-primary,use,"
    "archive,restore,bind-board",
    "hooks": "list,ls,test,revoke,remove,rm,doctor",
    "doctor": "",
    "verify": "",
    "security": "",
    "approvals": "",
    "dump": "",
    "debug": "share,delete",
    "backup": "",
    "checkpoints": "",
    "import": "",
    "config": "show,edit,get,set,unset,path,env-path,check,migrate",
    "skin": "list,use,set",
    "console": "",
    "pairing": "list,approve,revoke,clear-pending",
    "skills": "trust,untrust,browse,search,install,inspect,list,check,update,audit,"
    "uninstall,reset,list-modified,diff,opt-out,opt-in,repair-official,publish,snapshot,"
    "tap,config",
    "bundles": "list,show,create,delete,reload",
    "plugins": "install,search,browse,validate,update,adopt,trust-update-url,"
    "check-updates,check,remove,rm,uninstall,list,ls,enable,disable,capabilities,doctor,"
    "pack,show,info",
    "curator": "status,usage,run,pause,resume,pin,unpin,list-unmanaged,adopt,restore,"
    "list-archived,archive,prune,backup,rollback,ledger,purge",
    "pets": "list,install,select,show,off,scale,remove,doctor",
    "journey": "list,delete,edit",
    "memory": "setup,status,off,reset",
    "tools": "list,disable,enable,post-setup",
    "computer-use": "install,status,doctor,permissions,screen",
    "mcp": "add,remove,rm,list,ls,test,configure,config,login,reauth,picker,catalog,install",
    "connectors": "list,ls,accounts,connect,rename,disconnect",
    "sessions": "list,export,delete,prune,archive,optimize,clean-markers,optimize-storage,"
    "repair,set-journal-mode,repair-routing,repair-profiles,repair-prompts,recover,stats,"
    "rename,discard,pin,unpin,pinned,retitle-skills,browse,import",
    "insights": "",
    "usage": "",
    "monitoring": "status",
    "vault": "add,list,rm,sources",
    "update": "",
    "uninstall": "",
    "acp": "",
    "profile": "list,use,create,delete,describe,show,alias,rename,purge-identity,"
    "migrate-identity,export,import,install,update,info",
    "completion": "bash,zsh,fish",
    "dashboard": "register",
    "serve": "",
    "desktop": "",
    "logs": "",
    "prompt-size": "",
}
# `hermes --help` : « journey (learning, memory-graph) », « desktop (gui) ».
_ALIAS = {"learning": "journey", "memory-graph": "journey", "gui": "desktop"}

ACTIONS: dict[str, frozenset[str]] = {c: _liste(a) for c, a in _RELEVE.items()}
ACTIONS.update({alias: ACTIONS[c] for alias, c in _ALIAS.items()})
COMMANDES = frozenset(ACTIONS)
# `hermes kanban boards --help`.
ACTIONS_BOARDS = _liste(
    "list,ls,create,new,rm,remove,delete,switch,use,show,current,rename,"
    "set-default-workdir,export,import"
)


def connu(mot: str | None, vocabulaire: frozenset[str]) -> str:
    """Le mot s'il appartient au vocabulaire, sinon « ? »."""
    return mot if mot in vocabulaire else INCONNU


def nom(valeur: str | None) -> str:
    """Un nom de profil ou un slug de board, lu comme Hermes (`strip().lower()`), sinon « ? »."""
    s = str(valeur or "").strip().lower()
    return s if NOM.match(s) else INCONNU
