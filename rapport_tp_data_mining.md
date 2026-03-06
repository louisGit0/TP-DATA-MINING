# Rapport TP Data Mining -- Pipeline de donnees football

**Matiere** : Data Mining
**Annee** : 2e annee
**Technologie** : Python 3.12, MySQL 8, API REST
**Base de donnees** : foot_data
**API** : football-data.org (endpoint /v4/matches)

---

## Table des matieres

1. Analyse de la documentation de l'API
2. Modelisation des donnees
3. Couche Bronze
4. Nettoyage et normalisation
5. Creation des tables
6. Modele Silver
7. Transformation Silver
8. Expression des besoins metiers
9. Couche Gold -- Vues analytiques
10. Visualisation des donnees

---

## 1. Analyse de la documentation de l'API

### 1.1 Presentation de football-data.org

football-data.org est une API REST publique qui fournit des donnees sur le football mondial : matchs, competitions, equipes, classements. Elle couvre les grands championnats europeens (Premier League, Ligue 1, Bundesliga, Serie A, La Liga) ainsi que des competitions internationales (Copa Libertadores, Championship).

L'endpoint principal utilise dans ce projet est :

```
GET https://api.football-data.org/v4/matches
```

Cet endpoint retourne la liste des matchs du jour ou d'une plage de dates donnee.

### 1.2 Authentification

L'acces a l'API necessite un token gratuit (plan TIER_ONE). Ce token est passe dans le header HTTP de chaque requete :

```
X-Auth-Token: <votre_token>
```

Le plan gratuit donne acces aux principales competitions mais avec certaines limitations.

### 1.3 Structure JSON de la reponse

La reponse de l'endpoint /v4/matches a la structure suivante :

```
{
  "filters": { "dateFrom": "...", "dateTo": "...", "permission": "TIER_ONE" },
  "resultSet": { "count": 9, "competitions": "CLI,BSA,...", "first": "...", "last": "..." },
  "matches": [
    {
      "id": 553204,
      "utcDate": "2026-02-06T00:30:00Z",
      "status": "FINISHED",
      "matchday": 1,
      "stage": "ROUND_1",
      "group": null,
      "lastUpdated": "2026-02-06T02:59:57Z",
      "competition": { "id": 2152, "name": "Copa Libertadores", "code": "CLI", "type": "CUP", "emblem": "..." },
      "area": { "id": 2220, "name": "South America", "code": "SAM", "flag": "..." },
      "season": { "id": 2466, "startDate": "...", "endDate": "...", "currentMatchday": 1, "winner": null },
      "homeTeam": { "id": 11246, "name": "Juventud de Las Piedras", "shortName": "Juventud", "tla": "Juv", "crest": "..." },
      "awayTeam": { "id": 9377, "name": "Universidad Catolica", "shortName": "...", "tla": "UNI", "crest": "..." },
      "score": {
        "winner": "AWAY_TEAM",
        "duration": "REGULAR",
        "fullTime": { "home": 0, "away": 1 },
        "halfTime": { "home": 0, "away": 0 }
      },
      "odds": { "msg": "..." },
      "referees": [ { "id": 206800, "name": "...", "type": "REFEREE", "nationality": "..." } ]
    }
  ]
}
```

### 1.4 Champs importants identifies

| Champ | Type | Description |
|-------|------|-------------|
| id | entier | Identifiant unique du match |
| utcDate | string ISO 8601 | Date et heure du match en UTC |
| status | string | Statut du match (TIMED, IN_PLAY, FINISHED) |
| competition.id | entier | Identifiant de la competition |
| homeTeam.id / awayTeam.id | entier | Identifiants des equipes |
| score.winner | string | Equipe gagnante (HOME_TEAM, AWAY_TEAM, DRAW, null) |
| score.fullTime | objet | Score final (home, away) |
| score.halfTime | objet | Score a la mi-temps |
| matchday | entier | Journee de championnat |
| stage | string | Phase de la competition |

### 1.5 Limites techniques

- **Rate limiting** : le plan gratuit limite a 10 requetes par minute.
- **Couverture** : seules les competitions TIER_ONE sont accessibles (grandes ligues europeennes + quelques cups).
- **Donnees en temps reel** : les scores sont mis a jour regulierement mais ne sont pas du streaming.
- **Odds** : les cotes de paris ne sont pas disponibles dans le plan gratuit.
- **Format de date** : toutes les dates sont en ISO 8601 avec suffixe "Z" (UTC).

