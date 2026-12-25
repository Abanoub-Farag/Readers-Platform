# Project Structure

The backend lives in `backend/app/`.

```text
app/
├── domain/          Business entities and rules
├── application/     Use cases and interfaces for external services
├── infrastructure/  Database and external service implementations
├── presentation/    HTTP routes, schemas, and response handling
└── main.py          FastAPI application assembly and lifecycle
```

Group code by feature within each layer where useful. Domain imports no
outer layer. Application imports Domain and defines interfaces implemented
by Infrastructure. Presentation calls Application. Application assembly
connects concrete implementations to their consumers.

Database migrations live in `backend/alembic/`. The migration environment
uses the same settings loader as the application.
