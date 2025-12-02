# ADK-FinancialAgent

A personal finance assistant agent designed to help couples manage their expenses and balances.

## Prerequisites

- Python 3.8+
- PostgreSQL

## Installation

1.  **Clone the repository:**

    ```bash
    git clone <repository_url>
    cd ADK-FinancialAgent
    ```

2.  **Set up a virtual environment:**

    ```bash
    python -m venv .venv
    source .venv/bin/activate  # On Windows: .venv\Scripts\activate
    ```

3.  **Install dependencies:**

    ```bash
    pip install -r requirements.txt
    ```

## Configuration

1.  **Environment Variables:**

    Copy the example environment file to create your local configuration:

    ```bash
    cp .env.example .env
    ```

2.  **Edit `.env`:**

    Open the `.env` file and update the `DATABASE_URL` with your PostgreSQL credentials and database name. You will also need to add your `GOOGLE_API_KEY`.

    ```ini
    DATABASE_URL=postgresql://user:password@localhost:5432/personal_assistant
    GOOGLE_API_KEY=your_api_key_here
    ```

## Database Setup

Before running the application, you need to set up the database schema using Alembic.

1.  **Create the Database:**

    Ensure you have created the database specified in your `DATABASE_URL` (e.g., `personal_assistant`) in PostgreSQL.

    ```sql
    CREATE DATABASE personal_assistant;
    ```

1.1 **First time setup:**
    You will need to run the following commands only once:

    ```bash
    alembic init alembic
    ```

    ```bash
    alembic revision --autogenerate -m "Create initial tables for models"
    ```

    ```bash
    alembic upgrade head
    ```

2.  **Run Migrations:**

    Apply the Alembic migrations to create the necessary tables and apply any pending migrations.

    ```bash
    alembic upgrade head
    ```

## Running the Application

Once the database is set up, you can run the main application.

```bash
python main.py
```

This will start the `CouplesFinanceOrchestrator` and seed the database with initial users if they don't exist.
