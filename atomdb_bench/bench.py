import asyncio
import os
import random
from urllib.parse import urlparse
from typing import Any

import aiopg.sa
import aiosqlite.sa
import aiomysql.sa

from atomdb.sql import SQLModelManager

from common.base import Benchmark


def _parse_mysql_url(self, db_url: str) -> dict:
    """Parse MySQL URL into connection parameters."""
    parsed = urlparse(db_url)
    return {
        "host": parsed.hostname or "localhost",
        "port": parsed.port or 3306,
        "user": parsed.username or "bench",
        "password": parsed.password or "bench",
        "db": parsed.path.lstrip("/") or "bench",
    }

class AtomDBBenchmark(Benchmark):
    """Benchmark implementation for Django ORM."""

    name = "atomdb"
    is_async = True

    def __init__(self):
        self.db_url = None
        self.db_type = None
        self.engine = None
    # =========================================================================
    # Lifecycle
    # =========================================================================

    async def setup(self, db_url: str) -> None:
        """Initialize connection pool."""
        from atomdb_bench import models
        self.db_url = db_url

        if "sqlite" in db_url.lower():
            self.db_type = "sqlite"
            db_path = db_url.replace("sqlite://", "")
            engine = await aiosqlite.sa.create_engine(db_path)
            # await self.sqlite_conn.execute("PRAGMA foreign_keys=ON")
        elif "mysql" in db_url.lower():
            self.db_type = "mysql"
            params = _parse_mysql_url(db_url)
            engine = await aiomysql.sa.create_engine(
                host=params["host"],
                port=params["port"],
                user=params["user"],
                password=params["password"],
                db=params["db"],
                minsize=5,
                maxsize=20,
            )
        else:
            self.db_type = "postgres"
            engine = await aiopg.sa.create_engine(
                db_url,
                minsize=5,
                maxsize=20,
            )

        mgr = SQLModelManager.instance()
        mgr.database = engine
        mgr.create_tables()

    async def teardown(self) -> None:
        """Close database connections."""
        mgr = SQLModelManager.instance()
        if engine := mgr.database:
            engine.close()
            mgr.database = None

    async def clean_data(self) -> None:
        """Clear all data from tables."""
        from atomdb_bench.models import User, Post, Tag, PostTag

        await PostTag.objects.delete()
        await Post.objects.delete()
        await Tag.objects.delete()
        await User.objects.delete()

    # =========================================================================
    # CRUD Operations
    # =========================================================================

    async def insert_single(self) -> int:
        """Insert a single User record."""
        import uuid
        from atomdb_bench.models import User

        user = await User.objects.create(
            name="TestUser",
            email=f"test_{uuid.uuid4().hex}@example.com",
            age=25,
        )
        return user.id

    async def insert_bulk(self, count: int) -> list[int]:
        """Insert multiple User records at once."""
        import uuid
        from atomdb_bench.models import User

        batch_id = uuid.uuid4().hex[:8]

        users = [
            User(
                name=f"BulkUser{i}",
                email=f"bulk_{batch_id}_{i}@example.com",
                age=20 + i % 50,
            )
            for i in range(count)
        ]
        created = await User.objects.bulk_create(users)
        return [u.id for u in created]

    async def select_pk(self, pk: int) -> Any:
        """Select a single User by primary key."""
        from atomdb_bench.models import User

        return await User.objects.get(id=pk)

    async def select_filter(self) -> list:
        """Select all Users where age >= 18."""
        from atomdb_bench.models import User

        return await User.objects.filter(age__gte=18)

    async def update_single(self, pk: int) -> None:
        """Update a single User's name."""
        from atomdb_bench.models import User

        await User.objects.filter(id=pk).update(name="Updated")

    async def update_bulk(self) -> int:
        """Update all Users with age < 18 to set is_active=False."""
        from atomdb_bench.models import User

        await User.objects.filter(age__lt=18).update(is_active=False)

    async def delete_single(self, pk: int) -> None:
        """Delete a single User by primary key."""
        from atomdb_bench.models import User

        await User.objects.filter(id=pk).delete()

    # =========================================================================
    # Queries
    # =========================================================================

    async def filter_simple(self) -> list:
        """Filter Users WHERE name = 'User0'."""
        from atomdb_bench.models import User

        return await User.objects.filter(name="User0")

    async def filter_complex(self) -> list:
        """Complex filter: (age >= 18 AND is_active) OR name LIKE 'A%'."""
        from atomdb_bench.models import User

        return await User.objects.filter(
            (dict(age__gte=18, is_active=True), dict(name__startswith="A"))
        )

    async def filter_in(self, ids: list[int]) -> list:
        """Filter Users WHERE id IN (...)."""
        from atomdb_bench.models import User

        return await User.objects.filter(id__in=ids)

    async def order_limit(self) -> list:
        """Order by created_at DESC and limit to 10 rows."""
        from atomdb_bench.models import User

        return await User.objects.order_by("-created_at").limit(10)

    async def aggregate_count(self) -> int:
        """Count all Users."""
        from atomdb_bench.models import User

        return await User.objects.count()

    async def aggregate_mixed(self) -> dict:
        """Multiple aggregates: COUNT, AVG(age), MAX(age)."""
        from atomdb_bench.models import User
        raise NotImplementedError()
        # @run_sync
        # def _aggregate():
        #     result = User.objects.aggregate(
        #         count=Count("id"),
        #         avg_age=Avg("age"),
        #         max_age=Max("age"),
        #     )
        #     return {
        #         "count": result["count"] or 0,
        #         "avg_age": result["avg_age"] or 0,
        #         "max_age": result["max_age"] or 0,
        #     }
        #
        # return await _aggregate()

    # =========================================================================
    # Relations
    # =========================================================================

    async def join_simple(self) -> list:
        """Join Posts with Users."""
        from atomdb_bench.models import Post

        return await Post.objects.select_related("user")

    async def join_filter(self) -> list:
        """Join Posts with Users WHERE user.age >= 18."""
        from atomdb_bench.models import Post

        return await Post.objects.select_related("user").filter(user__age__gte=18)

    async def prefetch_related(self) -> list:
        """Load Users with their Posts (avoid N+1)."""
        from atomdb_bench.models import User

        return await User.objects.prefetch_related("posts")

    async def nested_prefetch(self) -> list:
        """Load Users -> Posts -> Tags."""
        from atomdb_bench.models import User

        return await User.objects.prefetch_related("posts__tag")

    async def concurrent_select(self, concurrency: int) -> list:
        """Run multiple SELECT queries concurrently."""
        from atomdb_bench.models import User

        async def select_random_user():
            pk = random.randint(1, 1000)
            return await User.objects.get(id=pk)

        tasks = [select_random_user() for _ in range(concurrency)]
        return await asyncio.gather(*tasks)
