"""Создать или принять исходную схему уровней 1 и 2."""

import sqlalchemy as sa
from alembic import op
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext


revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

metadata = sa.MetaData()

sa.Table(
    "matrix", metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    sa.Column("title", sa.String, nullable=False),
    sa.Column("size", sa.Integer, nullable=False),
    sa.CheckConstraint("size > 0", name="ck_matrix_size"),
)
sa.Table(
    "matrix_cell", metadata,
    sa.Column("matrix_id", sa.Integer, sa.ForeignKey(
        "matrix.id", ondelete="CASCADE",
    ), primary_key=True),
    sa.Column("row_index", sa.Integer, primary_key=True),
    sa.Column("col_index", sa.Integer, primary_key=True),
    sa.Column("value", sa.Float, nullable=False),
    sa.CheckConstraint(
        "row_index >= 0 AND col_index >= 0", name="ck_cell_indices",
    ),
)
sa.Table(
    "analysis_result", metadata,
    sa.Column("matrix_id", sa.Integer, sa.ForeignKey(
        "matrix.id", ondelete="CASCADE",
    ), primary_key=True),
    sa.Column("zeros_above_main", sa.Integer, nullable=False),
    sa.Column("zeros_below_main", sa.Integer, nullable=False),
    sa.Column("zeros_above_secondary", sa.Integer, nullable=False),
    sa.Column("zeros_below_secondary", sa.Integer, nullable=False),
)
sa.Table(
    "matrix_image", metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    sa.Column("matrix_id", sa.Integer, sa.ForeignKey(
        "matrix.id", ondelete="CASCADE",
    ), nullable=False, index=True),
    sa.Column("file_path", sa.String, nullable=False, unique=True),
)
sa.Table(
    "tag", metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    sa.Column("name", sa.String, nullable=False, unique=True),
)
sa.Table(
    "matrix_tag", metadata,
    sa.Column("matrix_id", sa.Integer, sa.ForeignKey(
        "matrix.id", ondelete="CASCADE",
    ), primary_key=True),
    sa.Column("tag_id", sa.Integer, sa.ForeignKey(
        "tag.id", ondelete="CASCADE",
    ), primary_key=True),
)


def relevant_name(name, kind, _parents):
    return kind != "table" or name in metadata.tables


def initial_object(_obj, name, kind, _reflected, _compare_to):
    return kind != "index" or name != "ix_matrix_cell_matrix_id_value"


def upgrade():
    connection = op.get_bind()
    inspector = sa.inspect(connection)
    known = set(metadata.tables)
    existing = known.intersection(inspector.get_table_names())
    if not existing:
        metadata.create_all(connection)
        return
    if existing != known:
        raise RuntimeError("Исходная схема неполная. Миграция остановлена.")

    for name in sorted(known):
        expected = list(metadata.tables[name].primary_key.columns.keys())
        actual = inspector.get_pk_constraint(name)["constrained_columns"]
        if actual != expected:
            raise RuntimeError(f"Не совпадает первичный ключ {name}.")

    options = {"include_name": relevant_name, "include_object": initial_object}
    migration = MigrationContext.configure(connection, opts=options)
    changes = compare_metadata(migration, metadata)
    if changes:
        raise RuntimeError(f"Схема отличается от 0001: {changes}")


def downgrade():
    metadata.drop_all(op.get_bind())
