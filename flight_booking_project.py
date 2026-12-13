"""
Flight Booking System (v2)
==========================

Console application built with Python and MySQL.

* Admin: manages flights, creates users, grants / revokes permissions,
  activates / deactivates accounts, views all bookings.
* User: has their own login; can only do what the admin has granted
  (search flights, book, cancel own tickets, view own bookings).
* Passwords are stored as salted PBKDF2 hashes, never as plain text.
* booking -> users and booking -> flight are linked with foreign keys.

Developed by: Shubham Srivastava

Configuration (environment variables, see README.md):
DB_HOST, DB_USER, DB_PASSWORD, DB_NAME
"""

import hashlib
import hmac
import os
import random
import secrets
import sys
from datetime import datetime
from getpass import getpass

try:
    import mysql.connector
    from mysql.connector import Error
except ImportError:
    sys.exit(
        "The 'mysql-connector-python' package is not installed.\n"
        "Install it with: pip install mysql-connector-python"
    )

# --------------------------------------------------------------------------
# Configuration
# --------------------------------------------------------------------------
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD")  # asked at start if not set
DB_NAME = os.getenv("DB_NAME", "airlines")

MAX_LOGIN_ATTEMPTS = 3
MIN_PASSWORD_LEN = 6
HASH_ROUNDS = 200_000
WIDTH = 80

# Permissions the admin can grant to / revoke from a user
PERMISSIONS = {
    "SEARCH_FLIGHT": "View and search flights",
    "BOOK_TICKET": "Book tickets",
    "CANCEL_TICKET": "Cancel own tickets",
    "VIEW_BOOKINGS": "View own bookings",
}


# --------------------------------------------------------------------------
# Console helpers
# --------------------------------------------------------------------------
def line(char="-"):
    print(char * WIDTH)


def banner(text):
    line("*")
    print(text.center(WIDTH))
    line("*")


def pause():
    input("Press <Enter> to continue ")


def ask_int(prompt, low=None, high=None):
    """Keep asking until the user enters a whole number (in range if given)."""
    while True:
        try:
            value = int(input(prompt).strip())
        except ValueError:
            print("Please enter a valid number.")
            continue
        if (low is not None and value < low) or (high is not None and value > high):
            print(f"Enter a number between {low} and {high}.")
            continue
        return value


def ask_text(prompt, max_len=None):
    """Keep asking until the user enters a non-empty string."""
    while True:
        value = input(prompt).strip()
        if not value:
            print("This field cannot be empty.")
        elif max_len and len(value) > max_len:
            print(f"Maximum {max_len} characters.")
        else:
            return value


def ask_digits(prompt, min_len, max_len):
    while True:
        value = input(prompt).strip()
        if value.isdigit() and min_len <= len(value) <= max_len:
            return value
        print(f"Enter {min_len}-{max_len} digits only.")


def ask_time(prompt):
    """Ask for HH:MM (24-hour) and return 'HH:MM:SS'."""
    while True:
        value = input(prompt).strip()
        try:
            return datetime.strptime(value, "%H:%M").strftime("%H:%M:%S")
        except ValueError:
            print("Use 24-hour HH:MM format, e.g. 14:30")


def ask_password(prompt):
    """Read a password showing '*' per character (falls back to getpass)."""
    if "idlelib.run" in sys.modules or not sys.stdin.isatty():
        return getpass(prompt)
    chars = []
    print(prompt, end="", flush=True)
    if sys.platform == "win32":
        import msvcrt

        while True:
            ch = msvcrt.getwch()
            if ch in ("\r", "\n"):
                break
            if ch == "\x03":
                raise KeyboardInterrupt
            if ch in ("\x00", "\xe0"):
                msvcrt.getwch()
            elif ch == "\b":
                if chars:
                    chars.pop()
                    print("\b \b", end="", flush=True)
            else:
                chars.append(ch)
                print("*", end="", flush=True)
    else:
        import termios
        import tty

        fd = sys.stdin.fileno()
        old = termios.tcgetattr(fd)
        try:
            tty.setcbreak(fd)
            while True:
                ch = sys.stdin.read(1)
                if ch in ("\r", "\n", ""):
                    break
                if ch == "\x03":
                    raise KeyboardInterrupt
                if ch in ("\x7f", "\b"):
                    if chars:
                        chars.pop()
                        print("\b \b", end="", flush=True)
                else:
                    chars.append(ch)
                    print("*", end="", flush=True)
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old)
    print()
    return "".join(chars)


