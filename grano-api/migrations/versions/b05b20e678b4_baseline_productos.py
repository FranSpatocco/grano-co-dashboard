"""baseline productos

Revision ID: b05b20e678b4
Revises: 
Create Date: 2026-11-25 14:54:44.952627

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b05b20e678b4'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema.

    La tabla `productos` se creó originalmente fuera de Alembic. Se crea acá solo si
    no existe, así una base nueva migra desde cero y una existente queda intacta.
    """
    if "productos" not in sa.inspect(op.get_bind()).get_table_names():
        op.create_table(
            "productos",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("nombre", sa.String(), nullable=False),
            sa.Column("precio", sa.Integer(), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )


def downgrade() -> None:
    """Downgrade schema. No se borra `productos`: es anterior al control con Alembic."""
    pass
