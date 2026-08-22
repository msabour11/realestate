# 🏢 Real Estate Management App

A comprehensive Real Estate Management application for ERPNext, designed specifically for **real estate development companies**.

## ✨ Features

### 🏗️ Project Management

- **Real Estate Project**: Manage development projects with phases, timelines, and financial tracking
- **Project Phases**: Track construction phases with completion percentages
- **Unit Types**: Define different unit types (Apartments, Villas, Offices, etc.)

### 🏠 Property & Unit Management

- **Property**: Manage buildings and properties with hierarchical structure
- **Property Unit**: Detailed unit management with:
  - Multiple status options (Available, Reserved, Sold, Rented, etc.)
  - Area specifications (Built-up, Carpet, Garden, Terrace)
  - Pricing and VAT support
  - Features and amenities
  - Floor plans and documents

### 📝 Bookings & Sales

- **Unit Booking**:
  - Customer reservation system
  - Automatic expiry management
  - Conversion to sales agreement
  - Discount management
  - Payment plan integration

- **Property Sale Agreement**:
  - Complete sale workflow
  - Payment schedule management
  - Handover tracking
  - Document management

### 💰 Payment Plans & Installments

- **Payment Plan**: Flexible payment plan templates
  - Booking percentage
  - Down payment
  - Construction installments
  - Handover payments
  - Post-handover installments

### 💼 Commission Management

- **Sales Commission**: Track agent commissions
  - Multiple agent types (Sales Person, Partner, Employee)
  - Commission structures
  - Payment tracking

- **Commission Structure**: Define commission rates per project

### 🏘️ Rental Management

- **Lease Agreement**: Rental contract management
- **Maintenance Request**: Property maintenance tracking
- **Facility Booking**: Shared facility reservations

### 📊 Reports

| Report               | Description                          |
| -------------------- | ------------------------------------ |
| Sales Summary Report | Project-wise sales analysis          |
| Collection Report    | Payment tracking with overdue alerts |
| Unit Status Report   | Real-time unit availability          |
| Commission Report    | Agent commission tracking            |
| Rent Roll Report     | Rental income analysis               |
| Lease Expiry Report  | Upcoming lease expirations           |

## 📦 Installation

```bash
cd $PATH_TO_YOUR_BENCH
bench get-app $URL_OF_THIS_REPO --branch develop
bench install-app real_estate
bench --site your-site migrate
```

## 📋 DocTypes

| DocType                 | Description            |
| ----------------------- | ---------------------- |
| Real Estate Project     | Development projects   |
| Property                | Buildings/Properties   |
| Property Unit           | Individual units       |
| Unit Type               | Unit type definitions  |
| Unit Booking            | Customer reservations  |
| Property Sale Agreement | Sales contracts        |
| Payment Plan            | Payment plan templates |
| Sales Commission        | Commission records     |
| Commission Structure    | Commission rates       |
| Lease Agreement         | Rental contracts       |
| Maintenance Request     | Maintenance tickets    |
| Real Estate Settings    | App settings           |

## 🔄 Workflow

```
Lead → Booking → Sale Agreement → Payment Collection → Handover → Registration
```

## ⏰ Scheduled Tasks

- **Daily**: Process lease expiries, Check booking expiry, Send payment reminders
- **Weekly**: Send collection summary to managers

## 👥 Roles

- **System Manager**: Full access
- **Sales Manager**: Sales and commission management
- **Sales User**: Basic sales operations

## 🔗 ERPNext Integration

- **Customer**: Buyers and tenants
- **Sales Person/Partner**: Sales agents and brokers
- **Sales Invoice**: Payment tracking
- **Subscription**: Recurring rent invoices

## 🤝 Contributing

This app uses `pre-commit` for code formatting:

```bash
cd apps/real_estate
pre-commit install
```

Tools: ruff, eslint, prettier, pyupgrade

## 📄 License

MIT - eng.mohammed.sabour@gmail.com
