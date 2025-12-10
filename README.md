# Wash-E Backend API

Flask-based REST API for the Wash-E laundry booking system.

## Features

- **JWT Authentication** - Secure token-based authentication
- **User Management** - Registration, login, and session handling
- **Booking System** - Create, read, update, and delete laundry bookings
- **Admin Panel** - Administrative controls for managing all bookings
- **Real-time Updates** - Polling-based updates for booking status changes
- **SQLite/PostgreSQL** - Flexible database support

## Tech Stack

- **Flask** - Web framework
- **Flask-SQLAlchemy** - ORM for database operations
- **Flask-JWT-Extended** - JWT authentication
- **Flask-CORS** - Cross-origin resource sharing
- **SQLite** - Default database (easily switchable to PostgreSQL)

## Installation

### Prerequisites

- Python 3.8 or higher
- pip (Python package manager)

### Setup Steps

1. **Navigate to backend directory:**
   ```bash
   cd backend
   ```

2. **Create virtual environment (recommended):**
   ```bash
   python -m venv venv
   ```

3. **Activate virtual environment:**
   - On Windows:
     ```bash
     venv\Scripts\activate
     ```
   - On macOS/Linux:
     ```bash
     source venv/bin/activate
     ```

4. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

5. **Configure environment variables (optional):**
   ```bash
   cp .env.example .env
   # Edit .env file with your configuration
   ```

6. **Run the server:**
   ```bash
   python app.py
   ```

The API will be available at `http://localhost:5000`

## API Endpoints

### Health Check
- `GET /api/health` - Check if API is running

### Authentication
- `POST /api/auth/register` - Register new user
- `POST /api/auth/login` - Login with email/password
- `POST /api/auth/guest` - Login as guest
- `GET /api/auth/me` - Get current user (requires auth)

### Bookings (User)
- `GET /api/bookings` - Get user's bookings (requires auth)
- `POST /api/bookings` - Create new booking (requires auth)
- `DELETE /api/bookings/:id` - Delete booking (requires auth)
- `GET /api/bookings/availability` - Check slot availability (requires auth)
- `GET /api/bookings/slots` - Get all booked slots (requires auth)

### Admin
- `GET /api/admin/bookings` - Get all bookings (requires admin)
- `PATCH /api/admin/bookings/:id/status` - Update booking status (requires admin)
- `PATCH /api/admin/bookings/:id/comment` - Update admin comment (requires admin)
- `DELETE /api/admin/bookings/:id` - Delete any booking (requires admin)
- `GET /api/admin/stats` - Get booking statistics (requires admin)

## Default Admin Account

- **Email:** `a.admin@aui.ma`
- **Password:** `administrator`

This account is automatically created when the server first starts.

## Database

The default configuration uses SQLite with a database file `washe.db` in the backend directory.

To use PostgreSQL, update the `DATABASE_URL` in your `.env` file:
```
DATABASE_URL=postgresql://username:password@localhost:5432/washe_db
```

## Environment Variables

Create a `.env` file in the backend directory with the following variables:

```env
SECRET_KEY=your-secret-key-here
JWT_SECRET_KEY=your-jwt-secret-key-here
DATABASE_URL=sqlite:///washe.db
FLASK_ENV=development
FLASK_DEBUG=1
```

## Development

The server runs in debug mode by default, which provides:
- Auto-reload on code changes
- Detailed error messages
- Interactive debugger

For production deployment, set `FLASK_DEBUG=0` and use a production WSGI server like Gunicorn.

## Testing API

You can test the API using tools like:
- Postman
- curl
- Thunder Client (VS Code extension)
- Browser (for GET requests)

Example curl request:
```bash
# Health check
curl http://localhost:5000/api/health

# Login
curl -X POST http://localhost:5000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"user@aui.ma","password":"password123"}'
```

## Troubleshooting

### Port already in use
If port 5000 is already in use, you can change it in `app.py`:
```python
app.run(debug=True, host='0.0.0.0', port=5001)  # Use different port
```

### Database errors
Delete the `washe.db` file and restart the server to recreate the database:
```bash
rm washe.db
python app.py
```

### CORS errors
The backend is configured to accept requests from any origin during development. For production, update the CORS configuration in `app.py`.

## License

This project is part of the Wash-E Software Engineering Project at Al Akhawayn University.
