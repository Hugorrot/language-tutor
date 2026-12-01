"""Check a Supabase pooler login without storing or printing the password.

Run from backend/: python check_supabase.py --host HOST --project-ref REF
"""

import argparse
import getpass


def main() -> int:
    parser = argparse.ArgumentParser(description="Check the Supabase database connection and vector extension")
    parser.add_argument("--host", required=True, help="Pooler host from Supabase Connect")
    parser.add_argument("--project-ref", required=True, help="Project reference from the pooler username")
    args = parser.parse_args()

    try:
        import psycopg2
    except ImportError:
        print("Install the client first: python -m pip install psycopg2-binary")
        return 2

    password = getpass.getpass("Database password: ")
    try:
        with psycopg2.connect(
            host=args.host,
            port=6543,
            dbname="postgres",
            user=f"postgres.{args.project_ref}",
            password=password,
            sslmode="require",
            connect_timeout=10,
        ) as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'vector')")
                vector_enabled = cursor.fetchone()[0]
    except psycopg2.Error as exc:
        print(f"Connection failed (SQLSTATE: {exc.pgcode or 'unavailable'}). Check the pooler URI and password.")
        return 1

    print("Database connection: OK")
    print(f"Vector extension: {'enabled' if vector_enabled else 'missing'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
