from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from flask_bcrypt import Bcrypt
from flask_jwt_extended import JWTManager, create_access_token, jwt_required, get_jwt_identity
import mysql.connector
from mysql.connector import Error
import json
from datetime import datetime, timedelta
import os
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.config['JWT_SECRET_KEY'] = 'your-super-secret-jwt-key-2024-change-in-production'
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = timedelta(hours=24)
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

# 创建上传目录
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(os.path.join(app.config['UPLOAD_FOLDER'], 'avatars'), exist_ok=True)
os.makedirs(os.path.join(app.config['UPLOAD_FOLDER'], 'pets'), exist_ok=True)

CORS(app)
bcrypt = Bcrypt(app)
jwt = JWTManager(app)

# 数据库配置 - 请修改为您的实际密码
db_config = {
    'host': 'localhost',
    'user': 'root', 
    'password': '123456',  # 修改为您的MySQL密码
    'database': 'pet_adoption_system',
    'port': 3306
}

def get_db_connection():
    try:
        connection = mysql.connector.connect(**db_config)
        return connection
    except Error as e:
        print(f"数据库连接错误: {e}")
        return None

# 静态文件服务
@app.route('/uploads/<path:filename>')
def serve_uploaded_files(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

# JWT错误处理
@jwt.invalid_token_loader
def invalid_token_callback(error):
    return jsonify({
        'message': '无效的令牌',
        'error': str(error)
    }), 422

@jwt.unauthorized_loader
def missing_token_callback(error):
    return jsonify({
        'message': '缺少访问令牌',
        'error': str(error)
    }), 401

@jwt.expired_token_loader
def expired_token_callback(jwt_header, jwt_payload):
    return jsonify({
        'message': '令牌已过期',
        'error': 'Token has expired'
    }), 401

# 辅助函数：获取当前用户ID
def get_current_user_id():
    """获取当前用户ID并确保是整数"""
    user_id = get_jwt_identity()
    return int(user_id)

# ==================== 用户认证路由 ====================
@app.route('/api/auth/register', methods=['POST'])
def register_user():
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')
    phone = data.get('phone')
    city = data.get('city')
    
    if not username or not password:
        return jsonify({'message': '用户名和密码是必需的'}), 400
    
    connection = get_db_connection()
    if not connection:
        return jsonify({'message': '数据库连接失败'}), 500
    
    try:
        cursor = connection.cursor(dictionary=True)
        
        # 检查用户名是否已存在
        cursor.execute("SELECT user_id FROM users WHERE username = %s", (username,))
        if cursor.fetchone():
            return jsonify({'message': '用户名已存在'}), 400
        
        # 加密密码
        hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')
        
        # 插入新用户
        cursor.execute("""
            INSERT INTO users (username, password, phone, city) 
            VALUES (%s, %s, %s, %s)
        """, (username, hashed_password, phone, city))
        
        user_id = cursor.lastrowid
        
        # 获取用户信息
        cursor.execute("SELECT user_id, username, phone, city, role FROM users WHERE user_id = %s", (user_id,))
        user = cursor.fetchone()
        
        # 创建JWT令牌 - 确保identity是字符串
        access_token = create_access_token(identity=str(user_id))
        
        connection.commit()
        
        return jsonify({
            'message': '注册成功',
            'user': user,
            'token': access_token
        }), 201
        
    except Error as e:
        connection.rollback()
        return jsonify({'message': f'注册失败: {str(e)}'}), 500
    finally:
        if cursor: cursor.close()
        if connection: connection.close()

@app.route('/api/auth/login', methods=['POST'])
def login_user():
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')
    
    if not username or not password:
        return jsonify({'message': '用户名和密码是必需的'}), 400
    
    connection = get_db_connection()
    if not connection:
        return jsonify({'message': '数据库连接失败'}), 500
    
    try:
        cursor = connection.cursor(dictionary=True)
        
        # 查找用户
        cursor.execute("""
            SELECT user_id, username, password, phone, avatar, city, role 
            FROM users WHERE username = %s
        """, (username,))
        user = cursor.fetchone()
        
        if not user or not bcrypt.check_password_hash(user['password'], password):
            return jsonify({'message': '用户名或密码错误'}), 401
        
        # 创建JWT令牌 - 确保identity是字符串
        access_token = create_access_token(identity=str(user['user_id']))
        
        # 移除密码字段
        user.pop('password')
        
        return jsonify({
            'message': '登录成功',
            'user': user,
            'token': access_token
        }), 200
        
    except Error as e:
        return jsonify({'message': f'登录失败: {str(e)}'}), 500
    finally:
        if cursor: cursor.close()
        if connection: connection.close()

# ==================== 用户个人信息路由 ====================
@app.route('/api/user/profile', methods=['GET'])
@jwt_required()
def get_user_profile_info():
    try:
        current_user_id = get_current_user_id()
        
        connection = get_db_connection()
        if not connection:
            return jsonify({'message': '数据库连接失败'}), 500
        
        cursor = connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT user_id, username, phone, avatar, city, role, created_time
            FROM users WHERE user_id = %s
        """, (current_user_id,))
        user = cursor.fetchone()
        
        if not user:
            return jsonify({'message': '用户不存在'}), 404
        
        return jsonify(user), 200
        
    except Exception as e:
        return jsonify({'message': f'获取用户信息失败: {str(e)}'}), 500
    finally:
        if cursor: cursor.close()
        if connection: connection.close()

@app.route('/api/user/profile', methods=['PUT'])
@jwt_required()
def update_user_profile_info():
    current_user_id = get_current_user_id()
    data = request.get_json()
    
    connection = get_db_connection()
    if not connection:
        return jsonify({'message': '数据库连接失败'}), 500
    
    try:
        cursor = connection.cursor()
        
        update_fields = []
        params = []
        
        if 'username' in data:
            update_fields.append("username = %s")
            params.append(data['username'])
        if 'phone' in data:
            update_fields.append("phone = %s")
            params.append(data['phone'])
        if 'city' in data:
            update_fields.append("city = %s")
            params.append(data['city'])
        
        if update_fields:
            params.append(current_user_id)
            sql = f"UPDATE users SET {', '.join(update_fields)} WHERE user_id = %s"
            cursor.execute(sql, params)
            connection.commit()
        
        return jsonify({'message': '个人信息更新成功'}), 200
        
    except Error as e:
        connection.rollback()
        return jsonify({'message': f'更新失败: {str(e)}'}), 500
    finally:
        if cursor: cursor.close()
        if connection: connection.close()

@app.route('/api/user/password', methods=['PUT'])
@jwt_required()
def change_user_password():
    current_user_id = get_current_user_id()
    data = request.get_json()
    
    current_password = data.get('currentPassword')
    new_password = data.get('newPassword')
    
    if not current_password or not new_password:
        return jsonify({'message': '当前密码和新密码是必需的'}), 400
    
    connection = get_db_connection()
    if not connection:
        return jsonify({'message': '数据库连接失败'}), 500
    
    try:
        cursor = connection.cursor(dictionary=True)
        
        # 验证当前密码
        cursor.execute("SELECT password FROM users WHERE user_id = %s", (current_user_id,))
        user = cursor.fetchone()
        
        if not user or not bcrypt.check_password_hash(user['password'], current_password):
            return jsonify({'message': '当前密码错误'}), 400
        
        # 更新密码
        hashed_password = bcrypt.generate_password_hash(new_password).decode('utf-8')
        cursor.execute("UPDATE users SET password = %s WHERE user_id = %s", 
                      (hashed_password, current_user_id))
        connection.commit()
        
        return jsonify({'message': '密码修改成功'}), 200
        
    except Error as e:
        connection.rollback()
        return jsonify({'message': f'密码修改失败: {str(e)}'}), 500
    finally:
        if cursor: cursor.close()
        if connection: connection.close()

# ==================== 用户联系信息路由 ====================
@app.route('/api/user/<int:user_id>/contact', methods=['GET'])
@jwt_required()
def get_user_contact_info(user_id):
    """获取用户联系信息（受保护，需要登录）"""
    connection = get_db_connection()
    if not connection:
        return jsonify({'message': '数据库连接失败'}), 500
    
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT user_id, username, phone, city
            FROM users WHERE user_id = %s
        """, (user_id,))
        user = cursor.fetchone()
        
        if not user:
            return jsonify({'message': '用户不存在'}), 404
        
        return jsonify(user), 200
        
    except Error as e:
        return jsonify({'message': f'获取用户信息失败: {str(e)}'}), 500
    finally:
        if cursor: cursor.close()
        if connection: connection.close()

