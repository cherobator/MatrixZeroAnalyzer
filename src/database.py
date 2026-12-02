"""Схема хранилища MatrixZeroAnalyzer."""

from pathlib import Path

from sqlalchemy import (
    CheckConstraint, Float, ForeignKey, Index, URL,
    create_engine, event, inspect,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


DB_PATH = Path(__file__).resolve().parents[1] / "matrix_lab5.sqlite3"


class Base(DeclarativeBase):
    pass


class Matrix(Base):
    __tablename__ = "matrix"
    __table_args__ = (CheckConstraint("size > 0", name="ck_matrix_size"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str]
    size: Mapped[int]


class MatrixCell(Base):
    __tablename__ = "matrix_cell"
    __table_args__ = (
        CheckConstraint(
            "row_index >= 0 AND col_index >= 0", name="ck_cell_indices"
        ),
        Index("ix_matrix_cell_matrix_id_value", "matrix_id", "value"),
    )

    matrix_id: Mapped[int] = mapped_column(
        ForeignKey("matrix.id", ondelete="CASCADE"), primary_key=True
    )
    row_index: Mapped[int] = mapped_column(primary_key=True)
    col_index: Mapped[int] = mapped_column(primary_key=True)
    value: Mapped[float] = mapped_column(Float)


class AnalysisResult(Base):
    __tablename__ = "analysis_result"

    matrix_id: Mapped[int] = mapped_column(
        ForeignKey("matrix.id", ondelete="CASCADE"), primary_key=True
    )
    zeros_above_main: Mapped[int]
    zeros_below_main: Mapped[int]
    zeros_above_secondary: Mapped[int]
    zeros_below_secondary: Mapped[int]


class MatrixImage(Base):
    __tablename__ = "matrix_image"

    id: Mapped[int] = mapped_column(primary_key=True)
    matrix_id: Mapped[int] = mapped_column(
        ForeignKey("matrix.id", ondelete="CASCADE"), index=True
    )
    file_path: Mapped[str] = mapped_column(unique=True)


class Tag(Base):
    __tablename__ = "tag"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(unique=True)


class MatrixTag(Base):
    __tablename__ = "matrix_tag"

    matrix_id: Mapped[int] = mapped_column(
        ForeignKey("matrix.id", ondelete="CASCADE"), primary_key=True
    )
    tag_id: Mapped[int] = mapped_column(
        ForeignKey("tag.id", ondelete="CASCADE"), primary_key=True
    )


def make_engine(database_path=DB_PATH):
    engine = create_engine(URL.create("sqlite", database=str(database_path)))

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _record):
        connection.execute("PRAGMA foreign_keys = ON").close()

    return engine


if __name__ == "__main__":
    from src.database_migrations import upgrade_database

    engine = make_engine()
    upgrade_database(engine)
    print("Database:", DB_PATH.name)
    print("Tables:", ", ".join(inspect(engine).get_table_names()))
    with engine.connect() as connection:
        print("PRAGMA foreign_keys:", connection.exec_driver_sql(
            "PRAGMA foreign_keys"
        ).scalar_one())
