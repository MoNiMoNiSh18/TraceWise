from sqlalchemy import select

from app.database.session import SessionLocal
from app.models.resources import Service


def main():
    db = SessionLocal()

    try:
        services = db.scalars(
            select(Service).order_by(Service.name)
        ).all()

        print("\nRegistered services:\n")

        for service in services:
            print(f"Name:           {service.name}")
            print(f"ID:             {service.id}")
            print(f"Organization:   {service.organization_id}")
            print(f"Environment:    {service.environment_id}")
            print(f"Slug:           {service.slug}")
            print("-" * 50)

    finally:
        db.close()


if __name__ == "__main__":
    main()