# ==================== 宠物相关路由 ====================
@app.route('/api/pets', methods=['GET'])
def get_all_pets():
    connection = get_db_connection()
    if not connection:
        return jsonify({'message': '数据库连接失败'}), 500
    
    try:
        cursor = connection.cursor(dictionary=True)
        
        # 获取查询参数
        pet_type = request.args.get('type')
        gender = request.args.get('gender')
        age = request.args.get('age')
        city = request.args.get('city')
        
        query = """
            SELECT p.*, u.username 
            FROM pets p 
            JOIN users u ON p.user_id = u.user_id 
            WHERE p.status = '可领养'
        """
        params = []
        
        if pet_type:
            query += " AND p.breed LIKE %s"
            params.append(f'%{pet_type}%')
        
        if gender:
            query += " AND p.gender = %s"
            params.append(gender)
            
        if city:
            query += " AND p.location LIKE %s"
            params.append(f'%{city}%')
        
        cursor.execute(query, params)
        pets = cursor.fetchall()
        
        # 处理图片字段
        for pet in pets:
            if pet['photo']:
                try:
                    pet['images'] = json.loads(pet['photo'])
                except:
                    pet['images'] = []
            else:
                pet['images'] = []
        
        return jsonify(pets), 200
        
    except Error as e:
        return jsonify({'message': f'获取宠物列表失败: {str(e)}'}), 500
    finally:
        if cursor: cursor.close()
        if connection: connection.close()

