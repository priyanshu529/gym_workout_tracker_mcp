import os
from datetime import date
from mcp.server.fastmcp import FastMCP
from utils.auth import create_auth0_verifier
from mcp.server.auth.settings import AuthSettings
from database import get_connection,initalize_db
from pydantic import AnyHttpUrl

auth0_domain = os.getenv("AUTH0_DOMAIN")
resource_server_url = os.getenv("RESOURCE_SERVER_URL")

if not auth0_domain:
    raise ValueError("AUTH0_DOMAIN environment variable is required")
if not resource_server_url:
    raise ValueError("RESOURCE_SERVER_URL environment variable is required")

print("A: before verifier", flush=True)
token_verifier = create_auth0_verifier()
print("B: verifier created", flush=True)


mcp=FastMCP(name="gym Tracker",
    host="0.0.0.0",
    port=int(os.environ.get("PORT", 8000)),
    # OAuth Configuration
    token_verifier=token_verifier,
    auth=AuthSettings(
        issuer_url=AnyHttpUrl(f"https://{auth0_domain}/"),
        resource_server_url=AnyHttpUrl(resource_server_url),
        required_scopes=["openid", "profile", "email", "address", "phone"],
    ),
            )

#CREATE WORKOUT

@mcp.tool()

def create_workout(workout_date:str,muscle_group:str,notes:str=""):
    """
    Create a workout session for a particular date.
    date should be in YYYY-MM-DD
    Example:
    workout_date = 2026-12-29
    muscle_groups = Chest + Bicep
    """

    try:
        workout_day=date.fromisoformat(workout_date)

    except ValueError:
        return {"error":"date must be in YYYY-MM-DD format"}

    day=workout_day.strftime("%A")

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
            INSERT INTO workout_sessions
            (workout_date,day,muscle_groups,notes)
            VALUES(%s,%s,%s,%s)
            RETURNING id""",
            (workout_day,day,muscle_group,notes))


            session_id=cur.fetchone()[0]

        return{
            "message":"workout created successfully",
            "session_id":session_id,
            "date":workout_date,
            "day":day,
            "muscle_groups":muscle_group
        }

@mcp.tool()
def add_exercise(session_id:int,exercise_name:str,equipment:str=""):
    """Add an exercise to an existing workout session."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO exercises
                (session_id, exercise_name, equipment)
                SELECT id, %s, %s
                FROM workout_sessions
                WHERE id = %s
                RETURNING id;
            """, (exercise_name, equipment, session_id))  # fix 1

            result = cur.fetchone()  # fix 2: inside the cursor block

            if result is None:
                return {"error": "workout session not found"}

            exercise_id = result[0]

#3 log sets
@mcp.tool()
def log_set(
    exercise_id: int,
    set_number: int,
    weight: float,
    reps: str,
    notes: str = ""
):
    """
    Log a set for an exercise.

    Reps are TEXT so formats like:
    7/7, 7.5, 10 + 2 single hand, 8, 6
    are supported.
    """

    if set_number <= 0:
        return {"error": "Set number must be positive"}

    if weight < 0:
        return {"error": "Weight cannot be negative"}

    if not reps.strip():
        return {"error": "Reps cannot be empty"}

    with get_connection() as conn:
        with conn.cursor() as cur:

            cur.execute("""
                INSERT INTO exercise_sets
                (exercise_id, set_number, weight, reps, notes)
                SELECT id, %s, %s, %s, %s
                FROM exercises
                WHERE id = %s
                RETURNING id;
            """, (set_number, weight, reps, notes, exercise_id))

            result = cur.fetchone()

            if result is None:
                return {"error": "Exercise not found"}

            set_id = result[0]

    return {
        "message": "Set logged successfully",
        "set_id": set_id,
        "set_number": set_number,
        "weight": weight,
        "reps": reps
    }


# --------------------------------------------------
# 4. GET WORKOUT BY DATE
# --------------------------------------------------

@mcp.tool()
def get_workout_by_date(workout_date: str):
    """
    Get all workouts performed on a particular date.
    """

    try:
        parsed_date = date.fromisoformat(workout_date)
    except ValueError:
        return {"error": "Date must be in YYYY-MM-DD format"}

    with get_connection() as conn:
        with conn.cursor() as cur:

            cur.execute("""
                SELECT
                    ws.id AS session_id,
                    ws.workout_date,
                    ws.day,
                    ws.muscle_groups,
                    ws.notes AS workout_notes,
                    e.id AS exercise_id,
                    e.exercise_name,
                    e.equipment,
                    s.id AS set_id,
                    s.set_number,
                    s.weight,
                    s.reps,
                    s.notes AS set_notes

                FROM workout_sessions ws

                LEFT JOIN exercises e
                    ON ws.id = e.session_id

                LEFT JOIN exercise_sets s
                    ON e.id = s.exercise_id

                WHERE ws.workout_date = %s

                ORDER BY ws.id, e.id, s.set_number;
            """, (parsed_date,))

            rows = cur.fetchall()

    if not rows:
        return {"message": "No workout found for this date"}

    return [
        {
            "session_id": row[0],
            "date": str(row[1]),
            "day": row[2],
            "muscle_groups": row[3],
            "workout_notes": row[4],
            "exercise_id": row[5],
            "exercise_name": row[6],
            "equipment": row[7],
            "set_id": row[8],
            "set_number": row[9],
            "weight": float(row[10]) if row[10] is not None else None,
            "reps": row[11],
            "set_notes": row[12]
        }
        for row in rows
    ]


# --------------------------------------------------
# 5. GET MONTHLY WORKOUTS
# --------------------------------------------------

@mcp.tool()
def get_monthly_workouts(year: int, month: int):
    """
    Get all workout sessions for a particular month.
    """

    if month < 1 or month > 12:
        return {"error": "Month must be between 1 and 12"}

    with get_connection() as conn:
        with conn.cursor() as cur:

            cur.execute("""
                SELECT
                    id,
                    workout_date,
                    day,
                    muscle_groups,
                    notes
                FROM workout_sessions
                WHERE workout_date >= %s
                  AND workout_date < %s
                ORDER BY workout_date, id;
            """, (
                date(year, month, 1),
                date(year + 1, 1, 1) if month == 12
                else date(year, month + 1, 1)
            ))

            rows = cur.fetchall()

    return [
        {
            "session_id": row[0],
            "date": str(row[1]),
            "day": row[2],
            "muscle_groups": row[3],
            "notes": row[4]
        }
        for row in rows
    ]


# --------------------------------------------------
# 6. EXERCISE HISTORY
# --------------------------------------------------

@mcp.tool()
def get_exercise_history(
    exercise_name: str,
    months: int = 3
):
    """
    Get the exercise's workout history for the last N months.
    Useful for tracking progressive overload.
    """

    if months <= 0 or months > 120:
        return {"error": "Months must be between 1 and 120"}

    with get_connection() as conn:
        with conn.cursor() as cur:

            cur.execute("""
                SELECT
                    ws.workout_date,
                    e.exercise_name,
                    e.equipment,
                    s.set_number,
                    s.weight,
                    s.reps,
                    s.notes

                FROM exercise_sets s

                JOIN exercises e
                    ON s.exercise_id = e.id

                JOIN workout_sessions ws
                    ON e.session_id = ws.id

                WHERE LOWER(e.exercise_name) = LOWER(%s)
                  AND ws.workout_date >=
                      CURRENT_DATE - (%s * INTERVAL '1 month')

                ORDER BY ws.workout_date, s.set_number;
            """, (exercise_name, months))

            rows = cur.fetchall()

    return [
        {
            "date": str(row[0]),
            "exercise": row[1],
            "equipment": row[2],
            "set_number": row[3],
            "weight": float(row[4]),
            "reps": row[5],
            "notes": row[6]
        }
        for row in rows
    ]


# --------------------------------------------------
# 7. MONTHLY SUMMARY
# --------------------------------------------------

@mcp.tool()
def get_monthly_summary(year: int, month: int):
    """
    Get total workouts and muscle group distribution.
    """

    if month < 1 or month > 12:
        return {"error": "Month must be between 1 and 12"}

    start_date = date(year, month, 1)

    end_date = (
        date(year + 1, 1, 1)
        if month == 12
        else date(year, month + 1, 1)
    )

    with get_connection() as conn:
        with conn.cursor() as cur:

            cur.execute("""
                SELECT COUNT(*)
                FROM workout_sessions
                WHERE workout_date >= %s
                  AND workout_date < %s;
            """, (start_date, end_date))

            total_workouts = cur.fetchone()[0]

            cur.execute("""
                SELECT muscle_groups, COUNT(*)
                FROM workout_sessions
                WHERE workout_date >= %s
                  AND workout_date < %s
                GROUP BY muscle_groups
                ORDER BY COUNT(*) DESC;
            """, (start_date, end_date))

            distribution = cur.fetchall()

    return {
        "year": year,
        "month": month,
        "total_workouts": total_workouts,
        "muscle_group_distribution": [
            {
                "muscle_groups": row[0],
                "workout_count": row[1]
            }
            for row in distribution
        ]
    }


# --------------------------------------------------
# 8. PERSONAL RECORD
# --------------------------------------------------

@mcp.tool()
def get_personal_record(exercise_name: str):
    """
    Get the maximum recorded weight for an exercise.
    """

    with get_connection() as conn:
        with conn.cursor() as cur:

            cur.execute("""
                SELECT
                    MAX(s.weight),
                    ws.workout_date
                FROM exercise_sets s

                JOIN exercises e
                    ON s.exercise_id = e.id

                JOIN workout_sessions ws
                    ON e.session_id = ws.id

                WHERE LOWER(e.exercise_name) = LOWER(%s)

                GROUP BY ws.workout_date
                ORDER BY MAX(s.weight) DESC
                LIMIT 1;
            """, (exercise_name,))

            result = cur.fetchone()

    if result is None:
        return {"message": "No records found"}

    return {
        "exercise": exercise_name,
        "max_weight": float(result[0]),
        "date": str(result[1])
    }


# --------------------------------------------------
# 9. DELETE WORKOUT
# --------------------------------------------------

@mcp.tool()
def delete_workout(session_id: int):
    """
    Delete a workout and all its exercises and sets.
    """

    with get_connection() as conn:
        with conn.cursor() as cur:

            cur.execute("""
                DELETE FROM workout_sessions
                WHERE id = %s
                RETURNING id;
            """, (session_id,))

            result = cur.fetchone()

    if result is None:
        return {"error": "Workout session not found"}

    return {
        "message": "Workout deleted successfully",
        "session_id": session_id
    }


# --------------------------------------------------
# SERVER START
# --------------------------------------------------

if __name__ == "__main__":

    print("C: starting DB init", flush=True)
    initalize_db()
    print("D: starting server", flush=True)

    mcp.run(transport="streamable-http")
