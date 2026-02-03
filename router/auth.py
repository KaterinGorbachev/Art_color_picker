from flask import Blueprint, session, render_template, request, g, request, flash, redirect, url_for
from authtoken import write_temporary_token, validate_token
import sqlite3
from datetime import datetime, timezone
from werkzeug.security import generate_password_hash, check_password_hash

auth = Blueprint('auth', __name__)


def get_db():
    db = getattr(g, '_database', None)
    if db is None:
        db = g._database = sqlite3.connect('./Colors.db')
    return db

def make_dicts(cursor, row):
    return {
        cursor.description[idx][0]: value
        for idx, value in enumerate(row)
    }


@auth.before_request
def check_token(): 
    """
    The `check_token` function checks for the validity of a user token and redirects the user to
    appropriate pages based on the token status and request endpoint.
    :return: The `check_token()` function returns either `None`, a redirect to the 'collection' route,
    or a redirect to the 'auth.login' route based on the conditions and logic within the function.
    - No token → cannot access logout or collection → redirect to login
    - Valid token → cannot access login or register → redirect to collection 
    - Valid token → logout is allowed
    - Invalid token → clear session → redirect to login

    """
    
    existing_token = session.get('user_token')
    
    if existing_token: 
                
        valid_token = validate_token(existing_token, output=False)
        if valid_token['valid']: 
            if request.endpoint == 'auth.logout': 
                return None
            else: 
                return redirect(url_for('collection'))
        else: 
            session.clear()
            return redirect(url_for('auth.login'))
        
    else: 
        if request.endpoint in ['collection', 'auth.logout']:
            return redirect(url_for('auth.login'))
        
        return None
    

     
    

        



@auth.route('/register', methods=['GET', 'POST'])
def register(): 
    """
    The `register` function handles user registration by checking for existing users, hashing passwords,
    and storing user information in a database.
    :return: The `register()` function returns a response based on the conditions met during the
    registration process. If the registration form is submitted via POST method, it processes the form
    data, checks for existing users, inserts a new user into the database, sets session variables, and
    redirects to the 'collection' route upon successful registration. If any errors occur during this
    process, it redirects back to the registration page.
    """
    if request.method == 'POST': 
        user_email = request.form.get('email', '').strip().lower()
        user_password = request.form.get('password', '').strip()

        if not user_email or not user_password: 
            flash('All fields are required', '❌')
            return redirect(url_for('auth.register'))
        
        try: 
            my_con = get_db()
            my_con.row_factory = make_dicts
            my_pointer = my_con.cursor()

            """ query = 'DELETE FROM users'
            my_pointer.execute(query)
            my_con.commit() """

            my_pointer.execute('SELECT id_user FROM users WHERE email=?', (user_email,))
            existing = my_pointer.fetchone()

            if existing: 
                flash(f'User with email {user_email} already registered', '❕')
                return redirect(url_for('auth.register'))

            password_hash = generate_password_hash(user_password)            
            query = "INSERT INTO users VALUES(NULL, ?, ?, ?)"
            created_at = datetime.now(timezone.utc)
            my_pointer.execute(query, (user_email, password_hash, created_at.isoformat() ))
            my_con.commit()
            print('User registered')
            flash(f'New user {user_email} has registered', '🫰')

            my_pointer.execute('SELECT * FROM users WHERE email=?', (user_email,))
            new_user = my_pointer.fetchone()

            session['user_id'] = new_user['id_user']
            session['user_email'] = new_user['email']
            user_data_for_token = {'id': new_user['id_user'], 'email': new_user['email']}
            session['user_token'] = write_temporary_token(user_data_for_token)

            return redirect(url_for('collection'))
            
        
        except Exception as e:
            print(e)          
            return redirect(url_for('auth.register'))
        
        finally: 
            my_pointer.close()

    else: 
        return render_template('register.html')
    

@auth.route('/login', methods=['GET', 'POST'])
def login(): 
    
    if request.method == 'POST':
        user_email = request.form.get('email', '').strip().lower()
        user_password = request.form.get('password', '').strip() 

        if not user_email or not user_password: 
            flash('All fields are required', '❌')
            return redirect(url_for('auth.login'))

        try: 
            my_con = get_db()
            my_con.row_factory = make_dicts
            my_pointer = my_con.cursor()

            my_pointer.execute('SELECT * FROM users WHERE email=?', (user_email,))
            user_existing = my_pointer.fetchone()
            print(user_existing)

            # The line `if not user_existing:` is checking if the variable `user_existing` is falsy.
            # In this context, it is checking if a user with the provided email exists in the
            # database. If `user_existing` is `None` or evaluates to `False`, it means that no user
            # with the specified email was found in the database.
            if not user_existing: 
                print(f'User with email {user_email} was not registered', '❕')
                flash(f'User with email {user_email} was not registered', '❕')
                return redirect(url_for('auth.register'))
            
            # The line `if not check_password_hash(user_password, user_existing['password_hash']):` is
            # checking if the password entered by the user during login matches the hashed password
            # stored in the database for the corresponding user.
            if not check_password_hash(user_existing['password_hash'], user_password): 
                # The line `flash('Incorrect password', '❌')` is displaying a flash message with the
                # text "Incorrect password" and an empty category. Flash messages are typically used
                # to provide feedback or notifications to users after certain actions are performed.
                # In this case, it is informing the user that the password entered during login is incorrect. 
                print('Incorrect password', '❌')
                flash('Incorrect password', '❌')
                return redirect(url_for('auth.login'))

            
            session['user_id'] = user_existing['id_user']
            session['user_email'] = user_existing['email']
            user_data_for_token = {'id': user_existing['id_user'], 'email': user_existing['email']}
            session['user_token'] = write_temporary_token(user_data_for_token)

            return redirect(url_for('collection'))
            

        except Exception as e:
            print(e)          
            return redirect(url_for('auth.login'))
        
        finally: 
            my_pointer.close()



    else: 

        return render_template('login.html')
    

@auth.route('/logout')
def logout(): 
    session.clear()
    return redirect(url_for('home'))

        








