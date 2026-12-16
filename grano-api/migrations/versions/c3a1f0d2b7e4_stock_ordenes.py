"""stock en productos y tablas de ordenes

Revision ID: c3a1f0d2b7e4
Revises: 0899a03a3ef5
Create Date: 2026-12-15 10:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c3a1f0d2b7e4'
down_revision: Union[str, Sequence[str], None] = '0899a03a3ef5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('productos') as batch:
        batch.add_column(sa.Column('stock', sa.Integer(), server_default='0', nullable=False))
        batch.add_column(sa.Column('stock_minimo', sa.Integer(), server_default='0', nullable=False))
        batch.add_column(sa.Column('activo', sa.Boolean(), server_default=sa.true(), nullable=False))
        batch.create_check_constraint('ck_productos_stock_no_negativo', 'stock >= 0')
        batch.create_check_constraint('ck_productos_stock_minimo_no_negativo', 'stock_minimo >= 0')

    op.create_table(
        'ordenes',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('fecha', sa.DateTime(), nullable=False),
        sa.Column('metodo_pago', sa.String(length=10), nullable=False),
        sa.Column('estado', sa.String(length=12), server_default='completada', nullable=False),
        sa.Column('total', sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_ordenes_fecha', 'ordenes', ['fecha'])
    op.create_table(
        'orden_items',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('orden_id', sa.Integer(), nullable=False),
        sa.Column('producto_id', sa.Integer(), nullable=False),
        sa.Column('cantidad', sa.Integer(), nullable=False),
        sa.Column('precio_unitario', sa.Integer(), nullable=False),
        sa.CheckConstraint('cantidad > 0', name='ck_orden_items_cantidad_positiva'),
        sa.ForeignKeyConstraint(['orden_id'], ['ordenes.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['producto_id'], ['productos.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_orden_items_orden_id', 'orden_items', ['orden_id'])
    op.create_index('ix_orden_items_producto_id', 'orden_items', ['producto_id'])


def downgrade() -> None:
    op.drop_index('ix_orden_items_producto_id', table_name='orden_items')
    op.drop_index('ix_orden_items_orden_id', table_name='orden_items')
    op.drop_table('orden_items')
    op.drop_index('ix_ordenes_fecha', table_name='ordenes')
    op.drop_table('ordenes')
    with op.batch_alter_table('productos') as batch:
        batch.drop_constraint('ck_productos_stock_minimo_no_negativo', type_='check')
        batch.drop_constraint('ck_productos_stock_no_negativo', type_='check')
        batch.drop_column('activo')
        batch.drop_column('stock_minimo')
        batch.drop_column('stock')
