
import sqlite3
from pathlib import Path


# Use the existing AstroVerse database
DB_PATH = Path(__file__).resolve().parent / "astroverse.db"


def migrate_database():
    if not DB_PATH.exists():
        raise FileNotFoundError(
            f"Database not found: {DB_PATH}\n"
            "Make sure this is the correct database path."
        )

    connection = sqlite3.connect(DB_PATH)

    try:
        cursor = connection.cursor()

        # --------------------------------------------
        # 1. Add password_hash to users table
        # --------------------------------------------

        cursor.execute("PRAGMA table_info(users)")
        user_columns = {
            column[1] for column in cursor.fetchall()
        }

        if "password_hash" not in user_columns:
            cursor.execute("""
                ALTER TABLE users
                ADD COLUMN password_hash VARCHAR(255)
            """)
            print("Added users.password_hash")
        else:
            print("users.password_hash already exists")

        # --------------------------------------------
        # 2. Add user_id to recommendation_history
        # --------------------------------------------

        cursor.execute("PRAGMA table_info(recommendation_history)")
        history_columns = {
            column[1] for column in cursor.fetchall()
        }

        if "user_id" not in history_columns:
            cursor.execute("""
                ALTER TABLE recommendation_history
                ADD COLUMN user_id INTEGER
                REFERENCES users(id)
            """)
            print("Added recommendation_history.user_id")
        else:
            print("recommendation_history.user_id already exists")

        # --------------------------------------------
        # 3. Create index for history ownership
        # --------------------------------------------

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS
            ix_recommendation_history_user_id
            ON recommendation_history(user_id)
        """)

        connection.commit()

        print("\nDatabase migration completed successfully!")
        print("Existing records have been preserved.")

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


if __name__ == "__main__":
    migrate_database()