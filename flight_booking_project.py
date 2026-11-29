"""
Flight Booking System
=====================
A console-based flight booking application built with Python and MySQL.

Features
--------
* Admin login (3 attempts)
* Add / display / search / edit / delete flights
* Book a ticket with a simulated payment (card, UPI, net banking)
* Cancel a ticket and view all booked tickets

Developed by: Shubham Srivastava

Configuration is read from environment variables (see README.md):
    DB_HOST, DB_USER, DB_PASSWORD, DB_NAME, ADMIN_USER, ADMIN_PASSWORD
"""

import os
import random
import sys
from datetime import datetime
from getpass import getpass

try:
    import mysql.connector
    from mysql.connector import Error
except ImportError:
    sys.exit(
        "The 'mysql-connector-python' package is not installed.\n"
        "Install it with:  pip install mysql-connector-python"
    )

# --------------------------------------------------------------------------
# Configuration (no secrets are hard-coded; set them as environment variables)
# --------------------------------------------------------------------------
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_USER = os.getenv("DB_USER", "root")
# If DB_PASSWORD is not set, the program asks for it when it starts.
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_NAME = os.getenv("DB_NAME", "airlines")

# App login. Optionally set these as environment variables on your own
# computer. If they are not set, the program asks you to create a login
# when it starts. Nothing is stored in the code or on disk.
ADMIN_USER = os.getenv("ADMIN_USER")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD")

MAX_LOGIN_ATTEMPTS = 3
WIDTH = 80


# --------------------------------------------------------------------------
# Small console helpers
# --------------------------------------------------------------------------
def line(char="-"):
    print(char * WIDTH)


def banner(text):
    line("*")
    print(text.center(WIDTH))
    line("*")


def pause():
    input("Press <Enter> to continue ")


def ask_int(prompt):
    """Keep asking until the user enters a whole number."""
    while True:
        try:
            return int(input(prompt).strip())
        except ValueError:
            print("Please enter a valid number.")


def ask_text(prompt):
    """Keep asking until the user enters a non-empty string."""
    while True:
        value = input(prompt).strip()
        if value:
            return value
        print("This field cannot be empty.")


def ask_digits(prompt, min_len, max_len):
    """Keep asking until the user enters only digits of an allowed length."""
    while True:
        value = input(prompt).strip()
        if value.isdigit() and min_len <= len(value) <= max_len:
            return value
        print(f"Enter {min_len}-{max_len} digits only.")


def ask_password(prompt):
    """
    Read a password and show '*' for every character typed.

    Works in a real terminal (PowerShell, Command Prompt, VS Code terminal,
    Linux/macOS). In IDLE (or when input is piped) it is not possible to mask
    typing, so it falls back to getpass().
    """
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
            if ch == "\x03":  # Ctrl+C
                raise KeyboardInterrupt
            if ch in ("\x00", "\xe0"):  # arrow / function key: ignore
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
        old_settings = termios.tcgetattr(fd)
        try:
            tty.setcbreak(fd)
            while True:
                ch = sys.stdin.read(1)
                if ch in ("\r", "\n", ""):
                    break
                if ch == "\x03":  # Ctrl+C
                    raise KeyboardInterrupt
                if ch in ("\x7f", "\b"):
                    if chars:
                        chars.pop()
                        print("\b \b", end="", flush=True)
                else:
                    chars.append(ch)
                    print("*", end="", flush=True)
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)

    print()
    return "".join(chars)


def ask_time(prompt):
    """Ask for a time in HH:MM (24-hour) format and return 'HH:MM:SS'."""
    while True:
        value = input(prompt).strip()
        try:
            return datetime.strptime(value, "%H:%M").strftime("%H:%M:%S")
        except ValueError:
            print("Use 24-hour HH:MM format, e.g. 14:30")


