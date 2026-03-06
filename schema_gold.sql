-- =====================================================
-- Couche Gold - Vues analytiques (foot_data)
-- Repond aux 4 besoins metiers identifies
-- =====================================================

USE foot_data;

-- =====================================================
-- Vue 1 : Calendrier des matchs
-- Besoin : voir le calendrier avec date, equipes, competition
-- =====================================================
CREATE OR REPLACE VIEW v_calendrier AS
SELECT
    m.match_id,
    m.utcdate                          AS date_heure_utc,
    c.name                             AS competition,
    c.code                             AS competition_code,
    c.type                             AS type_competition,
    ht.name                            AS equipe_domicile,
    at.name                            AS equipe_exterieur,
    m.status                           AS statut,
    m.matchday                         AS journee,
    m.stage                            AS phase
FROM matches m
JOIN competitions c  ON m.competition_id = c.competition_id
JOIN teams       ht  ON m.home_team_id   = ht.team_id
JOIN teams       at  ON m.away_team_id   = at.team_id
ORDER BY m.utcdate;

-- =====================================================
-- Vue 2 : Resultats par equipe
-- Besoin : victoires, defaites, nuls, buts marques/encaisses
-- Uniquement les matchs FINISHED
-- =====================================================
CREATE OR REPLACE VIEW v_resultats_equipes AS
SELECT
    t.team_id,
    t.name                                                    AS equipe,
    COUNT(*)                                                  AS matchs_joues,

    SUM(
        CASE
          WHEN m.home_team_id = t.team_id AND ms.winner = 'HOME_TEAM' THEN 1
          WHEN m.away_team_id = t.team_id AND ms.winner = 'AWAY_TEAM' THEN 1
          ELSE 0
        END
    )                                                         AS victoires,

    SUM(CASE WHEN ms.winner = 'DRAW' THEN 1 ELSE 0 END)      AS nuls,

    SUM(
        CASE
          WHEN m.home_team_id = t.team_id AND ms.winner = 'AWAY_TEAM' THEN 1
          WHEN m.away_team_id = t.team_id AND ms.winner = 'HOME_TEAM' THEN 1
          ELSE 0
        END
    )                                                         AS defaites,

    SUM(
        CASE
          WHEN m.home_team_id = t.team_id THEN CAST(ms.full_time_json->>'$.home' AS UNSIGNED)
          WHEN m.away_team_id = t.team_id THEN CAST(ms.full_time_json->>'$.away' AS UNSIGNED)
          ELSE 0
        END
    )                                                         AS buts_marques,

    SUM(
        CASE
          WHEN m.home_team_id = t.team_id THEN CAST(ms.full_time_json->>'$.away' AS UNSIGNED)
          WHEN m.away_team_id = t.team_id THEN CAST(ms.full_time_json->>'$.home' AS UNSIGNED)
          ELSE 0
        END
    )                                                         AS buts_encaisses

FROM teams t
JOIN matches      m   ON t.team_id IN (m.home_team_id, m.away_team_id)
JOIN match_scores ms  ON m.match_id = ms.match_id
WHERE m.status = 'FINISHED'
GROUP BY t.team_id, t.name
ORDER BY victoires DESC, buts_marques DESC;

-- =====================================================
-- Vue 3 : Matchs par competition avec scores
-- Besoin : suivre l'avancement d'une competition
-- =====================================================
CREATE OR REPLACE VIEW v_matchs_par_competition AS
SELECT
    c.name                                    AS competition,
    c.type                                    AS type_competition,
    m.match_id,
    m.matchday                                AS journee,
    m.stage                                   AS phase,
    ht.name                                   AS domicile,
    at.name                                   AS exterieur,
    m.status                                  AS statut,
    ms.winner                                 AS vainqueur,
    ms.full_time_json->>'$.home'              AS buts_domicile,
    ms.full_time_json->>'$.away'              AS buts_exterieur,
    m.utcdate                                 AS date_heure_utc
FROM matches m
JOIN competitions c   ON m.competition_id = c.competition_id
JOIN teams        ht  ON m.home_team_id   = ht.team_id
JOIN teams        at  ON m.away_team_id   = at.team_id
JOIN match_scores ms  ON m.match_id       = ms.match_id
ORDER BY c.name, m.utcdate;

-- =====================================================
-- Vue 4 : Repartition des matchs par statut
-- Besoin : vue d'ensemble de l'activite (termines, en cours, programmes)
-- =====================================================
CREATE OR REPLACE VIEW v_statut_matchs AS
SELECT
    status                AS statut,
    COUNT(*)              AS nombre_matchs,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 1) AS pourcentage
FROM matches
GROUP BY status
ORDER BY nombre_matchs DESC;
