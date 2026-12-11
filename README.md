# FastCad

Logiciel de CAO rapide, façon SpaceClaim, construit sur FreeCAD, pour Mac Apple Silicon. FastCad est une application indépendante (son nom, son icône, ses réglages) : FreeCAD classique peut rester installé à côté et n'est jamais modifié.

## Installer ou mettre à jour

1. Ouvre la page **Releases** du dépôt et télécharge `FastCad-x.y.z-arm64.dmg`.
2. Double-clique sur l'image disque.
3. Glisse **FastCad** sur **Applications**. S'il est déjà installé, choisis **Remplacer**.

C'est tout : tes réglages (profil `~/Library/Application Support/FastCad`) sont conservés d'une version à l'autre.

**Depuis FastCad** : menu Fichier > *Rechercher une mise à jour…* télécharge la nouvelle image, l'ouvre et te propose de quitter FastCad ; il ne reste que le glisser-déposer. FastCad vérifie aussi discrètement au démarrage (au plus une fois par jour), et ne dit rien s'il n'y a rien de neuf.

**Premier lancement d'une image téléchargée avec le navigateur** : FastCad n'est pas notarié par Apple, macOS le bloque donc une fois. Ouvre Réglages Système > Confidentialité et sécurité, puis clique *Ouvrir quand même* en face de FastCad. Les images téléchargées par FastCad lui-même ne déclenchent pas ce blocage.

## Publier une version

**Chaque Pull Request fusionnée dans `main` publie une nouvelle version**, sans rien faire de plus. Le numéro dépend des labels posés sur la PR :

| Label de la PR | Exemple | Quand l'utiliser |
|---|---|---|
| aucun | 1.4.2 devient 1.4.3 | une correction, une petite amélioration |
| `version mineure` | 1.4.2 devient 1.5.0 | un nouvel outil, une nouvelle fonction |
| `version majeure` | 1.4.2 devient 2.0.0 | un changement profond (nouvelle série de FreeCAD, réglages à refaire) |
| `sans publication` | rien n'est publié | documentation, réglages du dépôt, travail en cours |

La première version publiée est 1.0.0. À la fusion, GitHub Actions (`.github/workflows/publier.yml`) :

1. calcule le numéro (`packaging/prochaine_version.py`) et pose l'étiquette `v<numéro>` sur le commit de fusion, avec le titre de la PR ;
2. trouve la dernière FreeCAD stable de la série indiquée dans `packaging/FREECAD_VERSION` (`1.1` : toutes les 1.1.x, jamais une 1.2 non testée) et vérifie son empreinte ;
3. retire les modules sans rôle dans FastCad, ajoute les modules FastCad dans le paquet, le lanceur, l'icône et la version ;
4. précompile le Python, signe localement, lance les tests de géométrie avec le FreeCAD embarqué ;
5. fabrique l'image disque (fond « glisse sur Applications ») et la publie dans Releases. FastCad la propose ensuite tout seul.

Compter de 10 à 20 minutes entre la fusion et l'image disque. C'est le seul chemin de publication : une étiquette posée à la main ne déclenche rien, donc seul du code validé par une PR peut être publié. Le lancement manuel du workflow (onglet Actions) construit une image d'essai, gardée 7 jours dans l'onglet Actions, sans la publier.

Construire sur ton Mac, sans GitHub :

```zsh
pip3 install dmgbuild
```

```zsh
zsh packaging/construire.sh --freecad-app /Applications/FreeCAD.app --version 1.0.0 --tester
```

## Contribuer

### Travailler sur sa branche

La branche `main` est protégée : personne ne peut y pousser directement. Chacun travaille sur sa propre branche, nommée **`dev/<prénom>`** (par exemple `dev/robin`).

Créer sa branche, à partir de la dernière version de `main` :

```zsh
git switch main
git pull
git switch -c dev/prenom
git push -u origin dev/prenom
```

Récupérer les nouveautés de `main` dans sa branche :

```zsh
git pull origin main
```

Quand le travail est prêt, ouvre une **Pull Request** de ta branche vers `main` sur GitHub, avec le label de version qui convient (voir « Publier une version »). Elle ne peut être fusionnée qu'à deux conditions :

- **Revue du propriétaire** : le fichier `.github/CODEOWNERS` désigne le propriétaire du dépôt, dont l'approbation est obligatoire ; elle est redemandée si de nouveaux commits arrivent ensuite.
- **Vérification automatique au vert** : à chaque Pull Request, GitHub Actions (`.github/workflows/verification.yml`) contrôle la syntaxe Python et zsh, compile le lanceur, vérifie le choix de l'image FreeCAD et du numéro de version, et teste la mise à jour contre un faux GitHub. Si elle échoue, corrige sur ta branche et pousse : elle se relance d'elle-même.

