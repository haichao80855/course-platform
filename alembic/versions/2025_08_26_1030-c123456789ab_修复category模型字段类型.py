"""修复category模型字段类型

Revision ID: c123456789ab
Revises: b080b88df493
Create Date: 2025-08-26 10:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'c123456789ab'
down_revision: Union[str, None] = 'b080b88df493'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """执行数据库升级操作"""
    # 首先删除依赖于categories表的外键约束
    op.drop_constraint('courses_category_id_fkey', 'courses', type_='foreignkey')
    
    # 删除现有的categories表
    op.drop_index(op.f('ix_categories_slug'), table_name='categories')
    op.drop_index(op.f('ix_categories_id'), table_name='categories')
    op.drop_table('categories')
    
    # 重新创建categories表，使用UUID类型的id字段并添加时间戳字段
    op.create_table('categories',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False, comment='分类ID'),
        sa.Column('name', sa.String(length=100), nullable=False, comment='分类名称'),
        sa.Column('slug', sa.String(length=100), nullable=False, comment='分类标识符'),
        sa.Column('description', sa.Text(), nullable=True, comment='分类描述'),
        sa.Column('is_active', sa.Boolean(), nullable=False, comment='是否激活'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False, comment='创建时间'),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False, comment='更新时间'),
        sa.PrimaryKeyConstraint('id')
    )
    
    # 重新创建索引
    op.create_index(op.f('ix_categories_id'), 'categories', ['id'], unique=False)
    op.create_index(op.f('ix_categories_slug'), 'categories', ['slug'], unique=True)
    
    # 修改courses表的category_id字段类型为UUID
    # 由于无法直接转换Integer到UUID，我们需要使用原生SQL
    op.execute("ALTER TABLE courses ALTER COLUMN category_id TYPE UUID USING gen_random_uuid()")
    
    # 重新添加外键约束
    op.create_foreign_key('courses_category_id_fkey', 'courses', 'categories', ['category_id'], ['id'])
    
    # 创建更新时间触发器函数（如果不存在）
    op.execute("""
        CREATE OR REPLACE FUNCTION update_updated_at_column()
        RETURNS TRIGGER AS $$
        BEGIN
            NEW.updated_at = now();
            RETURN NEW;
        END;
        $$ language 'plpgsql';
    """)
    
    # 为categories表创建更新时间触发器
    op.execute("""
        CREATE TRIGGER update_categories_updated_at
            BEFORE UPDATE ON categories
            FOR EACH ROW
            EXECUTE FUNCTION update_updated_at_column();
    """)


def downgrade() -> None:
    """执行数据库降级操作"""
    # 删除触发器
    op.execute("DROP TRIGGER IF EXISTS update_categories_updated_at ON categories;")
    
    # 删除外键约束
    op.drop_constraint('courses_category_id_fkey', 'courses', type_='foreignkey')
    
    # 修改courses表的category_id字段类型回Integer
    # 由于无法直接转换UUID到Integer，我们需要使用原生SQL
    op.execute("ALTER TABLE courses ALTER COLUMN category_id TYPE INTEGER USING 1")
    
    # 删除现有的categories表
    op.drop_index(op.f('ix_categories_slug'), table_name='categories')
    op.drop_index(op.f('ix_categories_id'), table_name='categories')
    op.drop_table('categories')
    
    # 重新创建原始的categories表（Integer类型id，无时间戳字段）
    op.create_table('categories',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False, comment='分类名称'),
        sa.Column('slug', sa.String(length=100), nullable=False, comment='分类标识符'),
        sa.Column('description', sa.Text(), nullable=True, comment='分类描述'),
        sa.Column('is_active', sa.Boolean(), nullable=False, comment='是否激活'),
        sa.PrimaryKeyConstraint('id')
    )
    
    # 重新创建索引
    op.create_index(op.f('ix_categories_id'), 'categories', ['id'], unique=False)
    op.create_index(op.f('ix_categories_slug'), 'categories', ['slug'], unique=True)
    
    # 重新添加外键约束
    op.create_foreign_key('courses_category_id_fkey', 'courses', 'categories', ['category_id'], ['id'])