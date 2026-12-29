import os
import psycopg

from dotenv import load_dotenv
load_dotenv()

DATABASE_URL=os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise ValueError("databse url is missing")

def get_connection():
    return psycopg.connect(DATABASE_URL)

def initalize_db():
    with get_connection() as conn:
        with conn.cursor() as cur:

            #WORKOUT_SESSIONS
            cur.execute("""
                CREATE TABLE IF NOT EXISTS workout_sessions(
                id SERIAL PRIMARY KEY,
                workout_date DATE NOT NULL,
                day VARCHAR(20)  NOT NULL,
                muscle_groups TEXT NOT NULL,
                notes TEXT DEFAULT '',
                created_At TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)

            cur.execute("""
            CREATE TABLE IF NOT EXISTS exercises (
            id SERIAL PRIMARY KEY,
            session_id INTEGER NOT NULL
            REFERENCES workout_Sessions(id)
            ON DELETE CASCADE,
            exercise_name VARCHAR(150) NOT NULL,
            equipment VARCHAR(150) DEFAULT ''
            );      
            """)

            cur.execute("""
                CREATE TABLE IF NOT EXISTS exercise_Sets(
                id SERIAL PRIMARY KEY,
                exercise_id INTEGER NOT NULL
                REFERENCES exercises(id)
                ON DELETE CASCADE,
                set_number INTEGER NOT NULL,
                weight NUMERIC(7,2) NOT NULL,
                reps TEXT NOT NULL,
                notes TEXT DEFAULT ''
                );
            """)
        conn.commit()

            