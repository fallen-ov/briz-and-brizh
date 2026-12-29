import os
import secrets
import uuid
from datetime import datetime

from flask import Flask, flash, redirect, render_template, request, session, url_for
from flask_login import LoginManager, current_user, login_required, login_user, logout_user

from online_restaurant_db import Menu, Orders, Reservation, Session, Users, load_project_env

load_project_env()

app = Flask(__name__)

FILES_PATH = 'static/menu'

app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB
app.config['MAX_FORM_MEMORY_SIZE'] = 1024 * 1024  # 1MB
app.config['MAX_FORM_PARTS'] = 500

app.config['SESSION_COOKIE_SAMESITE'] = 'Strict'
app.config['SECRET_KEY'] = os.getenv('FLASK_SECRET_KEY') or secrets.token_hex(32)


RESTAURANT_COORDS = (
    float(os.getenv('RESTAURANT_LAT', '50.4501')),
    float(os.getenv('RESTAURANT_LON', '30.5234')),
)
DELIVERY_RADIUS_KM = float(os.getenv('DELIVERY_RADIUS_KM', '50.0'))

TABLE_NUM = {
    "2": 5,
    "4": 10,
    "6": 3
}

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'


@login_manager.user_loader
def load_user(user_id):

    with Session() as db_session:
        user = db_session.query(Users).filter_by(id=user_id).first()
        if user:
            return user
        return None


@app.after_request
def apply_csp(response):
    nonce = secrets.token_urlsafe(16)
    csp = (
        f"default-src 'self'; "
        f"script-src 'self' 'nonce-{nonce}'; "
        f"style-src 'self' 'unsafe-inline'; "  
        f"frame-ancestors 'none'; "
        f"base-uri 'self'; "
        f"form-action 'self'"
    )
    response.headers["Content-Security-Policy"] = csp
    response.set_cookie('nonce', nonce)
    return response


@app.route("/add_position", methods=['GET', 'POST'])
@login_required
def add_position():
    if current_user.nickname != 'Admin':
        return redirect(url_for('home'))

    if request.method == "POST":
        if request.form.get("csrf_token") != session["csrf_token"]:
            return "Запит заблоковано!", 403

        name = request.form['name']
        file = request.files.get('img')
        ingredients = request.form['ingredients']
        description = request.form['description']
        price = request.form['price']
        weight = request.form['weight']

        if not file or not file.filename:
            return 'Файл не вибрано або завантаження не вдалося'

        unique_filename = f"{uuid.uuid4()}_{file.filename}"
        output_path = os.path.join('static/menu', unique_filename)

        with open(output_path, 'wb') as f:
            f.write(file.read())

        with Session() as cursor:
            new_position = Menu(name=name, ingredients=ingredients, description=description,
                                price=price, weight=weight, file_name=unique_filename)
            cursor.add(new_position)
            cursor.commit()

        flash('Позицію додано успішно!')

    return render_template('add_position.html', csrf_token=session["csrf_token"])


@app.route('/reservations_check', methods=['GET', 'POST'])
@login_required
def reservations_check():
    if current_user.nickname != 'Admin':
        return redirect(url_for('home'))

    if request.method == "POST":
        if request.form.get("csrf_token") != session["csrf_token"]:
            return "Запит заблоковано!", 403

        reserv_id = request.form['reserv_id']
        with Session() as cursor:
            reservation = cursor.query(Reservation).filter_by(id=reserv_id).first()
            if reservation:
                cursor.delete(reservation)
                cursor.commit()

    with Session() as cursor:
        all_reservations = cursor.query(Reservation).all()
        return render_template('reservations_check.html', all_reservations=all_reservations,
                               csrf_token=session["csrf_token"])


@app.route('/menu')
@login_required
def menu():

    with Session() as db_session:
        all_positions = db_session.query(Menu).filter_by(active=True).all()
    return render_template('menu.html', all_positions=all_positions)


@app.route('/')
@app.route('/home')
def home():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(16)
    return render_template('home.html')


@app.route('/admin')
@login_required
def admin():

    if current_user.nickname != 'Admin':
        return redirect(url_for('home'))


    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(16)


    return render_template('admin.html', csrf_token=session["csrf_token"])