### Écrire ses messages de commit

Chaque message de commit commence par un **type**, suivi de deux-points et d'une courte description :

```
type: description de la modification
```

| Type | Quand l'utiliser |
|---|---|
| `feat` | Une nouvelle fonctionnalité (un outil, une commande, un panneau...) |
| `docs` | Documentation uniquement (README, AGENTS.md...) : l'application n'est pas modifiée |
| `fix` | Une correction de bug |
| `build` | La fusion d'une branche, ou la construction de l'application et de l'image disque (`packaging/`) |
| `style` | Des changements qui ne modifient pas le sens du code (espaces, mise en forme...) |
| `refactor` | Une modification du code qui ne corrige pas de bug et n'ajoute pas de fonctionnalité |
| `perf` | Une modification qui améliore les performances |
| `test` | L'ajout ou la correction de tests |
| `ci` | Des changements dans GitHub Actions (`.github/workflows/`) |
| `chore` | L'entretien du dépôt, sans toucher à l'application (`.gitignore`, réglages de `.claude/`...) |

Exemples :

```
feat: tirer une face à la souris
fix: menu du clic droit vide sur une arête
build: image disque avec fond « glisse sur Applications »
chore: ignorer les réglages locaux de Claude Code
```

## Contenu du dépôt

| Élément | Rôle |
|---|---|
| `Mod/FastCad/` | interface FastCad (ruban, menus, thème, icônes, commandes, mises à jour) |
| `Mod/Conception/` | outils de modélisation directe (Tirer, Déplacer, Combler…) |
| `packaging/construire.sh` | construit `FastCad.app` et son image disque |
| `packaging/lanceur.c` | exécutable principal : choisit le profil FastCad puis lance FreeCAD |
| `packaging/trouver_freecad.py` | choisit l'image FreeCAD à embarquer |
| `packaging/prochaine_version.py` | numéro de la version publiée à la fusion d'une PR |
| `packaging/FREECAD_VERSION` | série de FreeCAD utilisée (`1.1`) |
| `packaging/fond_dmg.svg` | fond de la fenêtre d'installation (PNG 1x et 2x générés) |
| `tests/` | tests de géométrie (FreeCAD) et de mise à jour (Python seul) |
| `.github/workflows/` | `verification.yml` (chaque Pull Request), `publier.yml` (chaque fusion dans `main`) |
| `AGENTS.md` | contexte et règles pour les agents IA |
| `Desinstaller FastCad.command` | supprime FastCad (et, si tu le confirmes, son profil) |

## Modifier FastCad

