# Car Wash Booking Platform

A booking and operations system for car wash sites: customers book a wash online, site staff run the day from a panel, and the system guarantees that a site never takes more cars than it has bays.

> **Status:** MVP in progress (December 2026). Backend: Django REST Framework. Frontend: React + TypeScript.

---

## 1. The problem

Car wash sites that take bookings by phone, chat or walk-in have no single source of truth for their capacity. The result is double bookings: two customers arrive for the same slot, one of them waits, and the site loses trust and money.

This platform solves that by:

- Letting customers book online against **real availability**, computed from each site's bays, opening hours and service durations.
- Giving site staff a **daily panel** to register walk-ins, start and finish services, and record cash payments.
- Giving the business admin control over **sites, services, prices, users and permissions**.

The long-term vision is a marketplace where customers can also book **at-home (mobile) washes**, and independent washers can sign up to provide them. The data model is designed so that this can be added without a rewrite.

---

## 2. Users and roles

| Role | Who | Can do |
| --- | --- | --- |
| **Customer** | Person booking a wash | Sign up / log in, see availability, create bookings, see booking history, cancel own bookings (≥ 2 h before start) |
| **Site staff** | Employee at a car wash site | See the site's bookings, create bookings for walk-in customers, check customers in (*Arrived*), move bookings to *In progress* and *Completed*, record on-site payments, request a cancellation (needs admin approval) |
| **Admin** | Business owner / manager | Manage sites (address, bays, opening hours), services (price, duration, description), users and roles; approve or reject staff cancellation requests; cancel or reschedule any booking |

---

## 3. Main flow

1. The customer logs in (or signs up).
2. They pick a **site** and a **service** (MVP: on-site services only).
3. The system shows the **available start times** for the chosen day.
4. The customer picks a time and chooses how to pay: **on site** (cash or card) — online payment comes after the MVP.
5. The booking is created as **Confirmed** and a **confirmation email** is sent.
6. At the site, staff move the booking to **In progress** when the car enters a bay, and to **Completed** when it leaves.
7. Customers can see their history and cancel upcoming bookings from *My bookings*.

---

## 4. Business rules

### Capacity

- Each site has a configurable number of **bays**.
- Each booking occupies **one bay** for `service duration + 15 min buffer`.
- A new booking is accepted only if, for its whole time range, the number of overlapping active bookings (*Confirmed* or *In progress*) at that site is **lower than the number of bays**.
- Bookings are only allowed inside the site's **opening hours**.
- Customers are warned that the actual duration **may vary** with the condition of the car.

### Arrival and check-in

- When the customer arrives, site staff **check them in**: the booking moves to *Arrived* (waiting for a bay) and the arrival time is saved.
- Customers have a **±10 min** arrival window. If check-in happens **more than 10 min after the start time**, the customer is told they may have to wait for a free bay.
- A checked-in customer is never cancelled automatically, even if no bay is free yet.

### Cancellations

There are four ways a booking gets cancelled. Each one is saved with its reason.

| Who | Rule | Approval |
| --- | --- | --- |
| **System (automatic)** | The customer has **not been checked in 25 min after the start time** → the booking is cancelled automatically and the bay is freed. Arriving at minute 26 does not reopen it. | None |
| **Customer** | Can cancel their own booking up to **2 hours before** the start time. After that, they must contact the site. | None |
| **Site staff** | Can **request** a cancellation up to **15 min before** the start time, with a reason (for example, a walk-in was served by mistake and there is no free bay). The booking stays *Confirmed* until the admin decides. | **Admin must approve** |
| **Admin** | Can cancel or **reschedule** any booking at any time. | None |

If the admin has not answered a staff request by the booking's start time, the request **expires** and the booking follows its normal flow (check-in, or automatic cancellation at 25 min).

### Walk-ins

- Walk-in customers are registered by site staff as bookings, so they count against capacity like any other booking.

### Booking states

| State | Set by | When |
| --- | --- | --- |
| **Confirmed** | Customer (online booking) or site staff (walk-in) | On creation |
| **Arrived** | Site staff | The customer is checked in and waiting for a bay |
| **In progress** | Site staff | The car enters a bay |
| **Completed** | Site staff | The service is finished |
| **Cancelled** | System, customer, admin, or staff with admin approval | See *Cancellations*; the reason is stored (`no_show`, `customer`, `admin`, `staff_request`) |

```mermaid
stateDiagram-v2
    [*] --> Confirmed: customer books / staff registers walk-in
    Confirmed --> Arrived: staff checks customer in
    Confirmed --> InProgress: staff (customer arrives and a bay is free)
    Arrived --> InProgress: staff (car enters bay)
    InProgress --> Completed: staff (service finished)
    Confirmed --> Cancelled: system (not checked in 25 min after start)
    Confirmed --> Cancelled: customer (≥ 2 h before)
    Confirmed --> Cancelled: admin, or staff request approved by admin (requested ≥ 15 min before)
    Completed --> [*]
    Cancelled --> [*]
```

Any other transition is rejected by the API.

---

## 5. MVP scope

**In the MVP**

