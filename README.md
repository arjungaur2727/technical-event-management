# Technical Event Management System

A Flask-based web application for managing technical event requirements including equipment, stalls, and services. The system supports three user roles: Admin, Vendor, and User (Student).

## Features

### Admin Features
- User and Vendor Management
- Order Management
- Request Management
- Dashboard with Statistics

### Vendor Features
- Product Management (Add, Edit, Delete)
- View Orders
- Product Status Management
- Request Item Management

### User Features
- Browse Products by Vendor
- Shopping Cart
- Order Placement
- Order Status Tracking
- Request New Items

## Installation

1. Clone the repository:
```bash
git clone https://github.com/YOUR_USERNAME/technical-event-management.git
cd technical-event-management
```

2. Install dependencies:
```bash
pip install flask
```

3. Run the application:
```bash
python app.py
```

4. Open your browser and navigate to:
```
http://127.0.0.1:5000
```

## Default Login Credentials

**Admin:**
- Email: `admin@collegefest.com`
- Password: `admin123`

## Project Structure

```
technical-event-management/
├── app.py                 # Main Flask application
├── template/              # HTML templates
│   ├── base.html
│   ├── index.html
│   ├── login.html
│   ├── signup.html
│   ├── admin_dashboard.html
│   ├── vendor_dashboard.html
│   ├── user_portal.html
│   └── ...
├── event_mgmt.db         # SQLite database (created automatically)
└── README.md
```

## Technologies Used

- **Backend:** Flask (Python)
- **Database:** SQLite
- **Frontend:** HTML, CSS, Jinja2 Templates

## Database Schema

- `users` - Stores admin, vendor, and user accounts
- `products` - Stores vendor products
- `cart_items` - Stores user cart items
- `orders` - Stores order information
- `order_items` - Stores items within each order
- `item_requests` - Stores user item requests

## Development

The application runs in debug mode by default. For production deployment, use a production WSGI server like Gunicorn or uWSGI.

## License

This project is open source and available for educational purposes.

## Author

Created for Technical Event Management