@app.route("/register", methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        if request.form.get("csrf_token") != session["csrf_token"]:
            return "Запит заблоковано!", 403
        nickname = request.form['nickname']
        email = request.form['email']
        password = request.form['password']

        with Session() as cursor:
            if cursor.query(Users).filter_by(email=email).first() or cursor.query(Users).filter_by(
                    nickname=nickname).first():
                flash('Користувач з таким email або нікнеймом вже існує!', 'danger')
                return render_template('register.html', csrf_token=session["csrf_token"])

            new_user = Users(nickname=nickname, email=email)
            new_user.set_password(password)
            cursor.add(new_user)
            cursor.commit()
            cursor.refresh(new_user)
            login_user(new_user)
            return redirect(url_for('home'))
    return render_template('register.html', csrf_token=session["csrf_token"])


@app.route('/position/<name>', methods=['GET', 'POST'])
@login_required
def position(name):
    if request.method == 'POST':
        if request.form.get("csrf_token") != session["csrf_token"]:
            return "Запит заблоковано!", 403

        position_name = request.form.get('name')
        position_num = request.form.get('num')


        basket = session.get('basket', {})
        basket[position_name] = position_num
        session['basket'] = basket
        session.modified = True

        flash('Позицію додано у кошик!')

    with Session() as cursor:
        us_position = cursor.query(Menu).filter_by(active=True, name=name).first()
        if not us_position:
            return "Страву не знайдено або вона неактивна", 404

    return render_template('position.html', csrf_token=session["csrf_token"], position=us_position)


@app.route('/basket', methods=['GET', 'POST'])
@login_required
def basket_page():

    if request.method == 'POST':
        if request.form.get("csrf_token") != session["csrf_token"]:
            return "Запит заблоковано!", 403

        dish_name = request.form.get('dish_name')
        basket = session.get('basket', {})

        if dish_name in basket:
            basket.pop(dish_name)
            session['basket'] = basket
            session.modified = True
            flash(f'Страва "{dish_name}" видалена з кошика')

        return redirect(url_for('basket_page'))


    basket = session.get('basket', {})
    basket_items = []
    total_price = 0

    with Session() as cursor:
        for dish_name, quantity in basket.items():
            dish = cursor.query(Menu).filter_by(name=dish_name).first()
            if dish:
                item_sum = int(dish.price) * int(quantity)
                total_price += item_sum
                basket_items.append({
                    'name': dish.name,
                    'quantity': quantity,
                    'price': dish.price,
                    'total': item_sum,
                    'file_name': dish.file_name
                })

    return render_template('basket.html', basket_items=basket_items, total_price=total_price,
                           csrf_token=session["csrf_token"])
@app.route('/all_users')
@login_required
def all_users():
    if current_user.nickname != 'Admin':
        return redirect(url_for('home'))

    with Session() as cursor:
        all_users = cursor.query(Users).with_entities(Users.id, Users.nickname, Users.email).all()
    return render_template('all_users.html', all_users=all_users)
@app.route('/create_order', methods=['GET', 'POST'])
@login_required
def create_order():
    basket = session.get('basket')
    if request.method == 'POST':
        if request.form.get("csrf_token") != session["csrf_token"]:
            return "Запит заблоковано!", 403


        if not current_user.is_authenticated:
            flash("Для оформлення замовлення необхідно бути зареєстрованим")
        else:
            if not basket:
                flash("Ваш кошик порожній")
            else:
                with Session() as cursor:
                    new_order = Orders(order_list=basket, order_time=datetime.now(), user_id=current_user.id)
                    cursor.add(new_order)
                    cursor.commit()
                    session.pop('basket', None)
                    cursor.refresh(new_order)
                    return redirect(f"/my_order/{new_order.id}")

    return render_template('create_order.html', csrf_token=session["csrf_token"], basket=basket)


@app.route('/reserved', methods=['GET', 'POST'])
@login_required
def reserved():

    TABLE_NUM = {
        "1-2": 5,
        "3-4": 10,
        "4+": 3
    }

    if request.method == "POST":
        if request.form.get("csrf_token") != session["csrf_token"]:
            return "Запит заблоковано!", 403

        table_type = request.form['table_type']
        reserved_time_start = request.form['time']

        with Session() as cursor:

            reserved_check = cursor.query(Reservation).filter_by(type_table=table_type).count()

            user_reserved_check = cursor.query(Reservation).filter_by(user_id=current_user.id).first()


            max_tables = TABLE_NUM.get(table_type, 0)

            if reserved_check < max_tables and not user_reserved_check:
                new_reserved = Reservation(type_table=table_type, time_start=reserved_time_start,
                                           user_id=current_user.id)
                cursor.add(new_reserved)
                cursor.commit()
                message = f'Бронь на {reserved_time_start} столика на {table_type} людини успішно створено!'
            elif user_reserved_check:
                message = 'Можна мати лише одну активну бронь'
            else:
                message = 'На жаль, бронь такого типу стола наразі неможлива (всі зайняті)'

            return render_template('reserved.html', message=message, csrf_token=session["csrf_token"])

    return render_template('reserved.html', csrf_token=session["csrf_token"])

@app.route('/menu_check', methods=['GET', 'POST'])
@login_required
def menu_check():

    if current_user.nickname != 'Admin':
        return redirect(url_for('home'))

    if request.method == "POST":

        if request.form.get("csrf_token") != session["csrf_token"]:
            return "Запит заблоковано!", 403

        action = request.form.get("action")
        item_id = request.form.get("item_id")

        with Session() as cursor:
            dish = cursor.query(Menu).filter_by(id=item_id).first()
            if dish:
                if action == "delete":
                    cursor.delete(dish)
                elif action == "toggle_status":

                    dish.active = not dish.active
                cursor.commit()
        return redirect(url_for('menu_check'))


    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(16)

    with Session() as cursor:

        all_dishes = cursor.query(Menu).order_by(Menu.id.desc()).all()
        return render_template('menu_check.html', all_dishes=all_dishes, csrf_token=session["csrf_token"])
@app.route("/my_order/<int:id>")
@login_required
def my_order(id):
    with Session() as cursor:
        us_order = cursor.query(Orders).filter_by(id=id).first()
        if not us_order:
            return "Замовлення не знайдено", 404
        total_price = sum(int(cursor.query(Menu).filter_by(name=i).first().price) * int(cnt) for i, cnt in
                          us_order.order_list.items())
    return render_template('my_order.html', order=us_order, total_price=total_price)


@app.route('/my_orders', methods=['GET', 'POST'])
@login_required
def my_orders():
    if request.method == 'POST':

        if request.form.get("csrf_token") != session["csrf_token"]:
            return "Запит заблоковано!", 403

        action = request.form.get('action')
        order_id = request.form.get('order_id')

        if action == 'delete':
            with Session() as cursor:

                order = cursor.query(Orders).filter_by(id=order_id, user_id=current_user.id).first()
                if order:
                    cursor.delete(order)
                    cursor.commit()
                    flash('Замовлення успішно скасовано/видалено!', 'success')
            return redirect(url_for('my_orders'))


    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(16)

    with Session() as cursor:

        us_orders = cursor.query(Orders).filter_by(user_id=current_user.id).order_by(Orders.id.desc()).all()

    return render_template('my_orders.html', us_orders=us_orders, csrf_token=session["csrf_token"])


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == 'POST':
        if request.form.get("csrf_token") != session["csrf_token"]:
            return "Запит заблоковано!", 403

        nickname = request.form['nickname']
        password = request.form['password']

        with Session() as cursor:
            user = cursor.query(Users).filter_by(nickname=nickname).first()
            if user and user.check_password(password):
                login_user(user)

                return redirect(url_for('menu'))

            flash('Неправильний nickname або пароль!', 'danger')

    return render_template('login.html', csrf_token=session["csrf_token"])
@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Ви успішно вийшли з аккаунта', 'success')
    return redirect(url_for('home'))

if __name__ == '__main__':
    debug_mode = os.getenv('FLASK_DEBUG', 'True').strip().lower() in ('1', 'true', 'yes', 'on')
    app.run(debug=debug_mode)