def choose(title, options, back_label="Go back"):
    """
    Show a numbered menu and return the chosen option (str),
    or None if the user picks the 'back' entry.
    """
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
# Database setup
# --------------------------------------------------------------------------
def connect_db():
    password = DB_PASSWORD
    if password is None:
        password = ask_password(f"Enter MySQL password for user '{DB_USER}': ")
    connection = mysql.connector.connect(
        host=DB_HOST, user=DB_USER, password=password, charset="utf8"
    )
    cursor = connection.cursor()
    cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{DB_NAME}`")
    cursor.execute(f"USE `{DB_NAME}`")
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS flight (
            flight_no    INT PRIMARY KEY,
            flight_name  VARCHAR(20),
            source       VARCHAR(20),
            destination  VARCHAR(20),
            amount       INT,
            departure    TIME,
            arrival      TIME
        )
        """
    )
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS booking (
            booking_id   INT PRIMARY KEY,
            p_name       VARCHAR(20),
            source       VARCHAR(20),
            destination  VARCHAR(20)
        )
        """
    )
    connection.commit()
    return connection, cursor


# --------------------------------------------------------------------------
# Login
# --------------------------------------------------------------------------
def login():
    banner("Project Topic:- Flight Booking System")
    for remaining in range(MAX_LOGIN_ATTEMPTS - 1, -1, -1):
        username = input("Enter user name:- ").strip()
        password = ask_password("Enter password:- ")
        if username == ADMIN_USER and password == ADMIN_PASSWORD:
            line("=")
            print("ACCESS GRANTED".center(WIDTH))
            line("=")
            return True
        print(f"Incorrect user name or password. Chances left: {remaining}")
    return False


# --------------------------------------------------------------------------
# Flight operations
# --------------------------------------------------------------------------
def print_flights(rows):
    header = (
        f"{'Flight':<8}{'Name':<16}{'Source':<14}"
        f"{'Destination':<14}{'Amount':<9}{'Dep.':<10}{'Arr.':<10}"
    )
    print(header)
    line("-")
    for no, name, src, dest, amount, dep, arr in rows:
        print(
            f"{no:<8}{name:<16}{src:<14}{dest:<14}{amount:<9}"
            f"{str(dep):<10}{str(arr):<10}"
        )
    line("=")


def add_flights(conn, cur):
    while True:
        flight_no = ask_int("Enter Four Digit Flight Number:- ")
        name = ask_text("Enter Flight Name:- ")
        source = ask_text("Enter Source:- ")
        destination = ask_text("Enter The Flight Destination:- ")
        amount = ask_int("Enter The Amount To Be Paid:- ")
        departure = ask_time("Enter The Departure Time (HH:MM):- ")
        arrival = ask_time("Enter The Arrival Time (HH:MM):- ")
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
        if input("Do you want to enter more records (y/n)? ").strip().lower() != "y":
            break


def display_flights(cur):
    cur.execute("SELECT * FROM flight")
    rows = cur.fetchall()
    print("Total number of rows retrieved:-", len(rows))
    print()
    if rows:
        print_flights(rows)


def search_flight(cur):
    while True:
        choice = choose(
            "Select The Criteria For Searching",
            ["Search Flight Number", "Search Flight Name"],
            back_label="Return To The Main Menu",
        )
        if choice is None:
            return
        if choice == "Search Flight Number":
            number = ask_int("Enter Flight Number To Search:- ")
            cur.execute("SELECT * FROM flight WHERE flight_no = %s", (number,))
        else:
            name = ask_text("Enter Flight Name To Search:- ")
            cur.execute(
                "SELECT * FROM flight WHERE flight_name LIKE %s", (f"%{name}%",)
            )
        rows = cur.fetchall()
        line("*")
        if rows:
            print(len(rows), "Record(s) Found!")
            line("*")
            print_flights(rows)
        else:
            print("Record Not Found".center(WIDTH))
            line("*")
        pause()
        return


def edit_flight(conn, cur):
    banner("Project Topic:- Flight Booking System")
    choice = choose(
        "Edit Flight Details",
        ["Modify Charges", "Modify Destination", "Delete Flight Record"],
        back_label="Return To The Main Menu",
    )
    if choice is None:
        return

    try:
        if choice == "Modify Charges":
            flight_no = ask_int("Enter The Flight Number To Modify:- ")
            charges = ask_int("Enter The Modified Charges:- ")
            cur.execute(
                "UPDATE flight SET amount = %s WHERE flight_no = %s",
                (charges, flight_no),
            )
        elif choice == "Modify Destination":
            flight_no = ask_int("Enter The Flight Number To Modify:- ")
            destination = ask_text("Enter Modified Destination:- ")
            cur.execute(
                "UPDATE flight SET destination = %s WHERE flight_no = %s",
                (destination, flight_no),
            )
        else:
            flight_no = ask_int("Enter The Flight Number To Be Deleted:- ")
            cur.execute("DELETE FROM flight WHERE flight_no = %s", (flight_no,))
        conn.commit()
    except Error as err:
        conn.rollback()
        print(f"Operation failed: {err}")
        pause()
        return

    if cur.rowcount:
        banner("Record Modified Successfully")
    else:
        banner("No flight found with that number")
    pause()


# --------------------------------------------------------------------------
# Payment (simulated - no real payment is processed and nothing is stored)
# --------------------------------------------------------------------------
def verify_otp():
    otp = random.randint(1000, 9999)
    print("OTP is:-", otp)  # shown on screen because this is a demo
    return ask_int("Enter OTP:- ") == otp


def pay_by_card():
    kind = choose("Card type", ["Credit Card", "Debit Card"])
    if kind is None:
        return None
    ask_digits("Enter Card Number:- ", 12, 19)
    ask_digits("Enter CVV:- ", 3, 4)
    ask_text("Enter Validity Through (MM/YY):- ")
    return verify_otp()


def pay_by_upi():
    app = choose("UPI app", ["Phone Pay", "Google Pay", "Paytm", "Bharat Pay"])
    if app is None:
        return None
    ask_text("Enter UPI id:- ")
    ask_digits("Enter UPI pin:- ", 4, 6)
    return True


def pay_by_netbanking():
    bank = choose("Select your bank", ["BOB", "HDFC", "ICICI", "SBI", "PNB"])
    if bank is None:
        return None
    ask_digits("Enter account number:- ", 9, 18)
    ask_text("Enter IFSC code:- ")
    return verify_otp()


def take_payment():
    """Return True (paid), False (failed) or None (user backed out)."""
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
# Booking operations
# --------------------------------------------------------------------------
def book_ticket(conn, cur):
    booking_id = ask_int("Enter Booking Id:- ")
    cur.execute("SELECT 1 FROM booking WHERE booking_id = %s", (booking_id,))
    if cur.fetchone():
        print("That Booking Id already exists. Please use a different one.")
        pause()
        return

    passenger = ask_text("Enter Passenger Name:- ")
    source = ask_text("Enter Source:- ")
    destination = ask_text("Enter Destination:- ")

    paid = take_payment()
    if paid is None:
        print("Booking cancelled.")
    elif paid:
        print("Payment Successful")
        try:
            cur.execute(
                "INSERT INTO booking VALUES (%s, %s, %s, %s)",
                (booking_id, passenger, source, destination),
            )
            conn.commit()
            banner("Ticket Booked Successfully")
        except Error as err:
            conn.rollback()
            print(f"Could not save booking: {err}")
    else:
        banner("Payment Failed")
    pause()


def print_bookings(rows):
    banner("Ticket Booking Details")
    if not rows:
        print("No bookings found.")
        return
    print(f"{'Booking Id':<12}{'Passenger':<22}{'Source':<16}{'Destination':<16}")
    line("-")
    for booking_id, name, source, destination in rows:
        print(f"{booking_id:<12}{name:<22}{source:<16}{destination:<16}")
    line("=")


def cancel_ticket(conn, cur):
    cur.execute("SELECT * FROM booking")
    rows = cur.fetchall()
    print_bookings(rows)
    if not rows:
        pause()
        return

    booking_id = ask_int("Enter The Booking Id Of The Ticket To Be Cancelled:- ")
    try:
        cur.execute("DELETE FROM booking WHERE booking_id = %s", (booking_id,))
        conn.commit()
    except Error as err:
        conn.rollback()
        print(f"Could not cancel ticket: {err}")
        pause()
        return

    if cur.rowcount:
        banner("Ticket Cancelled Successfully")
    else:
        banner("No booking found with that Id")
    pause()


def view_bookings(cur):
    cur.execute("SELECT * FROM booking")
    print_bookings(cur.fetchall())
    pause()


# --------------------------------------------------------------------------
# Main menu
# --------------------------------------------------------------------------
MENU = """
MENU

Following procedures could be used:-

1:- Add Flight Details
2:- Display Flight Details
3:- Search Flight
4:- Edit Flight Details
5:- Book Flight Ticket And Payment
6:- Cancel Ticket
7:- View All Booked Tickets
8:- Exit
"""


def setup_login():
    """
    Use ADMIN_USER / ADMIN_PASSWORD from the environment if they are set.
    Otherwise (e.g. when running from IDLE) ask the user to create a login
    for this session. Nothing is saved to disk.
    """
    global ADMIN_USER, ADMIN_PASSWORD
    if ADMIN_USER and ADMIN_PASSWORD:
        return

    banner("First-time setup: create a login for this session")
    print("(To skip this step, set ADMIN_USER and ADMIN_PASSWORD - see README.)")
    ADMIN_USER = ask_text("Create a user name:- ")
    while True:
        password = ask_password("Create a password:- ")
        if not password:
            print("Password cannot be empty.")
        elif password != ask_password("Confirm password:- "):
            print("Passwords did not match, try again.")
        else:
            ADMIN_PASSWORD = password
            break


def main():
    setup_login()
    try:
        conn, cur = connect_db()
    except Error as err:
        sys.exit(
            f"Could not connect to MySQL: {err}\n"
            "Check DB_HOST / DB_USER / DB_PASSWORD (see README.md)."
        )

    try:
        if not login():
            print("Too many failed attempts. Exiting.")
            return

        while True:
            print(MENU)
            choice = ask_int("Enter your choice as (1-8):- ")
            if choice == 1:
                add_flights(conn, cur)
            elif choice == 2:
                display_flights(cur)
                pause()
            elif choice == 3:
                search_flight(cur)
            elif choice == 4:
                edit_flight(conn, cur)
            elif choice == 5:
                book_ticket(conn, cur)
            elif choice == 6:
                cancel_ticket(conn, cur)
            elif choice == 7:
                view_bookings(cur)
            elif choice == 8:
                print("Thank You")
                print("Developed By:- Shubham Srivastava")
                break
            else:
                print("Invalid choice, enter a number from 1 to 8.")
    finally:
        cur.close()
        conn.close()


if __name__ == "__main__":
    main()
