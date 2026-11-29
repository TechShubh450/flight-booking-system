# Flight Booking System

A console-based flight booking application written in **Python** with a **MySQL** backend.

## Features

- Admin login (3 attempts) with masked (`*`) password typing
- Add, display, search, edit and delete flights
- Book a ticket with a simulated payment (card, UPI, net banking)
- Cancel a ticket and view all booked tickets
- Parameterised SQL queries and input validation

> **Note:** Payments are simulated for demonstration. No real payment is processed and no card/UPI/bank details are stored.

## Requirements

| Requirement                | Version | How to get it                              |
|----------------------------|---------|--------------------------------------------|
| Python                     | 3.8+    | [python.org](https://www.python.org)       |
| MySQL Server (SQL)         | 8.0+    | [mysql.com](https://dev.mysql.com/downloads/) |
| Python-MySQL connector     | 8.0+    | `pip install -r requirements.txt`          |

## Configuration

Settings can be given as environment variables, so no passwords live in the code.

| Variable         | Default     | Description                  |
|------------------|-------------|------------------------------|
| `DB_HOST`        | `localhost` | MySQL host                   |
| `DB_USER`        | `root`      | MySQL user                   |
| `DB_PASSWORD`    | *(asked at start)* | MySQL password (optional; if not set, the program asks) |
| `DB_NAME`        | `airlines`  | Database name (auto-created) |
| `ADMIN_USER`     | *(asked at start)* | App login user name (optional)  |
| `ADMIN_PASSWORD` | *(asked at start)* | App login password (optional)   |

**Easiest way:** just run `python flight_booking_project.py` (or press F5 in IDLE). If no app login is set, the program asks you to create a user name and password for that session, then asks for your MySQL password. Nothing is saved to disk.

**Optional:** set the login beforehand so you are not asked each time (it is never stored in the code):

Windows (PowerShell):

```powershell
$env:ADMIN_USER="your_username"
$env:ADMIN_PASSWORD="your_password"
python flight_booking_project.py
```

Linux / macOS:

```bash
export ADMIN_USER="your_username"
export ADMIN_PASSWORD="your_password"
python flight_booking_project.py
```

You can also set `DB_PASSWORD` the same way to skip the MySQL password prompt.

> **Note:** While you type a password, each character is shown as `*`. This works in a real terminal such as PowerShell, Command Prompt or the VS Code terminal (run `python flight_booking_project.py`). In IDLE, typing cannot be masked, so the text stays visible and a warning is shown.

The database and both tables (`flight`, `booking`) are created automatically on first run.

## Database schema

**flight**: `flight_no` (PK), `flight_name`, `source`, `destination`, `amount`, `departure`, `arrival`

**booking**: `booking_id` (PK), `p_name`, `source`, `destination`

## Authors

Shubham Srivastava
