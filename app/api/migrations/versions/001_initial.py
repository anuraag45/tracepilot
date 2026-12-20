"""Create TracePilot's initial persistence schema."""

from alembic import op
import sqlalchemy as sa

revision = "001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("cases",
                    sa.Column("id", sa.String(36), primary_key=True),
                    sa.Column("name", sa.String(100), nullable=False),
                    sa.Column("system", sa.String(60), nullable=False),
                    sa.Column("source", sa.String(20), nullable=False),
                    sa.Column("fault", sa.String(30)),
                    sa.Column("modality", sa.JSON(), nullable=False),
                    sa.Column("injection", sa.Integer(), nullable=False),
                    sa.Column("payload", sa.JSON()),
                    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))
    op.create_table("investigations",
                    sa.Column("id", sa.String(36), primary_key=True),
                    sa.Column("case_id", sa.String(36), sa.ForeignKey("cases.id"), nullable=False),
                    sa.Column("state", sa.String(16), nullable=False),
                    sa.Column("mode", sa.String(30)),
                    sa.Column("fallback", sa.String(100)),
                    sa.Column("timeline", sa.JSON()),
                    sa.Column("topology", sa.JSON()),
                    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_investigations_case_id", "investigations", ["case_id"])
    op.create_table("candidates",
                    sa.Column("investigation_id", sa.String(36), sa.ForeignKey("investigations.id"),
                              primary_key=True),
                    sa.Column("rank", sa.Integer(), primary_key=True),
                    sa.Column("service", sa.String(100), nullable=False),
                    sa.Column("baseline_rank", sa.Integer(), nullable=False),
                    sa.Column("reason", sa.Text()),
                    sa.Column("confidence", sa.Float()),
                    sa.Column("evidence_refs", sa.JSON(), nullable=False))
    op.create_table("evidence",
                    sa.Column("investigation_id", sa.String(36), sa.ForeignKey("investigations.id"),
                              primary_key=True),
                    sa.Column("id", sa.String(120), primary_key=True),
                    sa.Column("service", sa.String(100), nullable=False),
                    sa.Column("observation", sa.JSON(), nullable=False))
    op.create_table("reports",
                    sa.Column("investigation_id", sa.String(36), sa.ForeignKey("investigations.id"),
                              primary_key=True),
                    sa.Column("markdown", sa.Text(), nullable=False),
                    sa.Column("html", sa.Text(), nullable=False))
    op.create_table("llm_calls",
                    sa.Column("id", sa.Integer(), primary_key=True),
                    sa.Column("investigation_id", sa.String(36), sa.ForeignKey("investigations.id"),
                              nullable=False),
                    sa.Column("model", sa.String(100), nullable=False),
                    sa.Column("status", sa.String(100), nullable=False),
                    sa.Column("cached", sa.Boolean(), nullable=False),
                    sa.Column("input_tokens", sa.Integer()),
                    sa.Column("output_tokens", sa.Integer()),
                    sa.Column("latency_ms", sa.Integer()),
                    sa.Column("cost_usd", sa.Float(), nullable=False))
    op.create_index("ix_llm_calls_investigation_id", "llm_calls", ["investigation_id"])


def downgrade():
    for name in ("llm_calls", "reports", "evidence", "candidates", "investigations", "cases"):
        op.drop_table(name)
