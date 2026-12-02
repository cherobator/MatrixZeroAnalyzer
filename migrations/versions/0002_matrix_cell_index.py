"""Индекс для агрегации значений ячеек по матрицам."""

import sqlalchemy as sa
from alembic import op


revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

INDEX = "ix_matrix_cell_matrix_id_value"
COLUMNS = ["matrix_id", "value"]


def upgrade():
    indexes = sa.inspect(op.get_bind()).get_indexes("matrix_cell")
    existing = next((item for item in indexes if item["name"] == INDEX), None)
    if existing is None:
        op.create_index(INDEX, "matrix_cell", COLUMNS)
    elif existing["column_names"] != COLUMNS or existing["unique"]:
        raise RuntimeError(f"Индекс {INDEX} имеет другую структуру.")


def downgrade():
    op.drop_index(INDEX, table_name="matrix_cell")
