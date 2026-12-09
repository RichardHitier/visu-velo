# visu-velo

Sept usages principaux :

| Je veux…                       | Commande                                                      |
|--------------------------------|---------------------------------------------------------------|
| ods 2 PNG                      | `python show_graphs.py plot ProgrammeCyclo_25-26.ods`         |
| intervals.ico 2 ods            | `python download_intervals.py ProgrammeCyclo_26-27.ods`       |
| view opennrunner  trajectories | `gunicorn visu_velo_web:app` → http://127.0.0.1:8000/routes |
| saison sortie par sortie (web) | `gunicorn visu_velo_web:app` → http://127.0.0.1:8000/rides    |
| 52 semaines de la saison (web) | `gunicorn visu_velo_web:app` → http://127.0.0.1:8000/weeks    |
| km des 52 dernières semaines   | `python show_graphs.py weeks`                                 |
| km de toutes les semaines      | `python show_graphs.py years`                                 |

Toujours activer l'env avant : `workon visu-velo`.

## 1. PNG de la saison

    python show_graphs.py plot ProgrammeCyclo_25-26.ods        # → ProgrammeCyclo_25-26.png
    python show_graphs.py plot ProgrammeCyclo_25-26.ods show   # affiche au lieu d'enregistrer

Le PNG est écrit dans le dossier courant. Il contient trois graphiques : le D+, les km par jour colorés par zone, et les km par semaine avec le cumul.

## 2. Remplir l'ODS depuis intervals.icu

    export INTERVALS_API_KEY=...  INTERVALS_ATHLETE_ID=...
    python download_intervals.py ProgrammeCyclo_26-27.ods --dry-run         # liste sans écrire
    python download_intervals.py ProgrammeCyclo_26-27.ods                   # écrit dans le fichier
    python download_intervals.py ProgrammeCyclo_26-27.ods --output OUT.ods  # écrit ailleurs

La saison vient du nom du fichier (26-27, donc du 01/11/2026 au 31/10/2027). Seules les dates absentes du Journal sont ajoutées. `type`, `zone` et le commentaire restent à remplir à la main.

### Ancienne saison sans Journal (22-23)

    python historique_to_journal.py /home/richard/03COMMON/0000velo/ProgrammeCyclo_22-23.ods --dry-run
    python historique_to_journal.py /home/richard/03COMMON/0000velo/ProgrammeCyclo_22-23.ods

Ajoute une feuille Journal remplie depuis la feuille Historique (sorties vélo seulement ; `type` et `zone` vides, RPE, FC max et V max en commentaire). Une copie `.bak` est faite avant. Refuse si le Journal existe déjà.

## 3. Carte des parcours

    python download_openrunner.py --activity   # JSON manquants → data/openrunner/<id>.json
    python download_openrunner.py              # GPX manquants  → data/openrunner/<id>.gpx
    gunicorn visu_velo_web:app                 # puis http://127.0.0.1:8000/routes

La carte lit uniquement les JSON : tracé, km, D+ et cols. Les GPX ne servent que de sauvegarde. Les fichiers déjà présents ne sont pas retéléchargés.

### Un parcours a changé sur OpenRunner

    python download_openrunner.py --activity --force

1. `--force` retélécharge tous les JSON (environ 1 min pour 144 parcours ; pas d'option pour un seul).
2. Relancer gunicorn : les parcours sont gardés en cache.

Pour un nouveau parcours, l'ajouter d'abord à `openrunner_routes.json` : le script lit cette liste mais ne la crée pas.

### Sorties réelles, depuis intervals.icu

    export INTERVALS_API_KEY=...  INTERVALS_ATHLETE_ID=...
    python download_intervals_tracks.py                      # 60 derniers jours → data/intervals/<id>.json
    python download_intervals_tracks.py --oldest 2020-01-01  # tout l'historique, la première fois

Puis http://127.0.0.1:8000/routes?source=intervals, ou le bouton « intervals.icu » en haut de la carte (« OpenRunner » pour revenir aux parcours).

Un fichier par sortie vélo, tracé simplifié à une dizaine de mètres près. Les sorties déjà présentes ne sont pas retéléchargées. Une sortie sans GPS (home trainer) est notée, vide, pour ne pas être redemandée. Les sorties importées de Strava sont ignorées : intervals.icu ne donne pas leurs données. Les nouvelles sorties apparaissent sans relancer le site.

Sur le VPS, la mise à jour de la nuit (`deploy/update.sh`) télécharge les 60 derniers jours. Pour l'historique, une fois, depuis le compte `debian` :

    cd ~/visu-velo && set -a && . ~/.config/visu-velo/intervals.env && set +a \
        && .venv/bin/python download_intervals_tracks.py --oldest 2020-01-01

## Site web en local

    workon visu-velo
    gunicorn --reload visu_velo_web:app   # Ctrl+C pour arrêter

| Page                           | Contenu                                  |
|--------------------------------|------------------------------------------|
| http://127.0.0.1:8000/rides    | la saison sortie par sortie (3 panneaux) |
| http://127.0.0.1:8000/weeks    | les 52 semaines de la saison             |
| http://127.0.0.1:8000/routes   | les parcours OpenRunner, ou les sorties intervals.icu (`?source=intervals`) |

`?unit=minutes` affiche les durées (en minutes) au lieu des km, `?season=25-26` une autre saison ; les liens ◀ ▶ et « voir en … » de chaque page font la même chose.
Les ODS sont lus dans `/home/richard/03COMMON/0000velo`, sauf si `VISU_VELO_ODS_DIR` indique un autre dossier.

Le bouton « Update from intervals.icu », à droite du menu, lance tout de suite la mise à jour de la nuit (`deploy/update.sh` : traces des 60 derniers jours, puis nouvelles sorties dans l'ODS de la saison). La page suivante montre ce que le script a affiché, avec un lien « Retour » vers la page de départ, dont les graphes sont alors à jour. C'est le même script en local et sur le VPS : en local, il écrit donc dans les ODS de `/home/richard/03COMMON/0000velo`. Le script charge lui-même les clés depuis `~/.config/visu-velo/intervals.env` (sur le VPS) ; sans ce fichier (sur le PC), il prend `INTERVALS_API_KEY` et `INTERVALS_ATHLETE_ID` dans l'environnement de gunicorn. `gunicorn.conf.py` (lu automatiquement depuis le dépôt) porte le délai à 120 s, pour une mise à jour longue.

## 4. Km des 52 dernières semaines

    export INTERVALS_API_KEY=...  INTERVALS_ATHLETE_ID=...
    python show_graphs.py weeks        # → semaines_AAAA-MM-JJ.png
    python show_graphs.py weeks show   # affiche au lieu d'enregistrer

Une grille de 4 × 13 carrés, un par semaine (du lundi au dimanche), jusqu'à la semaine en cours incluse. La couleur va du bleu clair au bleu foncé selon les km ; une semaine sans sortie est grise. Les km viennent directement d'intervals.icu (sorties vélo uniquement), pas des ODS.
La couleur suit une échelle fixe de 0 à 120 km : du bleu clair au bleu foncé, puis du violet au rouge au-delà d'environ 80 km.

## 5. Km de toutes les semaines, année par année

    python show_graphs.py years        # → annees.png
    python show_graphs.py years show   # affiche au lieu d'enregistrer

Lit tous les `ProgrammeCyclo_YY-YY.ods` de `/home/richard/03COMMON/0000velo/` (feuille Journal). Un bloc de 13 × 4 semaines ISO par année, avec l'année et son total à gauche. Chaque carré porte son numéro de semaine et ses km, avec la même échelle de couleurs que la grille des 52 semaines.