@app.route('/api/pets', methods=['POST'])
@jwt_required()
def create_new_pet():
    current_user_id = get_current_user_id()
    data = request.get_json()
    
    required_fields = ['name', 'breed', 'gender', 'age', 'city', 'description']
    for field in required_fields:
        if not data.get(field):
            return jsonify({'message': f'{field}是必需的'}), 400
    
    connection = get_db_connection()
    if not connection:
        return jsonify({'message': '数据库连接失败'}), 500
    
    try:
        cursor = connection.cursor()
        
        cursor.execute("""
            INSERT INTO pets (name, breed, age, gender, description, location, user_id, status)
            VALUES (%s, %s, %s, %s, %s, %s, %s, '待审核')
        """, (
            data['name'], 
            data['breed'], 
            data['age'], 
            data['gender'], 
            data['description'], 
            data['city'], 
            current_user_id
        ))
        
        pet_id = cursor.lastrowid
        connection.commit()
        return jsonify({'message': '宠物发布成功，等待审核', 'pet_id': pet_id}), 201
        
    except Error as e:
        connection.rollback()
        return jsonify({'message': f'发布失败: {str(e)}'}), 500
    finally:
        if cursor: cursor.close()
        if connection: connection.close()

@app.route('/api/pets/my', methods=['GET'])
@jwt_required()
def get_user_pets():
    try:
        current_user_id = get_current_user_id()
        
        connection = get_db_connection()
        if not connection:
            return jsonify({'message': '数据库连接失败'}), 500
        
        cursor = connection.cursor(dictionary=True)
        
        cursor.execute("SELECT * FROM pets WHERE user_id = %s ORDER BY created_time DESC", (current_user_id,))
        pets = cursor.fetchall()
        
        # 处理图片字段
        for pet in pets:
            if pet['photo']:
                try:
                    pet['images'] = json.loads(pet['photo'])
                except:
                    pet['images'] = []
            else:
                pet['images'] = []
        
        return jsonify(pets), 200
        
    except Exception as e:
        return jsonify({'message': f'获取我的宠物失败: {str(e)}'}), 500
    finally:
        if cursor: cursor.close()
        if connection: connection.close()

@app.route('/api/pets/<int:pet_id>', methods=['GET'])
def get_pet_detail(pet_id):
    connection = get_db_connection()
    if not connection:
        return jsonify({'message': '数据库连接失败'}), 500
    
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT p.*, u.username, u.phone as contact_phone
            FROM pets p 
            JOIN users u ON p.user_id = u.user_id 
            WHERE p.pet_id = %s
        """, (pet_id,))
        pet = cursor.fetchone()
        
        if not pet:
            return jsonify({'message': '宠物不存在'}), 404
        
        # 处理图片字段
        if pet['photo']:
            try:
                pet['images'] = json.loads(pet['photo'])
            except:
                pet['images'] = []
        else:
            pet['images'] = []
        
        return jsonify(pet), 200
        
    except Error as e:
        return jsonify({'message': f'获取宠物详情失败: {str(e)}'}), 500
    finally:
        if cursor: cursor.close()
        if connection: connection.close()

# ==================== 领养申请路由 ====================
@app.route('/api/applications', methods=['POST'])
@jwt_required()
def create_adoption_application():
    current_user_id = get_current_user_id()
    data = request.get_json()
    
    pet_id = data.get('petId')
    application_text = data.get('applicationText')
    
    if not pet_id or not application_text:
        return jsonify({'message': '宠物ID和申请说明是必需的'}), 400
    
    connection = get_db_connection()
    if not connection:
        return jsonify({'message': '数据库连接失败'}), 500
    
    try:
        cursor = connection.cursor()
        
        # 检查是否已经申请过
        cursor.execute("""
            SELECT application_id FROM adoption_applications 
            WHERE pet_id = %s AND user_id = %s
        """, (pet_id, current_user_id))
        
        if cursor.fetchone():
            return jsonify({'message': '您已经申请过领养这只宠物'}), 400
        
        # 创建申请
        cursor.execute("""
            INSERT INTO adoption_applications (pet_id, user_id, application_text)
            VALUES (%s, %s, %s)
        """, (pet_id, current_user_id, application_text))
        
        connection.commit()
        return jsonify({'message': '领养申请提交成功'}), 201
        
    except Error as e:
        connection.rollback()
        return jsonify({'message': f'申请失败: {str(e)}'}), 500
    finally:
        if cursor: cursor.close()
        if connection: connection.close()

@app.route('/api/applications/my', methods=['GET'])
@jwt_required()
def get_user_applications():
    try:
        current_user_id = get_current_user_id()
        
        connection = get_db_connection()
        if not connection:
            return jsonify({'message': '数据库连接失败'}), 500
        
        cursor = connection.cursor(dictionary=True)
        
        cursor.execute("""
            SELECT aa.*, p.name as petName, p.photo, p.breed
            FROM adoption_applications aa
            JOIN pets p ON aa.pet_id = p.pet_id
            WHERE aa.user_id = %s
            ORDER BY aa.application_time DESC
        """, (current_user_id,))
        
        applications = cursor.fetchall()
        
        # 处理图片字段
        for app in applications:
            if app['photo']:
                try:
                    app['images'] = json.loads(app['photo'])
                except:
                    app['images'] = []
            else:
                app['images'] = []
        
        return jsonify(applications), 200
        
    except Exception as e:
        return jsonify({'message': f'获取申请记录失败: {str(e)}'}), 500
    finally:
        if cursor: cursor.close()
        if connection: connection.close()

# ==================== 寄养需求路由 ====================
@app.route('/api/foster', methods=['GET'])
def get_all_foster_requirements():
    connection = get_db_connection()
    if not connection:
        return jsonify({'message': '数据库连接失败'}), 500
    
    try:
        cursor = connection.cursor(dictionary=True)
        
        cursor.execute("""
            SELECT fr.*, p.name as pet_name, p.breed, p.gender, p.age, p.photo, u.username
            FROM foster_requirements fr
            JOIN pets p ON fr.pet_id = p.pet_id
            JOIN users u ON fr.user_id = u.user_id
            WHERE fr.status = '招募中'
            ORDER BY fr.created_time DESC
        """)
        
        fosters = cursor.fetchall()
        
        # 处理图片字段
        for foster in fosters:
            if foster['photo']:
                try:
                    foster['images'] = json.loads(foster['photo'])
                except:
                    foster['images'] = []
            else:
                foster['images'] = []
        
        return jsonify(fosters), 200
        
    except Error as e:
        return jsonify({'message': f'获取寄养需求失败: {str(e)}'}), 500
    finally:
        if cursor: cursor.close()
        if connection: connection.close()

@app.route('/api/foster', methods=['POST'])
@jwt_required()
def create_foster_requirement():
    current_user_id = get_current_user_id()
    data = request.get_json()
    
    required_fields = ['petId', 'title', 'startDate', 'endDate', 'requirements']
    for field in required_fields:
        if not data.get(field):
            return jsonify({'message': f'{field}是必需的'}), 400
    
    connection = get_db_connection()
    if not connection:
        return jsonify({'message': '数据库连接失败'}), 500
    
    try:
        cursor = connection.cursor()
        
        cursor.execute("""
            INSERT INTO foster_requirements (pet_id, title, start_date, end_date, requirements, reward, user_id)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (
            data['petId'],
            data['title'],
            data['startDate'],
            data['endDate'],
            data['requirements'],
            data.get('reward', 0),
            current_user_id
        ))
        
        connection.commit()
        return jsonify({'message': '寄养需求发布成功'}), 201
        
    except Error as e:
        connection.rollback()
        return jsonify({'message': f'发布失败: {str(e)}'}), 500
    finally:
        if cursor: cursor.close()
        if connection: connection.close()

