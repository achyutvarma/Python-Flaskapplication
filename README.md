# Flask Task Manager

A lightweight task and ticket management web application built with Flask, SQLAlchemy, and SQLite.

## 🚀 Features

- Create tickets with **auto-generated ticket numbers**
- Assign tickets to users, track statuses (New, In Progress, On Hold, Closed)
- Add comments/logs to tickets via a detailed view
- Create tasks associated with **open tickets**, tracking:
  - Description
  - Time spent
  - Tool used
  - Assignment and status
- Modern UI using Bootstrap for responsive, clean layouts

## 🧭 Project Structure

```
flask-taskmanager/
├── app.py                 # Main Flask app with routes and models
├── dashboard.db           # SQLite database
├── templates/             # Jinja templates
│   ├── login.html
│   ├── dashboard.html
│   ├── tickets.html
│   ├── create_ticket.html
│   ├── ticket_detail.html
│   ├── tasks.html
│   └── create_task.html
├── static/
│   ├── css/
│   └── js/
└── README.md
```



## 🛠️ Getting Started

### Prerequisites

- Python 3.8+
- `pip` package manager

### Installation

```bash
git clone https://github.com/achyutvarma/flask-taskmanager.git
cd flask-taskmanager
python -m venv venv
source venv/bin/activate        # On Windows use: venv\Scripts\activate
pip install Flask Flask-SQLAlchemy Flask-Migrate

# Run the Application
python app.py

Access at http://127.0.0.1:5000/ and log in with default credentials:
admin / admin123
```

###

# Login
<img width="943" height="470" alt="image" src="https://github.com/user-attachments/assets/418918b8-dce4-475c-aac4-1773e63c51d7" />

# Dahboard

<img width="947" height="449" alt="image" src="https://github.com/user-attachments/assets/3fed4cf9-a3c0-4500-8808-8be830e0e604" />


# Core Models
- User: holds username, password, full name.
- Ticket: tracks tickets with ticket_no, title, description, status, assigned user, comments.
- Comment: linked to tickets — logged by users when updating tickets.
- Task: associated with open tickets, capturing time spent, tool, description, status.

# Usage Flow
- Sign in as a user.
- Navigate to /tickets to see all tickets.
- Create a new ticket via /create_ticket, then view ticket details.
- In the Ticket Detail page:
- Change status or assignee.
- Use the Add Comment section to log notes.
  # Create user
  <img width="1901" height="890" alt="image" src="https://github.com/user-attachments/assets/e006bc17-9eab-44f0-b801-9529ca0584e2" />


  # After creating the users
    <img width="1895" height="942" alt="image" src="https://github.com/user-attachments/assets/17df10b3-ad3d-4c67-b36b-e85ae17625b8" />

  # Tickets(/tickets)
   <img width="946" height="470" alt="image" src="https://github.com/user-attachments/assets/fe5ffb43-e9a6-4d5c-afad-196b0772f9d5" />


  # Create tickets
  <img width="1897" height="943" alt="image" src="https://github.com/user-attachments/assets/031e3980-1557-4fa2-a766-3231c0770e7c" />


  # View ticket
 <img width="1909" height="959" alt="image" src="https://github.com/user-attachments/assets/70f93676-9aa6-4f84-98f8-6b771630c4c7" />


- Go to /tasks/add to create a new task:
  - Select from tickets with statuses other than Closed.
  - Provide description, time spent, tool used, etc.
- Review all tasks on the main /tasks page.

  # Tasks
  <img width="1906" height="950" alt="image" src="https://github.com/user-attachments/assets/9052397a-7ef7-4847-a6bd-558ff3fdebbe" />


  # Create tasks
 <img width="1893" height="939" alt="image" src="https://github.com/user-attachments/assets/6aacb916-e7b5-4750-ac59-26647e8bc8e6" />


  # View/Edit
  <img width="1867" height="938" alt="image" src="https://github.com/user-attachments/assets/2243f437-1b72-4164-8ab5-700388ae41e6" />



# Development Notes
- Use Flask-Migrate to handle schema changes going forward.
- For production, consider using PostgreSQL or MySQL instead of SQLite.
- Expandable features: user permissions, file attachments preview, email notifications, API endpoints.





