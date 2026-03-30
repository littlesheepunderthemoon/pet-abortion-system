import mysql.connector
from mysql.connector import Error
import os
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

def init_database():
    connection = None
    cursor = None
    
    try:
        # 获取数据库配置
        db_config = {
            'host': os.getenv('DB_HOST', 'localhost'),
            'user': os.getenv('DB_USER', 'root'),
            'password': os.getenv('DB_PASSWORD', ''),
            'database': 'mysql'  # 先连接到默认的mysql数据库
        }
        
        print("正在连接MySQL服务器...")
        print(f"连接信息: host={db_config['host']}, user={db_config['user']}")
        
        # 连接MySQL服务器（不指定数据库）
        connection = mysql.connector.connect(**db_config)
        
        if connection.is_connected():
            print("成功连接到MySQL服务器!")
            
        cursor = connection.cursor()
        
        # 创建数据库
        print("正在创建数据库...")
        cursor.execute("CREATE DATABASE IF NOT EXISTS pet_adoption_system CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
        cursor.execute("USE pet_adoption_system")
        print("数据库创建成功!")
        
        # 创建表结构
        tables_sql = [
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id INT AUTO_INCREMENT PRIMARY KEY COMMENT '用户ID，主键',
                username VARCHAR(50) NOT NULL UNIQUE COMMENT '用户名，唯一',
                password VARCHAR(255) NOT NULL COMMENT '密码',
                phone VARCHAR(20) COMMENT '联系电话',
                avatar VARCHAR(255) COMMENT '用户头像图片路径',
                city VARCHAR(50) COMMENT '所在城市',
                role ENUM('user', 'admin') DEFAULT 'user' COMMENT '用户角色',
                created_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
                INDEX idx_username (username),
                INDEX idx_city (city),
                INDEX idx_role (role)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='用户表'
            """,
            """
            CREATE TABLE IF NOT EXISTS pets (
                pet_id INT AUTO_INCREMENT PRIMARY KEY COMMENT '宠物ID，主键',
                name VARCHAR(100) NOT NULL COMMENT '宠物昵称',
                breed VARCHAR(50) NOT NULL COMMENT '品种',
                age INT COMMENT '年龄',
                gender ENUM('公', '母') COMMENT '性别',
                health_status TEXT COMMENT '健康状态',
                description TEXT COMMENT '描述',
                photo JSON COMMENT '存储图片路径的json数组',
                location VARCHAR(100) COMMENT '所在位置',
                status ENUM('待审核', '可领养', '已领养', '已下架') DEFAULT '待审核' COMMENT '状态',
                user_id INT NOT NULL COMMENT '发布者ID，外键',
                created_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
                FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
                INDEX idx_name (name),
                INDEX idx_breed (breed),
                INDEX idx_location (location),
                INDEX idx_status (status),
                INDEX idx_user_id (user_id)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='宠物表'
            """,
            """
            CREATE TABLE IF NOT EXISTS adoption_applications (
                application_id INT AUTO_INCREMENT PRIMARY KEY COMMENT '申请ID，主键',
                pet_id INT NOT NULL COMMENT '宠物ID，外键',
                user_id INT NOT NULL COMMENT '申请人ID，外键',
                application_text TEXT NOT NULL COMMENT '申请说明',
                status ENUM('待处理', '已通过', '已拒绝') DEFAULT '待处理' COMMENT '申请状态',
                application_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP COMMENT '申请时间',
                processed_time TIMESTAMP NULL COMMENT '处理时间',
                FOREIGN KEY (pet_id) REFERENCES pets(pet_id) ON DELETE CASCADE,
                FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
                INDEX idx_pet_id (pet_id),
                INDEX idx_user_id (user_id),
                INDEX idx_status (status),
                INDEX idx_application_time (application_time)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='领养申请表'
            """,
            """
            CREATE TABLE IF NOT EXISTS foster_requirements (
                foster_id INT AUTO_INCREMENT PRIMARY KEY COMMENT '需求ID，主键',
                pet_id INT NOT NULL COMMENT '宠物ID，外键',
                title VARCHAR(200) NOT NULL COMMENT '需求标题',
                start_date DATE COMMENT '开始日期',
                end_date DATE COMMENT '结束日期',
                requirements TEXT COMMENT '要求说明',
                reward DECIMAL(10,2) COMMENT '酬金',
                user_id INT NOT NULL COMMENT '发布者ID，外键',
                status ENUM('招募中', '已结束') DEFAULT '招募中' COMMENT '状态',
                created_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
                FOREIGN KEY (pet_id) REFERENCES pets(pet_id) ON DELETE CASCADE,
                FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
                INDEX idx_pet_id (pet_id),
                INDEX idx_user_id (user_id),
                INDEX idx_status (status),
                INDEX idx_dates (start_date, end_date)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='寄养需求表'
            """,
            """
            CREATE TABLE IF NOT EXISTS favorites (
                favorite_id INT AUTO_INCREMENT PRIMARY KEY COMMENT '收藏ID，主键',
                pet_id INT NOT NULL COMMENT '宠物ID，外键',
                user_id INT NOT NULL COMMENT '用户ID，外键',
                created_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP COMMENT '收藏时间',
                FOREIGN KEY (pet_id) REFERENCES pets(pet_id) ON DELETE CASCADE,
                FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
                UNIQUE KEY uk_pet_user (pet_id, user_id),
                INDEX idx_user_id (user_id),
                INDEX idx_created_time (created_time)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='收藏表'
            """,
            """
            CREATE TABLE IF NOT EXISTS messages (
                message_id INT AUTO_INCREMENT PRIMARY KEY COMMENT '消息ID，主键',
                from_user_id INT NOT NULL COMMENT '发送者ID，外键',
                to_user_id INT NOT NULL COMMENT '接收者ID，外键',
                content TEXT NOT NULL COMMENT '消息内容',
                is_read BOOLEAN DEFAULT FALSE COMMENT '是否已读',
                send_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP COMMENT '发送时间',
                FOREIGN KEY (from_user_id) REFERENCES users(user_id) ON DELETE CASCADE,
                FOREIGN KEY (to_user_id) REFERENCES users(user_id) ON DELETE CASCADE,
                INDEX idx_from_user (from_user_id),
                INDEX idx_to_user (to_user_id),
                INDEX idx_is_read (is_read),
                INDEX idx_send_time (send_time)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='消息表'
            """
        ]
        
        print("正在创建数据表...")
        for i, sql in enumerate(tables_sql, 1):
            print(f"创建表 {i}/{len(tables_sql)}...")
            cursor.execute(sql)
        
        print("所有数据表创建成功!")
        
        # 插入初始数据
        from werkzeug.security import generate_password_hash
        hashed_password = generate_password_hash('123456')
        
        init_data_sql = [
            # 插入管理员用户
            f"INSERT IGNORE INTO users (username, password, phone, city, role, created_time) VALUES ('admin', '{hashed_password}', '13800000000', '北京市', 'admin', '2026-03-12 00:00:00')",
            # 插入示例用户
            f"INSERT IGNORE INTO users (username, password, phone, city, created_time) VALUES ('zhangsan', '{hashed_password}', '13812345678', '北京市', '2026-03-12 00:00:00')",
            f"INSERT IGNORE INTO users (username, password, phone, city, created_time) VALUES ('lisi', '{hashed_password}', '13987654321', '上海市', '2026-03-12 00:00:00')"
        ]
        
        print("正在插入初始数据...")
        for sql in init_data_sql:
            cursor.execute(sql)
        
        connection.commit()
        print("数据库初始化成功！")
        
    except Error as e:
        print(f"数据库初始化失败: {e}")
        if connection:
            connection.rollback()
    finally:
        if connection and connection.is_connected():
            if cursor:
                cursor.close()
            connection.close()
            print("数据库连接已关闭")

if __name__ == '__main__':
    init_database()