---

## 2. Modelisation des donnees

### 2.1 Identification des entites

En analysant la structure JSON, on identifie 4 entites principales :

1. **Competition** : represente un championnat ou une coupe (ex: Ligue 1, Premier League)
2. **Team (Equipe)** : represente un club de football
3. **Match** : represente une rencontre entre deux equipes dans une competition
4. **Match Score** : represente le resultat d'un match (score, gagnant)

### 2.2 Schema relationnel

```
competitions (1) ----< (N) matches
teams (1)        ----< (N) matches (en tant que home_team)
teams (1)        ----< (N) matches (en tant que away_team)
matches (1)      ----  (1) match_scores
```

En notation textuelle :

```
[competitions]          [teams]
  competition_id (PK)     team_id (PK)
  name                    name
  code                    short_name
  type                    tla
  emblem                  crest

        |                    |  |
        |                    |  |
        v                    v  v

              [matches]
              match_id (PK)
              utcdate
              status, stage, group_name, matchday
              competition_id (FK -> competitions)
              home_team_id   (FK -> teams)
              away_team_id   (FK -> teams)
              season_json, area_json, odds_json, referees_json
                    |
                    |
                    v
              [match_scores]
              match_id (PK, FK -> matches)
              winner, duration
              full_time_json, half_time_json
```

### 2.3 Justification des cles primaires et etrangeres

- **competition_id** (PK de competitions) : c'est l'identifiant fourni directement par l'API. On l'utilise comme cle primaire car il est unique et stable.
- **team_id** (PK de teams) : meme logique, identifiant unique de l'API.
- **match_id** (PK de matches) : identifiant unique du match dans l'API.
- **match_id** (PK de match_scores) : relation 1:1 avec matches. Un match a exactement un score.
- **competition_id** (FK dans matches) : chaque match appartient a une competition.
- **home_team_id et away_team_id** (FK dans matches) : chaque match implique deux equipes. On utilise deux cles etrangeres distinctes vers la meme table teams.

### 2.4 Pourquoi certains champs sont stockes en JSON

Certaines donnees de l'API sont complexes et ne sont pas directement utiles pour l'analyse relationnelle. On a choisi de les stocker en colonnes JSON dans MySQL :

- **season_json** : contient les infos de saison (dates debut/fin, journee courante). Ce sont des metadonnees qu'on n'exploite pas dans nos jointures.
- **area_json** : contient la zone geographique (continent/pays). C'est informatif mais pas central pour notre analyse.
- **odds_json** : contient les cotes de paris (non disponibles dans le plan gratuit).
- **referees_json** : liste des arbitres. Donnee souvent vide avec le plan gratuit.

Ce choix evite de creer des tables supplementaires pour des donnees secondaires, tout en les conservant pour une eventuelle exploitation future.

---

## 3. Couche Bronze

### 3.1 Definition

La couche Bronze represente le stockage brut des donnees, telles qu'elles sont recues de la source (l'API). L'objectif est de conserver une copie fidele de la donnee originale sans aucune transformation.

### 3.2 Le fichier matches_raw.json

Dans notre projet, la couche Bronze est materialisee par le fichier `matches_raw.json`. Ce fichier contient la reponse JSON brute de l'endpoint /v4/matches, exactement telle que l'API l'a renvoyee.

Contenu de notre fichier Bronze :
- 9 matchs du 6 fevrier 2026
- 9 competitions differentes (Copa Libertadores, Serie A Bresilienne, Eredivisie, Bundesliga, Serie A, Ligue 1, La Liga, Premier League, Championship)
- 18 equipes

### 3.3 Pourquoi on ne transforme pas en Bronze

Le principe fondamental de la couche Bronze est l'immutabilite : on ne modifie jamais la donnee brute. Cela permet :

1. **Tracabilite** : on peut toujours revenir a la source originale en cas de probleme.
2. **Reproductibilite** : si le pipeline de transformation change, on peut relancer a partir du meme fichier Bronze.
3. **Audit** : on peut verifier que les transformations appliquees sont correctes en comparant avec la source.

Le fichier JSON brut joue donc le role d'archive de la donnee source.

---

## 4. Nettoyage et normalisation

### 4.1 Conversion des dates ISO 8601 vers DATETIME MySQL

