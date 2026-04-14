# Common Package

This directory is a shared Python package containing common code, models, and utilities used across the various Lambda functions in the application.

## Purpose

The purpose of this package is to promote code reuse and maintain a single source of truth for core components like the database schema.

## Subdirectories & Files

-   **`database.py`**: A crucial module that handles database connections. It is designed to work seamlessly in both a deployed AWS environment (by fetching credentials from Secrets Manager) and during local development (by reading a `DATABASE_URL` from a `.env` file).

-   **`models/`**: This subdirectory defines the entire application database schema using the SQLAlchemy Object-Relational Mapper (ORM).
    -   `base.py`: Contains the declarative base that all models inherit from.
    -   `user.py`: Defines the `User` and `SubscriptionTier` tables and their relationships.
    -   `business.py`: Defines the `Business` and `BusinessMember` tables and their relationships.

-   **`services/`**: This directory is intended to hold the service layer of the application. Service layers encapsulate business logic, separating it from the handler and data access layers (e.g., a `UserService` that handles all operations related to users).
