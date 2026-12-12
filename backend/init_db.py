"""Create the database tables.

    python -m backend.init_db           create missing tables
    python -m backend.init_db --reset   drop and recreate all tables (deletes all data)
    python -m backend.init_db --sql     print the PostgreSQL schema (CREATE TABLE statements)
"""
import argparse

from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateIndex, CreateTable


def schema_sql() -> str:
    from backend import models  # noqa: F401
    from backend.database import Base
    statements = []
    for table in Base.metadata.sorted_tables:
        statements.append(str(CreateTable(table).compile(dialect=postgresql.dialect())).strip() + ";")
        statements += [str(CreateIndex(index).compile(dialect=postgresql.dialect())).strip() + ";" for index in sorted(table.indexes, key=lambda i: i.name)]
    return "\n\n".join(statements) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--reset", action="store_true", help="drop all tables first (deletes all data)")
    parser.add_argument("--sql", action="store_true", help="print the schema instead of touching the database")
    args = parser.parse_args()
    if args.sql:
        print(schema_sql(), end="")
        return
    from backend.database import create_tables, drop_tables
    if args.reset:
        drop_tables()
    create_tables()
    print("Database schema is ready")


if __name__ == "__main__":
    main()
