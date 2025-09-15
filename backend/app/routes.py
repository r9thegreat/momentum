from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_user, logout_user, login_required, current_user
from app import db, bcrypt
from app.models import User, Market, Contract, UserRole, PriceHistory
from functools import wraps
from datetime import datetime 
import requests
import os
import subprocess
from newsapi import NewsApiClient
from textblob import TextBlob

# --- Blueprints ---
auth_bp = Blueprint('auth', __name__, template_folder='templates/auth')
main_bp = Blueprint('main', __name__, template_folder='templates/customer')
admin_bp = Blueprint('admin', __name__, template_folder='templates/admin')

# --- Decorators ---
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != UserRole.ADMIN:
            flash('Admin access required.', 'danger')
            return redirect(url_for('main.customer_dashboard'))
        return f(*args, **kwargs)
    return decorated_function

# --- Auth Routes ---
@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('main.customer_dashboard'))
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        
        user = User.query.filter_by(email=email).first()
        if user:
            flash('Email address already exists.', 'warning')
            return redirect(url_for('auth.register'))

        new_user = User(username=username, email=email)
        new_user.set_password(password)
        # For MVP, first registered user is an admin
        if User.query.count() == 0:
            new_user.role = UserRole.ADMIN
        db.session.add(new_user)
        db.session.commit()
        flash('Account created successfully!', 'success')
        return redirect(url_for('auth.login'))
    return render_template('auth/register.html')

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        if current_user.role == UserRole.ADMIN:
            return redirect(url_for('admin.admin_dashboard'))
        return redirect(url_for('main.customer_dashboard'))

    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        user = User.query.filter_by(email=email).first()
        if user and user.check_password(password):
            login_user(user)
            if user.role == UserRole.ADMIN:
                return redirect(url_for('admin.admin_dashboard'))
            return redirect(url_for('main.customer_dashboard'))
        else:
            flash('Login Unsuccessful. Please check email and password', 'danger')
    return render_template('auth/login.html')

@auth_bp.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('auth.login'))

# --- Main (Customer) Routes ---
@main_bp.route('/')
@login_required
def customer_dashboard():
    markets = Market.query.filter_by(is_resolved=False).all()
    return render_template('customer/customer_dashboard.html', markets=markets)

@main_bp.route('/my_bets')
@login_required
def my_bets():
    # Query for contracts and join with markets to get market info
    user_contracts = db.session.query(Contract, Market).join(Market).filter(Contract.user_id == current_user.id).all()
    return render_template('customer/my_bets.html', contracts=user_contracts)

