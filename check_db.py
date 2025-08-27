import asyncio
from app.core.database import get_db
from app.models.course import Category
from sqlalchemy import text

async def check_db():
    async for db in get_db():
        try:
            # 检查分类表数据
            result = await db.execute(text('SELECT * FROM categories LIMIT 5'))
            categories = result.fetchall()
            print('Categories:', categories)
            
            # 检查表结构
            result2 = await db.execute(text("SELECT column_name, data_type FROM information_schema.columns WHERE table_name = 'categories' ORDER BY ordinal_position"))
            structure = result2.fetchall()
            print('Table structure:', structure)
            
            # 检查表是否存在
            result3 = await db.execute(text("SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'categories'"))
            exists = result3.fetchall()
            print('Table exists:', exists)
            
        except Exception as e:
            print(f'Error: {e}')
        break

if __name__ == '__main__':
    asyncio.run(check_db())