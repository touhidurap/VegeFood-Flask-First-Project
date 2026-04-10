from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
# from werkzeug.security import check_password_hash
import requests
import math
import datetime
import time
import os
import uuid
import sqlite3
from database import init_db, get_db_connection
from flask_mail import Mail, Message
import json

# for csv
import csv
from flask import Response
import io 

app = Flask(__name__)
app.secret_key = 'grocery_secret_key' 
app.config['UPLOAD_FOLDER'] = 'static/images'

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

init_db()

####### gmail code #####
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USE_SSL'] = False  
app.config['MAIL_USERNAME'] = 'touhidurap@gmail.com' 
app.config['MAIL_PASSWORD'] = 'wven agrk sacj skxf'   
app.config['MAIL_DEFAULT_SENDER'] = ('VegeFood', 'touhidurap@gmail.com') 
mail = Mail(app)
####### gmail code ##### 

# SSLCommerz 
STORE_ID = 'peopl699aaaa58b546' 
STORE_PASS = 'peopl699aaaa58b546@ssl ' 
IS_SANDBOX = True # If it is live, set it to False.

##### Helper Functions

#Helper function to delete a file safely
def delete_physical_file(filename):
    if filename:
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        if os.path.exists(file_path):
            os.remove(file_path)


######## FrontEnd Routs ########
@app.route('/front/base')
def front_base():
    return render_template('/front/layouts/base.html')


@app.route('/customers/register', methods=['GET', 'POST'])
def customer_register():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        phone = request.form['phone']
        address = request.form['address']
        password = request.form['password']
        hashed_password = generate_password_hash(password)

        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            cursor.execute('INSERT INTO customers (name, email, phone, address, password) VALUES (?, ?, ?, ?, ?)', (name, email, phone, address, hashed_password))
            conn.commit()
            flash('Registration successfully! Please login.', 'success')
            return redirect(url_for('customer_login'))
        except sqlite3.IntegrityError:
            flash('Email already exists!', 'error')
        finally:
            conn.close()

    return render_template('front/customers/register.html')

@app.route('/customers/login', methods=['GET', 'POST'])
def customer_login():
    if request.method == 'POST':
        cust_login = request.form['cust_login']
        password = request.form['password']

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM customers WHERE email = ?', (cust_login,))
        customer = cursor.fetchone()
        conn.close()

        if customer:
            if customer['status'] == 'Inactive':
                flash('Your account is currently disabled. Please contact support.', 'danger')
                return redirect(url_for('customer_login'))

            if check_password_hash(customer['password'], password):
                session['cust_id'] = customer['id']
                session['name'] = customer['name']
                flash('Login Successfully!', 'success')
                return redirect(url_for('home'))
            else:
                flash('Invalid email or password!', 'error')
        else:
            flash('Invalid email or password!', 'error')

    return render_template('front/customers/login.html')


@app.route('/customers/logout')
def customer_logout():
    session.clear()
    flash('Logged out successfully!', 'success')
    return redirect(url_for('home'))

@app.route('/')
def home():
    conn = get_db_connection()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    products = cursor.execute('''
        SELECT * FROM products 
        WHERE status = 'Active' 
        ORDER BY id DESC 
        LIMIT 8
    ''').fetchall()

    categories = cursor.execute('SELECT * FROM categories ORDER BY id DESC LIMIT 5').fetchall()
   
    
    conn.close()
    return render_template('front/home.html', products=products, categories=categories)

@app.route('/product_details/<int:product_id>')
def product_details(product_id):
    conn = get_db_connection()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    product = cursor.execute('SELECT * FROM products WHERE id = ?', (product_id,)).fetchone()

    if product:
        related_products = cursor.execute('''
            SELECT * FROM products 
            WHERE category_id = ? AND id != ? 
            ORDER BY id DESC LIMIT 4
        ''', (product['category_id'], product_id)).fetchall()
    else:
        related_products = []

    conn.close()
    
    if product is None:
        return "Product not found", 404
        
    return render_template('/front/product_details.html', 
                           product=product, 
                           related_products=related_products)


