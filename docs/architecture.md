# Architecture

## Pattern
Clean Architecture

## Layers

### Domain
Contains business entities and rules.

### Application
Contains use cases and application logic.

### Infrastructure
Contains database implementations,
external services and integrations.

### Presentation
Contains HTTP routes, request schemas
and response handling.

## Dependency Rules
- Domain must not depend on other layers.
- Application depends on Domain.
- Infrastructure implements application
  interfaces.
- Presentation calls application use cases.