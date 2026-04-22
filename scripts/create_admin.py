"""
Create admin user script.
Usage: python -m scripts.create_admin
"""

import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


async def create_admin():
    from api.core.database import async_session_factory, init_db
    from api.core.security import hash_password
    from api.models.tenant import Tenant
    from api.models.user import User
    from sqlalchemy import select

    await init_db()

    async with async_session_factory() as session:
        # Get or create default tenant
        result = await session.execute(select(Tenant).where(Tenant.name == "EHCA Default"))
        tenant = result.scalar_one_or_none()

        if not tenant:
            tenant = Tenant(
                name="EHCA Default",
                subscription_tier="enterprise",
                settings={"max_documents": 1000, "max_queries_per_day": 500},
            )
            session.add(tenant)
            await session.flush()
            print(f"Created tenant: {tenant.name}")

        # Check if admin exists
        result = await session.execute(select(User).where(User.email == "admin@ehca.local"))
        existing = result.scalar_one_or_none()
        if existing:
            print("Admin user already exists:")
            print(f"   Email:    admin@ehca.local")
            print(f"   Password: Admin@EHCA2024!")
            return

        admin = User(
            email="admin@ehca.local",
            hashed_password=hash_password("Admin@EHCA2024!"),
            full_name="System Administrator",
            role="ADMIN",
            tenant_id=tenant.id,
            is_active=True,
        )
        session.add(admin)
        await session.commit()

        print("✅ Admin user created:")
        print(f"   Email:    admin@ehca.local")
        print(f"   Password: Admin@EHCA2024!")
        print(f"   Role:     ADMIN")


if __name__ == "__main__":
    asyncio.run(create_admin())
