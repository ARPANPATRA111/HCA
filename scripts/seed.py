"""
Seed script — creates initial admin user and sample tenant.
Usage: python -m scripts.seed
"""

import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


async def seed():
    from api.core.database import async_session_factory, init_db
    from api.core.security import hash_password
    from api.models.tenant import Tenant
    from api.models.user import User
    from sqlalchemy import select

    await init_db()

    async with async_session_factory() as session:
        # Check if admin already exists
        result = await session.execute(select(User).where(User.email == "admin@ehca.local"))
        existing = result.scalar_one_or_none()
        if existing:
            print("Admin user already exists. Skipping seed.")
            return

        # Create default tenant
        tenant = Tenant(
            name="EHCA Default",
            subscription_tier="enterprise",
            settings={"max_documents": 1000, "max_queries_per_day": 500},
        )
        session.add(tenant)
        await session.flush()

        # Create admin user
        admin = User(
            email="admin@ehca.local",
            hashed_password=hash_password("Admin@EHCA2024!"),
            full_name="System Administrator",
            role="ADMIN",
            tenant_id=tenant.id,
            is_active=True,
        )
        session.add(admin)

        # Create sample analyst
        analyst = User(
            email="analyst@ehca.local",
            hashed_password=hash_password("Analyst@EHCA2024!"),
            full_name="Compliance Analyst",
            role="COMPLIANCE_OFFICER",
            tenant_id=tenant.id,
            is_active=True,
        )
        session.add(analyst)

        await session.commit()

        print("✅ Seed completed:")
        print(f"   Tenant: {tenant.name} (ID: {tenant.id})")
        print(f"   Admin:  admin@ehca.local / Admin@EHCA2024!")
        print(f"   Analyst: analyst@ehca.local / Analyst@EHCA2024!")


if __name__ == "__main__":
    asyncio.run(seed())
