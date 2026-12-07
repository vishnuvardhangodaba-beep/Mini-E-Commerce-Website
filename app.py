import os, sqlite3, uuid, secrets
from datetime import datetime, date
from functools import wraps
from flask import Flask, g, render_template, request, redirect, url_for, session, flash, abort
from werkzeug.security import generate_password_hash, check_password_hash

BASE = os.path.dirname(os.path.abspath(__file__))
app = Flask(__name__)
app.config.update(SECRET_KEY=os.environ.get('SECRET_KEY') or secrets.token_hex(32), DATABASE=os.environ.get('DATABASE_PATH', os.path.join(BASE, 'shop.db')), SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax')

def db():
    if 'db' not in g:
        g.db = sqlite3.connect(app.config['DATABASE'])
        g.db.row_factory = sqlite3.Row
        g.db.execute('PRAGMA foreign_keys=ON')
    return g.db

@app.teardown_appcontext
def close_db(_=None):
    conn=g.pop('db',None)
    if conn: conn.close()

def init_db():
    conn=db()
    conn.executescript('''
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE COLLATE NOCASE, password_hash TEXT NOT NULL, address TEXT DEFAULT '', phone TEXT DEFAULT '', is_admin INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS categories(id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE);
    CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY, name TEXT NOT NULL, description TEXT NOT NULL DEFAULT '', category_id INTEGER REFERENCES categories(id) ON DELETE SET NULL, price REAL NOT NULL CHECK(price>=0), discount_price REAL CHECK(discount_price IS NULL OR discount_price>=0), stock INTEGER NOT NULL DEFAULT 0 CHECK(stock>=0), image TEXT DEFAULT '', rating REAL NOT NULL DEFAULT 4.5 CHECK(rating BETWEEN 0 AND 5));
    CREATE TABLE IF NOT EXISTS cart_items(user_id INTEGER REFERENCES users(id) ON DELETE CASCADE, product_id INTEGER REFERENCES products(id) ON DELETE CASCADE, quantity INTEGER NOT NULL CHECK(quantity>0), PRIMARY KEY(user_id,product_id));
    CREATE TABLE IF NOT EXISTS wishlist_items(user_id INTEGER REFERENCES users(id) ON DELETE CASCADE, product_id INTEGER REFERENCES products(id) ON DELETE CASCADE, PRIMARY KEY(user_id,product_id));
    CREATE TABLE IF NOT EXISTS coupons(code TEXT PRIMARY KEY, percent REAL NOT NULL CHECK(percent BETWEEN 0 AND 100), min_amount REAL NOT NULL DEFAULT 0, max_discount REAL, expires_at TEXT, active INTEGER NOT NULL DEFAULT 1);
    CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY, order_code TEXT NOT NULL UNIQUE, user_id INTEGER REFERENCES users(id), name TEXT NOT NULL, email TEXT NOT NULL, phone TEXT NOT NULL, address TEXT NOT NULL, payment_method TEXT NOT NULL, subtotal REAL NOT NULL, discount REAL NOT NULL, delivery REAL NOT NULL, total REAL NOT NULL, status TEXT NOT NULL DEFAULT 'Order Placed', created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS order_items(id INTEGER PRIMARY KEY, order_id INTEGER REFERENCES orders(id) ON DELETE CASCADE, product_id INTEGER, product_name TEXT NOT NULL, quantity INTEGER NOT NULL, unit_price REAL NOT NULL);
    ''')
    for name in ['Electronics','Accessories','Wearables']:
        conn.execute('INSERT OR IGNORE INTO categories(name) VALUES(?)',(name,))
    samples=[('Laptop','High-performance laptop for work and entertainment.','Electronics',50000,45000,10,4.7,'https://images.unsplash.com/photo-1496181133206-80ce9b88a853?auto=format&fit=crop&w=800&q=80'),('Headphones','Wireless over-ear headphones with rich sound.','Accessories',2000,None,7,4.8,'https://images.unsplash.com/photo-1505740420928-5e560c06d30e?auto=format&fit=crop&w=800&q=80'),('Smartphone','Powerful smartphone with a bright display.','Electronics',25000,None,15,4.5,'https://images.unsplash.com/photo-1511707171634-5f897ff02aa9?auto=format&fit=crop&w=800&q=80'),('Watch','Smart wearable watch for everyday activity.','Wearables',3000,2699,11,4.2,'https://images.unsplash.com/photo-1523275335684-37898b6baf30?auto=format&fit=crop&w=800&q=80')]
    # Repair repeated sample rows left by older versions before enforcing uniqueness.
    duplicate_groups=conn.execute("SELECT name,category_id,MIN(id) keep_id FROM products GROUP BY name,category_id HAVING COUNT(*)>1").fetchall()
    for group in duplicate_groups:
        keep_id=group['keep_id']
        duplicate_ids=[row['id'] for row in conn.execute('SELECT id FROM products WHERE name=? AND category_id=? AND id<>?',(group['name'],group['category_id'],keep_id)).fetchall()]
        for duplicate_id in duplicate_ids:
            for row in conn.execute('SELECT user_id,quantity FROM cart_items WHERE product_id=?',(duplicate_id,)).fetchall():
                conn.execute('INSERT INTO cart_items(user_id,product_id,quantity) VALUES(?,?,?) ON CONFLICT(user_id,product_id) DO UPDATE SET quantity=quantity+excluded.quantity',(row['user_id'],keep_id,row['quantity']))
            conn.execute('INSERT OR IGNORE INTO wishlist_items(user_id,product_id) SELECT user_id,? FROM wishlist_items WHERE product_id=?',(keep_id,duplicate_id))
            conn.execute('DELETE FROM products WHERE id=?',(duplicate_id,))
    conn.execute('CREATE UNIQUE INDEX IF NOT EXISTS idx_products_name_category ON products(name,category_id)')
    for n,d,c,p,dp,st,r,image in samples:
        category_id=conn.execute('SELECT id FROM categories WHERE name=?',(c,)).fetchone()[0]
        conn.execute("INSERT INTO products(name,description,category_id,price,discount_price,stock,image,rating) VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(name,category_id) DO UPDATE SET image=CASE WHEN products.image IS NULL OR products.image='' THEN excluded.image ELSE products.image END",(n,d,category_id,p,dp,st,image,r))
    conn.execute("INSERT OR IGNORE INTO coupons(code,percent,min_amount,max_discount,expires_at) VALUES('SAVE10',10,1000,2500,'2027-12-31')")
    conn.execute("INSERT OR IGNORE INTO coupons(code,percent,min_amount,max_discount,expires_at) VALUES('SAVE20',20,10000,5000,'2027-12-31')")
    admin=os.environ.get('ADMIN_EMAIL','admin@example.com').lower()
    if not conn.execute('SELECT 1 FROM users WHERE email=?',(admin,)).fetchone():
        conn.execute('INSERT INTO users(name,email,password_hash,is_admin) VALUES(?,?,?,1)',('Administrator',admin,generate_password_hash(os.environ.get('ADMIN_PASSWORD','Admin123!'))))
    conn.commit()

@app.before_request
def prepare():
    if request.method == 'POST':
        expected=session.get('_csrf_token','')
        supplied=request.form.get('_csrf_token','')
        if not expected or not secrets.compare_digest(expected,supplied): abort(400)

@app.context_processor
def csrf_context():
    if '_csrf_token' not in session: session['_csrf_token']=secrets.token_urlsafe(32)
    return {'csrf_token':session['_csrf_token']}

def login_required(fn):
    @wraps(fn)
    def wrapped(*a,**kw):
        if not session.get('user_id'): flash('Please log in to continue.','error'); return redirect(url_for('login'))
        return fn(*a,**kw)
    return wrapped

def admin_required(fn):
    @wraps(fn)
    def wrapped(*a,**kw):
        if not session.get('is_admin'): abort(403)
        return fn(*a,**kw)
    return wrapped

def user():
    return db().execute('SELECT * FROM users WHERE id=?',(session.get('user_id'),)).fetchone() if session.get('user_id') else None

@app.context_processor
def context():
    u=user()
    count=db().execute('SELECT COALESCE(SUM(quantity),0) n FROM cart_items WHERE user_id=?',(u['id'],)).fetchone()['n'] if u else 0
    wish=db().execute('SELECT COUNT(*) n FROM wishlist_items WHERE user_id=?',(u['id'],)).fetchone()['n'] if u else 0
    return {'current_user':u,'cart_count':count,'wishlist_count':wish}

@app.route('/')
def index():
    query=request.args.get('q','').strip(); cat=request.args.get('category',''); sort=request.args.get('sort','')
    sql='SELECT p.*,c.name category FROM products p LEFT JOIN categories c ON c.id=p.category_id WHERE 1=1'; args=[]
    if query: sql+=' AND (p.name LIKE ? OR p.description LIKE ?)'; args += [f'%{query}%',f'%{query}%']
    if cat: sql+=' AND c.name=?'; args.append(cat)
    sql += {'low-high':' ORDER BY COALESCE(p.discount_price,p.price)','high-low':' ORDER BY COALESCE(p.discount_price,p.price) DESC','name':' ORDER BY p.name'}.get(sort,' ORDER BY p.id')
    products=db().execute(sql,args).fetchall(); cats=db().execute('SELECT * FROM categories ORDER BY name').fetchall()
    return render_template('index.html',products=products,categories=cats,q=query,selected_category=cat,sort=sort)

@app.route('/wishlist')
@login_required
def wishlist():
    rows=db().execute('SELECT p.*,c.name category FROM wishlist_items w JOIN products p ON p.id=w.product_id LEFT JOIN categories c ON c.id=p.category_id WHERE w.user_id=? ORDER BY p.name',(session['user_id'],)).fetchall()
    return render_template('wishlist.html',products=rows)

@app.post('/wishlist/remove/<int:pid>')
@login_required
def wishlist_remove(pid):
    db().execute('DELETE FROM wishlist_items WHERE user_id=? AND product_id=?',(session['user_id'],pid)); db().commit(); return redirect(url_for('wishlist'))

@app.route('/product/<int:pid>')
def product_detail(pid):
    p=db().execute('SELECT p.*,c.name category FROM products p LEFT JOIN categories c ON c.id=p.category_id WHERE p.id=?',(pid,)).fetchone()
    if not p: abort(404)
    related=db().execute('SELECT p.*,c.name category FROM products p LEFT JOIN categories c ON c.id=p.category_id WHERE p.category_id=? AND p.id!=? LIMIT 4',(p['category_id'],pid)).fetchall()
    return render_template('product.html',p=p,related=related)

@app.route('/register',methods=['GET','POST'])
def register():
    if request.method=='POST':
        name=request.form.get('name','').strip(); email=request.form.get('email','').strip().lower(); password=request.form.get('password','')
        if len(name)<2 or '@' not in email or len(password)<8: flash('Enter a name, valid email, and password with at least 8 characters.','error')
        else:
            try:
                db().execute('INSERT INTO users(name,email,password_hash) VALUES(?,?,?)',(name,email,generate_password_hash(password))); db().commit(); flash('Account created. Please log in.','success'); return redirect(url_for('login'))
            except sqlite3.IntegrityError: flash('That email is already registered.','error')
    return render_template('auth.html',mode='Register')

@app.route('/login',methods=['GET','POST'])
def login():
    if request.method=='POST':
        u=db().execute('SELECT * FROM users WHERE email=?',(request.form.get('email','').strip().lower(),)).fetchone()
        if u and check_password_hash(u['password_hash'],request.form.get('password','')):
            session.clear(); session['user_id']=u['id']; session['is_admin']=bool(u['is_admin']); return redirect(url_for('admin') if u['is_admin'] else url_for('index'))
        flash('Email or password is incorrect.','error')
    return render_template('auth.html',mode='Login')

@app.post('/logout')
def logout(): session.clear(); return redirect(url_for('index'))

@app.route('/profile',methods=['GET','POST'])
@login_required
def profile():
    u=user()
    if request.method=='POST':
        name=request.form.get('name','').strip(); address=request.form.get('address','').strip(); phone=request.form.get('phone','').strip()
        if len(name)<2 or len(address)<5 or len(phone)<7: flash('Please enter valid contact and address details.','error')
        else: db().execute('UPDATE users SET name=?,address=?,phone=? WHERE id=?',(name,address,phone,u['id'])); db().commit(); flash('Profile updated.','success'); return redirect(url_for('profile'))
    return render_template('profile.html',u=u)

@app.post('/wishlist/add/<int:pid>')
@login_required
def wishlist_add(pid):
    conn=db()
    if not conn.execute('SELECT 1 FROM products WHERE id=?',(pid,)).fetchone(): abort(404)
    conn.execute('INSERT OR IGNORE INTO wishlist_items(user_id,product_id) VALUES(?,?)',(session['user_id'],pid)); conn.commit(); flash('Added to wishlist.','success')
    return redirect(request.referrer or url_for('index'))

@app.post('/cart/add/<int:pid>')
@login_required
def cart_add(pid):
    conn=db(); p=conn.execute('SELECT * FROM products WHERE id=?',(pid,)).fetchone()
    try: qty=max(1,min(99,int(request.form.get('quantity',1))))
    except (ValueError,TypeError): flash('Enter a valid quantity.','error'); return redirect(request.referrer or url_for('index'))
    existing=conn.execute('SELECT quantity FROM cart_items WHERE user_id=? AND product_id=?',(session['user_id'],pid)).fetchone()
    if not p or not p['stock'] or (existing and existing['quantity']+qty>p['stock']) or (not existing and qty>p['stock']): flash('Requested quantity is not available.','error')
    else:
        conn.execute('INSERT INTO cart_items VALUES(?,?,?) ON CONFLICT(user_id,product_id) DO UPDATE SET quantity=quantity+excluded.quantity',(session['user_id'],pid,qty)); conn.commit(); flash('Added to cart.','success')
    return redirect(request.referrer or url_for('index'))

@app.post('/cart/update/<int:pid>')
@login_required
def cart_update(pid):
    conn=db(); qty=request.form.get('quantity','1');
    try: qty=int(qty)
    except ValueError: qty=0
    p=conn.execute('SELECT stock FROM products WHERE id=?',(pid,)).fetchone()
    if qty<=0: conn.execute('DELETE FROM cart_items WHERE user_id=? AND product_id=?',(session['user_id'],pid))
    elif p and qty<=p['stock']: conn.execute('UPDATE cart_items SET quantity=? WHERE user_id=? AND product_id=?',(qty,session['user_id'],pid))
    else: flash('Quantity exceeds available stock.','error')
    conn.commit(); return redirect(url_for('checkout'))

@app.post('/cart/remove/<int:pid>')
@login_required
def cart_remove(pid): db().execute('DELETE FROM cart_items WHERE user_id=? AND product_id=?',(session['user_id'],pid)); db().commit(); return redirect(url_for('checkout'))

@app.route('/checkout',methods=['GET','POST'])
@login_required
def checkout():
    conn=db(); uid=session['user_id']; rows=conn.execute('SELECT p.*,ci.quantity,c.name category FROM cart_items ci JOIN products p ON p.id=ci.product_id LEFT JOIN categories c ON c.id=p.category_id WHERE ci.user_id=?',(uid,)).fetchall(); subtotal=sum((r['discount_price'] or r['price'])*r['quantity'] for r in rows); coupon=request.values.get('coupon','').strip().upper(); discount=0; coupon_error=''
    if coupon:
        c=conn.execute('SELECT * FROM coupons WHERE code=? AND active=1',(coupon,)).fetchone()
        if not c or (c['expires_at'] and c['expires_at']<date.today().isoformat()) or subtotal<c['min_amount']: coupon_error='Coupon is invalid, expired, or the minimum order is not met.'
        else: discount=min(subtotal*c['percent']/100,c['max_discount'] if c['max_discount'] is not None else subtotal)
    delivery=0 if subtotal>=5000 or not rows else 99; total=max(0,subtotal-discount+delivery); u=user()
    if request.method=='POST':
        name=request.form.get('name','').strip(); email=request.form.get('email','').strip(); phone=request.form.get('phone','').strip(); address=request.form.get('address','').strip(); payment=request.form.get('payment','')
        if not rows: flash('Your cart is empty.','error')
        elif coupon_error: flash(coupon_error,'error')
        elif not name or '@' not in email or len(phone)<7 or len(address)<5: flash('Complete valid contact and delivery details.','error')
        elif payment not in ('Simulated UPI','Simulated Card','Cash on Delivery'): flash('Select a payment method.','error')
        else:
            try:
                conn.execute('BEGIN IMMEDIATE')
                for r in rows:
                    stock=conn.execute('SELECT stock FROM products WHERE id=?',(r['id'],)).fetchone()['stock']
                    if stock<r['quantity']: raise ValueError('Stock changed while checking out. Please review your cart.')
                code='ORD-'+uuid.uuid4().hex[:10].upper()
                cur=conn.execute('INSERT INTO orders(order_code,user_id,name,email,phone,address,payment_method,subtotal,discount,delivery,total) VALUES(?,?,?,?,?,?,?,?,?,?,?)',(code,uid,name,email,phone,address,payment,subtotal,discount,delivery,total))
                oid=cur.lastrowid
                for r in rows:
                    unit=r['discount_price'] or r['price']; conn.execute('INSERT INTO order_items(order_id,product_id,product_name,quantity,unit_price) VALUES(?,?,?,?,?)',(oid,r['id'],r['name'],r['quantity'],unit)); conn.execute('UPDATE products SET stock=stock-? WHERE id=?',(r['quantity'],r['id']))
                conn.execute('DELETE FROM cart_items WHERE user_id=?',(uid,)); conn.commit(); return redirect(url_for('success',code=code))
            except (ValueError,sqlite3.Error) as e: conn.rollback(); flash(str(e) if isinstance(e,ValueError) else 'Checkout failed. Your cart is unchanged.','error')
    return render_template('checkout.html',rows=rows,subtotal=subtotal,discount=discount,delivery=delivery,total=total,coupon=coupon,coupon_error=coupon_error,u=u)

@app.route('/success/<code>')
@login_required
def success(code):
    order=db().execute('SELECT * FROM orders WHERE order_code=? AND user_id=?',(code,session['user_id'])).fetchone()
    if not order: abort(404)
    return render_template('success.html',order=order)

@app.route('/orders')
@login_required
def orders():
    rows=db().execute('SELECT * FROM orders WHERE user_id=? ORDER BY id DESC',(session['user_id'],)).fetchall(); items={o['id']:db().execute('SELECT * FROM order_items WHERE order_id=?',(o['id'],)).fetchall() for o in rows}
    return render_template('orders.html',orders=rows,items=items)

@app.post('/orders/<int:oid>/cancel')
@login_required
def cancel_order(oid):
    conn=db(); o=conn.execute("SELECT * FROM orders WHERE id=? AND user_id=? AND status='Order Placed'",(oid,session['user_id'])).fetchone()
    if not o: flash('This order can no longer be cancelled.','error')
    else:
        conn.execute("UPDATE orders SET status='Cancelled' WHERE id=?",(oid,))
        for i in conn.execute('SELECT product_id,quantity FROM order_items WHERE order_id=?',(oid,)).fetchall():
            if i['product_id']: conn.execute('UPDATE products SET stock=stock+? WHERE id=?',(i['quantity'],i['product_id']))
        conn.commit(); flash('Order cancelled and stock restored.','success')
    return redirect(url_for('orders'))

@app.route('/admin')
@admin_required
def admin():
    conn=db(); stats={'sales':conn.execute("SELECT COALESCE(SUM(total),0) n FROM orders WHERE status!='Cancelled'").fetchone()['n'],'orders':conn.execute('SELECT COUNT(*) n FROM orders').fetchone()['n'],'customers':conn.execute('SELECT COUNT(*) n FROM users WHERE is_admin=0').fetchone()['n']}
    products=conn.execute('SELECT p.*,c.name category FROM products p LEFT JOIN categories c ON c.id=p.category_id ORDER BY p.id').fetchall(); orders=conn.execute('SELECT * FROM orders ORDER BY id DESC').fetchall(); customers=conn.execute('SELECT id,name,email,created_at FROM users WHERE is_admin=0 ORDER BY id DESC').fetchall(); cats=conn.execute('SELECT * FROM categories ORDER BY name').fetchall(); low=conn.execute('SELECT * FROM products WHERE stock<5 ORDER BY stock').fetchall()
    return render_template('admin.html',stats=stats,products=products,orders=orders,customers=customers,categories=cats,low=low)

@app.post('/admin/product')
@admin_required
def product_save():
    conn=db(); pid=request.form.get('id',''); name=request.form.get('name','').strip(); desc=request.form.get('description','').strip(); cat=request.form.get('category_id',''); image=request.form.get('image','').strip();
    try: price=float(request.form.get('price','')); stock=int(request.form.get('stock','')); rating=float(request.form.get('rating','4.5')); dp=request.form.get('discount_price','').strip(); dp=float(dp) if dp else None; cat=int(cat)
    except ValueError: flash('Enter valid product numbers and category.','error'); return redirect(url_for('admin'))
    if not name or price<0 or (dp is not None and (dp<0 or dp>price)) or stock<0 or not 0<=rating<=5 or image.startswith(('javascript:','data:')): flash('Product details are invalid.','error')
    else:
        args=(name,desc,cat,price,dp,stock,image,rating)
        if pid: conn.execute('UPDATE products SET name=?,description=?,category_id=?,price=?,discount_price=?,stock=?,image=?,rating=? WHERE id=?',args+(int(pid),))
        else: conn.execute('INSERT INTO products(name,description,category_id,price,discount_price,stock,image,rating) VALUES(?,?,?,?,?,?,?,?)',args)
        conn.commit(); flash('Product saved.','success')
    return redirect(url_for('admin'))

@app.post('/admin/product/<int:pid>/delete')
@admin_required
def product_delete(pid): db().execute('DELETE FROM products WHERE id=?',(pid,)); db().commit(); return redirect(url_for('admin'))

@app.post('/admin/category')
@admin_required
def category_add():
    name=request.form.get('name','').strip()
    if name:
        try: db().execute('INSERT INTO categories(name) VALUES(?)',(name,)); db().commit()
        except sqlite3.IntegrityError: flash('Category already exists.','error')
    return redirect(url_for('admin'))

@app.post('/admin/order/<int:oid>/status')
@admin_required
def order_status(oid):
    status=request.form.get('status',''); allowed=('Order Placed','Processing','Shipped','Delivered','Cancelled'); conn=db(); o=conn.execute('SELECT * FROM orders WHERE id=?',(oid,)).fetchone()
    if not o or status not in allowed: abort(400)
    if o['status']=='Cancelled' and status!='Cancelled':
        flash('Cancelled orders cannot be reopened.','error'); return redirect(url_for('admin'))
    if status=='Cancelled' and o['status']!='Cancelled':
        for i in conn.execute('SELECT product_id,quantity FROM order_items WHERE order_id=?',(oid,)).fetchall():
            if i['product_id']: conn.execute('UPDATE products SET stock=stock+? WHERE id=?',(i['quantity'],i['product_id']))
    conn.execute('UPDATE orders SET status=? WHERE id=?',(status,oid)); conn.commit(); return redirect(url_for('admin'))

@app.errorhandler(403)
def forbidden(_): return render_template('error.html',message='Administrator access required.'),403

if __name__=='__main__':
    with app.app_context(): init_db()
    app.run(host='127.0.0.1', port=5001, debug=os.environ.get('FLASK_DEBUG')=='1')
