# Flight Booking System

A console-based flight booking system built with **Python** and **MySQL**. It has separate **admin** and **user** logins, an admin-controlled permission system, hashed passwords, and bookings linked to flights and users through foreign keys.

## Features

- **Role-based login:** one login screen; the account's role decides whether you see the admin menu or the user menu.
- **Admin controls:**
  - Add, display, search, edit (charges, source, destination) and delete flights
  - View all bookings
  - Create users, list users with their permissions
  - Grant or revoke permissions per user
  - Activate or deactivate accounts
- **Permission system:** users can only do what the admin has granted: `SEARCH_FLIGHT`, `BOOK_TICKET`, `CANCEL_TICKET`, `VIEW_BOOKINGS`.
- **Private data:** a user can only see and cancel their own bookings.
- **Secure passwords:** salted PBKDF2-SHA256 hashes (standard library `hashlib`), never stored as plain text. Input is masked with `*`.
- **Data integrity:** foreign keys link `booking` to `users` and `flight`. A flight that has bookings cannot be deleted.
- **Simulated payment:** card, UPI and net banking flows with OTP check. Nothing is processed or stored.
- **Auto setup:** the database and all tables are created on first run.

## Tech stack

| Part | Details |
|------|---------|
| Language | Python 3.8+ |
| Database | MySQL 8.0+ |
| Library | `mysql-connector-python` |

## Setup

1. Clone the repository:

   ```bash
   git clone https://github.com/TechShubh450/flight-booking-system.git
   cd flight-booking-system
   ```

2. Install the MySQL connector:

   ```bash
   pip install mysql-connector-python
   ```

3. Make sure MySQL is running, then set your configuration (all optional):

   | Variable | Default | Purpose |
   |----------|---------|---------|
   | `DB_HOST` | `localhost` | MySQL host |
   | `DB_USER` | `root` | MySQL user |
   | `DB_PASSWORD` | *(asked at start)* | MySQL password |
   | `DB_NAME` | `airlines` | Database name (created if missing) |

   PowerShell:

   ```powershell
   $env:DB_PASSWORD="your_mysql_password"
   ```

   Linux / macOS:

   ```bash
   export DB_PASSWORD="your_mysql_password"
   ```

4. Run it:

   ```bash
   python flight_booking_project.py
   ```

> Use a real terminal (PowerShell, Command Prompt, VS Code terminal). In IDLE the password is not masked.

## First run

On the first run there are no accounts, so the program asks you to **create the admin account**. After that:

1. Log in as the admin.
2. Add some flights (option 1).
3. Create users (option 6). New users start with all four permissions.
4. Use options 8 and 9 to grant or revoke permissions.

Users log in from the same Login screen and get the user menu automatically. Only the admin can create user accounts.

## Screenshots

**Login and admin menu**

![Login and admin menu](screenshots/login-admin-menu.jpeg)

**Users and their permissions (admin)**

![User list](screenshots/user-list.jpeg)

**Booking a ticket (user)**

![Booking](screenshots/booking.jpeg)

**Permission denied after the admin revokes `BOOK_TICKET`**

![Permission denied](screenshots/permission-denied.jpeg)

*Screenshots use dummy accounts and placeholder data.*

## Database schema

| Table | Purpose | Key columns |
|-------|---------|-------------|
| `users` | Accounts | `user_id` (PK), `username` (unique), `password_hash`, `role` (`admin`/`user`), `is_active` |
| `permissions` | Available permissions | `perm_id` (PK), `code` (unique) |
| `user_permissions` | Which user has which permission | `user_id` (FK), `perm_id` (FK) |
| `flight` | Flights | `flight_no` (PK), `flight_name`, `source`, `destination`, `amount`, `departure`, `arrival` |
| `booking` | Tickets | `booking_id` (PK), `user_id` (FK), `flight_no` (FK), `p_name`, `status` (`BOOKED`/`CANCELLED`), `booked_on` |

If an older version's `booking` table is found, it is renamed to `booking_old` so no data is lost.

## Menus

**Admin:** add flight · display flights · search flight · edit/delete flight · view all bookings · create user · list users and permissions · grant permission · revoke permission · activate/deactivate user · logout

**User:** display flights · search flight · book ticket and payment · cancel my ticket · view my bookings · change password · logout

Each user action is checked against the permissions the admin has granted.

## Limitations and future scope

- There is no admin "reset password" option yet.
- The protection is inside the application; anyone with MySQL credentials can read the database directly. A production version would use a web or API layer with separate database accounts.
- Booking has no date, seat selection or passenger count.
- Payment is simulated only.

## License

Released under the [MIT License](LICENSE).

## Author

**Shubham Srivastava**, BCA (AI & ML), University of Lucknow
[GitHub](https://github.com/TechShubh450)
