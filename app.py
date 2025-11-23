from flask import Flask, render_template, request, redirect, url_for, jsonify
from flask_sqlalchemy import SQLAlchemy
import json
import os
import datetime

# --- FLASK APP AND CONFIGURATION ---
app = Flask(__name__)

# Config: Use SQLite database file named 'milkywaytea.db'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///milkywaytea.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Initialize the database
db = SQLAlchemy(app)


# --- DATABASE MODELS ---

class User(db.Model):
    """Database model for storing registered users."""
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(120), nullable=False)  # WARNING: In a real app, hash this!

    def to_dict(self):
        return {'id': self.id, 'username': self.username, 'email': self.email}

    def __repr__(self):
        return f'<User {self.username}>'


class Order(db.Model):
    """Database model for storing customer orders."""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    customer_name = db.Column(db.String(100), nullable=False)
    address = db.Column(db.String(255), nullable=False)
    contact = db.Column(db.String(20), nullable=False)
    items_json = db.Column(db.Text, nullable=False)  # Store cart items as JSON string
    total_price = db.Column(db.Float, nullable=False)
    payment_method = db.Column(db.String(50), nullable=False)
    order_date = db.Column(db.DateTime, default=datetime.datetime.utcnow)

    # Relationship to User model
    user = db.relationship('User', backref=db.backref('orders', lazy=True))

    def __repr__(self):
        return f'<Order {self.id} by {self.customer_name}>'


# --- DATABASE SETUP ---

# Use application context to ensure tables are created correctly
with app.app_context():
    db.create_all()
    print("Database tables ensured to be created.")


# --- ROUTE HANDLERS ---

# Static Routes (Unchanged)
@app.route('/')
def index():
    return render_template('index.html')


@app.route('/about')
def about():
    return render_template('about.html')


@app.route('/services')
def menu():
    return render_template('menu.html')


@app.route('/contact')
def contact():
    return render_template('contact.html')


# --- API ENDPOINTS FOR AUTHENTICATION ---

@app.route('/api/signup', methods=['POST'])
def signup():
    data = request.get_json()
    username = data.get('username')
    email = data.get('email')
    password = data.get('password')

    if User.query.filter_by(username=username).first() or User.query.filter_by(email=email).first():
        return jsonify({'success': False, 'message': 'Username or Email already exists.'}), 409

    new_user = User(username=username, email=email, password=password)
    db.session.add(new_user)
    db.session.commit()
    return jsonify({'success': True, 'message': 'Registration successful!'})


@app.route('/api/login', methods=['POST'])
def login():
    data = request.get_json()
    credential = data.get('credential')
    password = data.get('password')

    # Try matching username or email
    user = User.query.filter(
        (User.username == credential) | (User.email == credential)
    ).first()

    if user and user.password == password:  # WARNING: Check password hash in a real app
        return jsonify({
            'success': True,
            'message': 'Login successful!',
            # Return user details including ID
            'user': user.to_dict()
        })
    return jsonify({'success': False, 'message': 'Invalid credentials.'}), 401


# --- API ENDPOINT FOR PLACING ORDER (Saving to DB) ---
@app.route('/api/place_order', methods=['POST'])
def place_order():
    data = request.get_json()

    # Required data from the checkout form and current user state
    user_id = data.get('user_id')
    shipping_name = data.get('shipping_name')
    address = data.get('address')
    contact = data.get('contact')
    payment_method = data.get('payment_method')
    cart = data.get('cart')
    # MODIFIED: Get total price string from frontend
    total_price_str = data.get('total_price')

    if not all([user_id, shipping_name, address, contact, payment_method, cart, total_price_str]):
        return jsonify({'success': False, 'message': 'Missing required order details.'}), 400

    try:
        # CONVERSION: Convert the total price string to a float
        total_price = float(total_price_str)

        # Check if the user ID exists
        if not User.query.get(user_id):
            return jsonify({'success': False, 'message': 'User not found or not logged in.'}), 404

        # Create a new Order record
        new_order = Order(
            user_id=user_id,
            customer_name=shipping_name,
            address=address,
            contact=contact,
            payment_method=payment_method,
            items_json=json.dumps(cart),
            total_price=total_price
        )

        db.session.add(new_order)
        db.session.commit()

        return jsonify({
            'success': True,
            'message': 'Order successfully placed and saved to the database!',
            'order_id': new_order.id
        })

    except ValueError:
        db.session.rollback()
        return jsonify({'success': False, 'message': 'Invalid total price format received.'}), 400
    except Exception as e:
        db.session.rollback()
        # Print the error for debugging on the server console
        print(f"--- DATABASE ERROR ---: {e}")
        return jsonify({'success': False, 'message': f'Server error placing order: {str(e)}'}), 500


if __name__ == '__main__':
    # REMINDER: Delete milkywaytea.db if you want to start fresh with new users
    app.run(debug=True)