from datetime import datetime
from atom.api import Int, Str, Bool, Typed
from atomdb.sql import SQLModel, Relation

class User(SQLModel):
    """ User model matching benchmark schema. """
    id = Int().tag(primary_key=True)
    name = Str().tag(length=100)
    email = Str().tag(length=255, unique=True)
    age = Int()
    is_active = Bool(True)
    created_at = Typed(datetime, factory=datetime.now)
    posts = Relation(lambda: Post)

    class Meta:
        db_table = "users"


class Post(SQLModel):
    """Post model with foreign key to User."""
    id = Int().tag(primary_key=True)
    user = Typed(User).tag(name="user_id", ondelete="CASCADE")
    title = Str().tag(length=100)
    content = Str()
    views = Int()
    created_at = Typed(datetime, factory=datetime.now)
    tags = Relation(lambda: Tag, through=lambda: PostTag)

    class Meta:
        db_table = "posts"


class Tag(SQLModel):
    """Tag model for many-to-many relation."""
    id = Int().tag(primary_key=True)
    name = Str().tag(length=50, unique=True)

    class Meta:
        db_table = "tags"


class PostTag(SQLModel):
    """Junction table for Post-Tag many-to-many."""
    id = Int().tag(primary_key=True)
    post = Typed(Post).tag(name="post_id", ondelete="CASCADE")
    tag = Typed(Tag).tag(name="tag_id", ondelete="CASCADE")

    class Meta:
        db_table = "post_tags"
