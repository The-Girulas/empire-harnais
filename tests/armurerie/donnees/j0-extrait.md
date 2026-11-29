<!-- Extrait mot pour mot de inventaire-B.md (dépôt du projet, J0), lignes 1, 33 à 48, 52 à 66 et 178 à 190, tiré par sed. Données des tests d acceptation de C3. -->

# Inventaire J0 · Extension B, l'Armurerie

## 1. Vue d'ensemble

| Catégorie | default | chasseur | juriste | poste | Source |
|---|---|---|---|---|---|
| Skills installées (actives) | 97 (97) | 92 (92) | 97 (93) | 85 (85) | `skills list` (ligne de synthèse) |
| dont livrées / officielles / locales | 44 / 14 / 39 | 57 / 14 / 21 | 57 / 14 / 26 | 57 / 14 / 14 | idem |
| Skills archivées / périmées | 34 / 52 | 1 / 2 | 0 / 6 | 3 / 1 | `.usage.json` (champ `state`) |
| Écritures au ledger des skills | 330 | 134 | 38 | 67 | `.curator_ledger.jsonl` |
| Outils distincts appelés (appels) | 79 (19 347) | 57 (55 967) | 43 (3 371) | 26 (1 827) | `state.db`, `messages.tool_name` |
| Plugins hors livrés (activés) | 16 dossiers (12 activés, plus memoire chargé par `memory.provider` ; costtrack hors liste) | 1 (freelance) | 2 (noyau, deep-research-engine) | 0 | `plugins list` ; `passerelle.md` § 8 |
| Plugins livrés (activés) | 62 | 62 (57) | 62 (57) | 62 (57) | `plugins list` |
| Serveurs MCP | 1 (context7) | 0 | 1 (jurisprudence) | 0 | keytree `mcp_servers.*` |
| Routines (actives) | 15 (14) | 2 (1) | 1 (1) | 0 | `hermes -p <p> cron list` |
| Scripts de profil | 17 dans `~/.hermes/scripts` | 2 | 1 | 0 | `ls` ; `scripts.md` § 3 et 4 |

Hors profils : 2 plugins Desktop, 3 serveurs de modèles à la demande (Chandra 8092, VoiceA 8743, VoiceB 8742), 2 services maison (8701, 8766), 2 moteurs (noyau, deep-research-engine), 63 outils dans `~/Dossiers/outils`.

## 2. Skills

### 2.1 État par profil

| Mesure | default | chasseur | juriste | poste | Source |
|---|---|---|---|---|---|
| `SKILL.md` sur disque (hors archive) | 98 (+2 en quarantaine `.hub/quarantine/2026-06-09-self-created`) | 93 | 98 | 86 | `find` |
| Clés de `.usage.json` avec au moins un usage (hors archivées) | 34 | 14 | 15 | 7 | `.usage.json` |
| Dernier usage d'une skill | 28/10 09 h 02 | 28/10 09 h 06 | 27/10 23 h 29 | 27/10 15 h 09 | `last_used_at` max |
| Entrées de l'index injecté au prompt | 98 (environ 6 700 caractères, 1 700 jetons) | 93 (1 580 jetons) | 98 (1 690 jetons) | fichier absent | `.skills_prompt_snapshot.json` |
| Dernier passage du curateur | 27/10 : « 10 marked stale, 1 archived » | 23/10 : « no changes » | 26/10 : « 1 marked stale » | 26/10 : « 1 reactivated » | `.curator_state` |
| Consolidation par LLM | coupée (« llm: skipped ») partout | | | | idem |
| Versionnement git | `skills/.git`, 1 commit (13/10), 102 changements non commités | aucun | aucun | aucun | `git log`, `git status` |

Le profil default a 13 skills livrées de moins que les autres (44 contre 57). C'est cohérent avec `curator.prune_builtins = True` (keytree) et les 34 archivages du ledger ; déduction, non vérifiée skill par skill.

## 4. Serveurs MCP

| Nom | Profil | Transport | État | Usage | Source |
|---|---|---|---|---|---|
| context7 | default | stdio, `npx -y @upstash/context7-mcp` | activé, sans clé | 0 appel `mcp_*` dans `state.db` de default | keytree ; `state.db` |
| jurisprudence | juriste | stdio vers HTTP distant, `npx -y mcp-remote https://jurisprudence.exemple.invalid/mcp` | activé, sans authentification déclarée | 68 appels, dernier 21/10 | keytree ; `state.db` |

| Autre point | Constat | Source |
|---|---|---|
| Dossier de jetons MCP | `~/.hermes/mcp-tokens` absent ; caches `~/.mcp-auth/mcp-remote-*` présents (non lus) | `ls` |
| Catalogue MCP local | 65 serveurs dans `hermes-agent/optional-mcps/` | `ls` |
| Délégation | `delegation.inherit_mcp_toolsets = True` (les sous-agents héritent des MCP) | keytree |
| Côté atelier (Claude Code, hors Empire) | `context7` (stdio) en global ; `github` et `gitnexus` (stdio) sur le projet Projet-RAG | `~/.claude.json` (noms et transport seuls) |