- [ ] Authentication for customers and staff (JWT)
- [ ] Roles and permissions (customer, site staff, admin)
- [ ] Catalogs: sites, bays, opening hours, services
- [ ] Availability endpoint: free start times per site, service and day
- [ ] Bookings with **no double booking** (capacity rule enforced in a database transaction)
- [ ] Walk-in bookings created by site staff
- [ ] *My bookings* for customers (history + cancel)
- [ ] Booking state transitions with permission checks
- [ ] Check-in (*Arrived*) and late-arrival notice (> 10 min)
- [ ] Scheduled job that cancels bookings not checked in 25 min after start
- [ ] Cancellation requests from site staff, approved or rejected by the admin
- [ ] Site staff panel (today's bookings, state changes, on-site payment)
- [ ] Admin panel (Django admin, customized)
- [ ] Confirmation email
- [ ] Automated tests (pytest) written alongside each module
- [ ] Dockerized, deployed on AWS

**Roadmap (after the MVP)**

- Online payments (Stripe)
- AI assistant that answers questions and suggests time slots
- Booking as a guest (no account)
- Rewards and special offers for registered customers
- Promotions per site
- Customer complaints
- At-home (mobile) washes and sign-up for independent washers
- Metrics dashboard (occupancy, revenue, no-show cancellations)

---

## 6. Data model

```mermaid
erDiagram
    USER ||--o{ BOOKING : "books (customer)"
    USER ||--o{ BOOKING : "creates (staff)"
    SITE ||--o{ USER : "employs (site staff)"
    SITE ||--o{ OPENING_HOURS : has
    SITE ||--o{ BOOKING : receives
    SERVICE ||--o{ BOOKING : "is booked in"
    BOOKING ||--o{ CANCELLATION_REQUEST : "may have"

    USER {
        int id
        string email
        string role "customer | site_staff | admin"
        int site_id "only for site staff"
    }
    SITE {
        int id
        string name
        string address
        int bays
        string timezone
        bool is_active
    }
    OPENING_HOURS {
        int id
        int site_id
        int weekday
        time opens_at
        time closes_at
        bool is_closed
    }
    SERVICE {
        int id
        string name
        string description
        int duration_minutes
        decimal price
        string service_type "on_site | at_home"
        bool is_active
    }
    BOOKING {
        int id
        int customer_id "null for walk-ins without account"
        string walk_in_name
        string walk_in_phone
        int site_id
        int service_id
        datetime start_at
        datetime end_at "start + duration + 15 min"
        string status
        string source "online | walk_in"
        string payment_method "cash | card | online"
        bool is_paid
        datetime arrived_at "set on check-in"
        string cancellation_reason "no_show | customer | admin | staff_request"
        int cancelled_by_id
        datetime cancelled_at
    }
    CANCELLATION_REQUEST {
        int id
        int booking_id
        int requested_by_id "site staff"
        string reason
        string status "pending | approved | rejected | expired"
        int reviewed_by_id "admin"
        datetime reviewed_at
    }
```

All models inherit from a `BaseModel` with audit fields: `created_at`, `updated_at`, `created_by`, `updated_by`.

---

## 7. Technical decisions

| Decision | Why |
| --- | --- |
| **Django REST Framework** | Mature, fast to build CRUD + permissions, strong admin for internal tools |
| **PostgreSQL** | Transactions and row locking to enforce the capacity rule safely under concurrent bookings |
| **Capacity check inside `transaction.atomic()` with `select_for_update()` on the site row** | Two customers booking the last bay at the same time cannot both succeed |
| **`end_at` stored on the booking** | Overlap queries become a simple range comparison and can be indexed |
| **Custom `User` with a `role` field from day one** | Changing the user model after the first migration is costly in Django |
| **Django admin for the admin panel in the MVP** | Frontend time goes to the customer and staff experience |
| **React + TypeScript (Vite)** | Typed frontend, fast dev server |
| **Docker + AWS** | Same environment locally and in production |
| **Scheduled auto-cancel job** (Celery Beat, or a Django management command run every minute by cron / AWS EventBridge) | Bookings not checked in 25 min after start are cancelled without depending on staff; the bay is freed for walk-ins |
| **Cancellation requests as their own model** (not a booking state) | The booking keeps holding its bay while the admin decides, and every request keeps an audit trail |
| **pytest** | Tests written per module; the capacity rule is the first thing tested |

---

## 8. Getting started

**Requirements:** Docker Desktop.

```bash
git clone https://github.com/TU_USUARIO/carwash-booking-platform.git
cd carwash-booking-platform
cp backend/.env.example backend/.env
docker compose up --build
```

In another terminal:

```bash
docker compose exec api python manage.py migrate
docker compose exec api python manage.py createsuperuser
```

Admin: http://localhost:8000/admin

---

## 9. Project structure

```
backend/
  accounts/   # custom User, roles, auth
  core/       # BaseModel, shared mixins
  sites/      # sites, opening hours
  services/   # service catalog
  bookings/   # bookings, availability, state transitions
frontend/     # React + TypeScript
```
