import sqlite3

def init_db():
    conn = sqlite3.connect('grocery.db', timeout=10)
    cursor = conn.cursor()

    # category table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT,
            is_featured INTEGER DEFAULT 0,
            status TEXT DEFAULT 'Active',
            image TEXT
                 
        )
    ''')

    # product table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category_id INTEGER,
            name TEXT NOT NULL,
            description TEXT,
            color TEXT,
            size TEXT,
            stock INTEGER DEFAULT 0,
            price REAL NOT NULL, 
            is_featured INTEGER DEFAULT 0,
            status TEXT,
            image TEXT,
            FOREIGN KEY (category_id) REFERENCES categories (id) 
        )      
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS employees (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            user_name TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            phone TEXT UNIQUE NOT NULL,
            address TEXT,
            role TEXT,
            is_admin INTEGER DEFAULT 0,
            status TEXT DEFAULT 'active',
            password TEXT NOT NULL
        )

    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            phone TEXT UNIQUE NOT NULL,
            address TEXT,
            status TEXT DEFAULT 'active',
            password TEXT NOT NULL  
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS customers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL,
            phone NOT NULL,
            address TEXT,
            password TEXT NOT NULL
        )
    ''')

    # Add status column if it doesn't exist
    cursor.execute("PRAGMA table_info(customers)")
    columns = [row[1] for row in cursor.fetchall()]
    if 'status' not in columns:
        cursor.execute("ALTER TABLE customers ADD COLUMN status TEXT DEFAULT 'Active'")

    

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS cart (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cust_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL DEFAULT 1,
            UNIQUE(cust_id, product_id),
            FOREIGN KEY (cust_id) REFERENCES customers(id),
            FOREIGN KEY (product_id) REFERENCES products(id)
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id TEXT UNIQUE NOT NULL,
            cust_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            phone TEXT NOT NULL,
            email TEXT,
            address TEXT NOT NULL,
            total_amount REAL NOT NULL,
            payment_method TEXT CHECK(payment_method IN ('cash', 'cod')),
            status TEXT DEFAULT 'Pending',
            date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Add status column if it doesn't exist
    cursor.execute("PRAGMA table_info(orders)")
    columns = [row[1] for row in cursor.fetchall()]
    if 'payment_status' not in columns:
        cursor.execute("ALTER TABLE orders ADD COLUMN payment_status TEXT DEFAULT 'Unpaid'")

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS order_details (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            price REAL NOT NULL,
            subtotal REAL NOT NULL,
            FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
            FOREIGN KEY (product_id) REFERENCES products(id)
        )
    ''')

    # ফরেন কি সাপোর্ট এনাবল করা (SQLite এর জন্য জরুরি)
    # cursor.execute("PRAGMA foreign_keys = ON")
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            transaction_id TEXT NOT NULL,
            order_id INTEGER NOT NULL,
            amount REAL NOT NULL,
            request TEXT NOT NULL,
            response TEXT DEFAULT NULL,
            status TEXT DEFAULT 'Pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (order_id) REFERENCES orders (id) ON DELETE CASCADE
        )
    ''')


    conn.commit()
    conn.close()

def get_db_connection():
    conn = sqlite3.connect('grocery.db', timeout=10)
    conn.row_factory = sqlite3.Row
    return conn

