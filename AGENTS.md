# AGENTS.md : FastCad

Contexte pour les agents IA qui travaillent sur ce dépôt. Rôle de chaque fichier : [README.md](README.md).

## Le projet

- **Logiciel** de CAO rapide pour Mac Apple Silicon, façon SpaceClaim (modélisation directe : Tirer, Déplacer, Combler…), construit sur FreeCAD 1.1 dont il cache tout ce qui n'a pas été choisi.
- Python (ateliers FreeCAD), Qt par PySide, OpenCascade par le module Part. Aucune dépendance en dehors de ce que FreeCAD embarque.
- Distribué en image disque par GitHub Releases : chaque fusion d'une PR dans `main`, et elle seule, lance `.github/workflows/publier.yml`, qui pose l'étiquette et construit `FastCad.app` sur un Mac de GitHub. L'application vérifie elle-même les nouvelles versions (`Mod/FastCad/fastcad_maj.py`).
- Rien de FreeCAD n'apparaît dans l'interface sans avoir été décidé avec le propriétaire : `Mod/FastCad/fastcad_config.py` est la seule liste de ce qui est visible.

## Si tu touches à… lis d'abord…

| Si tu touches à… | Lis d'abord… |
|---|---|
| le ruban, les menus, le clic droit, les raccourcis | `Mod/FastCad/fastcad_config.py` (tout y est déclaré) |
| un outil interactif (Tirer à la souris, outil d'abord) | `Mod/FastCad/fastcad_outils.py` (classe `Outil`, `SPECS`) |
| la géométrie des outils Conception | `Mod/Conception/concept_geom.py` (sans interface, testé par `tests/test_geom.py`) |
| les outils de l'onglet Réparer | `Mod/FastCad/fastcad_reparer.py` (noyau sans interface, registre `OUTILS`, testé par `tests/test_reparer.py`), puis `OutilReparer` dans `fastcad_outils.py` |
| les couleurs, les icônes | `Mod/FastCad/fastcad_theme.py`, `Mod/FastCad/fastcad_icones.py` (C = corps gris, A = accent orange) |
| l'application, l'image disque, la publication | `packaging/construire.sh`, puis `.github/workflows/publier.yml` |
| les mises à jour | `Mod/FastCad/fastcad_maj.py` (réseau sans Qt en haut, interface en bas) |

## Pièges connus de FreeCAD

- Ne pas retirer le menu Aide (FreeCAD plante) : il est gardé et masqué.
- `Std_ClarifySelection` doit avoir une action (menu interne jamais affiché), sinon le clic droit plante.
- Le Python embarqué ignore les variables d'environnement `PYTHON*` ; rien ne doit s'écrire dans le paquet signé (précompilation à la construction, `Mod/Conception/Init.py`).
- Dans `InitGui.py`, les noms du module ne sont pas visibles dans la classe : imports dans les méthodes.

## Code et vérification

- Code, commentaires et textes en français, dans le style existant. Jamais de tiret cadratin ni demi-cadratin. La modification la plus simple : ni fonctionnalité, ni dépendance, ni fichier non demandés.
- Vérifier : tests de géométrie avec FreeCAD (`FASTCAD_BILAN=/tmp/bilan freecadcmd tests/test_geom.py`, depuis la racine), tests de mise à jour sans FreeCAD (`python3 tests/maj_reseau_test.py`), puis l'outil touché dans FastCad lui-même ; vue rapport sans erreur.
- Vérification automatique sur chaque Pull Request vers `main` (`.github/workflows/verification.yml`) : syntaxe Python et zsh, lanceur compilé sans avertissement, choix de l'image FreeCAD, numéro de version, mise à jour ; elle doit être au vert avant le merge. Actions GitHub épinglées par empreinte, avec la version en commentaire.

## Façon de travailler

- Ne jamais committer sur `main` : travailler sur `dev/<prénom>` de la personne qui utilise l'agent.
- Committer et pousser sur sa branche `dev/<prénom>` à chaque étape vérifiée ; demander avant d'ouvrir une Pull Request (`main` est protégée par CODEOWNERS).
- Commits `type: description` en français : `feat`, `fix`, `docs`, `style` (mise en forme seule), `refactor`, `perf`, `test`, `ci`, `build` (fusion de branche, construction de l'application), `chore` (entretien du dépôt) ; voir README, « Contribuer ».
- Versions : chaque PR fusionnée dans `main` publie une version (correctif par défaut). En ouvrant une PR, proposer le label (`version mineure`, `version majeure`, `sans publication`) et le dire au propriétaire. Ne jamais poser d'étiquette `v*` soi-même (README, « Publier une version »).
- Commits sous l'identité git de la personne qui utilise l'agent (sa propre configuration), jamais sous un nom d'IA : si `git config user.name` ou `user.email` désigne un agent (« Claude », `noreply@anthropic.com`), le remplacer par sa propre identité puis `git commit --amend --reset-author --no-edit` avant push. Aucune mention d'IA (ni `Co-Authored-By`, ni « Generated with »), assurée par `.claude/settings.json`.
- Jamais de push forcé (seul le propriétaire en décide) ni de secret (mot de passe, jeton, `.env`). Push refusé car la branche distante a été réécrite (« non-fast-forward », « fetch first ») : `git branch sauvegarde-<date>`, `git fetch`, `git reset --hard origin/<branche>`, `git cherry-pick` de ses commits non poussés, puis prévenir le propriétaire.
