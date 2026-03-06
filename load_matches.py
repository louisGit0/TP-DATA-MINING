import json
from datetime import datetime, timezone
import mysql.connector

# ========= CONFIG =========
MYSQL_HOST = "localhost"
MYSQL_PORT = 3306
MYSQL_USER = "foot_user"
MYSQL_PASSWORD = "FootData123!"
MYSQL_DATABASE = "foot_data"

JSON_PATH = "matches_raw.json"
# =========================

def parse_iso_utc_to_mysql_dt(s: str) -> str:
    """
    Convertit un ISO8601 UTC (ex: 2026-02-06T13:00:00Z) en 'YYYY-MM-DD HH:MM:SS'
    MySQL DATETIME ne stocke pas le timezone.
    """
    if s is None:
        return None
    # football-data renvoie souvent "...Z"
    s = s.replace("Z", "+00:00")
    dt = datetime.fromisoformat(s)
    # normalise en UTC sans offset puis format MySQL
    dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt.strftime("%Y-%m-%d %H:%M:%S")

def dumps_or_none(obj):
    return json.dumps(obj, ensure_ascii=False) if obj is not None else None

def main():
    with open(JSON_PATH, "r", encoding="utf-8-sig") as f:
        payload = json.load(f)


    matches = payload.get("matches", [])
    if not matches:
        print("Aucun match dans matches_raw.json")
        return

    conn = mysql.connector.connect(
        host=MYSQL_HOST,
        port=MYSQL_PORT,
        user=MYSQL_USER,
        password=MYSQL_PASSWORD,
        database=MYSQL_DATABASE,
        autocommit=False,
    )

    try:
        cur = conn.cursor()

        # --- prepared statements (UPSERT) ---
        sql_upsert_competition = """
        INSERT INTO competitions (competition_id, name, code, type, emblem)
        VALUES (%s, %s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE
          name=VALUES(name),
          code=VALUES(code),
          type=VALUES(type),
          emblem=VALUES(emblem)
        """

        sql_upsert_team = """
        INSERT INTO teams (team_id, name, short_name, tla, crest)
        VALUES (%s, %s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE
          name=VALUES(name),
          short_name=VALUES(short_name),
          tla=VALUES(tla),
          crest=VALUES(crest)
        """

        # matches : note bien utcdate (sans underscore)
        sql_upsert_match = """
        INSERT INTO matches (
          match_id, utcdate, status, stage, group_name, matchday, last_updated,
          competition_id, home_team_id, away_team_id,
          season_json, area_json, odds_json, referees_json
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE
          utcdate=VALUES(utcdate),
          status=VALUES(status),
          stage=VALUES(stage),
          group_name=VALUES(group_name),
          matchday=VALUES(matchday),
          last_updated=VALUES(last_updated),
          competition_id=VALUES(competition_id),
          home_team_id=VALUES(home_team_id),
          away_team_id=VALUES(away_team_id),
          season_json=VALUES(season_json),
          area_json=VALUES(area_json),
          odds_json=VALUES(odds_json),
          referees_json=VALUES(referees_json)
        """

        sql_upsert_score = """
        INSERT INTO match_scores (match_id, winner, duration, full_time_json, half_time_json)
        VALUES (%s, %s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE
          winner=VALUES(winner),
          duration=VALUES(duration),
          full_time_json=VALUES(full_time_json),
          half_time_json=VALUES(half_time_json)
        """

        comp_count = team_count = match_count = score_count = 0

        for m in matches:
            # --- competition ---
            comp = m.get("competition") or {}
            competition_id = comp.get("id")
            if competition_id is not None:
                cur.execute(
                    sql_upsert_competition,
                    (
                        int(competition_id),
                        comp.get("name"),
                        comp.get("code"),
                        comp.get("type"),
                        comp.get("emblem"),
                    ),
                )
                comp_count += 1

            # --- teams ---
            home = m.get("homeTeam") or {}
            away = m.get("awayTeam") or {}

            if home.get("id") is not None:
                cur.execute(
                    sql_upsert_team,
                    (
                        int(home["id"]),
                        home.get("name"),
                        home.get("shortName"),
                        home.get("tla"),
                        home.get("crest"),
                    ),
                )
                team_count += 1

            if away.get("id") is not None:
                cur.execute(
                    sql_upsert_team,
                    (
                        int(away["id"]),
                        away.get("name"),
                        away.get("shortName"),
                        away.get("tla"),
                        away.get("crest"),
                    ),
                )
                team_count += 1

            # --- match ---
            match_id = m.get("id")
            if match_id is None:
                continue

            utcdate = parse_iso_utc_to_mysql_dt(m.get("utcDate"))
            last_updated = parse_iso_utc_to_mysql_dt(m.get("lastUpdated"))

            cur.execute(
                sql_upsert_match,
                (
                    int(match_id),
                    utcdate,
                    m.get("status"),
                    m.get("stage"),
                    m.get("group"),
                    m.get("matchday"),
                    last_updated,
                    int(competition_id) if competition_id is not None else None,
                    int(home["id"]) if home.get("id") is not None else None,
                    int(away["id"]) if away.get("id") is not None else None,
                    dumps_or_none(m.get("season")),
                    dumps_or_none(m.get("area")),
                    dumps_or_none(m.get("odds")),
                    dumps_or_none(m.get("referees")),
                ),
            )
            match_count += 1

            # --- score ---
            score = m.get("score") or {}
            cur.execute(
                sql_upsert_score,
                (
                    int(match_id),
                    score.get("winner"),
                    score.get("duration"),
                    dumps_or_none(score.get("fullTime")),
                    dumps_or_none(score.get("halfTime")),
                ),
            )
            score_count += 1

        conn.commit()
        print(f"OK ✅ competitions upserts: {comp_count}")
        print(f"OK ✅ teams upserts: {team_count}")
        print(f"OK ✅ matches upserts: {match_count}")
        print(f"OK ✅ match_scores upserts: {score_count}")

    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

if __name__ == "__main__":
    main()
