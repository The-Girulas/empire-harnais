"""L'onglet « Armurerie » (C3-7 à C3-9) : un plugin de tableau de bord de Hermes, sans serveur.

Forme lue dans la doc de Hermes installé
(`website/docs/user-guide/features/extending-the-dashboard.md`) : un dossier `dashboard/` qui
porte `manifest.json` (`name`, `label`, `tab.path` et `entry` exigés, `:471-485`) et un paquet JS
`dist/index.js`, une IIFE qui prend React au SDK (`window.__HERMES_PLUGIN_SDK__`, `:366`,
`:497-539`) et appelle `window.__HERMES_PLUGINS__.register(name, Component)` (`:417`, `:848`).
Aucune clé `api` : aucun code côté serveur. Le paquet porte le catalogue entier et n'appelle
pas le réseau.

Le lieu : le dossier `onglet/` s'installe en `~/.hermes/plugins/armurerie/`, geste de classe 1
hors du paquet (docs/armurerie.md).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .commun import Illisible, ecrire_atomique, lire_json, masquer, texte_json

NOM = "armurerie"
MANIFESTE = {
    "name": NOM,
    "label": "Armurerie",
    "description": "Le catalogue des armes de l'Empire, par profil (empire armurerie recenser).",
    "icon": "Wrench",
    "version": "1.0.0",
    "tab": {"path": "/armurerie", "position": "after:skills"},
    "entry": "dist/index.js",
}
APPELS_RESEAU = ("fetch(", "XMLHttpRequest", "WebSocket", "import(")
# Dans une chaîne JSON, ces suites s'écrivent par un échappement que JS relit à l'identique :
# un texte du catalogue ne peut pas faire paraître un appel réseau dans le paquet.
ECHAPPEMENTS = (
    ("fetch(", "fetch\\u0028"),
    ("import(", "import\\u0028"),
    ("XMLHttpRequest", "XMLHttp\\u0052equest"),
    ("WebSocket", "Web\\u0053ocket"),
    (" ", "\\u2028"),
    (" ", "\\u2029"),
)
MARQUE = "__CATALOGUE__"

PAQUET = """\
(function () {
  "use strict";

  /* L'onglet Armurerie, écrit par `empire armurerie recenser` (docs/armurerie.md). */
  var CATALOGUE = __CATALOGUE__;

  var SDK = window.__HERMES_PLUGIN_SDK__ || {};
  var React = SDK.React || window.React;
  var h = React.createElement;
  var useState = (SDK.hooks && SDK.hooks.useState) || React.useState;
  var ui = SDK.components || {};
  var Card = ui.Card || "section";
  var CardHeader = ui.CardHeader || "header";
  var CardTitle = ui.CardTitle || "h2";
  var CardContent = ui.CardContent || "div";
  var Badge = ui.Badge || "span";
  var Input = ui.Input || "input";

  var TYPES = ["skill", "outil", "mcp", "plugin", "script", "modele", "routine"];
  var LIBELLES = {
    skill: "Skills", outil: "Outils", mcp: "Serveurs MCP", plugin: "Plugins",
    script: "Scripts", modele: "Modèles locaux", routine: "Routines"
  };

  function cellule(texte, classe) {
    return h("td", {className: "p-1 " + (classe || "")}, texte);
  }

  function Resume() {
    var colonnes = CATALOGUE.profils.concat(["commun"]);
    var entete = h("tr", null, h("th", {className: "p-1 text-left"}, "Type"),
      colonnes.map(function (p) {
        return h("th", {key: p, className: "p-1 text-right"}, p);
      }));
    var lignes = TYPES.map(function (t) {
      var parProfil = CATALOGUE.resume[t] || {};
      return h("tr", {key: t}, cellule(LIBELLES[t]),
        colonnes.map(function (p) {
          var n = parProfil[p];
          return h("td", {key: p, className: "p-1 text-right"},
            n === undefined ? "" : String(n));
        }));
    });
    return h("table", {className: "w-full text-sm"},
      h("thead", null, entete), h("tbody", null, lignes));
  }

  function retenue(arme, filtre, type) {
    if (type !== "tous" && arme.type !== type) { return false; }
    if (!filtre) { return true; }
    var texte = [arme.id, arme.etat, arme.description || ""].join(" ").toLowerCase();
    return texte.indexOf(filtre.toLowerCase()) >= 0;
  }

  function Liste(props) {
    var armes = CATALOGUE.armes.filter(function (a) {
      return retenue(a, props.filtre, props.type);
    });
    var titres = ["Type", "Nom", "Profil", "État", "Preuve"].map(function (x) {
      return h("th", {key: x, className: "p-1 text-left"}, x);
    });
    var lignes = armes.map(function (a) {
      return h("tr", {key: a.id, title: a.description || ""},
        cellule(a.type), cellule(a.nom), cellule(a.profil),
        h("td", {className: "p-1"}, h(Badge, null, a.etat)),
        cellule(a.preuve, "font-mono text-xs"));
    });
    return h("div", null,
      h("p", {className: "text-sm text-muted-foreground"},
        armes.length + " armes sur " + CATALOGUE.armes.length),
      h("table", {className: "w-full text-sm"},
        h("thead", null, h("tr", null, titres)), h("tbody", null, lignes)));
  }

  function Anomalies() {
    if (!CATALOGUE.anomalies.length) { return null; }
    return h(Card, null,
      h(CardHeader, null, h(CardTitle, null, "Sources illisibles")),
      h(CardContent, null, h("ul", null, CATALOGUE.anomalies.map(function (x) {
        return h("li", {key: x, className: "text-sm"}, x);
      }))));
  }

  function Armurerie() {
    var etatFiltre = useState("");
    var etatType = useState("tous");
    var filtre = etatFiltre[0];
    var type = etatType[0];
    var boutons = ["tous"].concat(TYPES).map(function (t) {
      return h("button", {
        key: t, type: "button", "aria-pressed": t === type,
        className: "rounded border px-2 py-1 text-sm" + (t === type ? " font-bold" : ""),
        onClick: function () { etatType[1](t); }
      }, t === "tous" ? "Tout" : LIBELLES[t]);
    });
    return h("div", {className: "flex flex-col gap-4"},
      h(Card, null,
        h(CardHeader, null, h(CardTitle, null, "Armurerie")),
        h(CardContent, null, h(Resume))),
      h(Card, null,
        h(CardContent, null,
          h("div", {className: "flex flex-wrap gap-2"}, boutons),
          h(Input, {
            value: filtre, placeholder: "Filtrer par nom, état ou description",
            onChange: function (e) { etatFiltre[1](e.target.value); }
          }),
          h(Liste, {filtre: filtre, type: type}))),
      h(Anomalies));
  }

  window.__HERMES_PLUGINS__.register("armurerie", Armurerie);
})();
"""


def donnees_js(catalogue: dict[str, Any]) -> str:
    """Le catalogue en littéral JS : du JSON, chaque suite d'appel réseau échappée."""
    texte = json.dumps(catalogue, ensure_ascii=False, sort_keys=True, indent=1)
    for suite, echappee in ECHAPPEMENTS:
        texte = texte.replace(suite, echappee)
    return texte


