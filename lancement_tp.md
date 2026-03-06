# Lancement du TP

## 1. Creer la base et l'utilisateur (une seule fois)
**Dans MySQL Workbench** (connecte en root) :
```sql
CREATE DATABASE IF NOT EXISTS foot_data CHARACTER SET utf8mb4;
CREATE USER 'foot_user'@'localhost' IDENTIFIED BY 'FootData123!';
GRANT ALL PRIVILEGES ON foot_data.* TO 'foot_user'@'localhost';
FLUSH PRIVILEGES;
```

## 2. Installer les packages Python (une seule fois)
**Dans le terminal VSCode** :
```powershell
pip install mysql-connector-python matplotlib
```

## 3. Creer les tables

**Dans MySQL Workbench** (connecte en foot_user sur foot_data) :
Ouvrir le fichier `schema_foot_data.sql` > executer avec l'eclair (Ctrl+Maj+Enter)

## 4. Charger les donnees
**Dans le terminal VSCode** :
```powershell
python load_matches.py
```

> Le fichier `matches_raw.json` contient uniquement les matchs du 6 fevrier 2026.
> Pour charger d'autres journees, appeler l'API puis relancer `python load_matches.py`.

**Dans le terminal VSCode** (changer les dates) :
```powershell
Invoke-WebRequest `
  -Uri "https://api.football-data.org/v4/matches?dateFrom=2026-03-01&dateTo=2026-03-01" `
  -Headers @{"X-Auth-Token" = "4ca136023c274182a73bc26b83f765a1"} `
  -OutFile matches_raw.json
```

> Modifier `dateFrom` et `dateTo` pour choisir la periode. Les donnees s'ajoutent sans doublons grace aux UPSERT.

## 5. Creer les vues

**Dans MySQL Workbench** (connecte en foot_user sur foot_data) :
Ouvrir le fichier `schema_gold.sql` > executer avec l'eclair (Ctrl+Maj+Enter)

## 6. Lancer les graphiques
**Dans le terminal VSCode** :
```powershell
python visualisation.py
```

Les 4 graphiques s'affichent a l'ecran et sont sauvegardes en PNG dans le dossier tp.