L'API retourne les dates au format ISO 8601 avec le suffixe "Z" (indiquant UTC) :

```
"utcDate": "2026-02-06T00:30:00Z"
```

MySQL attend un format DATETIME sans timezone : `2026-02-06 00:30:00`.

La fonction Python suivante effectue cette conversion :

```python
def parse_iso_utc_to_mysql_dt(s: str) -> str:
    if s is None:
        return None
    s = s.replace("Z", "+00:00")
    dt = datetime.fromisoformat(s)
    dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt.strftime("%Y-%m-%d %H:%M:%S")
```

Etapes :
1. On remplace "Z" par "+00:00" pour le rendre compatible avec `fromisoformat`.
2. On parse la chaine en objet `datetime`.
3. On normalise en UTC puis on supprime l'info de timezone.
4. On formate en chaine compatible MySQL.

### 4.2 Gestion des relations

Le JSON de l'API imbrique les donnees (competition, equipes, score sont a l'interieur de chaque match). Pour inserer en base relationnelle, on doit :

1. Extraire la competition et l'inserer/mettre a jour dans la table `competitions`.
2. Extraire les deux equipes et les inserer/mettre a jour dans la table `teams`.
3. Inserer le match avec les cles etrangeres vers competitions et teams.
4. Inserer le score avec la cle etrangere vers matches.

L'ordre d'insertion est important a cause des contraintes de cles etrangeres : competitions et teams doivent etre inseres avant matches, et matches avant match_scores.

### 4.3 Gestion des valeurs NULL

Certains champs peuvent etre absents ou nuls dans la reponse API :

- `group` est souvent `null` (pas de groupe dans les ligues classiques).
- `score.winner` est `null` quand le match n'a pas encore ete joue.
- `score.fullTime.home` et `away` sont `null` pour les matchs non joues.
- `referees` est souvent un tableau vide dans le plan gratuit.

Le script Python utilise `.get()` pour acceder aux champs de maniere securisee, ce qui retourne `None` si le champ est absent. Les colonnes MySQL correspondantes acceptent les valeurs NULL.

### 4.4 Probleme BOM rencontre

Lors de la premiere lecture du fichier `matches_raw.json`, une erreur de parsing JSON est survenue. Le probleme venait d'un BOM (Byte Order Mark) UTF-8 insere au debut du fichier. Ce caractere invisible (EF BB BF en hexadecimal) est parfois ajoute par certains editeurs ou par PowerShell lors de la sauvegarde du fichier.

La solution a ete d'utiliser l'encodage `utf-8-sig` a la place de `utf-8` lors de l'ouverture du fichier :

```python
with open(JSON_PATH, "r", encoding="utf-8-sig") as f:
    payload = json.load(f)
```

L'encodage `utf-8-sig` ignore automatiquement le BOM s'il est present.

---

## 5. Creation des tables

Voici le script SQL complet utilise pour creer le schema de la base de donnees :

```sql
CREATE DATABASE IF NOT EXISTS foot_data
CHARACTER SET utf8mb4
COLLATE utf8mb4_0900_ai_ci;

USE foot_data;

-- Suppression dans l'ordre inverse des dependances
DROP TABLE IF EXISTS match_scores;
DROP TABLE IF EXISTS matches;
DROP TABLE IF EXISTS teams;
DROP TABLE IF EXISTS competitions;

-- 1) Table competitions
CREATE TABLE IF NOT EXISTS competitions (
  competition_id INT PRIMARY KEY,
  name           VARCHAR(255) NOT NULL,
  code           VARCHAR(32) NULL,
  type           VARCHAR(32) NULL,
  emblem         VARCHAR(1024) NULL,
  updated_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- 2) Table teams
CREATE TABLE IF NOT EXISTS teams (
  team_id     INT PRIMARY KEY,
  name        VARCHAR(255) NOT NULL,
  short_name  VARCHAR(255) NULL,
  tla         VARCHAR(8) NULL,
  crest       VARCHAR(1024) NULL,
  updated_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
               ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- 3) Table matches
CREATE TABLE IF NOT EXISTS matches (
  match_id       INT PRIMARY KEY,
  utcdate        DATETIME NOT NULL,

  status         VARCHAR(32) NOT NULL,
  stage          VARCHAR(64) NULL,
  group_name     VARCHAR(64) NULL,
  matchday       INT NULL,
  last_updated   DATETIME NULL,

  competition_id INT NOT NULL,
  home_team_id   INT NOT NULL,
  away_team_id   INT NOT NULL,

  season_json    JSON NULL,
  area_json      JSON NULL,
  odds_json      JSON NULL,
  referees_json  JSON NULL,

  created_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                 ON UPDATE CURRENT_TIMESTAMP,

  CONSTRAINT fk_matches_competition
    FOREIGN KEY (competition_id) REFERENCES competitions(competition_id),
  CONSTRAINT fk_matches_home_team
    FOREIGN KEY (home_team_id) REFERENCES teams(team_id),
  CONSTRAINT fk_matches_away_team
    FOREIGN KEY (away_team_id) REFERENCES teams(team_id),

  INDEX idx_matches_utcdate (utcdate),
  INDEX idx_matches_status (status),
  INDEX idx_matches_competition_date (competition_id, utcdate)
) ENGINE=InnoDB;

-- 4) Table match_scores
CREATE TABLE IF NOT EXISTS match_scores (
  match_id       INT PRIMARY KEY,

  winner         VARCHAR(16) NULL,
  duration       VARCHAR(32) NULL,

  full_time_json JSON NULL,
  half_time_json JSON NULL,

  updated_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                 ON UPDATE CURRENT_TIMESTAMP,

  CONSTRAINT fk_scores_match
    FOREIGN KEY (match_id) REFERENCES matches(match_id)
) ENGINE=InnoDB;
```