def paquet(catalogue: dict[str, Any], compiles: list[re.Pattern[str]]) -> str:
    texte = masquer(PAQUET.replace(MARQUE, donnees_js(catalogue)), compiles)
    reste = [appel for appel in APPELS_RESEAU if appel in texte]
    if reste:  # le gabarit et l'échappement l'excluent ; gardé pour ne jamais l'écrire
        raise ValueError(f"onglet : appel réseau dans le paquet ({', '.join(reste)})")
    return texte


def elements(dossier: Path) -> list[Path]:
    """Chaque chemin que l'onglet écrit ou retire sous `dossier`, dossiers compris, du haut vers
    le bas (catalogue.verifier_sortie les juge avant toute écriture et tout retrait)."""
    tableau = dossier / "dashboard"
    return [
        tableau,
        tableau / "manifest.json",
        tableau / "dist",
        tableau / "dist" / "index.js",
    ]


def ecrire(
    dossier: Path, catalogue: dict[str, Any], compiles: list[re.Pattern[str]]
) -> list[Path]:
    """`<dossier>/dashboard/manifest.json` et `<dossier>/dashboard/dist/index.js`."""
    manifeste = dossier / "dashboard" / "manifest.json"
    script = dossier / "dashboard" / "dist" / "index.js"
    ecrire_atomique(manifeste, masquer(texte_json(MANIFESTE), compiles))
    ecrire_atomique(script, paquet(catalogue, compiles))
    return [manifeste, script]


def retirer(dossier: Path) -> str | None:
    """L'onglet coupé (C3-8) : retire l'onglet qu'un passage précédent a écrit sous la sortie.

    Seuls les deux fichiers de l'Armurerie partent, puis les dossiers restés vides ; un dossier
    `onglet/` qui n'est pas le sien, ou qui porte d'autres fichiers, reste, et un avis le dit."""
    if not dossier.exists():
        return None
    manifeste = dossier / "dashboard" / "manifest.json"
    try:
        nom = lire_json(manifeste).get("name") if manifeste.is_file() else None
    except (Illisible, AttributeError):
        nom = None
    if nom != NOM:
        return (
            f"onglet coupé, mais {dossier} n'est pas un onglet de l'Armurerie : laissé"
        )
    script = dossier / "dashboard" / "dist" / "index.js"
    for fichier in (manifeste, script):
        if fichier.is_file():
            fichier.unlink()
    for vide in (script.parent, manifeste.parent, dossier):
        if vide.is_dir() and not any(vide.iterdir()):
            vide.rmdir()
    if dossier.exists():
        return f"onglet coupé : {dossier} garde des fichiers qui ne sont pas de l'Armurerie"
    return None
