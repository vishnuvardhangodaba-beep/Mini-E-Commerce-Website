import os, tempfile, unittest
import app as shop

class ShopTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); shop.app.config.update(TESTING=True,SECRET_KEY='test-secret',DATABASE=os.path.join(self.tmp.name,'test.db'))
        self.client=shop.app.test_client()
        with shop.app.app_context(): shop.init_db()
    def tearDown(self): self.tmp.cleanup()
    def token(self):
        self.client.get('/')
        with self.client.session_transaction() as s: return s['_csrf_token']
    def post(self,url,data=None):
        data=dict(data or {}); data['_csrf_token']=self.token(); return self.client.post(url,data=data,follow_redirects=True)
    def register_login(self,email='user@example.com'):
        self.post('/register',{'name':'Test User','email':email,'password':'password123'})
        return self.post('/login',{'email':email,'password':'password123'})
    def test_register_login_hash_and_invalid_login(self):
        self.post('/register',{'name':'Test User','email':'user@example.com','password':'password123'})
        with shop.app.app_context():
            u=shop.db().execute('SELECT * FROM users WHERE email=?',('user@example.com',)).fetchone(); self.assertNotEqual(u['password_hash'],'password123')
        self.assertIn(b'incorrect',self.post('/login',{'email':'user@example.com','password':'badpassword'}).data)
        self.assertIn(b'Find something',self.post('/login',{'email':'user@example.com','password':'password123'}).data)
    def test_listing_search_filter_and_seed_idempotence(self):
        first=self.client.get('/').data
        self.assertEqual(first.count(b'class=\"card\"'),4)
        with shop.app.app_context(): shop.init_db(); shop.init_db()
        second=self.client.get('/').data
        self.assertEqual(second.count(b'class=\"card\"'),4)
        for product in (b'>Laptop</a>',b'>Headphones</a>',b'>Smartphone</a>',b'>Watch</a>'):
            self.assertEqual(second.count(product),1)
        with shop.app.app_context():
            images=shop.db().execute('SELECT image FROM products ORDER BY id').fetchall()
            self.assertEqual(len(images),4)
            self.assertEqual(len({row['image'] for row in images}),4)
            self.assertTrue(all(row['image'].startswith('https://images.unsplash.com/') for row in images))
        self.assertIn(b'Headphones',self.client.get('/?q=phone').data)
        self.assertNotIn(b'Laptop',self.client.get('/?category=Wearables').data)
    def test_legacy_duplicate_migration_preserves_cart_and_wishlist(self):
        self.register_login()
        with shop.app.app_context():
            conn=shop.db(); conn.execute('DROP INDEX idx_products_name_category')
            original=conn.execute('SELECT * FROM products WHERE id=1').fetchone()
            conn.execute('INSERT INTO products(name,description,category_id,price,discount_price,stock,image,rating) VALUES(?,?,?,?,?,?,?,?)',tuple(original[k] for k in ('name','description','category_id','price','discount_price','stock','image','rating')))
            duplicate=conn.execute('SELECT MAX(id) FROM products').fetchone()[0]
            # Resolve the signed-in user from the users table for this test client.
            user_id=conn.execute("SELECT id FROM users WHERE email='user@example.com'").fetchone()['id']
            conn.execute('INSERT INTO cart_items(user_id,product_id,quantity) VALUES(?,?,?)',(user_id,1,1))
            conn.execute('INSERT INTO cart_items(user_id,product_id,quantity) VALUES(?,?,?)',(user_id,duplicate,2))
            conn.execute('INSERT INTO wishlist_items(user_id,product_id) VALUES(?,?)',(user_id,duplicate)); conn.commit()
            shop.init_db()
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM products WHERE name='Laptop'").fetchone()[0],1)
            self.assertEqual(conn.execute('SELECT quantity FROM cart_items WHERE user_id=? AND product_id=1',(user_id,)).fetchone()['quantity'],3)
            self.assertEqual(conn.execute('SELECT COUNT(*) FROM wishlist_items WHERE user_id=? AND product_id=1',(user_id,)).fetchone()[0],1)
            self.assertTrue(conn.execute("SELECT 1 FROM sqlite_master WHERE type='index' AND name='idx_products_name_category'").fetchone())

    def test_cart_coupon_checkout_history_cancel_and_stock(self):
        self.register_login(); self.post('/cart/add/2')
        self.assertIn(b'Headphones',self.client.get('/checkout').data)
        self.assertIn('₹200.00'.encode(),self.client.get('/checkout?coupon=SAVE10').data)
        response=self.post('/checkout',{'name':'Test User','email':'user@example.com','phone':'1234567890','address':'123 Test Street, City','payment':'Simulated UPI'})
        self.assertIn(b'Order confirmed',response.data)
        with shop.app.app_context():
            p=shop.db().execute('SELECT stock FROM products WHERE id=2').fetchone(); o=shop.db().execute('SELECT * FROM orders').fetchone()
            self.assertEqual(p['stock'],6); self.assertEqual(o['total'],2099.0)
        hist=self.client.get('/orders'); self.assertIn(b'ORD-',hist.data)
        oid=shop.db if False else None
        with shop.app.app_context(): order_id=shop.db().execute('SELECT id FROM orders').fetchone()['id']
        self.post(f'/orders/{order_id}/cancel')
        with shop.app.app_context(): self.assertEqual(shop.db().execute('SELECT stock FROM products WHERE id=2').fetchone()['stock'],7)
    def test_admin_authorization_and_product_management(self):
        self.assertEqual(self.client.get('/admin').status_code,403)
        self.post('/login',{'email':'admin@example.com','password':'Admin123!'})
        self.assertEqual(self.client.get('/admin').status_code,200)
        with shop.app.app_context(): cat=shop.db().execute("SELECT id FROM categories WHERE name='Electronics'").fetchone()['id']
        self.post('/admin/product',{'name':'Demo','description':'Demo product','category_id':cat,'price':'50','stock':'3','rating':'4.5'})
        with shop.app.app_context(): self.assertTrue(shop.db().execute("SELECT 1 FROM products WHERE name='Demo'").fetchone())

    def test_stock_limit_coupon_limit_and_wishlist(self):
        self.register_login(); self.post('/cart/add/2',{'quantity':'7'})
        self.assertIn(b'7',self.client.get('/checkout').data)
        self.post('/cart/update/2',{'quantity':'8'})
        with shop.app.app_context(): self.assertEqual(shop.db().execute('SELECT quantity FROM cart_items').fetchone()['quantity'],7)
        self.assertEqual(self.post('/wishlist/add/2').status_code,200)
        self.assertIn(b'Headphones',self.client.get('/wishlist').data)
        self.post('/cart/update/2',{'quantity':'1'})
        self.assertIn(b'minimum order',self.client.get('/checkout?coupon=SAVE20').data)

    def test_csrf_and_customer_isolation(self):
        self.assertEqual(self.client.post('/logout').status_code,400)
        self.register_login(); self.assertEqual(self.client.get('/profile').status_code,200); self.assertIn(b'No orders yet',self.client.get('/orders').data)

if __name__=='__main__': unittest.main()
