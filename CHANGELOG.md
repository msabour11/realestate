# Changelog

All notable changes to the Real Estate Management app will be documented here.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [1.0.0] - 2026-03-30

### Added
- **Property Management**: Tree-structured `Property` and `Property Unit` DocTypes
- **Unit Booking**: Full booking lifecycle with auto-expiry, discount calculation, and conversion to sale
- **Property Sale Agreement**: Sale workflow with ERPNext Sales Invoice integration and Payment Terms
- **Lease Agreement**: Lease management with ERPNext Subscription for recurring rent invoices
- **Cheque Management**: Full cheque lifecycle (collect, bounce, return, settle) with automated Journal Entries
- **Property Purchase**: External and buyback purchase workflows with auto-creation of Purchase Invoices
- **Maintenance Requests**: Cost tracking with rollup to Property and Unit
- **Facility Booking**: Bookable facility management with conflict detection and invoicing
- **8 Reports**: Installment Tracker, Collection Report, Sales Summary, Unit Availability, Unit Status, Rent Roll, Lease Expiry, Property Unit Transactions
- **Portal Pages**: My Properties, My Lease, Pay Rent, Book Facility
- **Cheque Dashboard**: Dedicated page for cheque collection management
- **Installment Popup**: Daily summary popup for upcoming installments
- **Scheduled Tasks**: Automated booking expiry, lease expiry, payment reminders, project stats
- **ERPNext Integration**: Custom fields on Sales Invoice, Payment Entry, Customer, and Project

### Infrastructure
- Proper Frappe patch system for database migrations
- CI/CD workflows for GitHub Actions (tests + linting)
- Pre-commit configuration for code quality (Ruff, ESLint, Prettier)
