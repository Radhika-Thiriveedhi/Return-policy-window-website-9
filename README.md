# ReturnWindow — Return Policy & Deadline Checker

ReturnWindow is a full-stack Flask & SQLite web application for tracking product purchases, locking seller return-policy terms at purchase time, calculating exact return deadlines, verifying eligibility, storing invoices and product photographs, and managing return claims across **Customer**, **Shop Owner**, and **Administrator** roles.

## Core Features

- **Immutable Policy Snapshots**: When a customer registers a purchase, ReturnWindow snapshots the seller's active policy (`return_days`, calendar vs. business days, inclusive cutoff, timezone, conditions, refund type, and restocking fee). Later edits by the seller only affect future purchases.
- **Deadline Calculation Engine (`services/deadline_service.py`)**:
  - Supports **calendar days** and **business days (Mon–Fri)**
  - Supports **inclusive (`23:59:59`)** and **strict exclusive (`00:00:00`)** cutoffs
  - Evaluates current date and remaining hours in the **seller policy's timezone**
- **Five-Point Eligibility Audit (`services/eligibility_service.py`)**:
  1. Within return window
  2. Policy permits returns (not final sale)
  3. Product condition & packaging/tags match seller requirements (with damaged-on-arrival handling)
  4. Purchase proof (invoice upload or order reference) is available
  5. No duplicate active return request exists
- **Invoices, Photos & Downloadable PDF Packets (`services/invoice_service.py`)**:
  - Role-verified uploads (`invoices/`, `product_photos/`, `return_evidence/`)
  - Generates a downloadable PDF **Return Eligibility Summary** per purchase via ReportLab
- **Three Role Workspaces**:
  - **Customer**: Purchase & deadline tracker, live eligibility audit, return claim submission & cancellation, timeline history, alert preferences
  - **Shop Owner**: Storefront profile, product catalog, versioned return policies, return review queue (Under Review / Approved / Refunded / Rejected)
  - **Admin**: User moderation, shop verification, policy registry audit, platform analytics & CSV ledger export

## Project Structure

```text
ReturnWindow/
├── app.py
├── config.py
├── extensions.py
├── requirements.txt
├── models/
│   ├── user.py
│   ├── shop.py
│   ├── product.py
│   ├── purchase.py
│   ├── return_policy.py
│   ├── return_request.py
│   └── notification.py
├── routes/
│   ├── auth_routes.py
│   ├── customer_routes.py
│   ├── shop_routes.py
│   ├── admin_routes.py
│   └── return_routes.py
├── services/
│   ├── deadline_service.py
│   ├── eligibility_service.py
│   ├── policy_service.py
│   ├── notification_service.py
│   └── invoice_service.py
├── utils/
│   ├── decorators.py
│   ├── validators.py
│   ├── helpers.py
│   └── seed.py
├── templates/
├── static/
├── uploads/
└── tests/
```

## Quick Start

1. Create and activate a virtual environment (recommended), then install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Run the application:
   ```bash
   python app.py
   ```
3. Open `http://127.0.0.1:5000` in your browser. On first launch, `instance/returnwindow.db` is created and populated automatically with realistic demo data.

### Demo Accounts

| Role | Email | Password |
| :--- | :--- | :--- |
| **Customer** | `ananya.sharma@example.com` | `Customer@123` |
| **Shop Owner (SoundCraft)** | `owner@soundcraft.shop` | `ShopOwner@123` |
| **Shop Owner (Nordic Home)** | `owner@nordichome.shop` | `ShopOwner@123` |
| **Administrator** | `admin@returnwindow.app` | `Admin@123` |

## Running Tests

```bash
pytest -v
```