def ask_new_password(label="password"):
    """Ask for a new password twice; enforce a minimum length."""
    while True:
        pw = ask_password(f"Create {label}:- ")
        if len(pw) < MIN_PASSWORD_LEN:
            print(f"Password must be at least {MIN_PASSWORD_LEN} characters.")
        elif pw != ask_password("Confirm password:- "):
            print("Passwords did not match, try again.")
        else:
            return pw


def choose(title, options, back_label="Go back"):
    """Numbered menu; returns the chosen option or None for 'back'."""
    while True:
        print()
        print(title)
        for number, option in enumerate(options, start=1):
            print(f"{number}:- {option}")
        print(f"{len(options) + 1}:- {back_label}")
        pick = ask_int("Enter your choice:- ")
        if 1 <= pick <= len(options):
            return options[pick - 1]
        if pick == len(options) + 1:
            return None
        print("Invalid choice, try again.")


# --------------------------------------------------------------------------
# Password hashing (salted PBKDF2-SHA256, standard library only)
# --------------------------------------------------------------------------
def hash_password(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, HASH_ROUNDS)
    return f"{salt.hex()}${digest.hex()}"


def check_password(password, stored):
    try:
        salt_hex, hash_hex = stored.split("$")
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode(), bytes.fromhex(salt_hex), HASH_ROUNDS
        )
        return hmac.compare_digest(digest.hex(), hash_hex)
    except ValueError:
        return False


