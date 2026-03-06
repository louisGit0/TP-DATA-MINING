-- =====================================================
-- Script final - Schéma MySQL (foot_data)
-- Tables: competitions, teams, matches, match_scores
-- =====================================================

CREATE DATABASE IF NOT EXISTS foot_data
CHARACTER SET utf8mb4
COLLATE utf8mb4_0900_ai_ci;

USE foot_data;

-- Repartir de zéro
DROP TABLE IF EXISTS match_scores;
DROP TABLE IF EXISTS matches;
DROP TABLE IF EXISTS teams;
DROP TABLE IF EXISTS competitions;

-- =====================================================
-- 1) competitions
-- =====================================================
CREATE TABLE IF NOT EXISTS competitions (
  competition_id INT PRIMARY KEY,
  name           VARCHAR(255) NOT NULL,
  code           VARCHAR(32) NULL,
  type           VARCHAR(32) NULL,
  emblem         VARCHAR(1024) NULL,
  updated_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- =====================================================
-- 2) teams
-- =====================================================
CREATE TABLE IF NOT EXISTS teams (
  team_id     INT PRIMARY KEY,
  name        VARCHAR(255) NOT NULL,
  short_name  VARCHAR(255) NULL,
  tla         VARCHAR(8) NULL,
  crest       VARCHAR(1024) NULL,
  updated_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
               ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- =====================================================
-- 3) matches
-- =====================================================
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

  -- champs JSON (ajoutés car utilisés par le script Python)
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

-- =====================================================
-- 4) match_scores
-- =====================================================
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