Points importants :
- Les tables sont supprimees dans l'ordre inverse des dependances (match_scores, puis matches, puis teams/competitions) pour respecter les contraintes FK.
- On utilise `utf8mb4` pour supporter les caracteres speciaux (accents, etc.).
- Des index sont crees sur les colonnes les plus frequemment utilisees dans les requetes (utcdate, status, competition_id).

---

## 6. Modele Silver

### 6.1 Explication du modele relationnel

La couche Silver represente les donnees nettoyees, structurees et normalisees dans un schema relationnel. C'est le passage du JSON brut (Bronze) vers des tables MySQL exploitables.

Notre modele Silver est compose de 4 tables :

| Table | Role | Type |
|-------|------|------|
| competitions | Reference des competitions | Dimension |
| teams | Reference des equipes | Dimension |
| matches | Fait central : une rencontre | Fait |
| match_scores | Detail du resultat d'un match | Fait |

### 6.2 Separation faits / dimensions

En modelisation de donnees, on distingue :

- **Tables de dimension** : contiennent les donnees descriptives (qui, quoi). Elles changent peu. Ici : `competitions` et `teams`.
- **Tables de fait** : contiennent les evenements mesurables (quand, combien). Ici : `matches` et `match_scores`.

La table `matches` est la table de fait centrale. Elle reference les dimensions via les cles etrangeres (competition_id, home_team_id, away_team_id).

### 6.3 Logique analytique

Ce modele permet de repondre a des questions comme :
- Quels matchs ont lieu dans une competition donnee ?
- Quels sont les resultats d'une equipe ?
- Combien de matchs sont termines / programmes / en cours ?
- Quel est le score moyen par competition ?

Les jointures entre les tables de fait et de dimension permettent de combiner les informations pour produire des analyses.

---

## 7. Transformation Silver

### 7.1 Explication du script Python (load_matches.py)

Le script `load_matches.py` est responsable de la transformation Bronze vers Silver. Il lit le JSON brut et insere les donnees dans MySQL.

### 7.2 Ordre d'insertion

L'ordre d'insertion respecte les contraintes de cles etrangeres :

1. **competitions** : inserees en premier car `matches` les reference.
2. **teams** : inserees ensuite car `matches` les reference.
3. **matches** : inserees apres les dimensions car elles referencent competitions et teams.
4. **match_scores** : inserees en dernier car elles referencent matches.

Pour chaque match dans le JSON, le script effectue ces 4 insertions dans cet ordre.

### 7.3 Strategie UPSERT

Le script utilise la clause `INSERT ... ON DUPLICATE KEY UPDATE` de MySQL. Cette technique, appelee UPSERT, permet de :

- **Inserer** la ligne si elle n'existe pas encore (la cle primaire n'existe pas).
- **Mettre a jour** la ligne si elle existe deja (la cle primaire est deja presente).

Exemple pour les competitions :

