# ReturnWindow Architecture

## Modular Layers
- **Factory & Security Middleware (`app.py`, `config.py`, `extensions.py`)**: Initializes SQLAlchemy, Flask-Login, CSRFProtect, template helpers, custom error handlers (`403`/`404`/`500`), and HTTP security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, `Cross-Origin-Opener-Policy`).
- **ORM Models & Mixins (`models/`)**: `User`, `Shop`, `Product`, `ReturnPolicy`, `Purchase` (immutable snapshot storage), `ReturnRequest`, `ReturnHistory`, and `Notification`, sharing `TimestampMixin`, `MutableTimestampMixin`, and `ActiveFlagMixin`.
- **Blueprints (`routes/`)**: Public/simulator/uploads (`routes/__init__.py`), `auth`, `customer`, `shop`, `returns`, and `admin`.
- **Domain Services (`services/`)**: Timezone-aware calendar/business day deadline calculation, five-point eligibility audit, XML-safe ReportLab PDF export, policy versioning, and deadline alert synchronization.
- **UI Macros (`templates/_macros.html`)**: Shared `status_badge`, `sidebar_rail`, `timezone_options`, `tracker_window_metrics`, `audit_checks_list`, and `history_timeline`.
