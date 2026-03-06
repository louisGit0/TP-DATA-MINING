import json
import mysql.connector
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches

# ========= CONFIG =========
MYSQL_HOST     = "localhost"
MYSQL_PORT     = 3306
MYSQL_USER     = "foot_user"
MYSQL_PASSWORD = "FootData123!"
MYSQL_DATABASE = "foot_data"
# ==========================

def get_connection():
    return mysql.connector.connect(
        host=MYSQL_HOST,
        port=MYSQL_PORT,
        user=MYSQL_USER,
        password=MYSQL_PASSWORD,
        database=MYSQL_DATABASE,
    )

def fetch_all(query):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(query)
    rows = cur.fetchall()
    cols = [d[0] for d in cur.description]
    conn.close()
    return cols, rows

def get_periode():
    _, rows = fetch_all("SELECT DATE(MIN(utcdate)), DATE(MAX(utcdate)) FROM matches")
    d_min, d_max = rows[0]
    if d_min == d_max:
        return str(d_min)
    return f"{d_min} au {d_max}"

# -------------------------------------------------------
# Graphique 1 : Repartition des matchs par statut (camembert)
# -------------------------------------------------------
def graph_statut():
    _, rows = fetch_all("SELECT statut, nombre_matchs FROM v_statut_matchs")
    labels  = [r[0] for r in rows]
    values  = [r[1] for r in rows]
    colors  = ["#4CAF50", "#2196F3", "#FF9800"]

    fig, ax = plt.subplots(figsize=(6, 6))
    wedges, texts, autotexts = ax.pie(
        values,
        labels=labels,
        autopct="%1.0f%%",
        colors=colors[:len(labels)],
        startangle=90,
        wedgeprops={"edgecolor": "white", "linewidth": 1.5},
    )
    for t in autotexts:
        t.set_fontsize(12)
        t.set_fontweight("bold")

    ax.set_title(f"Repartition des matchs par statut\n({get_periode()})", fontsize=14, fontweight="bold", pad=20)
    plt.tight_layout()
    plt.savefig("graph_statut.png", dpi=150)
    print("Sauvegarde : graph_statut.png")
    plt.show()

# -------------------------------------------------------
# Graphique 2 : Nombre de matchs par competition (barres)
# -------------------------------------------------------
def graph_matchs_par_competition():
    _, rows = fetch_all("""
        SELECT competition, COUNT(*) AS nb
        FROM v_matchs_par_competition
        GROUP BY competition
        ORDER BY nb DESC
    """)
    competitions = [r[0] for r in rows]
    counts       = [r[1] for r in rows]

    fig, ax = plt.subplots(figsize=(10, 5))
    bars = ax.barh(competitions, counts, color="#1565C0", edgecolor="white")
    ax.bar_label(bars, padding=4, fontsize=11, fontweight="bold")
    ax.set_xlabel("Nombre de matchs", fontsize=11)
    ax.set_title(f"Matchs par competition ({get_periode()})", fontsize=14, fontweight="bold")
    ax.set_xlim(0, max(counts) + 0.5)
    ax.invert_yaxis()
    ax.spines[["top", "right"]].set_visible(False)
    plt.tight_layout()
    plt.savefig("graph_competitions.png", dpi=150)
    print("Sauvegarde : graph_competitions.png")
    plt.show()

# -------------------------------------------------------
# Graphique 3 : Scores des matchs termines (barres groupees)
# -------------------------------------------------------
def graph_scores_termines():
    _, rows = fetch_all("""
        SELECT domicile, exterieur, buts_domicile, buts_exterieur
        FROM v_matchs_par_competition
        WHERE statut = 'FINISHED'
    """)

    if not rows:
        print("Aucun match termine dans la base.")
        return

    labels     = [f"{r[0]}\nvs\n{r[1]}" for r in rows]
    buts_home  = [int(r[2]) if r[2] is not None else 0 for r in rows]
    buts_away  = [int(r[3]) if r[3] is not None else 0 for r in rows]

    x = range(len(labels))
    width = 0.35

    fig, ax = plt.subplots(figsize=(max(6, len(labels) * 3), 5))
    b1 = ax.bar([i - width/2 for i in x], buts_home, width, label="Domicile", color="#E53935", edgecolor="white")
    b2 = ax.bar([i + width/2 for i in x], buts_away, width, label="Exterieur", color="#1E88E5", edgecolor="white")

    ax.bar_label(b1, padding=3, fontsize=11, fontweight="bold")
    ax.bar_label(b2, padding=3, fontsize=11, fontweight="bold")
    ax.set_xticks(list(x))
    ax.set_xticklabels(labels, fontsize=9)
    ax.set_ylabel("Buts", fontsize=11)
    ax.set_title("Scores des matchs termines", fontsize=14, fontweight="bold")
    ax.legend(fontsize=11)
    ax.spines[["top", "right"]].set_visible(False)
    plt.tight_layout()
    plt.savefig("graph_scores.png", dpi=150)
    print("Sauvegarde : graph_scores.png")
    plt.show()

# -------------------------------------------------------
# Graphique 4 : Calendrier - heure des matchs
# -------------------------------------------------------
def graph_calendrier_horaires():
    _, rows = fetch_all("""
        SELECT TIME(date_heure_utc) AS heure, competition, equipe_domicile, equipe_exterieur
        FROM v_calendrier
        ORDER BY date_heure_utc
    """)

    horaires     = [str(r[0]) for r in rows]
    competitions = [r[1] for r in rows]
    matchs       = [f"{r[2]} vs {r[3]}" for r in rows]

    unique_comps = list(dict.fromkeys(competitions))
    color_map    = plt.cm.get_cmap("tab10", len(unique_comps))
    comp_colors  = {c: color_map(i) for i, c in enumerate(unique_comps)}
    colors       = [comp_colors[c] for c in competitions]

    fig, ax = plt.subplots(figsize=(10, 6))
    y_pos = range(len(matchs))
    ax.barh(list(y_pos), [1] * len(matchs), color=colors, edgecolor="white", height=0.6)
    ax.set_yticks(list(y_pos))
    ax.set_yticklabels([f"{h}  |  {m}" for h, m in zip(horaires, matchs)], fontsize=8)
    ax.set_xticks([])
    ax.invert_yaxis()
    ax.set_title(f"Calendrier des matchs par heure UTC ({get_periode()})", fontsize=13, fontweight="bold")

    legend_patches = [
        mpatches.Patch(color=comp_colors[c], label=c) for c in unique_comps
    ]
    ax.legend(handles=legend_patches, loc="lower right", fontsize=8, title="Competition")
    ax.spines[["top", "right", "bottom", "left"]].set_visible(False)
    plt.tight_layout()
    plt.savefig("graph_calendrier.png", dpi=150)
    print("Sauvegarde : graph_calendrier.png")
    plt.show()

# -------------------------------------------------------
# Main
# -------------------------------------------------------
if __name__ == "__main__":
    print("=== Visualisation foot_data ===\n")
    graph_statut()
    graph_matchs_par_competition()
    graph_scores_termines()
    graph_calendrier_horaires()
    print("\nTous les graphiques ont ete generes.")
