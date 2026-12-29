"""Create examples/wealth/portfolios.xlsx: fictional wealth-management data across three tabs.

All names, tickers and identifiers are made up. Deliberate problems are included so the
error report has something to show:
  - BALANCED model sleeves add up to 90%, not 100%
  - a holding points at a sleeve (B-ALT) that doesn't exist
  - INCOME / I-EQ holds EXDV twice
  - account A-1005 uses a model (ESG) that doesn't exist
  - account A-1006 has no market value
Run:  python make_workbook.py [OUTPUT.xlsx]
"""
import datetime
import os
import sys

import openpyxl

HERE = os.path.dirname(os.path.abspath(__file__))
wb = openpyxl.Workbook()

acc = wb.active
acc.title = "Accounts"
acc.append(["Account #", "Account Name", "Custodian", "Model Code", "Market Value", "Inception Date"])
for row in [
    ["A-1001", "Rivera Family Trust", "Schwab", "GROWTH", 1250000.00, datetime.date(2021, 3, 1)],
    ["A-1002", "Chen IRA", "Fidelity", "INCOME", 480500.50, datetime.date(2019, 7, 15)],
    ["A-1003", "Okoro Joint", "Schwab", "GROWTH", 2000000, datetime.date(2022, 1, 10)],
    ["A-1004", "Patel Roth IRA", "Pershing", "BALANCED", 310000, datetime.date(2020, 11, 2)],
    ["A-1005", "Lindqvist Revocable", "Fidelity", "ESG", 650000, datetime.date(2023, 5, 20)],
    ["A-1006", "Moreau Custodial", "Schwab", "INCOME", None, datetime.date(2024, 2, 1)],
]:
    acc.append(row)
for c in acc["E"][1:]:
    c.number_format = "$#,##0.00"

mod = wb.create_sheet("Models & Sleeves")
mod.append(["Model Code", "Model Name", "Sleeve ID", "Sleeve Name", "Sleeve Target %"])
for row in [
    ["GROWTH", "Global Growth", "G-EQ-US", "US Equity", 60],
    ["GROWTH", "Global Growth", "G-EQ-INTL", "International Equity", 30],
    ["GROWTH", "Global Growth", "G-FI", "Core Bonds", 10],
    ["INCOME", "Conservative Income", "I-FI", "Core Bonds", 70],
    ["INCOME", "Conservative Income", "I-EQ", "Dividend Equity", 30],
    ["BALANCED", "Balanced 60/40", "B-EQ", "Equity", 50],
    ["BALANCED", "Balanced 60/40", "B-FI", "Fixed Income", 40],
]:
    mod.append(row)

hold = wb.create_sheet("Holdings")
hold.append(["Model Code", "Sleeve ID", "Ticker", "CUSIP", "Security Name", "Weight in Sleeve"])
for row in [
    ["GROWTH", "G-EQ-US", "EXTM", "EX0000011", "Example Total Market ETF", 0.70],
    ["GROWTH", "G-EQ-US", "EXNQ", "EX0000029", "Example Nasdaq Growth ETF", 0.30],
    ["GROWTH", "G-EQ-INTL", "EXIN", "EX0000037", "Example International Equity ETF", 1.00],
    ["GROWTH", "G-FI", "EXBD", "EX0000045", "Example Total Bond ETF", 1.00],
    ["INCOME", "I-FI", "EXAG", "EX0000052", "Example Aggregate Bond ETF", 0.60],
    ["INCOME", "I-FI", "EXMU", "EX0000060", "Example Municipal Bond ETF", 0.40],
    ["INCOME", "I-EQ", "EXDV", "EX0000078", "Example Dividend Equity ETF", 1.00],
    ["BALANCED", "B-EQ", "EXTM", "EX0000011", "Example Total Market ETF", 1.00],
    ["BALANCED", "B-FI", "EXBD", "EX0000045", "Example Total Bond ETF", 1.00],
    ["BALANCED", "B-ALT", "EXGD", "EX0000086", "Example Gold Trust", 1.00],
    ["INCOME", "I-EQ", "EXDV", "EX0000078", "Example Dividend Equity ETF", 1.00],
]:
    hold.append(row)
for c in hold["F"][1:]:
    c.number_format = "0%"

out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "portfolios.xlsx")
wb.save(out)
print(f"wrote {out}")