#####
@app.route('/add_to_cart/<int:product_id>', methods=['POST'])
def add_to_cart(product_id):
    if 'cust_id' not in session:
        flash('Please login to add to cart.', 'danger')
        return redirect(url_for('customer_login'))
    
    cust_id = session['cust_id']
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute('SELECT * FROM cart WHERE cust_id = ? AND product_id = ?', (cust_id, product_id))
    existing = cursor.fetchone()
    if existing:
        cursor.execute('UPDATE cart SET quantity = quantity + 1 WHERE cust_id = ? AND product_id = ?', (cust_id, product_id))
    else:
        cursor.execute('INSERT INTO cart (cust_id, product_id, quantity) VALUES (?, ?, ?)', (cust_id, product_id, 1))
    conn.commit()
    
    cursor.execute('SELECT COUNT(product_id) FROM cart WHERE cust_id = ?', (cust_id,))
    unique_items = cursor.fetchone()[0]
    session['cart_count'] = unique_items 

    conn.close()

    flash('Product add to cart!', 'success')
    return redirect(url_for('home'))



@app.route('/cart', methods=['GET', 'POST'])
def cart():
    if 'cust_id' not in session:
        return redirect(url_for('customer_login'))
    
    cust_id = session['cust_id']
    conn = get_db_connection()
    cursor = conn.cursor()

    remove_id = request.args.get('remove') 
    if remove_id:
        cursor.execute('DELETE FROM cart WHERE id = ? AND cust_id = ?', (remove_id, cust_id))
        conn.commit()
        flash('Product removed successfully', 'success') 
        return redirect(url_for('cart'))

    cursor.execute('''
        SELECT c.id, p.id AS product_id, p.name, p.price, c.quantity, p.image
        FROM cart c JOIN products p ON c.product_id = p.id 
        WHERE c.cust_id = ?
    ''', (cust_id,))
    cart_items = cursor.fetchall()
    
    total_amount = sum(item['price'] * item['quantity'] for item in cart_items)
    
    conn.close()
    return render_template('front/cart.html', cart_items=cart_items, total_amount=total_amount )