# --------------------------------------------------------------------------
# Database setup
# --------------------------------------------------------------------------
def create_schema(cur):
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            user_id INT AUTO_INCREMENT PRIMARY KEY,
            username VARCHAR(30) UNIQUE NOT NULL,
            password_hash VARCHAR(255) NOT NULL,
            role ENUM('admin','user') NOT NULL DEFAULT 'user',
            is_active BOOLEAN NOT NULL DEFAULT TRUE
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS permissions (
            perm_id INT AUTO_INCREMENT PRIMARY KEY,
            code VARCHAR(30) UNIQUE NOT NULL
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS user_permissions (
            user_id INT NOT NULL,
            perm_id INT NOT NULL,
            PRIMARY KEY (user_id, perm_id),
            FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
            FOREIGN KEY (perm_id) REFERENCES permissions(perm_id)
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS flight (
            flight_no INT PRIMARY KEY,
            flight_name VARCHAR(30) NOT NULL,
            source VARCHAR(30) NOT NULL,
            destination VARCHAR(30) NOT NULL,
            amount INT NOT NULL,
            departure TIME,
            arrival TIME
        )
        """
    )

    # An older (v1) booking table has no user_id: keep it as booking_old.
    cur.execute(
        "SELECT COUNT(*) FROM information_schema.tables "
        "WHERE table_schema = %s AND table_name = 'booking'",
        (DB_NAME,),
    )
    exists = cur.fetchone()[0]
    cur.execute(
        "SELECT COUNT(*) FROM information_schema.columns "
        "WHERE table_schema = %s AND table_name = 'booking' "
        "AND column_name = 'user_id'",
        (DB_NAME,),
    )
    is_new = cur.fetchone()[0]
    if exists and not is_new:
        cur.execute("RENAME TABLE booking TO booking_old")

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS booking (
            booking_id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            flight_no INT NOT NULL,
            p_name VARCHAR(50) NOT NULL,
            status ENUM('BOOKED','CANCELLED') NOT NULL DEFAULT 'BOOKED',
            booked_on DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(user_id),
            FOREIGN KEY (flight_no) REFERENCES flight(flight_no)
        )
        """
    )
    for code in PERMISSIONS:
        cur.execute("INSERT IGNORE INTO permissions (code) VALUES (%s)", (code,))


def connect_db():
    password = DB_PASSWORD
    if password is None:
        password = ask_password(f"Enter MySQL password for user '{DB_USER}': ")
    conn = mysql.connector.connect(
        host=DB_HOST, user=DB_USER, password=password, charset="utf8"
    )
    cur = conn.cursor()
    cur.execute(f"CREATE DATABASE IF NOT EXISTS `{DB_NAME}`")
    cur.execute(f"USE `{DB_NAME}`")
    create_schema(cur)
    conn.commit()
    return conn, cur


# --------------------------------------------------------------------------
# Users, login, permissions
# --------------------------------------------------------------------------
def create_user(conn, cur, username, password, role="user"):
    """Insert a user. Normal users start with every permission (admin can revoke)."""
    cur.execute(
        "INSERT INTO users (username, password_hash, role) VALUES (%s, %s, %s)",
        (username, hash_password(password), role),
    )
    user_id = cur.lastrowid
    if role == "user":
        cur.execute(
            "INSERT INTO user_permissions (user_id, perm_id) "
            "SELECT %s, perm_id FROM permissions",
            (user_id,),
        )
    conn.commit()
    return user_id


def first_run_setup(conn, cur):
    cur.execute("SELECT COUNT(*) FROM users WHERE role = 'admin'")
    if cur.fetchone()[0]:
        return
    banner("First-time setup: create the admin account")
    username = ask_text("Admin user name:- ", 30)
    password = ask_new_password("admin password")
    create_user(conn, cur, username, password, role="admin")
    print("Admin account created.")


def login(cur):
    """Return {'id', 'name', 'role'} on success, else None."""
    for remaining in range(MAX_LOGIN_ATTEMPTS - 1, -1, -1):
        username = input("Enter user name:- ").strip()
        password = ask_password("Enter password:- ")
        cur.execute(
            "SELECT user_id, username, password_hash, role, is_active "
            "FROM users WHERE username = %s",
            (username,),
        )
        row = cur.fetchone()
        if row and check_password(password, row[2]):
            if not row[4]:
                print("This account is deactivated. Contact the admin.")
                return None
            line("=")
            print("ACCESS GRANTED".center(WIDTH))
            line("=")
            return {"id": row[0], "name": row[1], "role": row[3]}
        print(f"Incorrect user name or password. Chances left: {remaining}")
    return None


def has_perm(cur, user_id, code):
    cur.execute(
        "SELECT 1 FROM user_permissions up "
        "JOIN permissions p ON p.perm_id = up.perm_id "
        "WHERE up.user_id = %s AND p.code = %s",
        (user_id, code),
    )
    return cur.fetchone() is not None


def require(cur, user, code):
    if has_perm(cur, user["id"], code):
        return True
    print(f"Permission denied. Ask the admin to grant you: {code}")
    pause()
    return False


def change_own_password(conn, cur, user):
    cur.execute("SELECT password_hash FROM users WHERE user_id = %s", (user["id"],))
    if not check_password(ask_password("Current password:- "), cur.fetchone()[0]):
        print("Current password is incorrect.")
        pause()
        return
    new = ask_new_password("new password")
    cur.execute(
        "UPDATE users SET password_hash = %s WHERE user_id = %s",
        (hash_password(new), user["id"]),
    )
    conn.commit()
    banner("Password changed")
    pause()


# --------------------------------------------------------------------------
# Flights (admin writes; users read if permitted)
# --------------------------------------------------------------------------
def print_flights(rows):
    print(
        f"{'Flight':<8}{'Name':<16}{'Source':<14}"
        f"{'Destination':<14}{'Amount':<9}{'Dep.':<10}{'Arr.':<10}"
    )
    line("-")
    for no, name, src, dest, amount, dep, arr in rows:
        print(
            f"{no:<8}{name:<16}{src:<14}{dest:<14}{amount:<9}"
            f"{str(dep):<10}{str(arr):<10}"
        )
    line("=")


def add_flights(conn, cur):
    while True:
        flight_no = ask_int("Enter Four Digit Flight Number:- ", 1000, 9999)
        name = ask_text("Enter Flight Name:- ", 30)
        source = ask_text("Enter Source:- ", 30)
        destination = ask_text("Enter Destination:- ", 30)
        amount = ask_int("Enter The Amount To Be Paid:- ", 1)
        departure = ask_time("Enter Departure Time (HH:MM):- ")
        arrival = ask_time("Enter Arrival Time (HH:MM):- ")
        try:
            cur.execute(
                "INSERT INTO flight VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (flight_no, name, source, destination, amount, departure, arrival),
            )
            conn.commit()
            banner("Record Entered Successfully")
        except Error as err:
            conn.rollback()
            print(f"Could not add flight: {err}")
        if input("Enter more records (y/n)? ").strip().lower() != "y":
            break


def display_flights(cur):
    cur.execute("SELECT * FROM flight ORDER BY flight_no")
    rows = cur.fetchall()
    print("Total number of rows retrieved:-", len(rows))
    print()
    if rows:
        print_flights(rows)


def search_flight(cur):
    choice = choose(
        "Select The Criteria For Searching",
        ["Search Flight Number", "Search Source / Destination", "Search Flight Name"],
        back_label="Return To The Menu",
    )
    if choice is None:
        return
    if choice == "Search Flight Number":
        number = ask_int("Enter Flight Number To Search:- ")
        cur.execute("SELECT * FROM flight WHERE flight_no = %s", (number,))
    elif choice == "Search Source / Destination":
        place = ask_text("Enter a city:- ")
        like = f"%{place}%"
        cur.execute(
            "SELECT * FROM flight WHERE source LIKE %s OR destination LIKE %s",
            (like, like),
        )
    else:
        name = ask_text("Enter Flight Name To Search:- ")
        cur.execute("SELECT * FROM flight WHERE flight_name LIKE %s", (f"%{name}%",))
    rows = cur.fetchall()
    line("*")
    if rows:
        print(len(rows), "Record(s) Found!")
        line("*")
        print_flights(rows)
    else:
        print("Record Not Found".center(WIDTH))
        line("*")


def edit_flight(conn, cur):
    choice = choose(
        "Edit Flight Details",
        ["Modify Charges", "Modify Source", "Modify Destination", "Delete Flight Record"],
        back_label="Return To The Menu",
    )
    if choice is None:
        return
    try:
        flight_no = ask_int("Enter The Flight Number:- ")
        if choice == "Modify Charges":
            charges = ask_int("Enter The New Charges:- ", 1)
            cur.execute(
                "UPDATE flight SET amount = %s WHERE flight_no = %s",
                (charges, flight_no),
            )
        elif choice == "Modify Source":
            src = ask_text("Enter New Source:- ", 30)
            cur.execute(
                "UPDATE flight SET source = %s WHERE flight_no = %s",
                (src, flight_no),
            )
        elif choice == "Modify Destination":
            dest = ask_text("Enter New Destination:- ", 30)
            cur.execute(
                "UPDATE flight SET destination = %s WHERE flight_no = %s",
                (dest, flight_no),
            )
        else:
            cur.execute("DELETE FROM flight WHERE flight_no = %s", (flight_no,))
        conn.commit()
    except Error as err:
        conn.rollback()
        if err.errno == 1451:  # foreign key: flight has bookings
            print("This flight has bookings, so it cannot be deleted.")
        else:
            print(f"Operation failed: {err}")
        pause()
        return
    banner("Record Modified Successfully" if cur.rowcount else "No flight found")
    pause()


# --------------------------------------------------------------------------
# Payment (simulated: nothing is processed or stored)
# --------------------------------------------------------------------------
def verify_otp():
    otp = random.randint(1000, 9999)
    print("OTP is:-", otp)  # shown on screen because this is a demo
    return ask_int("Enter OTP:- ") == otp


def pay_by_card():
    if choose("Card type", ["Credit Card", "Debit Card"]) is None:
        return None
    ask_digits("Enter Card Number:- ", 12, 19)
    ask_digits("Enter CVV:- ", 3, 4)
    ask_text("Enter Validity Through (MM/YY):- ")
    return verify_otp()


def pay_by_upi():
    if choose("UPI app", ["Phone Pay", "Google Pay", "Paytm", "Bharat Pay"]) is None:
        return None
    ask_text("Enter UPI id:- ")
    ask_digits("Enter UPI pin:- ", 4, 6)
    return True


def pay_by_netbanking():
    if choose("Select your bank", ["BOB", "HDFC", "ICICI", "SBI", "PNB"]) is None:
        return None
    ask_digits("Enter account number:- ", 9, 18)
    ask_text("Enter IFSC code:- ")
    return verify_otp()


def take_payment(amount):
    """Return True (paid), False (failed) or None (user backed out)."""
    print(f"Amount to pay: Rs. {amount}")
    method = choose(
        "Select payment method",
        ["Card Payment", "UPI", "Net Banking"],
        back_label="Exit",
    )
    if method == "Card Payment":
        return pay_by_card()
    if method == "UPI":
        return pay_by_upi()
    if method == "Net Banking":
        return pay_by_netbanking()
    return None


# --------------------------------------------------------------------------
# Bookings
# --------------------------------------------------------------------------
BOOKING_QUERY = (
    "SELECT b.booking_id, u.username, b.p_name, f.flight_no, f.source, "
    "f.destination, f.amount, b.status "
    "FROM booking b "
    "JOIN users u ON u.user_id = b.user_id "
    "JOIN flight f ON f.flight_no = b.flight_no "
)


def print_bookings(rows, show_user):
    banner("Ticket Booking Details")
    if not rows:
        print("No bookings found.")
        return
    user_col = f"{'User':<12}" if show_user else ""
    print(
        f"{'ID':<6}{user_col}{'Passenger':<18}{'Flight':<8}"
        f"{'From':<12}{'To':<12}{'Amount':<8}{'Status':<10}"
    )
    line("-")
    for bid, uname, pname, fno, src, dest, amt, status in rows:
        user_val = f"{uname:<12}" if show_user else ""
        print(
            f"{bid:<6}{user_val}{pname:<18}{fno:<8}"
            f"{src:<12}{dest:<12}{amt:<8}{status:<10}"
        )
    line("=")


def book_ticket(conn, cur, user):
    if not require(cur, user, "BOOK_TICKET"):
        return
    display_flights(cur)
    flight_no = ask_int("Enter the Flight Number to book:- ")
    cur.execute(
        "SELECT source, destination, amount FROM flight WHERE flight_no = %s",
        (flight_no,),
    )
    flight = cur.fetchone()
    if not flight:
        print("No such flight.")
        pause()
        return
    print(f"Route: {flight[0]} -> {flight[1]}")
    passenger = ask_text("Enter Passenger Name:- ", 50)
    paid = take_payment(flight[2])
    if paid is None:
        print("Booking cancelled.")
    elif paid:
        print("Payment Successful")
        try:
            cur.execute(
                "INSERT INTO booking (user_id, flight_no, p_name) VALUES (%s, %s, %s)",
                (user["id"], flight_no, passenger),
            )
            conn.commit()
            banner(f"Ticket Booked Successfully. Booking Id: {cur.lastrowid}")
        except Error as err:
            conn.rollback()
            print(f"Could not save booking: {err}")
    else:
        banner("Payment Failed")
    pause()


def my_bookings(cur, user):
    if not require(cur, user, "VIEW_BOOKINGS"):
        return
    cur.execute(BOOKING_QUERY + "WHERE b.user_id = %s ORDER BY b.booking_id", (user["id"],))
    print_bookings(cur.fetchall(), show_user=False)
    pause()


def cancel_ticket(conn, cur, user):
    if not require(cur, user, "CANCEL_TICKET"):
        return
    cur.execute(
        BOOKING_QUERY + "WHERE b.user_id = %s AND b.status = 'BOOKED' "
        "ORDER BY b.booking_id",
        (user["id"],),
    )
    rows = cur.fetchall()
    print_bookings(rows, show_user=False)
    if not rows:
        pause()
        return
    booking_id = ask_int("Enter The Booking Id To Cancel:- ")
    try:
        cur.execute(
            "UPDATE booking SET status = 'CANCELLED' "
            "WHERE booking_id = %s AND user_id = %s AND status = 'BOOKED'",
            (booking_id, user["id"]),
        )
        conn.commit()
    except Error as err:
        conn.rollback()
        print(f"Could not cancel ticket: {err}")
        pause()
        return
    banner("Ticket Cancelled Successfully" if cur.rowcount else "No such booking")
    pause()


# --------------------------------------------------------------------------
# Admin: users and permissions
# --------------------------------------------------------------------------
def all_bookings(cur):
    cur.execute(BOOKING_QUERY + "ORDER BY b.booking_id")
    print_bookings(cur.fetchall(), show_user=True)
    pause()


def create_user_menu(conn, cur):
    username = ask_text("New user name:- ", 30)
    password = ask_new_password("password for the user")
    try:
        create_user(conn, cur, username, password)
        banner("User created with all permissions (revoke any you don't want)")
    except Error as err:
        conn.rollback()
        print("That user name already exists." if err.errno == 1062 else err)
    pause()


def list_users(cur):
    cur.execute(
        "SELECT u.username, u.role, u.is_active, "
        "COALESCE(GROUP_CONCAT(p.code ORDER BY p.code SEPARATOR ', '), '-') "
        "FROM users u "
        "LEFT JOIN user_permissions up ON up.user_id = u.user_id "
        "LEFT JOIN permissions p ON p.perm_id = up.perm_id "
        "GROUP BY u.user_id, u.username, u.role, u.is_active "
        "ORDER BY u.user_id"
    )
    print(f"{'User':<14}{'Role':<8}{'Active':<8}Permissions")
    line("-")
    for name, role, active, perms in cur.fetchall():
        shown = "(all admin rights)" if role == "admin" else perms
        print(f"{name:<14}{role:<8}{'yes' if active else 'no':<8}{shown}")
    line("=")
    pause()


def pick_user(cur):
    """Ask for a normal user's name; return (user_id, username) or None."""
    name = ask_text("Enter the user name:- ")
    cur.execute(
        "SELECT user_id, username FROM users WHERE username = %s AND role = 'user'",
        (name,),
    )
    row = cur.fetchone()
    if not row:
        print("No such user (admins cannot be changed here).")
        pause()
    return row


def change_permission(conn, cur, grant):
    target = pick_user(cur)
    if not target:
        return
    user_id, name = target
    comparison = "NOT IN" if grant else "IN"
    cur.execute(
        f"SELECT code FROM permissions WHERE perm_id {comparison} "
        "(SELECT perm_id FROM user_permissions WHERE user_id = %s) ORDER BY code",
        (user_id,),
    )
    codes = [row[0] for row in cur.fetchall()]
    if not codes:
        print("Nothing to " + ("grant." if grant else "revoke."))
        pause()
        return
    code = choose(
        f"{'Grant to' if grant else 'Revoke from'} {name}", codes, back_label="Cancel"
    )
    if code is None:
        return
    if grant:
        cur.execute(
            "INSERT INTO user_permissions (user_id, perm_id) "
            "SELECT %s, perm_id FROM permissions WHERE code = %s",
            (user_id, code),
        )
    else:
        cur.execute(
            "DELETE up FROM user_permissions up "
            "JOIN permissions p ON p.perm_id = up.perm_id "
            "WHERE up.user_id = %s AND p.code = %s",
            (user_id, code),
        )
    conn.commit()
    banner(f"{code} {'granted' if grant else 'revoked'} for {name}")
    pause()


def toggle_active(conn, cur):
    target = pick_user(cur)
    if not target:
        return
    user_id, name = target
    cur.execute(
        "UPDATE users SET is_active = NOT is_active WHERE user_id = %s", (user_id,)
    )
    conn.commit()
    cur.execute("SELECT is_active FROM users WHERE user_id = %s", (user_id,))
    state = "activated" if cur.fetchone()[0] else "deactivated"
    banner(f"{name} {state}")
    pause()


# --------------------------------------------------------------------------
# Menus
# --------------------------------------------------------------------------
ADMIN_MENU = """
ADMIN MENU

 1:- Add Flight Details
 2:- Display Flight Details
 3:- Search Flight
 4:- Edit / Delete Flight
 5:- View All Bookings
 6:- Create User
 7:- List Users And Permissions
 8:- Grant Permission
 9:- Revoke Permission
10:- Activate / Deactivate User
11:- Logout
"""

USER_MENU = """
USER MENU

1:- Display Flights
2:- Search Flight
3:- Book Ticket And Payment
4:- Cancel My Ticket
5:- View My Bookings
6:- Change Password
7:- Logout
"""


def admin_session(conn, cur, user):
    while True:
        print(ADMIN_MENU)
        choice = ask_int("Enter your choice (1-11):- ")
        if choice == 1:
            add_flights(conn, cur)
        elif choice == 2:
            display_flights(cur)
            pause()
        elif choice == 3:
            search_flight(cur)
            pause()
        elif choice == 4:
            edit_flight(conn, cur)
        elif choice == 5:
            all_bookings(cur)
        elif choice == 6:
            create_user_menu(conn, cur)
        elif choice == 7:
            list_users(cur)
        elif choice == 8:
            change_permission(conn, cur, grant=True)
        elif choice == 9:
            change_permission(conn, cur, grant=False)
        elif choice == 10:
            toggle_active(conn, cur)
        elif choice == 11:
            return
        else:
            print("Invalid choice, enter a number from 1 to 11.")


def user_session(conn, cur, user):
    while True:
        print(USER_MENU)
        choice = ask_int("Enter your choice (1-7):- ")
        if choice == 1:
            if require(cur, user, "SEARCH_FLIGHT"):
                display_flights(cur)
                pause()
        elif choice == 2:
            if require(cur, user, "SEARCH_FLIGHT"):
                search_flight(cur)
                pause()
        elif choice == 3:
            book_ticket(conn, cur, user)
        elif choice == 4:
            cancel_ticket(conn, cur, user)
        elif choice == 5:
            my_bookings(cur, user)
        elif choice == 6:
            change_own_password(conn, cur, user)
        elif choice == 7:
            return
        else:
            print("Invalid choice, enter a number from 1 to 7.")


def main():
    try:
        conn, cur = connect_db()
    except Error as err:
        sys.exit(
            f"Could not connect to MySQL: {err}\n"
            "Check DB_HOST / DB_USER / DB_PASSWORD (see README.md)."
        )
    try:
        first_run_setup(conn, cur)
        while True:
            banner("Project Topic:- Flight Booking System")
            if choose("Welcome", ["Login"], back_label="Exit") is None:
                print("Thank You")
                print("Developed By:- Shubham Srivastava")
                break
            user = login(cur)
            if user is None:
                print("Login failed.")
                continue
            if user["role"] == "admin":
                admin_session(conn, cur, user)
            else:
                user_session(conn, cur, user)
    except KeyboardInterrupt:
        print("\nExiting.")
    finally:
        cur.close()
        conn.close()


if __name__ == "__main__":
    main()