| Fichier | Contenu |
|---|---|
| `fastcad_config.py` | ruban, menus, clic droit, raccourcis, navigation, panneaux, thème, effets macOS, mises à jour |
| `fastcad_theme.py` | couleurs, accent, vue 3D, animation de survol |
| `fastcad_icones.py` | icônes (C = corps gris, A = accent orange) |
| `fastcad_outils.py` | outils interactifs (Tirer à la souris, outil d'abord, consignes, mesures dans la vue) |
| `fastcad_reparer.py` | outils de l'onglet Réparer : analyse et correction des formes, sans interface (testé par `tests/test_reparer.py`) |
| `fastcad_maj.py` | vérification, téléchargement et installation des mises à jour |

Une modification du dépôt arrive dans l'application à la version publiée suivante.

**Réglages personnels qui survivent aux mises à jour** : crée `~/Library/Application Support/FastCad/fastcad_perso.py` avec les valeurs à changer, par exemple :

```python
THEME = "clair"
MISE_A_JOUR = {"verifier_au_demarrage": False, "intervalle_heures": 24, "depot": None}
```

## Formats

| Import | Export |
|---|---|
| STEP, IGES, BREP, STL, OBJ, DXF, DWG*, SVG, FCStd | STEP, IGES, BREP, STL, OBJ, DXF, DWG*, SVG, FCStd |

\* DWG : nécessite le convertisseur gratuit ODA File Converter.

## Utilisation (façon SpaceClaim)

- **Outil d'abord ou sélection d'abord** : clique un outil (ou sa touche), puis sélectionne ; ou sélectionne puis clique l'outil. L'outil actif est allumé dans le ruban et une consigne s'affiche en haut de la vue. `Échap` quitte l'outil.
- **Tirer (P)** : clique une face, puis glisse-la (ou sa flèche orange) ; un aperçu et la valeur suivent la souris. `Maj` pendant le glisser : pas de 1 mm. Tape un nombre puis `Entrée` pour une cote exacte. Sur un trou ou un bossage : le glisser ou la valeur tapée change le diamètre. Sur une arête : tape le rayon du congé (`Tab` : chanfrein). L'outil reste actif et la face reste sélectionnée pour continuer.
- **Combler (F)** : sélectionne les faces (Maj pour plusieurs), puis `Entrée`. L'outil reste actif.
- **Mesures** : clique deux éléments (ou un pour le rayon) ; le résultat s'affiche dans la vue. L'outil reste actif.
- **Esquisse** : les outils de dessin (polyligne, ligne, rectangle, cercle, arc, oblong, polygone, cercle et arc par 3 points, ellipse, spline, point) sont toujours dans l'onglet Esquisse. Hors esquisse, un clic en ouvre une sur la face plane ou le plan sélectionné (sinon le plan XY) et lance l'outil. Modifier (congé, chanfrein, ajuster, décaler, prolonger, scinder, projeter, construction), contraintes et « Terminer » s'activent dans l'esquisse ; Extruder et Révolution sont dans le même onglet, pour la suite.
- **Tirer, Déplacer, Combler dans une esquisse ouverte** :
  - **Tirer** ferme l'esquisse et tire une de ses zones fermées en volume (clic sur la zone s'il y en a plusieurs, puis glisser ou valeur tapée) ; sur un corps, + ajoute et - enlève. Tirer reste ensuite actif sur la face obtenue.
  - **Déplacer** pose deux flèches et un anneau sur les courbes sélectionnées : glisser une flèche les déplace, l'anneau les tourne (Maj : pas de 1 mm ou 15°, valeur tapée possible, Tab change de poignée). Les courbes reliées suivent.
  - **Combler** : un clic sur un congé ou un chanfrein le retire et prolonge les deux segments voisins jusqu'à leur coin.
- Les messages s'affichent dans la vue, sans fenêtre à fermer.

## Navigation

| Souris | Action |
|---|---|
| clic gauche | sélectionner |
| clic droit glissé | tourner |
| clic droit simple | menu contextuel |
| molette enfoncée glissée | translater |
| molette | zoom (au curseur) |

Sens de la molette : `NAVIGATION["inverser_zoom"]`.

## Raccourcis

Ils fonctionnent quel que soit l'onglet affiché.

| Touche | Action | Touche | Action |
|---|---|---|---|
| P | Tirer | H | Vue isométrique |
| M | Déplacer | Z | Ajuster tout |
| F | Combler | Maj + Z | Ajuster la sélection |
| I | Combiner | Espace | Masquer |
| K | Esquisse | Maj + Espace | Isoler |
| E | Extruder | Cmd + Maj + H | Tout afficher |
| Cmd + Z | Annuler | Cmd + Maj + Z | Rétablir |
| Échap | quitter l'outil | Entrée | valider |
| L, R, C, A | ligne, rectangle, cercle, arc (ouvre une esquisse si besoin) | D | cote (en esquisse) |

## En cas de souci

- **Affichage** : dans `fastcad_perso.py`, mets `MAC = {"titre_integre": False, "verre": False, "materiau": "barre_laterale"}`.
- **« FastCad est endommagé »** : l'image a été téléchargée par le navigateur et la signature locale n'est pas reconnue. Supprime l'application, puis réinstalle depuis l'image ; en dernier recours, retire l'attribut de quarantaine :

```zsh
xattr -dr com.apple.quarantine /Applications/FastCad.app
```

- **Ancienne installation** (avant les images disque, dans `~/Applications`) : mets `~/Applications/FastCad.app` à la corbeille. Au premier lancement, la nouvelle version range les anciens modules du profil dans `Ancienne installation/`.

## Licence

FastCad embarque FreeCAD (LGPL 2.1 ou ultérieure) et ses bibliothèques, avec leurs licences d'origine ; voir `packaging/A_PROPOS.txt`. Le dépôt doit être **public** pour que la mise à jour depuis l'application fonctionne sans identifiant.

## Ce qui reste de FreeCAD en coulisse (invisible, nécessaire)

- Le menu Aide : FreeCAD plante s'il n'existe plus ; il est gardé mais masqué.
- La commande « Clarifier la sélection » : FreeCAD en a besoin pour le clic droit ; elle est rangée dans un menu jamais affiché.
- L'atelier Sketcher s'active brièvement en édition d'esquisse : FastCad reprend la main aussitôt et neutralise ses raccourcis concurrents.