```sql
INSERT INTO competitions (competition_id, name, code, type, emblem)
VALUES (%s, %s, %s, %s, %s)
ON DUPLICATE KEY UPDATE
  name=VALUES(name),
  code=VALUES(code),
  type=VALUES(type),
  emblem=VALUES(emblem)
```

L'interet est de pouvoir relancer le script plusieurs fois sans erreur de doublons. C'est important car les memes competitions et equipes apparaissent dans plusieurs matchs.

### 7.4 Gestion des erreurs

Le script utilise un bloc `try/except/finally` avec gestion transactionnelle :

- `autocommit=False` : les insertions ne sont pas validees immediatement.
- `conn.commit()` : toutes les insertions sont validees en une seule fois si tout se passe bien.
- `conn.rollback()` : en cas d'erreur, toutes les insertions sont annulees. La base reste dans un etat coherent.
- `conn.close()` : la connexion est toujours fermee, meme en cas d'erreur.

### 7.5 Resultats de l'ingestion

Apres execution du script :
- 9 competitions inserees (avec des UPSERT, donc pas de doublons)
- 18 equipes inserees
- 9 matchs inseres
- 9 scores inseres

---

## 8. Expression des besoins metiers

### 8.1 Contexte

Avant de creer la couche Gold (couche analytique), il faut definir les besoins metiers auxquels les donnees doivent repondre. On se place du point de vue d'un utilisateur final (journaliste sportif, analyste, parieur) qui souhaite exploiter les donnees de matchs.

### 8.2 Besoins identifies

**Besoin 1 -- Calendrier des matchs**
En tant qu'utilisateur, je veux voir le calendrier des matchs a venir avec la date, l'heure, les equipes et la competition, pour savoir quand regarder un match.

**Besoin 2 -- Resultats par equipe**
En tant qu'utilisateur, je veux consulter les resultats d'une equipe (victoires, defaites, nuls, buts marques, buts encaisses), pour evaluer ses performances.

**Besoin 3 -- Matchs par competition**
En tant qu'utilisateur, je veux voir tous les matchs d'une competition donnee avec leur statut et leur score, pour suivre l'avancement du championnat.

**Besoin 4 -- Statut des matchs**
En tant qu'utilisateur, je veux savoir combien de matchs sont termines, en cours ou programmes, pour avoir une vue d'ensemble de l'activite.

---

---

## 9. Couche Gold -- Vues analytiques

### 9.1 Definition

La couche Gold represente les donnees prets a l'emploi pour les utilisateurs finaux. Elle est construite au-dessus de la couche Silver et expose des vues pre-calculees qui repondent directement aux besoins metiers identifies en section 8. Ces vues evitent aux utilisateurs d'ecrire des jointures complexes.

### 9.2 Les 4 vues creees (schema_gold.sql)

**Vue 1 -- v_calendrier**

Repond au besoin 1 (calendrier des matchs). Jointure entre `matches`, `competitions`, et `teams` (deux fois : domicile et exterieur). Expose la date, la competition, les deux equipes, le statut et la phase.

```sql
SELECT m.match_id, m.utcdate AS date_heure_utc,
       c.name AS competition, c.type AS type_competition,
       ht.name AS equipe_domicile, at.name AS equipe_exterieur,
       m.status AS statut, m.matchday AS journee, m.stage AS phase
FROM matches m
JOIN competitions c  ON m.competition_id = c.competition_id
JOIN teams       ht  ON m.home_team_id   = ht.team_id
JOIN teams       at  ON m.away_team_id   = at.team_id
ORDER BY m.utcdate;
```

**Vue 2 -- v_resultats_equipes**

Repond au besoin 2 (resultats par equipe). Calcule victoires, nuls, defaites, buts marques et buts encaisses. Utilise l'operateur JSON `->>` de MySQL pour extraire les valeurs `home` et `away` depuis `full_time_json`. Ne porte que sur les matchs `FINISHED`.

Logique de victoire : une equipe gagne si elle joue a domicile et que `winner = 'HOME_TEAM'`, ou si elle joue a l'exterieur et que `winner = 'AWAY_TEAM'`.

**Vue 3 -- v_matchs_par_competition**

Repond au besoin 3 (matchs par competition). Ajoute les scores `buts_domicile` et `buts_exterieur` extraits depuis `full_time_json`. Permet de filtrer facilement par competition dans un outil de reporting.

**Vue 4 -- v_statut_matchs**

