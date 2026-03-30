import mysql.connector
from flask_bcrypt import Bcrypt
from dotenv import load_dotenv
import os

# 加载环境变量
load_dotenv()
bcrypt = Bcrypt()

# 数据库配置
db_config = {
    'host': os.getenv('DB_HOST', 'localhost'),
    'user': os.getenv('DB_USER', 'root'),
    'password': os.getenv('DB_PASSWORD', '123456'),
    'database': 'pet_adoption_system'
}

# 连接数据库并重置admin密码
try:
    connection = mysql.connector.connect(**db_config)
    cursor = connection.cursor()
    
    # 用flask-bcrypt加密密码（和app.py一致）
    hashed_password = bcrypt.generate_password_hash('123456').decode('utf-8')
    
    # 更新admin用户密码
    cursor.execute("""
        UPDATE users SET password = %s WHERE username = 'admin'
    """, (hashed_password,))
    
    connection.commit()
    print("admin密码重置成功！现在可以用 admin/123456 登录")
    
except Exception as e:
    print(f"重置失败：{e}")
finally:
    if connection:
        connection.close()