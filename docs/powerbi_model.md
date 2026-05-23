# Phase 1 Power BI Semantic Model

## Purpose

This semantic model supports the Power BI DAX Assistant project. It replaces the Phase 0 smoke-test model with a realistic Contoso-style sales model.

## Tables

### Sales

Fact table with 100,000 sales transactions.

Key columns:

- SalesKey
- OrderID
- DateKey
- OrderDate
- ProductKey
- CustomerKey
- StoreKey
- Quantity
- UnitPrice
- UnitCost
- DiscountPct
- SalesAmount
- CostAmount
- GrossMargin

### Date

Date dimension from 2021-01-01 to 2024-12-31.

Key columns:

- DateKey
- Date
- Year
- Quarter
- MonthNumber
- MonthName
- YearMonth
- DayOfWeek
- IsWeekend

### Product

Product dimension.

Key columns:

- ProductKey
- ProductName
- Category
- Subcategory
- Brand
- StandardCost
- UnitPrice

### Customer

Customer dimension.

Key columns:

- CustomerKey
- CustomerName
- Gender
- AgeGroup
- Segment
- Country
- State
- City

### Store

Store and geography dimension.

Key columns:

- StoreKey
- StoreName
- StoreType
- Country
- State
- City
- Region

## Relationships

Create these one-to-many relationships in Power BI Desktop:

| From dimension | To fact | Cardinality | Cross-filter |
|---|---|---|---|
| Date[DateKey] | Sales[DateKey] | One-to-many | Single |
| Product[ProductKey] | Sales[ProductKey] | One-to-many | Single |
| Customer[CustomerKey] | Sales[CustomerKey] | One-to-many | Single |
| Store[StoreKey] | Sales[StoreKey] | One-to-many | Single |

## Date Table

Mark `Date` as the official date table using:

- Table: Date
- Date column: Date[Date]

## Core Measures

Measures are stored in:

```text
powerbi/measures.dax
Report Pages

Recommended report pages:

Executive Overview
Sales Performance
Customer Insights
Assistant Tie-in
Phase 1 Acceptance Criteria

Phase 1 is complete when:

All CSV files exist in data/processed
Data quality verification passes
Power BI Desktop loads all five tables
Relationships are created correctly
Date table is marked
Measures are created
Report is built
PBIX is saved as powerbi/model.pbix
Model is published to the DAX Assistant Dev workspace
A real DAX query against [Total Sales] succeeds through the REST API