Repond au besoin 4 (statut des matchs). Compte le nombre de matchs par statut et calcule leur pourcentage avec la fonction de fenetre `SUM(...) OVER ()`.

```sql
SELECT status AS statut,
       COUNT(*) AS nombre_matchs,
       ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 1) AS pourcentage
FROM matches
GROUP BY status;
```

### 9.3 Comment appliquer les vues

```bash
mysql -u foot_user -p foot_data < schema_gold.sql
```

Puis pour interroger :

```sql
SELECT * FROM v_calendrier;
SELECT * FROM v_resultats_equipes;
SELECT * FROM v_statut_matchs;
```

### 9.4 Resultats obtenus

Avec les 9 matchs du 6 fevrier 2026 :

| Statut   | Nombre | Pourcentage |
|----------|--------|-------------|
| TIMED    | 7      | 77.8 %      |
| FINISHED | 1      | 11.1 %      |
| IN_PLAY  | 1      | 11.1 %      |

Le seul match termine (FINISHED) est Cruzeiro EC 1-2 Coritiba FBC (Campeonato Brasileiro Serie A).

---

## 10. Visualisation des donnees

### 10.1 Outil utilise

La visualisation est realisee en Python avec la bibliotheque **matplotlib**. Le script `visualisation.py` se connecte a MySQL, interroge les vues Gold et genere 4 graphiques exportes en PNG.

Installation :
```bash
pip install matplotlib mysql-connector-python
```

Execution :
```bash
python visualisation.py
```

### 10.2 Les 4 graphiques generes

**Graphique 1 -- Repartition des matchs par statut (camembert)**

Interroge `v_statut_matchs`. Montre visuellement que la majorite des matchs (77.8 %) sont programmes (TIMED), ce qui est attendu car les donnees correspondent a une plage de quelques heures le 6 fevrier 2026.

Fichier genere : `graph_statut.png`

**Graphique 2 -- Nombre de matchs par competition (barres horizontales)**

Interroge `v_matchs_par_competition`. Montre que chaque competition presente exactement 1 match sur la periode, illustrant la diversite des championnats couverts (Copa Libertadores, Bundesliga, Premier League, Ligue 1, etc.).

Fichier genere : `graph_competitions.png`

**Graphique 3 -- Scores des matchs termines (barres groupees)**

Interroge `v_matchs_par_competition` avec filtre `statut = 'FINISHED'`. Affiche le score domicile vs exterieur pour chaque match termine. Buts domicile en rouge, buts exterieur en bleu.

Resultat visible : Cruzeiro 1 - Coritiba 2.

Fichier genere : `graph_scores.png`

**Graphique 4 -- Calendrier des matchs par heure UTC (timeline)**

Interroge `v_calendrier`. Affiche tous les matchs de la journee ordonnes par heure, avec une couleur par competition. Permet de voir la distribution temporelle des matchs (certains a 00h30, la majorite entre 19h et 20h01 UTC).

Fichier genere : `graph_calendrier.png`

### 10.3 Architecture du script

Le script est organise en fonctions independantes, une par graphique. La fonction `fetch_all(query)` centralise la connexion MySQL et retourne les colonnes et les lignes, ce qui evite la repetition du code de connexion.

```python
def fetch_all(query):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(query)
    rows = cur.fetchall()
    cols = [d[0] for d in cur.description]
    conn.close()
    return cols, rows
```

Chaque graphique est sauvegarde en PNG (`dpi=150`) et affiche a l'ecran via `plt.show()`.

---

## Conclusion

Ce projet a mis en pratique un pipeline de traitement de donnees complet en trois couches :

1. **Bronze** : stockage brut du JSON de l'API dans `matches_raw.json`. Donnee immuable, source de verite.
2. **Silver** : nettoyage, normalisation et insertion dans un schema relationnel MySQL avec 4 tables liees par des cles etrangeres (`schema_foot_data.sql`, `load_matches.py`).
3. **Gold** : 4 vues analytiques (`schema_gold.sql`) repondant directement aux besoins metiers, exploitables sans ecrire de jointures.
4. **Visualisation** : 4 graphiques matplotlib (`visualisation.py`) generant des PNG depuis les vues Gold.

Le pipeline est idempotent grace a la strategie UPSERT : on peut le relancer sans risque de doublons. Le modele Gold en vues SQL offre une couche d'abstraction propre entre la base relationnelle et les outils de reporting ou de visualisation.