@main_bp.route('/market/<int:market_id>')
@login_required
def market_detail(market_id):
    market = Market.query.get_or_404(market_id)
    price_history = PriceHistory.query.filter_by(market_id=market_id).order_by(PriceHistory.timestamp.asc()).all()

    # --- Pagination Logic ---
    page = request.args.get('page', 1, type=int)
    per_page = 5
    max_pages = 10

    # --- Fetch News Using News API ---
    all_articles = []
    sentiment_data = {"label": "Unavailable", "score": 0}
    
    api_key = os.getenv('NEWS_API_KEY')

    if not api_key:
        print("ERROR: NEWS_API_KEY environment variable not set.")
    else:
        # The 'try' block starts here
        try:
            newsapi = NewsApiClient(api_key=api_key)
            api_response = newsapi.get_everything(q=market.title,
                                                  language='en',
                                                  sort_by='relevancy',
                                                  page_size=max_pages * per_page)

            if api_response['status'] == 'ok':
                for article in api_response['articles']:
                    all_articles.append({'title': article['title'], 'link': article['url']})
            else:
                print(f"Error from News API: {api_response.get('message')}")
        
        # The 'except' block correctly follows the 'try'
        except Exception as e:
            print(f"Error fetching news via News API: {e}")

    # --- Sentiment Analysis ---
    if all_articles:
        total_polarity = sum(TextBlob(article['title']).sentiment.polarity for article in all_articles)
        avg_polarity = total_polarity / len(all_articles)
        sentiment_data['score'] = round(avg_polarity, 2)
        if avg_polarity > 0.1:
            sentiment_data['label'] = 'Positive'
        elif avg_polarity < -0.1:
            sentiment_data['label'] = 'Negative'
        else:
            sentiment_data['label'] = 'Neutral'

    # --- Paginate the articles ---
    start = (page - 1) * per_page
    end = start + per_page
    news_headlines = all_articles[start:end]
    total_articles = len(all_articles)
    total_pages = min(max_pages, (total_articles + per_page - 1) // per_page)
    
    # --- Prepare chart data ---
    labels = [h.timestamp.strftime('%-I:%M %p') for h in price_history]
    data = [h.yes_price for h in price_history]
    
    return render_template('customer/market_detail.html',
                           market=market,
                           price_history_labels=labels,
                           price_history_data=data,
                           news_headlines=news_headlines,
                           sentiment=sentiment_data,
                           current_page=page,
                           total_pages=total_pages)

@main_bp.route('/trade', methods=['POST'])
@login_required
def trade():
    data = request.get_json()
    market_id = data['market_id']
    contract_type = data['contract_type']
    quantity = int(data['quantity'])
    action = data['action'] # 'BUY' or 'SELL'

    market = Market.query.get(market_id)
    if not market or market.is_resolved:
        return jsonify({'success': False, 'message': 'Market is not active.'}), 400

    price = market.yes_price if contract_type == 'YES' else 1 - market.yes_price
    total_cost = price * quantity

    if action == 'BUY':
        if current_user.balance < total_cost:
            return jsonify({'success': False, 'message': 'Insufficient funds.'}), 400
        current_user.balance -= total_cost
        
        # Update or create contract holding
        contract = Contract.query.filter_by(user_id=current_user.id, market_id=market_id, contract_type=contract_type).first()
        if contract:
            new_total_quantity = contract.quantity + quantity
            new_avg_price = ((contract.avg_price * contract.quantity) + (price * quantity)) / new_total_quantity
            contract.quantity = new_total_quantity
            contract.avg_price = new_avg_price
        else:
            contract = Contract(user_id=current_user.id, market_id=market_id, contract_type=contract_type, quantity=quantity, avg_price=price)
            db.session.add(contract)
        
        # Simple price adjustment model for MVP
        if contract_type == 'YES':
            market.yes_price = min(0.99, market.yes_price + 0.01 * quantity)
        else:
            market.yes_price = max(0.01, market.yes_price - 0.01 * quantity)

    elif action == 'SELL':
        contract = Contract.query.filter_by(user_id=current_user.id, market_id=market_id, contract_type=contract_type).first()
        if not contract or contract.quantity < quantity:
            return jsonify({'success': False, 'message': 'Not enough contracts to sell.'}), 400
        
        contract.quantity -= quantity
        current_user.balance += total_cost
        
        if contract.quantity == 0:
            db.session.delete(contract)
        
        # Simple price adjustment model for MVP
        if contract_type == 'YES':
            market.yes_price = max(0.01, market.yes_price - 0.01 * quantity)
        else:
            market.yes_price = min(0.99, market.yes_price + 0.01 * quantity)
            
    # Record the new price in history
    price_record = PriceHistory(
        market_id=market_id, 
        yes_price=market.yes_price,
        timestamp=datetime.utcnow())
    print(datetime.now())

    db.session.add(price_record)

    db.session.commit()
    return jsonify({'success': True, 'message': 'Trade successful!', 'new_balance': current_user.balance})

# --- Admin Routes ---
@admin_bp.route('/dashboard')
@login_required
@admin_required
def admin_dashboard():
    markets = Market.query.all()
    return render_template('admin/admin_dashboard.html', markets=markets)

@admin_bp.route('/create_market', methods=['GET', 'POST'])
@login_required
@admin_required
def create_market():
    if request.method == 'POST':
        title = request.form.get('title')
        question = request.form.get('question')
        resolution_source = request.form.get('resolution_source')
        
        new_market = Market(title=title, question=question, resolution_source=resolution_source)
        db.session.add(new_market)
        
        # Flush the session to assign an ID and default values to new_market
        db.session.flush()
        
        # Now new_market.yes_price will correctly be 0.50
        initial_price = PriceHistory(market_id=new_market.id, yes_price=new_market.yes_price)
        db.session.add(initial_price)
        
        # Commit the entire transaction
        db.session.commit()
        
        flash('Market created successfully!', 'success')
        return redirect(url_for('admin.admin_dashboard'))
    return render_template('admin/create_market.html')

@admin_bp.route('/resolve_market/<int:market_id>', methods=['POST'])
@login_required
@admin_required
def resolve_market(market_id):
    market = Market.query.get_or_404(market_id)
    outcome = request.form.get('outcome')

    if market.is_resolved:
        flash('Market is already resolved.', 'warning')
        return redirect(url_for('admin.admin_dashboard'))

    market.is_resolved = True
    market.outcome = outcome
    market.yes_price = 1.0 if outcome == 'YES' else 0.0

    # Payout logic
    winning_contracts = Contract.query.filter_by(market_id=market_id, contract_type=outcome).all()
    for contract in winning_contracts:
        payout = contract.quantity * 1.0
        user = User.query.get(contract.user_id)
        user.balance += payout
    
    # Add final price point
    final_price = PriceHistory(market_id=market_id, yes_price=market.yes_price)
    db.session.add(final_price)
    
    db.session.commit()
    flash(f'Market "{market.title}" resolved to {outcome}. Payouts processed.', 'success')
    return redirect(url_for('admin.admin_dashboard'))

