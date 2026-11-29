# Inventaire J0 · Extension E, Empire Pulse

Relevé du 28 octobre 2026, entre 10 h 55 et 11 h 30, en lecture seule. Hermes v0.22.1+683 (`hermes --version`). Le Mac a redémarré à 9 h 26 (`ps -p 585 -o lstart`), la passerelle a repris à 9 h 28 (`~/.hermes/logs/gateway.log`).

## Résumé

## 3. Les routines Hermes

Tirs par jour : calculés depuis la cadence. Jetons et durée : `usage_audit.jsonl` (routines à agent) ou `executions.db` (durée médiane, fenêtre du 25 au 28 octobre pour default, depuis l'origine pour chasseur et juriste). Coût : estimation Hermes appariée (§ 1). « Lu » : voir § 11.

### Profil default (Amadeus)

| Id | Routine | Cat. | Cadence | Tirs par jour | Ce qu'il réveille | Coût par tir | Utilité constatée | Source |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 3712ddc75394 | orion-veilleur | T1 | 10 min | 144 | `orion-watcher.py` ; crée une carte si clic | 0 jeton ; 0,1 s | 2 102 tics « rien à faire » sur 2 106 lignes de journal ; 4 cartes créées, toutes les 11 et 12 octobre | `~/.hermes/scripts/orion-watcher.log` |
| 23bf07797eed | Journal des coûts | T1 | 15 min | 96 | `cost-logger.py` ; appel réseau OpenRouter | 0 jeton ; 0,7 s | Alimente `cost-log.jsonl` (3 375 relevés), seule mesure du coût réel | `executions.db` ; `cost-log.jsonl` |
| 76ae44ee7a4b | Digest courriels notables | T1 | 30 min | 48 | `mail_digest.py` ; IMAP | 0 jeton ; 22 s | 50 sorties sur 50 silencieuses (25 h) ; doublon de la ligne crontab (S6 de `scripts.md`) | `cron/output/76ae44ee7a4b/` |
| 682ae95e647c | Sentinelle des backends | T1 | 30 min | 48 | `serve-watch.py` | 0 jeton ; 0,1 s | 50 sorties sur 50 silencieuses ; livraison `all`, donc Discord en cas d'alerte | `cron/output/682ae95e647c/` |
| 3ef477654b2b | tableau-pouls-refresh | T1 | 60 min | 24 | `board-refresh.py` ; réécrit le board Desktop et `pulse.json` | 0 jeton ; 0,1 s | Nourrit flux-empire et le board « Pouls de l'Empire » ; chiffres en partie en dur (§ 10) | `board-refresh.py` |
| bd636de8d80c | Empire Pulse, matière brute | T1 | 8 h 05 | 1 | `empire-pulse-report.py` | 0 jeton ; 0,2 s | Lu par la machine seulement : `orion-cron-bridge.py` en tire une phrase qui ne contient que l'en-tête (§ 10) | `~/Notes/Orion/Etat/empire.json` (`retours`) |
| 58ed2947d6cd | orion-cron-bridge | T1, C | 8 h 30 | 1 | `orion-cron-bridge.py` | 0 jeton ; 0,1 s | Écrit 3 « retours » par jour dans Orion ; 2 sur 3 portent l'en-tête du rapport (« Run Time… »), pas son résultat | `empire.json` (`retours`) |
| f723721da313 | Garde des coûts IA | T1 | 9 h 15 | 1 | `cost-watchdog.py` | 0 jeton ; 0,7 s | 7 alertes sur 37 rapports, toutes du 22 septembre au 14 octobre, livrées sur Discord (`all`) | `cron/output/f723721da313/` |
| 6acb6062840b | Session Archive | T1 | 4 h | 1 | `session-archive.py` | 0 jeton ; 0,1 s | 7 sorties silencieuses ; produit les copies de `~/.hermes/backups/sessions-archive/` | `cron/output/6acb6062840b/` |
| 40fa8d1f6b1f | Archivage sessions agents | T1 | 23 h 55 | 1 | `nightly-session-archiver.py` | 0 jeton ; 1,8 s | 37 sorties silencieuses ; renomme les sessions de juriste et poste | `cron/output/40fa8d1f6b1f/` |
| 8dcf5749bfc7 | orion-qualificateur | T3 | 30 min | 48 | Modèle `xiaomi/mimo-v2.6-pro` (défaut du profil, `reasoning_effort: xhigh`), aucun script de garde, aucune restriction d'outils dans `jobs.json` | 0,12 M jetons (89 % en cache) ; 0,007 $ en moyenne ; 37 s | **50 sorties sur 50 « rien à qualifier »** (27 au 28 octobre) ; 324 tirs et 41,4 M jetons en 7 jours | `usage_audit.jsonl` ; `cron/output/8dcf5749bfc7/` |
| 8a1799f6634f | Veille emploi GATE | T2 | 2 h, de 8 h à 20 h | 7 | Monitor `veille_gate.sh` puis modèle mimo ou glm ; outils `freelance`, `company`, `file` | 0,39 M jetons en médiane (89 % en cache) ; 0,042 $ en moyenne ; 344 s | Sur ses 50 derniers rapports : 15 tics sans réveil, **34 réveils sans candidat** (26 « N nouvelles, 0 pertinente », 8 changement de date), 1 réveil avec candidats | `cron/output/8a1799f6634f/` (bloc `### Current output`) |
| 5746af08dbf3 | Relances et détecteurs de dérive | T3 | 8 h 15 | 1 | Modèle `z-ai/glm-5.3-flash`, outil `file` | 0,04 M jetons ; 0,005 $ ; 53 s | 40 rapports sur 46 signalent des points ; aucune trace de lecture | `cron/output/5746af08dbf3/` |
| c8906722d3e0 | nettoyeur-graphique | T3 | le 2 du mois, 9 h | 1 par mois | Modèle mimo, outils `file` et `terminal`, `git commit` dans `~/Dossiers` | 1,7 M jetons en moyenne ; 0,135 $ (tir du 2 octobre) ; 7 min en médiane | Prochain tir le 2 novembre pendant le passage noyau (S2 de `scripts.md`) | `hermes -p default cron list` |
| a0c744c3f4c9 | reflow-resolution | T3 | 30 min | 0 | en pause depuis juin | sans objet | sans objet | `cron list` |

### Profil chasseur

| Id | Routine | Cat. | Cadence | Tirs par jour | Ce qu'il réveille | Coût par tir | Utilité constatée | Source |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 5585eb74d3fa | veille-2h-emploi-semaine | T2 | 2 h, de 8 h à 20 h | 7 | Monitor `profiles/chasseur/scripts/veille_gate.sh` (Job-Board, Job-Scraper, relances) puis modèle mimo ; dépôts autonomes | 3,8 M jetons en moyenne (93 % en cache) ; 0,133 $ en moyenne ; 14 min en médiane, jusqu'à 4 h 55 | Réveil à **chaque** tir depuis 7 jours (49 sur 49) : Job-Scraper trouve toujours de nouvelles offres. Base `atelier.db` : 901 candidatures créées en 7 jours, dont 32 au statut `submitted` ; le champ `submitted_at` n'est rempli que pour 1 | `usage_audit.jsonl` ; `executions.db` ; `atelier.db` (agrégats, sans le WAL) |
| a5ef62c00e23 | veille-pigiste-matin | T3 | 8 h | 0 | en pause | sans objet | sans objet | `cron list` |

### Profil juriste

| Id | Routine | Cat. | Cadence | Tirs par jour | Ce qu'il réveille | Coût par tir | Utilité constatée | Source |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 199b0e83a208 | noyau-determinisme | T1 | lundi 8 h | 1 par semaine | `noyau-determinisme.sh` (`noyau check --determinism`) ; livraison Telegram seulement en cas d'échec | 0 jeton (en-tête du script) ; 234 s | 4 tirs, 4 succès silencieux | `executions.db` du juriste ; le script |

### Profil poste

Aucune routine (`hermes -p poste cron list`). Son activité vient de la crontab (§ 4).

---

## 4. La crontab

Source : `crontab -l` ; journaux dans `~/.hermes/logs/`. Ces tirs échappent au ticker, au parcage et au nettoyage d'environnement de Hermes (`scripts.md`, § 5).

| Cadence | Script | Cat. | Tirs par jour | Ce qu'il réveille | Coût | Utilité constatée | Source |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 5 min | `src/watchdog.sh` | T4 | 288 | `curl` vers Discord au changement d'état | 0 jeton | Aveugle : juge sur `~/.hermes/heartbeat`, immobile depuis le 7 septembre 22 h 46 ; état `dead` en continu, plus aucune alerte possible | `stat` ; `watchdog.log` (40 191 lignes) |
| 5 min | `Officine/messager/mail_watch.py` | T4, X | 288 | Scan IMAP ; si expéditeur surveillé, `hermes -p poste chat -Q` (modèle glm de la Poste), qui peut à son tour écrire au juriste | 0 jeton sans réveil | Réveils de la Poste sur 8 jours distincts du 28 septembre au 21 octobre (sessions `cli` et `local` de son `state.db`) ; 217 réveils réussis depuis l'origine du journal (`scripts.md`, § 5) | `mail_watch.log` (sans horodatage) ; `profiles/poste/state.db` |
| 30 min | `Officine/messager/mail_digest.py` | T4 | 48 | Même fichier que la routine 76ae44ee7a4b | 0 jeton | Doublon ; le journal ne contient que des erreurs `JSONDecodeError` (« digest indisponible »), dernière écriture le 25 octobre | `mail_digest.log` |
| 8 h 30 et 17 h 30 | `Officine/messager/empire_digest.py` | T4, X | 2 | Scan Boîte A et Boîte B ; `hermes -p chasseur|juriste chat -c "Bot Chat" -Q` ; résumé `hermes send` vers Discord | jetons du profil réveillé, non isolables | « 1 mail(s) dispatchés » deux fois dans le journal ; erreurs avalées | `empire_digest.log` ; `scripts.md` |
| commentée | `tetris.solver.agenda --apply` | sans objet | 0 | désactivée le 4 juillet | sans objet | sans objet | `crontab -l` |

---

## 5. Les services launchd

Source : `plistlib` sur chaque plist. Aucun plist n'a de clé `StartInterval`, `StartCalendarInterval`, `WatchPaths` ni `QueueDirectories` : launchd ne porte **aucun tir planifié**, seulement des services permanents ou lancés au démarrage.

| Libellé | Cat. | Déclencheur launchd | Ce qu'il déclenche ensuite | Source |
| --- | --- | --- | --- | --- |
| `ai.hermes.gateway` | S | `RunAtLoad`, `KeepAlive` (sortie en échec) | La passerelle multiplexée des 4 profils : ticker cron, dispatcher Kanban, curateur, adaptateurs Discord et Telegram (§ 6) | plist ; `gateway_state.json` |
| `com.empire.archive-server` | S, H | `RunAtLoad`, `KeepAlive` | API de démonstration sur toutes les interfaces ; un POST `/api/orion` écrit `empire.json` et `journal.jsonl`, que lit le veilleur ; un POST `/api/reconnect` dépose `~/Comptes/ENTREE/reconnect.request.json` | `~/.hermes/archive-server.py` |
| `com.empire.notes-server` | S, H | `RunAtLoad`, `KeepAlive` | API `/api/vie/*` qui écrit dans `~/Notes/Projets` et l'inbox, lus ensuite par la routine des relances | `~/.hermes/notes-server.py` |
| `ai.voicea.tts-server` | S | `RunAtLoad`, `KeepAlive` (sortie en échec), sortie volontaire à l'inactivité | Synthèse vocale locale à la demande | plist (clé `VOICEA_IDLE_EXIT_S`) |
| `homebrew.mxcl.syncapp` | S | `RunAtLoad`, `KeepAlive` | Fait arriver sur le Mac les écritures faites ailleurs (archive, plugins Desktop) ; aucun script ne surveille ces arrivées | plist |
| `com.pegase.claude` | S | `RunAtLoad` | Hors Empire (projet PEGASE) | plist |
| `/Library/LaunchDaemons/com.officine.iogpu-wired-limit` | S | `RunAtLoad` | Réglage mémoire GPU au démarrage | plist |
| `/Library/LaunchDaemons/homebrew.mxcl.meshvpn` | S | `RunAtLoad`, `KeepAlive` | Réseau du tailnet (accès du Desktop par SSH) | plist |
| Désactivés : `ai.amadeus.boot` (mal formé, ligne 39), `ai.hermes.dashboard`, `ai.voiceb.tts-server` | sans objet | aucun | aucun | plists `.disabled` |
| Rangés dans `.amadeus-disabled-20260616/` : ancienne passerelle Hermes, passerelle Legacy, `com.amadeus.officine` | sans objet | aucun | aucun ; l'ancien plist de passerelle déclare une variable nommée `OPENAI_API_KEY` (valeur non lue) | plists |

---