@app.route('/checkout', methods=['GET', 'POST'])
def checkout():
    if 'cust_id' not in session:
        return redirect(url_for('customer_login'))
    
    cust_id = session['cust_id']
    conn = get_db_connection()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute('''
        SELECT p.id, p.name, p.price, c.quantity
        FROM cart c 
        JOIN products p ON c.product_id = p.id 
        WHERE c.cust_id = ?
    ''', (cust_id,))
    cart_items = cursor.fetchall()

    if not cart_items and request.method == 'POST':
        conn.close()
        return redirect(url_for('cart'))

    total_amount = sum(item['price'] * item['quantity'] for item in cart_items)

    if request.method == 'POST':
        name = request.form.get('name')
        phone = request.form.get('phone')
        email = request.form.get('email')
        address = request.form.get('address')
        payment_method = request.form.get('payment_method')
        
        order_id_unique = "O-" + str(int(time.time()))
        
        try:
            cursor.execute('''
                INSERT INTO orders (order_id, cust_id, name, phone, email, address, total_amount, payment_method, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (order_id_unique, cust_id, name, phone, email, address, total_amount, payment_method, 'Pending'))
            
            last_order_id = cursor.lastrowid

            for item in cart_items:
                sub_total = item['price'] * item['quantity']
                cursor.execute('''
                    INSERT INTO order_details (order_id, product_id, quantity, price, subtotal)
                    VALUES (?, ?, ?, ?, ?)
                ''', (last_order_id, item['id'], item['quantity'], item['price'], sub_total))

            cursor.execute('DELETE FROM cart WHERE cust_id = ?', (cust_id,))
            conn.commit()
            session['cart_count'] = 0

            if payment_method != 'cash':
                conn.close()
                return redirect(url_for('order_pay', order_id=last_order_id))
            
            if email:
                send_order_email(email, order_id_unique, total_amount)
            
            flash("Thank you for your order", "success") 
            conn.close()
            return redirect(url_for('order_success'))

        except Exception as e:
            conn.rollback()
            conn.close()
            print(f"Error: {e}")
            flash("Order failed. Please try again.")
            return redirect(url_for('checkout'))

    customer = conn.execute('SELECT * FROM customers WHERE id = ?', (cust_id,)).fetchone()
    conn.close()

    return render_template('front/checkout.html', 
                           customer=customer, 
                           cart_items=cart_items, 
                           total_amount=total_amount)
        

@app.route('/remove-from-cart/<int:product_id>')
def remove_from_cart(product_id):
    if 'cust_id' not in session:
        return redirect(url_for('customer_login'))
    
    cust_id = session['cust_id']
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute('DELETE FROM cart WHERE cust_id = ? AND product_id = ?', (cust_id, product_id))
    conn.commit()

    cursor.execute('SELECT SUM(quantity) FROM cart WHERE cust_id = ?', (cust_id,))
    new_count = cursor.fetchone()[0]
    
    session['cart_count'] = new_count if new_count else 0
    
    conn.close()
    flash("Product removed successfully", "success") 
    return redirect(url_for('cart'))

@app.context_processor
def inject_cart_count():
    if 'cust_id' in session:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT COUNT(product_id) FROM cart WHERE cust_id = ?', (session['cust_id'],))
        result = cursor.fetchone()
        count = result[0] if result[0] is not None else 0
        conn.close()
        return dict(cart_count=count)
    return dict(cart_count=0)

@app.route('/front/order_success')
def order_success():
    return render_template('front/order_success.html')

def send_order_email(cust_email, order_id, total):
    try:
        msg = Message(subject=f"Order Confirmation - #{order_id}",
                      recipients=[cust_email])
        msg.body = f"Hello,\n\nYour order has been placed successfully!\nOrder ID: {order_id}\nTotal Amount: ৳{total}\n\nThank you for shopping with VegeFood!"
        mail.send(msg)
        print("Email sent successfully!")
    except Exception as e:
        print(f"Email Error: {e}")

@app.route('/front/order_pay/<int:order_id>')
def order_pay(order_id):
    conn = get_db_connection()
    order = conn.execute('SELECT * FROM orders WHERE id = ?', (order_id,)).fetchone()
    conn.close()

    if not order:
        return "Order not found", 404
    
    if order['payment_status'] == 'Paid':
        flash("Your payment has been successfull.", "success") 
        return render_template('front/order_success.html', tran_id=order['order_id'])
    
    return render_template('front/pay_now.html', order=order)



@app.route('/payment/initiate/<int:order_id>')
def payment_initiate(order_id):
    conn = get_db_connection()
    order = conn.execute('SELECT * FROM orders WHERE id = ?', (order_id,)).fetchone()
    
    if not order:
        conn.close()
        return "Order not found", 404

    if order['payment_status'] == 'Paid':
        conn.close()
        flash("Your payment has been successfull", "success")
        return render_template('front/order_success.html', tran_id=order['order_id'])

    tran_id = order['order_id']
    
    payload = {
        'store_id': STORE_ID,
        'store_passwd': STORE_PASS,
        'total_amount': order['total_amount'],
        'currency': 'BDT',
        'tran_id': tran_id,
        'success_url': url_for('payment_success', _external=True),
        'fail_url': url_for('payment_fail', _external=True),
        'cancel_url': url_for('payment_cancel', _external=True),
        'cus_name': order['name'],
        'cus_phone': order['phone'],
    }

    conn.execute('''
        INSERT INTO transactions (transaction_id, order_id, amount, request, status)
        VALUES (?, ?, ?, ?, ?)
    ''', (tran_id, order['id'], order['total_amount'], json.dumps(payload), 'Pending'))
    conn.commit()
    conn.close()

    post_url = "https://sandbox.sslcommerz.com/gwprocess/v4/api.php" if IS_SANDBOX else "https://securepay.sslcommerz.com/gwprocess/v4/api.php"
    response = requests.post(post_url, data=payload)
    result = response.json()

    if result.get('status') == 'SUCCESS':
        return redirect(result['GatewayPageURL'])
    else:
        return f"Error: {result.get('failedreason')}"
    
@app.route('/order/success-page/<tran_id>')
def order_success_page(tran_id):
    return render_template('front/order_success.html', tran_id=tran_id)


# with email
@app.route('/payment/success', methods=['POST'])
def payment_success():
    data = request.form.to_dict()
    tran_id = data.get('tran_id')
    
    conn = get_db_connection()
    order = conn.execute('SELECT * FROM orders WHERE order_id = ?', (tran_id,)).fetchone()
    
    if order:
        conn.execute('UPDATE orders SET payment_status = "Paid", status = "Processing" WHERE order_id = ?', (tran_id,))
        conn.execute('UPDATE transactions SET status = "Success", response = ? WHERE transaction_id = ?', (json.dumps(data), tran_id))
        conn.commit()
        conn.close()

        try:
            send_status_update_email(order['name'], order['email'], tran_id, "Paid & Processing")
        except Exception as e:
            print(f"Mail Error: {e}")

        flash("Your payment has been successfull", "success")
        return render_template('front/order_success.html', tran_id=tran_id)
    
    conn.close()
    return "Order Not Found", 404

# with email
@app.route('/payment/fail', methods=['POST'])
def payment_fail():
    data = request.form.to_dict()
    tran_id = data.get('tran_id')
    
    conn = get_db_connection()
    
    if tran_id:
        conn.execute('''
            UPDATE transactions 
            SET status = 'Failed', 
                response = ? 
            WHERE transaction_id = ?
        ''', (json.dumps(data), tran_id))
        
        conn.execute('UPDATE orders SET payment_status = "Failed" WHERE order_id = ?', (tran_id,))
        conn.commit()

        order = conn.execute('SELECT * FROM orders WHERE order_id = ?', (tran_id,)).fetchone()
        if order:
            try:
                send_status_update_email(order['name'], order['email'], tran_id, "Failed")
            except Exception as e:
                print(f"Mail Error: {e}")

    conn.close()
    flash("Payment Failed! Please try again.", "danger")
    return redirect(url_for('order_success'))

# with email
@app.route('/payment/cancel', methods=['POST'])
def payment_cancel():
    data = request.form.to_dict()
    tran_id = data.get('tran_id')
    
    conn = get_db_connection()
    order = conn.execute('SELECT * FROM orders WHERE order_id = ?', (tran_id,)).fetchone()
    
    if order:
        send_status_update_email(order['name'], order['email'], tran_id, "Cancelled")
        
    conn.close()
    flash("Payment Cancelled.", "warning")
    return redirect(url_for('order_success'))

@app.route('/shop')
@app.route('/shop/<category_name>')
def shop(category_name=None):
    page = request.args.get('page', 1, type=int)
    per_page = 4
    offset = (page - 1) * per_page

    conn = get_db_connection()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    query_cat = '''
        SELECT name FROM categories 
        GROUP BY name 
        ORDER BY CASE name 
            WHEN 'Vegetables' THEN 1 
            WHEN 'Fruits' THEN 2 
            WHEN 'Juice' THEN 3 
            WHEN 'Dried' THEN 4 
            ELSE 5 END
    '''
    categories = cursor.execute(query_cat).fetchall()

    if category_name:
        total_products = cursor.execute('''
            SELECT COUNT(*) FROM products p 
            JOIN categories c ON p.category_id = c.id 
            WHERE c.name = ? AND p.status = 'Active'
        ''', (category_name,)).fetchone()[0]

        products = cursor.execute('''
            SELECT p.* FROM products p
            JOIN categories c ON p.category_id = c.id
            WHERE c.name = ? AND p.status = 'Active'
            LIMIT ? OFFSET ?
        ''', (category_name, per_page, offset)).fetchall()
    else:
        total_products = cursor.execute('''
            SELECT COUNT(*) FROM products WHERE status = 'Active'
        ''').fetchone()[0]
        
        products = cursor.execute('''
            SELECT * FROM products 
            WHERE status = 'Active' 
            LIMIT ? OFFSET ?
        ''', (per_page, offset)).fetchall()

    conn.close()

    total_pages = math.ceil(total_products / per_page)

    return render_template('front/products/shop.html', 
                           products=products, 
                           categories=categories, 
                           active_category=category_name,
                           page=page,
                           total_pages=total_pages)


@app.route('/profile')
def profile():
    if 'cust_id' not in session:
        return redirect(url_for('customer_login'))
    
    cust_id = session['cust_id']
    conn = get_db_connection()
    conn.row_factory = sqlite3.Row  
    cursor = conn.cursor()

    cursor.execute('''
        SELECT * FROM orders WHERE cust_id = ? ORDER BY date DESC
    ''', (cust_id,))
    orders = cursor.fetchall()

    latest_order = orders[0] if orders else None

    conn.close()
    
    return render_template('front/profile/index.html', orders=orders, latest_order=latest_order)

@app.route('/profile/show/<int:order_id>')
def profile_details(order_id):
    if 'cust_id' not in session:
        return redirect(url_for('customer_login'))
    
    cust_id = session['cust_id']
    
    conn = get_db_connection()
    conn.row_factory = sqlite3.Row 
    cursor = conn.cursor() 

    cursor.execute('''
        SELECT 
            od.*, 
            p.name AS product_name, 
            p.image AS product_image 
        FROM order_details od
        JOIN products p ON od.product_id = p.id
        JOIN orders o ON od.order_id = o.id
        WHERE od.order_id = ? AND o.cust_id = ?
        ORDER BY od.id DESC
    ''', (order_id, cust_id))
    
    items = cursor.fetchall()
    conn.close()

    if not items:
        return "Order details not found."

    return render_template('front/profile/show.html', items=items)



# ####################################################################################################################################################
# ################### admin Routes #################################################################################################################

# admin required
def admin_required(f):
    def wrap(*args, **kwargs):
        if 'is_admin' not in session or not session['is_admin']:
            flash('Access denied. Admin only.', 'error')
            return redirect(url_for('admin_home'))
        return f(*args, **kwargs)
    wrap.__name__ = f.__name__
    return wrap


@app.route('/admin/base')
def base():
    return render_template('admin/layouts/base.html')

@app.route('/admin/home')
def admin_home():
    return render_template('homepage.html')

@app.route('/blog')
def blog():
    return render_template('blog.html')

@app.route('/admin/dashboard')
@admin_required
def dashboard():
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute('SELECT COUNT(*) FROM orders')
    total_orders = cursor.fetchone()[0]

   
    cursor.execute("SELECT COUNT(*) FROM orders WHERE status IN ('Pending', 'Processing')")
    new_orders = cursor.fetchone()[0]

    cursor.execute('SELECT COUNT(*) FROM customers')
    total_customers = cursor.fetchone()[0]

    cursor.execute("SELECT SUM(total_amount) FROM orders")
    total_earnings = cursor.fetchone()[0]
    
    if total_earnings is None:
        total_earnings = 0
    
    conn.close()
    return render_template('admin/dashboard.html', total_orders=total_orders, new_orders=new_orders, total_customers=total_customers, total_earnings=total_earnings)
    


@app.route('/admin/category/index')
def category_index():
    search_query = request.args.get('table_search', '')
    
    page = request.args.get('page', 1, type=int)
    per_page = 5
    offset = (page - 1) * per_page
    
    conn = get_db_connection()
    
    if search_query:
        query = """SELECT * FROM categories 
                   WHERE name LIKE ? OR description LIKE ? 
                   ORDER BY id DESC 
                   LIMIT ? OFFSET ?"""
        search_pattern = f"%{search_query}%"
        categories = conn.execute(query, (search_pattern, search_pattern, per_page, offset)).fetchall()
        
        total_count = conn.execute("SELECT COUNT(*) FROM categories WHERE name LIKE ? OR description LIKE ?", 
                                   (search_pattern, search_pattern)).fetchone()[0]
    else:
        categories = conn.execute('SELECT * FROM categories ORDER BY id DESC LIMIT ? OFFSET ?', 
                                  (per_page, offset)).fetchall()
        total_count = conn.execute('SELECT COUNT(*) FROM categories').fetchone()[0]
        
    conn.close()

    total_pages = (total_count + per_page - 1) // per_page

    return render_template('/admin/category/index.html', 
                           categories=categories, 
                           search_query=search_query,
                           page=page,
                           total_pages=total_pages)

@app.route('/admin/category/export')
def export_categories():
    search_query = request.args.get('table_search', '')
    conn = get_db_connection()
    
    if search_query:
        query = "SELECT id, name, description FROM categories WHERE name LIKE ? OR description LIKE ?"
        search_pattern = f"%{search_query}%"
        categories = conn.execute(query, (search_pattern, search_pattern)).fetchall()
    else:
        categories = conn.execute('SELECT id, name, description FROM categories').fetchall()
    
    conn.close()

    output = io.StringIO()
    writer = csv.writer(output)
    
    writer.writerow(['ID', 'Name', 'Description'])
    
    for row in categories:
        writer.writerow([row['id'], row['name'], row['description']])
    
    output.seek(0)
    
    return Response(
        output,
        mimetype="text/csv",
        headers={"Content-disposition": "attachment; filename=categories_export.csv"}
    )

@app.route('/admin/category/create', methods=['GET', 'POST'])
def category_create():
    if request.method == 'POST':
        name = request.form['name']
        description = request.form['description']
        is_featured = 1 if request.form.get('is_featured') else 0
        status = request.form['status']
        file = request.files['image']

        if file: 
            ext = os.path.splitext(file.filename)[1]
            unique_name = str(uuid.uuid4()) + ext
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], unique_name))
        else:
            unique_name = None
        
        conn = get_db_connection()
        conn.execute('INSERT INTO categories (name, description, is_featured, status, image) VALUES (?, ?, ?, ?, ?)', (name, description, is_featured, status, unique_name))

        conn.commit()
        conn.close()
        flash('Product created successfully!', 'success')
        return redirect(url_for('category_index'))

    return render_template('/admin/category/create.html')

@app.route('/admin/category/edit<int:id>', methods=['GET', 'POST'])
def category_edit(id):
    conn = get_db_connection()
    category = conn.execute('SELECT * FROM categories WHERE id = ?', (id,)).fetchone()

    if request.method == 'POST':
        name = request.form['name']
        description = request.form['description']
        is_featured = 1 if request.form.get('is_featured') else 0
        status = request.form['status']
        file = request.files['image']
        img_name = category['image']

        if file and file.filename != '':
            delete_physical_file(category['image'])

            ext = os.path.splitext(file.filename)[1]
            img_name = str(uuid.uuid4()) + ext
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], img_name))

        conn.execute('UPDATE categories SET name = ?, description = ?, is_featured = ?, status = ?, image = ? WHERE id = ?', (name, description, is_featured, status, img_name, id))
        conn.commit()
        conn.close()
        flash('Product updated successfully!', 'success')
        return redirect(url_for('category_index'))
    
    
    conn.close()
    return render_template('/admin/category/edit.html', category=category)

@app.route('/admin/category/delete<int:id>', methods=['POST'])
def category_delete(id):
    conn = get_db_connection()
    category = conn.execute('SELECT image FROM categories WHERE id = ?', (id,)).fetchone()

    if category:
        delete_physical_file(category['image'])

        conn.execute('DELETE FROM categories WHERE id = ?', (id,))
        conn.commit()

    conn.close()
    flash('Product deleted successfully!', 'success')
    return redirect(url_for('category_index'))

@app.route('/admin/product/index')
def product_index():
    conn = get_db_connection()
    products = conn.execute('''
        SELECT p.*, c.name as category_name 
        FROM products p 
        LEFT JOIN categories c ON p.category_id = c.id 
        ORDER BY p.id DESC
    ''').fetchall()
    conn.close()
    return render_template('/admin/product/index.html', products=products)



@app.route('/admin/product/create', methods=['GET', 'POST'])
def product_create():
    conn = get_db_connection()
    categories = conn.execute('SELECT * FROM categories').fetchall()

    if request.method == 'POST':
        category_id = request.form['category_id']
        name = request.form['name']
        description = request.form['description']
        color = request.form['color']
        size = request.form['size']
        stock = request.form['stock']
        price = request.form['price']
        is_featured = 1 if request.form.get('is_featured') else 0
        status = request.form['status']
        file = request.files['image']

        if file: 
            ext = os.path.splitext(file.filename)[1]
            unique_name = str(uuid.uuid4()) + ext
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], unique_name))
        else:
            unique_name = None
        
        conn.execute('INSERT INTO products (category_id, name, description, color, size, stock, price, is_featured, status, image) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)', (category_id, name, description, color, size, stock, price, is_featured, status, unique_name))
        conn.commit()
        conn.close()
        flash('Product created successfully!', 'success')
        return redirect(url_for('product_index'))
    
    return render_template('/admin/product/create.html', categories=categories)

@app.route('/admin/product/edit<int:id>', methods=['GET', 'POST'])
def product_edit(id):
    conn = get_db_connection()
    categories = conn.execute('SELECT * FROM categories').fetchall()
    product = conn.execute('SELECT * FROM products WHERE id = ?', (id,)).fetchone()
    
    if request.method == 'POST':
        category_id = request.form['category_id']
        name = request.form['name']
        description = request.form['description']
        color = request.form['color']
        size = request.form['size']
        stock = request.form['stock']
        price = request.form['price']
        is_featured = 1 if request.form.get('is_featured') else 0
        status = request.form['status']
        file = request.files['image']
        img_name = product['image']

        if file and file.filename != '':
            delete_physical_file(product['image'])

            ext = os.path.splitext(file.filename)[1]
            img_name = str(uuid.uuid4()) + ext
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], img_name))

        conn.execute('UPDATE products SET category_id = ?, name = ?, description = ?, color = ?, size = ?, stock = ?, price = ?, is_featured = ?, status = ?, image = ? WHERE id = ?', (category_id, name, description, color, size, stock, price, is_featured, status, img_name, id))
        conn.commit()
        conn.close()
        flash('Product updated successfully!', 'success')
        return redirect(url_for('product_index'))

    conn.close()
    return render_template('/admin/product/edit.html', product=product, categories=categories)

@app.route('/admin/product/delete<int:id>', methods=['POST'])
def product_delete(id):
    conn = get_db_connection()
    product = conn.execute('SELECT image FROM products WHERE id = ?', (id,)).fetchone()

    if product:
        delete_physical_file(product['image'])

        conn.execute('DELETE FROM products WHERE id = ?', (id,))
        conn.commit()

    conn.close()
    flash('Product deleted successfully!', 'success')
    return redirect(url_for('product_index'))

@app.route('/admin/customers/index')
def customer_index():
    conn = get_db_connection()
    customers = conn.execute('SELECT * FROM customers ORDER BY id DESC').fetchall()
    conn.close()
    return render_template('/front/customers/index.html', customers=customers)

@app.route('/admin/customers/edit/<int:id>', methods=['GET', 'POST'])
def customer_edit(id):
    conn = get_db_connection()
    cursor = conn.cursor()
    customer = conn.execute('SELECT * FROM customers WHERE id = ?', (id,)).fetchone()
    
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        phone = request.form['phone']
        address = request.form['address']
        status = request.form['status']
          
        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            conn.execute('UPDATE customers SET name = ?, email = ?, phone = ?, address = ?, status = ? WHERE id = ?', (name, email, phone, address, status, id))
            conn.commit()
            flash('Updated successfully!', 'success')
            return redirect(url_for('customer_index'))
        except sqlite3.IntegrityError:
            flash('Email already exists!', 'error')
        finally:
            conn.close()
    return render_template('/front/customers/edit.html', customer=customer)


@app.route('/admin/customers/delete/<int:id>', methods=['POST'])
def customer_delete(id):
    conn = get_db_connection()
    conn.execute('DELETE FROM customers WHERE id = ?', (id,))
    conn.commit()
    conn.close()
    flash("Customer deleted successfully", 'danger')
    return redirect(url_for('customer_index'))

@app.route('/admin/employee/index')
@admin_required
def employee_index():
    conn = get_db_connection()
    employees = conn.execute('SELECT * FROM employees ORDER BY id DESC').fetchall()
    conn.close()
    return render_template('/admin/employee/index.html', employees=employees)

@app.route('/admin/employee/create', methods=['GET', 'POST'])
@admin_required
def employee_create():
    if request.method == 'POST':
        name = request.form['name']
        user_name = request.form['user_name']
        email = request.form['email']
        phone = request.form['phone']
        address = request.form['address']
        role = request.form['role']
        is_admin = 1 if request.form.get('is_admin') else 0
        status = request.form['status']
        password = request.form['password']
        confirm_password = request.form['confirm_password']

        if password != confirm_password:
            flash("Passwords do not match!", 'success')
            return redirect(url_for('employee_create'))
        
        hashed_pw = generate_password_hash(password)

        try:
            conn = get_db_connection()
            conn.execute('''INSERT INTO employees (name, user_name, email, phone, address, role, is_admin, status, password)
                VALUES(?,?,?,?,?,?,?,?,?)''', 
                (name, user_name, email, phone, address, role, is_admin, status, hashed_pw))
            conn.commit()
            conn.close()
            flash("Employee created successfully", 'success')
            return redirect(url_for('employee_index'))
        except sqlite3.IntegrityError:
            flash("Error: Username, Email or Phone already exists!", 'success')

    return render_template('/admin/employee/create.html')

@app.route('/admin/employee/edit<int:id>', methods=['GET', 'POST'])
@admin_required
def employee_edit(id):
    conn = get_db_connection()
    employee = conn.execute('SELECT * FROM employees WHERE id = ?', (id,)).fetchone()
    if request.method == 'POST':
        name = request.form['name']
        user_name = request.form['user_name']
        email = request.form['email']
        phone = request.form['phone']
        address = request.form['address']
        role = request.form['role']
        is_admin = 1 if request.form.get('is_admin') else 0
        status = request.form['status']
        password = request.form['password']
        confirm_password = request.form['confirm_password']

        if password != confirm_password:
            flash("Passwords do not match!", 'success')
            return redirect(url_for('employee_edit', id=id))
        
        hashed_pw = generate_password_hash(password)

        try:
            conn.execute('''UPDATE employees SET name=?, user_name=?, email=?, phone=?, address=?, role=?, is_admin=?, status=?, password=? WHERE id=?''',
                (name, user_name, email, phone, address, role, is_admin, status, hashed_pw, id))
            conn.commit()
            conn.close()
            flash("Employee updated successfully", 'success')
            return redirect(url_for('employee_index'))
        except sqlite3.IntegrityError:
            flash("Error: Username, Email or Phone already exists!", 'success')

    return render_template('/admin/employee/edit.html', employee=employee)

@app.route('/admin/employee/delete/<int:id>', methods=['POST'])
@admin_required
def employee_delete(id):
    conn = get_db_connection()
    conn.execute('DELETE FROM employees WHERE id = ?', (id,))
    conn.commit()
    conn.close()
    flash("Employee deleted successfully", 'danger')
    return redirect(url_for('employee_index'))


@app.route('/admin/employee/login', methods=['GET', 'POST'])
def employee_login():
    if request.method == 'POST':
        login_id = request.form['login_id']
        password = request.form['password']

        conn = get_db_connection()
        user = conn.execute('''
            SELECT * FROM employees 
            WHERE user_name = ? OR email = ? OR phone = ?
        ''', (login_id, login_id, login_id)).fetchone()
        conn.close()

        
        if user:
            if user['status'] == 'Inactive':
                flash("Your account is Inactive. Please contact the administrator.", "danger")
                return redirect(url_for('employee_login'))

            if check_password_hash(user['password'], password):
                session['emp_id'] = user['id']
                session['user_name'] = user['user_name']
                session['role'] = user['role']
                session['name'] = user['name']
                session['is_admin'] = user['is_admin']
                
                flash("Login successful!", "success")
                return redirect(url_for('dashboard'))
            else:
                flash("Invalid Username or Password!", "danger")
                return redirect(url_for('employee_login'))
        else:
            flash("Invalid Username or Password!", "danger")
            return redirect(url_for('employee_login'))

    return render_template('/admin/employee/login.html')


@app.route('/admin/employee/logout')
def employee_logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for('employee_login'))

@app.route('/admin/orders')
@admin_required
def order_index():
    client_info = request.args.get('client_information', '').strip()
    order_id = request.args.get('order_id', '').strip()
    status = request.args.get('status', '').strip()

    conn = get_db_connection()
    conn.row_factory = sqlite3.Row 
    
    query = "SELECT * FROM orders WHERE 1=1"
    params = []

    if client_info:
        query += " AND (name LIKE ? OR phone LIKE ? OR email LIKE ?)"
        params.extend([f'%{client_info}%', f'%{client_info}%', f'%{client_info}%'])

    if order_id:
        query += " AND order_id = ?"
        params.append(order_id)

    if status:
        query += " AND status = ?"
        params.append(status)
    query += " ORDER BY id DESC"

    orders = conn.execute(query, params).fetchall()
    conn.close()

    return render_template('admin/order/index.html', orders=orders, search_values=request.args)

@app.route('/admin/orders/show/<int:id>')
@admin_required
def order_details(id):
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute('''
        SELECT * FROM orders WHERE id = ?
    ''', (id,))
    order = cursor.fetchone()

    if not order:
        conn.close()
        flash("Order not found!")
        return redirect(url_for('order_list'))
    
    cursor.execute('''
        SELECT od.*, p.name as product_name, p.image as product_image, cat.name as category_name
        FROM order_details od
        JOIN products p ON od.product_id = p.id
        LEFT JOIN categories cat ON p.category_id = cat.id
        WHERE od.order_id = ?
        ORDER BY od.id DESC
    ''', (id,))
    items = cursor.fetchall()
    conn.close()
    return render_template('admin/order/show.html', order=order, items=items)

@app.route('/update_order_status/<int:id>/<string:new_status>')
@admin_required
def update_order_status(id, new_status):
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        cursor.execute('SELECT name, email, order_id FROM orders WHERE id = ?', (id,))
        order_data = cursor.fetchone()
        
        if order_data:
            customer_name = order_data['name']
            customer_email = order_data['email']
            unique_order_id = order_data['order_id']

            cursor.execute('UPDATE orders SET status = ? WHERE id = ?', (new_status, id))
            conn.commit()

            if customer_email:
                try:
                    send_status_update_email(customer_name, customer_email, unique_order_id, new_status)
                except Exception as mail_error:
                    print(f"Mail Error: {mail_error}") 

        flash("Status updated successfully", "success") 
    except Exception as e:
        conn.rollback()
        flash(f"Error: {e}", "danger")
    finally:
        conn.close()
    
    return redirect(url_for('order_details', id=id))

def send_status_update_email(customer_name, cust_email, order_id, status):
    msg = Message(subject=f'Order Status Updated - {order_id}',
                  recipients=[cust_email])
    
    msg.body = f"""
    Hello, {customer_name}
    
    We wanted to let you know that the status of your order #{order_id} has been updated to: {status}.
    
    If you have any questions, feel free to contact us.
    
    Thank you for shopping with us!
    """
    mail.send(msg)




if __name__ == '__main__':
    app.run(debug =True)
    