@app.route('/api/foster/my', methods=['GET'])
@jwt_required()
def get_user_foster_requirements():
    try:
        current_user_id = get_current_user_id()
        
        connection = get_db_connection()
        if not connection:
            return jsonify({'message': '数据库连接失败'}), 500
        
        cursor = connection.cursor(dictionary=True)
        
        cursor.execute("""
            SELECT fr.*, p.name as pet_name
            FROM foster_requirements fr
            JOIN pets p ON fr.pet_id = p.pet_id
            WHERE fr.user_id = %s
            ORDER BY fr.created_time DESC
        """, (current_user_id,))
        
        fosters = cursor.fetchall()
        return jsonify(fosters), 200
        
    except Exception as e:
        return jsonify({'message': f'获取我的寄养需求失败: {str(e)}'}), 500
    finally:
        if cursor: cursor.close()
        if connection: connection.close()

@app.route('/api/foster/<int:foster_id>', methods=['GET'])
def get_foster_detail(foster_id):
    connection = get_db_connection()
    if not connection:
        return jsonify({'message': '数据库连接失败'}), 500
    
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT fr.*, p.name as pet_name, p.breed, p.gender, p.age, p.photo,
                   u.username, u.phone as contact_phone, u.city
            FROM foster_requirements fr
            JOIN pets p ON fr.pet_id = p.pet_id
            JOIN users u ON fr.user_id = u.user_id
            WHERE fr.foster_id = %s
        """, (foster_id,))
        foster = cursor.fetchone()
        
        if not foster:
            return jsonify({'message': '寄养需求不存在'}), 404
        
        # 处理图片字段
        if foster['photo']:
            try:
                foster['images'] = json.loads(foster['photo'])
            except:
                foster['images'] = []
        else:
            foster['images'] = []
        
        return jsonify(foster), 200
        
    except Error as e:
        return jsonify({'message': f'获取寄养需求详情失败: {str(e)}'}), 500
    finally:
        if cursor: cursor.close()
        if connection: connection.close()
    
    # ==================== 取消寄养需求路由 ====================
@app.route('/api/foster/<int:foster_id>', methods=['DELETE'])
@jwt_required()
def delete_foster_requirement(foster_id):
    current_user_id = get_current_user_id()
    
    connection = get_db_connection()
    if not connection:
        return jsonify({'message': '数据库连接失败'}), 500
    
    try:
        cursor = connection.cursor()
        
        # 检查寄养需求是否存在且属于当前用户
        cursor.execute("""
            SELECT foster_id FROM foster_requirements 
            WHERE foster_id = %s AND user_id = %s
        """, (foster_id, current_user_id))
        
        if not cursor.fetchone():
            return jsonify({'message': '寄养需求不存在或无权操作'}), 404
        
        # 删除寄养需求
        cursor.execute("DELETE FROM foster_requirements WHERE foster_id = %s", (foster_id,))
        connection.commit()
        
        return jsonify({'message': '寄养需求已取消'}), 200
        
    except Error as e:
        connection.rollback()
        return jsonify({'message': f'取消寄养需求失败: {str(e)}'}), 500
    finally:
        if cursor: cursor.close()
        if connection: connection.close()

# ==================== 收藏路由 ====================
@app.route('/api/favorites', methods=['GET'])
@jwt_required()
def get_user_favorites():
    try:
        current_user_id = get_current_user_id()
        
        connection = get_db_connection()
        if not connection:
            return jsonify({'message': '数据库连接失败'}), 500
        
        cursor = connection.cursor(dictionary=True)
        
        cursor.execute("""
            SELECT p.*, f.created_time as favorite_time
            FROM favorites f
            JOIN pets p ON f.pet_id = p.pet_id
            WHERE f.user_id = %s
            ORDER BY f.created_time DESC
        """, (current_user_id,))
        
        favorites = cursor.fetchall()
        
        # 处理图片字段
        for fav in favorites:
            if fav['photo']:
                try:
                    fav['images'] = json.loads(fav['photo'])
                except:
                    fav['images'] = []
            else:
                fav['images'] = []
        
        return jsonify(favorites), 200
        
    except Exception as e:
        return jsonify({'message': f'获取收藏失败: {str(e)}'}), 500
    finally:
        if cursor: cursor.close()
        if connection: connection.close()

@app.route('/api/favorites', methods=['POST'])
@jwt_required()
def toggle_favorite_pet():
    current_user_id = get_current_user_id()
    data = request.get_json()
    
    pet_id = data.get('petId')
    
    if not pet_id:
        return jsonify({'message': '宠物ID是必需的'}), 400
    
    connection = get_db_connection()
    if not connection:
        return jsonify({'message': '数据库连接失败'}), 500
    
    try:
        cursor = connection.cursor()
        
        # 检查是否已经收藏
        cursor.execute("""
            SELECT favorite_id FROM favorites 
            WHERE user_id = %s AND pet_id = %s
        """, (current_user_id, pet_id))
        
        existing = cursor.fetchone()
        
        if existing:
            # 取消收藏
            cursor.execute("DELETE FROM favorites WHERE user_id = %s AND pet_id = %s", 
                          (current_user_id, pet_id))
            message = '取消收藏成功'
        else:
            # 添加收藏
            cursor.execute("INSERT INTO favorites (user_id, pet_id) VALUES (%s, %s)", 
                          (current_user_id, pet_id))
            message = '添加收藏成功'
        
        connection.commit()
        return jsonify({'message': message}), 200
        
    except Error as e:
        connection.rollback()
        return jsonify({'message': f'操作失败: {str(e)}'}), 500
    finally:
        if cursor: cursor.close()
        if connection: connection.close()

# ==================== 消息路由 ====================
@app.route('/api/messages', methods=['GET'])
@jwt_required()
def get_user_messages():
    try:
        current_user_id = get_current_user_id()
        
        connection = get_db_connection()
        if not connection:
            return jsonify({'message': '数据库连接失败'}), 500
        
        cursor = connection.cursor(dictionary=True)
        
        # 简化版本：直接获取所有消息
        cursor.execute("""
            SELECT m.*, u_from.username as from_username, u_to.username as to_username
            FROM messages m
            JOIN users u_from ON m.from_user_id = u_from.user_id
            JOIN users u_to ON m.to_user_id = u_to.user_id
            WHERE m.from_user_id = %s OR m.to_user_id = %s
            ORDER BY m.send_time DESC
        """, (current_user_id, current_user_id))
        
        messages = cursor.fetchall()
        return jsonify(messages), 200
        
    except Exception as e:
        return jsonify({'message': f'获取消息列表失败: {str(e)}'}), 500
    finally:
        if cursor: cursor.close()
        if connection: connection.close()

@app.route('/api/messages/<int:other_user_id>', methods=['GET'])
@jwt_required()
def get_chat_messages_with_user(other_user_id):
    current_user_id = get_current_user_id()
    
    connection = get_db_connection()
    if not connection:
        return jsonify({'message': '数据库连接失败'}), 500
    
    try:
        cursor = connection.cursor(dictionary=True)
        
        cursor.execute("""
            SELECT m.*, u_from.username as from_username, u_to.username as to_username
            FROM messages m
            JOIN users u_from ON m.from_user_id = u_from.user_id
            JOIN users u_to ON m.to_user_id = u_to.user_id
            WHERE (m.from_user_id = %s AND m.to_user_id = %s) 
               OR (m.from_user_id = %s AND m.to_user_id = %s)
            ORDER BY m.send_time ASC
        """, (current_user_id, other_user_id, other_user_id, current_user_id))
        
        messages = cursor.fetchall()
        
        # 标记消息为已读
        cursor.execute("""
            UPDATE messages SET is_read = TRUE 
            WHERE to_user_id = %s AND from_user_id = %s AND is_read = FALSE
        """, (current_user_id, other_user_id))
        connection.commit()
        
        return jsonify(messages), 200
        
    except Error as e:
        return jsonify({'message': f'获取聊天记录失败: {str(e)}'}), 500
    finally:
        if cursor: cursor.close()
        if connection: connection.close()

@app.route('/api/messages', methods=['POST'])
@jwt_required()
def send_new_message():
    current_user_id = get_current_user_id()
    data = request.get_json()
    
    to_user_id = data.get('to_user_id')
    content = data.get('content')
    
    if not to_user_id or not content:
        return jsonify({'message': '接收用户ID和消息内容是必需的'}), 400
    
    connection = get_db_connection()
    if not connection:
        return jsonify({'message': '数据库连接失败'}), 500
    
    try:
        cursor = connection.cursor()
        
        cursor.execute("""
            INSERT INTO messages (from_user_id, to_user_id, content)
            VALUES (%s, %s, %s)
        """, (current_user_id, to_user_id, content))
        
        connection.commit()
        return jsonify({'message': '消息发送成功'}), 201
        
    except Error as e:
        connection.rollback()
        return jsonify({'message': f'发送消息失败: {str(e)}'}), 500
    finally:
        if cursor: cursor.close()
        if connection: connection.close()

# ==================== 管理员路由 ====================
@app.route('/api/admin/stats', methods=['GET'])
@jwt_required()
def get_admin_statistics():
    try:
        current_user_id = get_current_user_id()
        
        # 检查用户是否为管理员
        connection = get_db_connection()
        if not connection:
            return jsonify({'message': '数据库连接失败'}), 500
        
        cursor = connection.cursor(dictionary=True)
        
        cursor.execute("SELECT role FROM users WHERE user_id = %s", (current_user_id,))
        user = cursor.fetchone()
        
        if not user or user['role'] != 'admin':
            return jsonify({'message': '权限不足'}), 403
        
        # 获取统计数据
        cursor.execute("SELECT COUNT(*) as total_users FROM users")
        total_users = cursor.fetchone()['total_users']
        
        cursor.execute("SELECT COUNT(*) as total_pets FROM pets")
        total_pets = cursor.fetchone()['total_pets']
        
        cursor.execute("SELECT COUNT(*) as pending_reviews FROM pets WHERE status = '待审核'")
        pending_reviews = cursor.fetchone()['pending_reviews']
        
        # 添加status字段到users表（如果不存在）
        try:
            cursor.execute("SELECT COUNT(*) as banned_users FROM users WHERE status = 'banned'")
            banned_users = cursor.fetchone()['banned_users']
        except:
            banned_users = 0
        
        return jsonify({
            'totalUsers': total_users,
            'totalPets': total_pets,
            'pendingReviews': pending_reviews,
            'bannedUsers': banned_users
        }), 200
        
    except Exception as e:
        return jsonify({'message': f'获取统计数据失败: {str(e)}'}), 500
    finally:
        if cursor: cursor.close()
        if connection: connection.close()

@app.route('/api/admin/pets/pending', methods=['GET'])
@jwt_required()
def get_pending_pets_for_review():
    try:
        current_user_id = get_current_user_id()
        
        # 检查用户是否为管理员
        connection = get_db_connection()
        if not connection:
            return jsonify({'message': '数据库连接失败'}), 500
        
        cursor = connection.cursor(dictionary=True)
        
        cursor.execute("SELECT role FROM users WHERE user_id = %s", (current_user_id,))
        user = cursor.fetchone()
        
        if not user or user['role'] != 'admin':
            return jsonify({'message': '权限不足'}), 403
        
        cursor.execute("""
            SELECT p.*, u.username 
            FROM pets p 
            JOIN users u ON p.user_id = u.user_id 
            WHERE p.status = '待审核'
            ORDER BY p.created_time DESC
        """)
        pets = cursor.fetchall()
        
        # 处理图片字段
        for pet in pets:
            if pet['photo']:
                try:
                    pet['images'] = json.loads(pet['photo'])
                except:
                    pet['images'] = []
            else:
                pet['images'] = []
        
        return jsonify(pets), 200
        
    except Exception as e:
        return jsonify({'message': f'获取待审核宠物失败: {str(e)}'}), 500
    finally:
        if cursor: cursor.close()
        if connection: connection.close()

@app.route('/api/admin/foster/pending', methods=['GET'])
@jwt_required()
def get_pending_foster_requirements():
    try:
        current_user_id = get_current_user_id()
        
        connection = get_db_connection()
        if not connection:
            return jsonify({'message': '数据库连接失败'}), 500
        
        cursor = connection.cursor(dictionary=True)
        
        cursor.execute("SELECT role FROM users WHERE user_id = %s", (current_user_id,))
        user = cursor.fetchone()
        
        if not user or user['role'] != 'admin':
            return jsonify({'message': '权限不足'}), 403
        
        cursor.execute("""
            SELECT fr.*, p.name as pet_name, u.username
            FROM foster_requirements fr
            JOIN pets p ON fr.pet_id = p.pet_id
            JOIN users u ON fr.user_id = u.user_id
            WHERE fr.status = '招募中'
            ORDER BY fr.created_time DESC
        """)
        fosters = cursor.fetchall()
        
        return jsonify(fosters), 200
        
    except Exception as e:
        return jsonify({'message': f'获取待审核寄养需求失败: {str(e)}'}), 500
    finally:
        if cursor: cursor.close()
        if connection: connection.close()

@app.route('/api/admin/users', methods=['GET'])
@jwt_required()
def get_all_system_users():
    try:
        current_user_id = get_current_user_id()
        
        connection = get_db_connection()
        if not connection:
            return jsonify({'message': '数据库连接失败'}), 500
        
        cursor = connection.cursor(dictionary=True)
        
        cursor.execute("SELECT role FROM users WHERE user_id = %s", (current_user_id,))
        user = cursor.fetchone()
        
        if not user or user['role'] != 'admin':
            return jsonify({'message': '权限不足'}), 403
        
        cursor.execute("""
            SELECT user_id, username, phone, city, role, created_time
            FROM users 
            ORDER BY created_time DESC
        """)
        users = cursor.fetchall()
        
        return jsonify(users), 200
        
    except Exception as e:
        return jsonify({'message': f'获取用户列表失败: {str(e)}'}), 500
    finally:
        if cursor: cursor.close()
        if connection: connection.close()

@app.route('/api/admin/applications', methods=['GET'])
@jwt_required()
def get_all_applications():
    try:
        current_user_id = get_current_user_id()
        
        connection = get_db_connection()
        if not connection:
            return jsonify({'message': '数据库连接失败'}), 500
        
        cursor = connection.cursor(dictionary=True)
        
        cursor.execute("SELECT role FROM users WHERE user_id = %s", (current_user_id,))
        user = cursor.fetchone()
        
        if not user or user['role'] != 'admin':
            return jsonify({'message': '权限不足'}), 403
        
        cursor.execute("""
            SELECT aa.*, u.username, p.name as petName
            FROM adoption_applications aa
            JOIN users u ON aa.user_id = u.user_id
            JOIN pets p ON aa.pet_id = p.pet_id
            ORDER BY aa.application_time DESC
        """)
        applications = cursor.fetchall()
        
        return jsonify(applications), 200
        
    except Exception as e:
        return jsonify({'message': f'获取申请记录失败: {str(e)}'}), 500
    finally:
        if cursor: cursor.close()
        if connection: connection.close()

@app.route('/api/admin/pets/<int:pet_id>/approve', methods=['POST'])
@jwt_required()
def approve_pet_by_admin(pet_id):
    current_user_id = get_current_user_id()
    
    connection = get_db_connection()
    if not connection:
        return jsonify({'message': '数据库连接失败'}), 500
    
    try:
        cursor = connection.cursor(dictionary=True)
        
        cursor.execute("SELECT role FROM users WHERE user_id = %s", (current_user_id,))
        user = cursor.fetchone()
        
        if not user or user['role'] != 'admin':
            return jsonify({'message': '权限不足'}), 403
        
        cursor.execute("UPDATE pets SET status = '可领养' WHERE pet_id = %s", (pet_id,))
        connection.commit()
        
        return jsonify({'message': '宠物审核通过'}), 200
        
    except Error as e:
        connection.rollback()
        return jsonify({'message': f'审核失败: {str(e)}'}), 500
    finally:
        if cursor: cursor.close()
        if connection: connection.close()

@app.route('/api/admin/pets/<int:pet_id>/reject', methods=['POST'])
@jwt_required()
def reject_pet_by_admin(pet_id):
    current_user_id = get_current_user_id()
    
    connection = get_db_connection()
    if not connection:
        return jsonify({'message': '数据库连接失败'}), 500
    
    try:
        cursor = connection.cursor(dictionary=True)
        
        cursor.execute("SELECT role FROM users WHERE user_id = %s", (current_user_id,))
        user = cursor.fetchone()
        
        if not user or user['role'] != 'admin':
            return jsonify({'message': '权限不足'}), 403
        
        cursor.execute("UPDATE pets SET status = '已下架' WHERE pet_id = %s", (pet_id,))
        connection.commit()
        
        return jsonify({'message': '宠物审核拒绝'}), 200
        
    except Error as e:
        connection.rollback()
        return jsonify({'message': f'拒绝失败: {str(e)}'}), 500
    finally:
        if cursor: cursor.close()
        if connection: connection.close()

@app.route('/api/admin/foster/<int:foster_id>/approve', methods=['POST'])
@jwt_required()
def approve_foster_by_admin(foster_id):
    current_user_id = get_current_user_id()
    
    connection = get_db_connection()
    if not connection:
        return jsonify({'message': '数据库连接失败'}), 500
    
    try:
        cursor = connection.cursor(dictionary=True)
        
        cursor.execute("SELECT role FROM users WHERE user_id = %s", (current_user_id,))
        user = cursor.fetchone()
        
        if not user or user['role'] != 'admin':
            return jsonify({'message': '权限不足'}), 403
        
        cursor.execute("UPDATE foster_requirements SET status = '招募中' WHERE foster_id = %s", (foster_id,))
        connection.commit()
        
        return jsonify({'message': '寄养需求审核通过'}), 200
        
    except Error as e:
        connection.rollback()
        return jsonify({'message': f'审核失败: {str(e)}'}), 500
    finally:
        if cursor: cursor.close()
        if connection: connection.close()

@app.route('/api/admin/foster/<int:foster_id>/reject', methods=['POST'])
@jwt_required()
def reject_foster_by_admin(foster_id):
    current_user_id = get_current_user_id()
    
    connection = get_db_connection()
    if not connection:
        return jsonify({'message': '数据库连接失败'}), 500
    
    try:
        cursor = connection.cursor(dictionary=True)
        
        cursor.execute("SELECT role FROM users WHERE user_id = %s", (current_user_id,))
        user = cursor.fetchone()
        
        if not user or user['role'] != 'admin':
            return jsonify({'message': '权限不足'}), 403
        
        cursor.execute("UPDATE foster_requirements SET status = '已结束' WHERE foster_id = %s", (foster_id,))
        connection.commit()
        
        return jsonify({'message': '寄养需求审核拒绝'}), 200
        
    except Error as e:
        connection.rollback()
        return jsonify({'message': f'拒绝失败: {str(e)}'}), 500
    finally:
        if cursor: cursor.close()
        if connection: connection.close()

@app.route('/api/admin/applications/<int:application_id>/approve', methods=['POST'])
@jwt_required()
def approve_application_by_admin(application_id):
    current_user_id = get_current_user_id()
    
    connection = get_db_connection()
    if not connection:
        return jsonify({'message': '数据库连接失败'}), 500
    
    try:
        cursor = connection.cursor(dictionary=True)
        
        cursor.execute("SELECT role FROM users WHERE user_id = %s", (current_user_id,))
        user = cursor.fetchone()
        
        if not user or user['role'] != 'admin':
            return jsonify({'message': '权限不足'}), 403
        
        cursor.execute("UPDATE adoption_applications SET status = '已通过', processed_time = NOW() WHERE application_id = %s", (application_id,))
        connection.commit()
        
        return jsonify({'message': '领养申请已通过'}), 200
        
    except Error as e:
        connection.rollback()
        return jsonify({'message': f'审核失败: {str(e)}'}), 500
    finally:
        if cursor: cursor.close()
        if connection: connection.close()

@app.route('/api/admin/applications/<int:application_id>/reject', methods=['POST'])
@jwt_required()
def reject_application_by_admin(application_id):
    current_user_id = get_current_user_id()
    
    connection = get_db_connection()
    if not connection:
        return jsonify({'message': '数据库连接失败'}), 500
    
    try:
        cursor = connection.cursor(dictionary=True)
        
        cursor.execute("SELECT role FROM users WHERE user_id = %s", (current_user_id,))
        user = cursor.fetchone()
        
        if not user or user['role'] != 'admin':
            return jsonify({'message': '权限不足'}), 403
        
        cursor.execute("UPDATE adoption_applications SET status = '已拒绝', processed_time = NOW() WHERE application_id = %s", (application_id,))
        connection.commit()
        
        return jsonify({'message': '领养申请已拒绝'}), 200
        
    except Error as e:
        connection.rollback()
        return jsonify({'message': f'拒绝失败: {str(e)}'}), 500
    finally:
        if cursor: cursor.close()
        if connection: connection.close()

@app.route('/api/admin/users/<int:user_id>/ban', methods=['POST'])
@jwt_required()
def ban_user_by_admin(user_id):
    current_user_id = get_current_user_id()
    
    connection = get_db_connection()
    if not connection:
        return jsonify({'message': '数据库连接失败'}), 500
    
    try:
        cursor = connection.cursor(dictionary=True)
        
        cursor.execute("SELECT role FROM users WHERE user_id = %s", (current_user_id,))
        user = cursor.fetchone()
        
        if not user or user['role'] != 'admin':
            return jsonify({'message': '权限不足'}), 403
        
        # 这里需要先添加status字段到users表
        try:
            cursor.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS status VARCHAR(20) DEFAULT 'active'")
        except:
            pass  # 字段可能已存在
        
        cursor.execute("UPDATE users SET status = 'banned' WHERE user_id = %s", (user_id,))
        connection.commit()
        
        return jsonify({'message': '用户已封禁'}), 200
        
    except Error as e:
        connection.rollback()
        return jsonify({'message': f'封禁失败: {str(e)}'}), 500
    finally:
        if cursor: cursor.close()
        if connection: connection.close()

@app.route('/api/applications/<int:application_id>', methods=['DELETE'])
@jwt_required()
def cancel_adoption_application(application_id):
    current_user_id = get_current_user_id()
    
    connection = get_db_connection()
    if not connection:
        return jsonify({'message': '数据库连接失败'}), 500
    
    try:
        cursor = connection.cursor()
        
        # 检查申请是否存在且属于当前用户
        cursor.execute("""
            SELECT application_id FROM adoption_applications 
            WHERE application_id = %s AND user_id = %s
        """, (application_id, current_user_id))
        
        if not cursor.fetchone():
            return jsonify({'message': '申请不存在或无权操作'}), 404
        
        # 删除申请
        cursor.execute("DELETE FROM adoption_applications WHERE application_id = %s", (application_id,))
        connection.commit()
        
        return jsonify({'message': '申请已取消'}), 200
        
    except Error as e:
        connection.rollback()
        return jsonify({'message': f'取消申请失败: {str(e)}'}), 500
    finally:
        if cursor: cursor.close()
        if connection: connection.close()

# 健康检查路由
@app.route('/api/health', methods=['GET'])
def health_check():
    return jsonify({'status': 'healthy', 'message': '宠物领养系统API运行正常'})

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=3000)