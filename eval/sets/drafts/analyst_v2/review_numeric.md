# analyst_v2 numeric spot check (30 rows)

Bound to these drafts (promotion recomputes them; regenerate the sheet if they differ):
- sha256 family_a.jsonl 6bad453033c80f7e301363bfe3eaa10b3159fdd6013729a10f69ba01c7075abe
- sha256 family_b.jsonl a9ac96851e5356bfcabad3518eca0165966e8b7c3ee94d8f7fb9dcab510a2247
- sha256 family_c.jsonl eb3272c4c12b39388f86c77e35332417d4cdbf38ba1fa4f5f6573bd9261f84a5
- sha256 family_d.jsonl 1f83f61f7f41d9251fa4897deb9c87cf460ed203b042c94a6e9db856051a92e3
- sha256 family_e.jsonl 9f30c128e09b7c8d761c926e7929c28553e1f2372aee66cedddac82ff3c61078
- sha256 family_f.jsonl bf91f681ba716b6e459a1396dd080b5046b0d6a048f64aa8d6508e38d7adb4fc
- sha256 family_g.jsonl 0347dc03c00726dad2825519455c27bfca54fff7b390df09bfc8d203eaa1ffcd
- sha256 splits.json 41c8ccae825cb4acb5c0a01448cb029c723e2572fc92b75e3535c9ce6e883030
- sha256 summary.json 9d13c295f11e8332c5288aa15e3dc67d4b92298a409642fd39c7d58d4c2bd091

For each row open the filing and look at the statement line named below. Set the `Verdict:` line to `agree` if the line shows the SQL value (or the inputs that give it), else `disagree`. At least 28 of 30 must agree before promotion; disagreements go back for a generator fix, they are not edited away.

### 1. av2-A1-003 (A1)
- Question: What was Walt Disney Co's revenue in fiscal year 2022?
- SQL value: value = 82722000000.0000 USD
- Statement line: income statement, "revenue" (Revenues), period ending 2022-09-30, filed 2022-11-29, value 82722000000.0000, https://www.sec.gov/Archives/edgar/data/1744489/000174448922000213/0001744489-22-000213-index.htm
- Verdict: pending

### 2. av2-A2-025 (A2)
- Question: What were Roper Technologies' accounts receivable at the end of fiscal 2021, both as first filed and as later restated?
- SQL value: as_filed = 839400000.0000 USD; latest_restated = 687600000.0000 USD
- Statement line: balance sheet, "accounts receivable" (AccountsReceivableNetCurrent), period ending 2021-12-31, filed 2022-02-22, value 839400000.0000, https://www.sec.gov/Archives/edgar/data/882835/000088283522000012/0000882835-22-000012-index.htm
- Statement line: balance sheet, "accounts receivable" (AccountsReceivableNetCurrent), period ending 2021-12-31, filed 2023-02-27, value 687600000.0000, https://www.sec.gov/Archives/edgar/data/882835/000088283523000016/0000882835-23-000016-index.htm
- Verdict: pending

### 3. av2-A3-026 (A3)
- Question: Can you tell me what Centene Corp's net income was in Q4 of fiscal year 2023?
- SQL value: value = 45000000.0000 USD
- Statement line: income statement, "net income" (NetIncomeLoss), period ending 2023-12-31, filed 2024-02-20, value 2702000000.0000, https://www.sec.gov/Archives/edgar/data/1071739/000107173924000037/0001071739-24-000037-index.htm
- Statement line: income statement, "net income" (NetIncomeLoss), period ending 2023-09-30, filed 2023-10-24, value 2657000000.0000, https://www.sec.gov/Archives/edgar/data/1071739/000107173923000209/0001071739-23-000209-index.htm
- Verdict: pending

### 4. av2-A4-014 (A4)
- Question: What was Salesforce, Inc.'s net cash provided by operating activities for fiscal year 2021?
- SQL value: value = 6000000000.0000 USD
- Statement line: cash flow statement, "net cash provided by operating activities" (NetCashProvidedByUsedInOperatingActivities), period ending 2022-01-31, filed 2022-03-11, value 6000000000.0000, https://www.sec.gov/Archives/edgar/data/1108524/000110852422000013/0001108524-22-000013-index.htm
- Verdict: pending

### 5. av2-B1-015 (B1)
- Question: How much did TE Connectivity plc's income tax expense go up or down from fiscal year 2022 to fiscal year 2023? Give the dollar change and the percentage change.
- SQL value: amount = 58000000.0000 USD; percent = 0.1895424837 ratio
- Statement line: income statement, "income tax expense" (IncomeTaxExpenseBenefit), period ending 2023-09-30, filed 2023-11-13, value 364000000.0000, https://www.sec.gov/Archives/edgar/data/1385157/000155837023018833/0001558370-23-018833-index.htm
- Statement line: income statement, "income tax expense" (IncomeTaxExpenseBenefit), period ending 2022-09-30, filed 2022-11-15, value 306000000.0000, https://www.sec.gov/Archives/edgar/data/1385157/000155837022017931/0001558370-22-017931-index.htm
- Verdict: pending

### 6. av2-B2-023 (B2)
- Question: How did EBAY INC's total stockholders' equity trend from the end of fiscal year 2021 to the end of fiscal year 2023? Say whether it was increasing, decreasing or mixed, which year was the peak, and how many year-over-year increases there were.
- SQL value: FY2021: 9778000000.0000, FY2022: 5153000000.0000, FY2023: 6396000000.0000; mixed, peak 2021, 1 increases
- Statement line: balance sheet, "total stockholders' equity" (StockholdersEquity), period ending 2021-12-31, filed 2022-02-24, value 9778000000.0000, https://www.sec.gov/Archives/edgar/data/1065088/000106508822000006/0001065088-22-000006-index.htm
- Statement line: balance sheet, "total stockholders' equity" (StockholdersEquity), period ending 2022-12-31, filed 2023-02-23, value 5153000000.0000, https://www.sec.gov/Archives/edgar/data/1065088/000106508823000006/0001065088-23-000006-index.htm
- Statement line: balance sheet, "total stockholders' equity" (StockholdersEquity), period ending 2023-12-31, filed 2024-02-28, value 6396000000.0000, https://www.sec.gov/Archives/edgar/data/1065088/000106508824000036/0001065088-24-000036-index.htm
- Verdict: pending

### 7. av2-B3-013 (B3)
- Question: Aon CAGR in net income, FY2020 to FY2023?
- SQL value: cagr = 0.0920036791 ratio
- Statement line: income statement, "net income" (NetIncomeLoss), period ending 2020-12-31, filed 2022-02-18, value 1969000000.0000, https://www.sec.gov/Archives/edgar/data/315293/000162828022003180/0001628280-22-003180-index.htm
- Statement line: income statement, "net income" (NetIncomeLoss), period ending 2023-12-31, filed 2024-02-16, value 2564000000.0000, https://www.sec.gov/Archives/edgar/data/315293/000162828024005392/0001628280-24-005392-index.htm
- Verdict: pending

### 8. av2-C1-020 (C1)
- Question: Hey, what was Copart's working capital for fiscal year 2023?
- SQL value: current assets - current liabilities (default) = 2769835000.0000 USD
- Statement line: balance sheet, "total current assets" (AssetsCurrent), period ending 2023-07-31, filed 2023-09-28, value 3262604000.0000, https://www.sec.gov/Archives/edgar/data/900075/000090007523000034/0000900075-23-000034-index.htm
- Statement line: balance sheet, "total current liabilities" (LiabilitiesCurrent), period ending 2023-07-31, filed 2023-09-28, value 492769000.0000, https://www.sec.gov/Archives/edgar/data/900075/000090007523000034/0000900075-23-000034-index.htm
- Verdict: pending

### 9. av2-C2-004 (C2)
- Question: What was Booking Holdings' debt-to-assets ratio in 2022, calculated as (current debt plus noncurrent long-term debt) divided by total assets?
- SQL value: (current debt + noncurrent long-term debt) / total assets (default) = 0.4922913134 ratio
- Statement line: balance sheet, "current portion of debt" (LongTermDebtCurrent), period ending 2022-12-31, filed 2023-02-23, value 500000000.0000, https://www.sec.gov/Archives/edgar/data/1075531/000107553123000016/0001075531-23-000016-index.htm
- Statement line: balance sheet, "noncurrent long-term debt" (LongTermDebtNoncurrent), period ending 2022-12-31, filed 2023-02-23, value 11985000000.0000, https://www.sec.gov/Archives/edgar/data/1075531/000107553123000016/0001075531-23-000016-index.htm
- Statement line: balance sheet, "total assets" (Assets), period ending 2022-12-31, filed 2023-02-23, value 25361000000.0000, https://www.sec.gov/Archives/edgar/data/1075531/000107553123000016/0001075531-23-000016-index.htm
- Verdict: pending

### 10. av2-C3-022 (C3)
- Question: What was Walmart's return on assets in fiscal 2023? I need the number.
- SQL value: net income / average total assets (default) = 0.0625953398 ratio; year-end total assets = 0.0614542847 ratio
- Statement line: income statement, "net income" (NetIncomeLoss), period ending 2024-01-31, filed 2024-03-15, value 15511000000.0000, https://www.sec.gov/Archives/edgar/data/104169/000010416924000056/0000104169-24-000056-index.htm
- Statement line: balance sheet, "total assets" (Assets), period ending 2024-01-31, filed 2024-03-15, value 252399000000.0000, https://www.sec.gov/Archives/edgar/data/104169/000010416924000056/0000104169-24-000056-index.htm
- Statement line: balance sheet, "total assets" (Assets), period ending 2023-01-31, filed 2023-03-17, value 243197000000.0000, https://www.sec.gov/Archives/edgar/data/104169/000010416923000020/0000104169-23-000020-index.htm
- Verdict: pending

### 11. av2-C4-007 (C4)
- Question: Hey, I've been looking at TE Connectivity plc and want to know its asset turnover for fiscal 2023. That's revenue divided by the average of total assets at the beginning and end of the year. What did it come out to?
- SQL value: revenue / average total assets (default) = 0.7546477150 multiple
- Statement line: income statement, "revenue" (RevenueFromContractWithCustomerExcludingAssessedTax), period ending 2023-09-30, filed 2023-11-13, value 16034000000.0000, https://www.sec.gov/Archives/edgar/data/1385157/000155837023018833/0001558370-23-018833-index.htm
- Statement line: balance sheet, "total assets" (Assets), period ending 2023-09-30, filed 2023-11-13, value 21712000000.0000, https://www.sec.gov/Archives/edgar/data/1385157/000155837023018833/0001558370-23-018833-index.htm
- Statement line: balance sheet, "total assets" (Assets), period ending 2022-09-30, filed 2022-11-15, value 20782000000.0000, https://www.sec.gov/Archives/edgar/data/1385157/000155837022017931/0001558370-22-017931-index.htm
- Verdict: pending

### 12. av2-C5-018 (C5)
- Question: What was the capital expenditure intensity of Yum! Brands, Inc. in fiscal year 2023?
- SQL value: capital expenditures / revenue (default) = 0.0402769927 ratio
- Statement line: cash flow statement, "capital expenditures" (PaymentsToAcquirePropertyPlantAndEquipment), period ending 2023-12-31, filed 2024-02-20, value 285000000.0000, https://www.sec.gov/Archives/edgar/data/1041061/000104106124000011/0001041061-24-000011-index.htm
- Statement line: income statement, "revenue" (Revenues), period ending 2023-12-31, filed 2024-02-20, value 7076000000.0000, https://www.sec.gov/Archives/edgar/data/1041061/000104106124000011/0001041061-24-000011-index.htm
- Verdict: pending

### 13. av2-D1-003 (D1)
- Question: Can you tell me which company had the larger total current liabilities at the end of fiscal year 2022, Halliburton Co or EOG Resources Inc, and by how much?
- SQL value: highest current_liabilities: EOG RESOURCES INC; current_liabilities = 168000000.0000 USD
- Statement line: balance sheet, "total current liabilities" (LiabilitiesCurrent), period ending 2022-12-31, filed 2023-02-23, value 5513000000.0000, https://www.sec.gov/Archives/edgar/data/821189/000082118923000015/0000821189-23-000015-index.htm
- Statement line: balance sheet, "total current liabilities" (LiabilitiesCurrent), period ending 2022-12-31, filed 2023-02-07, value 5345000000.0000, https://www.sec.gov/Archives/edgar/data/45012/000004501223000011/0000045012-23-000011-index.htm
- Verdict: pending

### 14. av2-D2-045 (D2)
- Question: Please rank the following companies by their current portion of debt as of the end of fiscal year 2021, from highest to lowest: Workday, Inc., Equifax Inc., Adobe Inc., MSCI Inc., and HCA Healthcare, Inc.
- SQL value: descending: Workday, Inc. (1222443000.0000) > EQUIFAX INC (824800000.0000) > HCA Healthcare, Inc. (237000000.0000) > ADOBE INC. (0.0000) > MSCI Inc. (0.0000)
- Statement line: balance sheet, "current portion of debt" (DebtCurrent), period ending 2021-12-31, filed 2022-02-24, value 824800000.0000, https://www.sec.gov/Archives/edgar/data/33185/000003318522000014/0000033185-22-000014-index.htm
- Statement line: balance sheet, "current portion of debt" (LongTermDebtCurrent), period ending 2022-01-31, filed 2022-02-28, value 1222443000.0000, https://www.sec.gov/Archives/edgar/data/1327811/000132781122000030/0001327811-22-000030-index.htm
- Statement line: balance sheet, "current portion of debt" (DebtCurrent), period ending 2021-11-30, filed 2022-03-30, value 0.0000, https://www.sec.gov/Archives/edgar/data/796343/000079634322000099/0000796343-22-000099-index.htm
- Statement line: balance sheet, "current portion of debt" (LongTermDebtCurrent), period ending 2021-12-31, filed 2022-02-18, value 237000000.0000, https://www.sec.gov/Archives/edgar/data/860730/000119312522046707/0001193125-22-046707-index.htm
- Statement line: balance sheet, "current portion of debt" (LongTermDebtCurrent), period ending 2021-12-31, filed 2022-10-25, value 0.0000, https://www.sec.gov/Archives/edgar/data/1408198/000140819822000012/0001408198-22-000012-index.htm
- Verdict: pending

### 15. av2-D3-038 (D3)
- Question: Among Universal Health Services Inc., IQVIA Holdings Inc., Wynn Resorts Ltd and Gartner Inc, which company had the highest current portion of debt at the end of fiscal year 2021, and what was its cash and cash equivalents at the end of fiscal year 2021?
- SQL value: highest current_debt: IQVIA HOLDINGS INC.; cash = 1366000000.0000 USD
- Statement line: balance sheet, "current portion of debt" (LongTermDebtCurrent), period ending 2021-12-31, filed 2022-02-23, value 5931000.0000, https://www.sec.gov/Archives/edgar/data/749251/000074925122000006/0000749251-22-000006-index.htm
- Statement line: balance sheet, "current portion of debt" (LongTermDebtCurrent), period ending 2021-12-31, filed 2022-02-28, value 50000000.0000, https://www.sec.gov/Archives/edgar/data/1174922/000117492222000031/0001174922-22-000031-index.htm
- Statement line: balance sheet, "current portion of debt" (LongTermDebtCurrent), period ending 2021-12-31, filed 2022-02-16, value 91000000.0000, https://www.sec.gov/Archives/edgar/data/1478242/000147824222000041/0001478242-22-000041-index.htm
- Statement line: balance sheet, "current portion of debt" (LongTermDebtCurrent), period ending 2021-12-31, filed 2022-02-24, value 48409000.0000, https://www.sec.gov/Archives/edgar/data/352915/000156459022006717/0001564590-22-006717-index.htm
- Statement line: balance sheet, "cash and cash equivalents" (CashAndCashEquivalentsAtCarryingValue), period ending 2021-12-31, filed 2022-02-16, value 1366000000.0000, https://www.sec.gov/Archives/edgar/data/1478242/000147824222000041/0001478242-22-000041-index.htm
- Verdict: pending

### 16. av2-A1-020 (A1)
- Question: WY cost of revenue FY2022? need it quick
- SQL value: value = 6564000000.0000 USD
- Statement line: income statement, "cost of revenue" (CostOfGoodsAndServicesSold), period ending 2022-12-31, filed 2023-02-17, value 6564000000.0000, https://www.sec.gov/Archives/edgar/data/106535/000095017023003217/0000950170-23-003217-index.htm
- Verdict: pending

### 17. av2-A2-020 (A2)
- Question: Hey, I heard DuPont de Nemours restated its income tax expense for fiscal 2021. What did they originally report for that number, and what's the latest figure now?
- SQL value: as_filed = 392000000.0000 USD; latest_restated = 237000000.0000 USD
- Statement line: income statement, "income tax expense" (IncomeTaxExpenseBenefit), period ending 2021-12-31, filed 2022-02-11, value 392000000.0000, https://www.sec.gov/Archives/edgar/data/1666700/000166670022000009/0001666700-22-000009-index.htm
- Statement line: income statement, "income tax expense" (IncomeTaxExpenseBenefit), period ending 2021-12-31, filed 2024-02-15, value 237000000.0000, https://www.sec.gov/Archives/edgar/data/1666700/000166670024000008/0001666700-24-000008-index.htm
- Verdict: pending

### 18. av2-A3-020 (A3)
- Question: How much did American Tower spend on capital expenditures in Q4 2023?
- SQL value: value = 524600000.0000 USD
- Statement line: cash flow statement, "capital expenditures" (PaymentsToAcquirePropertyPlantAndEquipment), period ending 2023-12-31, filed 2024-02-27, value 1798100000.0000, https://www.sec.gov/Archives/edgar/data/1053507/000105350724000011/0001053507-24-000011-index.htm
- Statement line: cash flow statement, "capital expenditures" (PaymentsToAcquirePropertyPlantAndEquipment), period ending 2023-09-30, filed 2023-10-26, value 1273500000.0000, https://www.sec.gov/Archives/edgar/data/1053507/000105350723000161/0001053507-23-000161-index.htm
- Verdict: pending

### 19. av2-A4-008 (A4)
- Question: What was DOLLAR GENERAL CORP's interest expense for fiscal year 2023?
- SQL value: value = 326781000.0000 USD
- Statement line: income statement, "interest expense" (InterestExpense), period ending 2024-01-31, filed 2024-03-25, value 326781000.0000, https://www.sec.gov/Archives/edgar/data/29534/000155837024003813/0001558370-24-003813-index.htm
- Verdict: pending

### 20. av2-B1-003 (B1)
- Question: Can you tell me how much Cencora, Inc.'s net cash provided by operating activities changed from fiscal year 2022 to fiscal year 2023, both in dollar amount and as a percent?
- SQL value: amount = 1208246000.0000 USD; percent = 0.4469872975 ratio
- Statement line: cash flow statement, "net cash provided by operating activities" (NetCashProvidedByUsedInOperatingActivities), period ending 2023-09-30, filed 2023-11-21, value 3911334000.0000, https://www.sec.gov/Archives/edgar/data/1140859/000114085923000197/0001140859-23-000197-index.htm
- Statement line: cash flow statement, "net cash provided by operating activities" (NetCashProvidedByUsedInOperatingActivities), period ending 2022-09-30, filed 2022-11-22, value 2703088000.0000, https://www.sec.gov/Archives/edgar/data/1140859/000114085922000098/0001140859-22-000098-index.htm
- Verdict: pending

### 21. av2-B2-035 (B2)
- Question: Looking at Airbnb, Inc.'s research and development expense from fiscal year 2020 to fiscal year 2023: what was the overall direction (increasing, decreasing or mixed), the peak year, and the number of years it increased?
- SQL value: FY2020: 2752872000.0000, FY2021: 1425048000.0000, FY2022: 1502000000.0000, FY2023: 1722000000.0000; mixed, peak 2020, 2 increases
- Statement line: income statement, "research and development expense" (ResearchAndDevelopmentExpense), period ending 2020-12-31, filed 2022-02-25, value 2752872000.0000, https://www.sec.gov/Archives/edgar/data/1559720/000155972022000006/0001559720-22-000006-index.htm
- Statement line: income statement, "research and development expense" (ResearchAndDevelopmentExpense), period ending 2020-12-31, filed 2023-02-17, value 2753000000.0000, https://www.sec.gov/Archives/edgar/data/1559720/000155972023000003/0001559720-23-000003-index.htm
- Statement line: income statement, "research and development expense" (ResearchAndDevelopmentExpense), period ending 2021-12-31, filed 2022-02-25, value 1425048000.0000, https://www.sec.gov/Archives/edgar/data/1559720/000155972022000006/0001559720-22-000006-index.htm
- Statement line: income statement, "research and development expense" (ResearchAndDevelopmentExpense), period ending 2021-12-31, filed 2024-02-16, value 1425000000.0000, https://www.sec.gov/Archives/edgar/data/1559720/000155972024000006/0001559720-24-000006-index.htm
- Statement line: income statement, "research and development expense" (ResearchAndDevelopmentExpense), period ending 2022-12-31, filed 2023-02-17, value 1502000000.0000, https://www.sec.gov/Archives/edgar/data/1559720/000155972023000003/0001559720-23-000003-index.htm
- Statement line: income statement, "research and development expense" (ResearchAndDevelopmentExpense), period ending 2023-12-31, filed 2024-02-16, value 1722000000.0000, https://www.sec.gov/Archives/edgar/data/1559720/000155972024000006/0001559720-24-000006-index.htm
- Verdict: pending

### 22. av2-B3-006 (B3)
- Question: What was the compound annual growth rate of Airbnb, Inc.'s research and development expense over the period from fiscal year 2020 through fiscal year 2023?
- SQL value: cagr = -0.1447710842 ratio
- Statement line: income statement, "research and development expense" (ResearchAndDevelopmentExpense), period ending 2020-12-31, filed 2022-02-25, value 2752872000.0000, https://www.sec.gov/Archives/edgar/data/1559720/000155972022000006/0001559720-22-000006-index.htm
- Statement line: income statement, "research and development expense" (ResearchAndDevelopmentExpense), period ending 2020-12-31, filed 2023-02-17, value 2753000000.0000, https://www.sec.gov/Archives/edgar/data/1559720/000155972023000003/0001559720-23-000003-index.htm
- Statement line: income statement, "research and development expense" (ResearchAndDevelopmentExpense), period ending 2023-12-31, filed 2024-02-16, value 1722000000.0000, https://www.sec.gov/Archives/edgar/data/1559720/000155972024000006/0001559720-24-000006-index.htm
- Verdict: pending

### 23. av2-C1-003 (C1)
- Question: Can you tell me what Chipotle Mexican Grill's working capital was for fiscal year 2023, meaning current assets minus current liabilities?
- SQL value: current assets - current liabilities (default) = 590088000.0000 USD
- Statement line: balance sheet, "total current assets" (AssetsCurrent), period ending 2023-12-31, filed 2024-02-08, value 1620713000.0000, https://www.sec.gov/Archives/edgar/data/1058090/000156276224000023/0001562762-24-000023-index.htm
- Statement line: balance sheet, "total current liabilities" (LiabilitiesCurrent), period ending 2023-12-31, filed 2024-02-08, value 1030625000.0000, https://www.sec.gov/Archives/edgar/data/1058090/000156276224000023/0001562762-24-000023-index.htm
- Verdict: pending

### 24. av2-C2-005 (C2)
- Question: Can you tell me Ross Stores' debt-to-assets ratio for fiscal year 2021, meaning (current debt plus noncurrent long-term debt) divided by total assets?
- SQL value: (current debt + noncurrent long-term debt) / total assets (default) = 0.1797858486 ratio
- Statement line: balance sheet, "current portion of debt" (LongTermDebtCurrent), period ending 2022-01-31, filed 2022-03-29, value 0.0000, https://www.sec.gov/Archives/edgar/data/745732/000074573222000014/0000745732-22-000014-index.htm
- Statement line: balance sheet, "noncurrent long-term debt" (LongTermDebtNoncurrent), period ending 2022-01-31, filed 2022-03-29, value 2452325000.0000, https://www.sec.gov/Archives/edgar/data/745732/000074573222000014/0000745732-22-000014-index.htm
- Statement line: balance sheet, "total assets" (Assets), period ending 2022-01-31, filed 2022-03-29, value 13640256000.0000, https://www.sec.gov/Archives/edgar/data/745732/000074573222000014/0000745732-22-000014-index.htm
- Verdict: pending

### 25. av2-C3-006 (C3)
- Question: For fiscal year 2023, what was Occidental Petroleum's net profit margin, calculated as net income divided by revenue?
- SQL value: net income / revenue (default) = 0.1661889089 ratio
- Statement line: income statement, "net income" (NetIncomeLoss), period ending 2023-12-31, filed 2024-02-14, value 4696000000.0000, https://www.sec.gov/Archives/edgar/data/797468/000079746824000034/0000797468-24-000034-index.htm
- Statement line: income statement, "revenue" (Revenues), period ending 2023-12-31, filed 2024-02-14, value 28257000000.0000, https://www.sec.gov/Archives/edgar/data/797468/000079746824000034/0000797468-24-000034-index.htm
- Statement line: income statement, "revenue" (Revenues), period ending 2023-12-31, filed 2026-02-18, value 23156000000.0000, https://www.sec.gov/Archives/edgar/data/797468/000162828026009059/0001628280-26-009059-index.htm
- Verdict: pending

### 26. av2-C4-014 (C4)
- Question: Give me Arista Networks, Inc.'s days sales outstanding for fiscal year 2023.
- SQL value: 365 x average receivables / revenue (default) = 60.6550635579 days; year-end receivables = 63.8151815784 days
- Statement line: balance sheet, "accounts receivable" (AccountsReceivableNetCurrent), period ending 2023-12-31, filed 2024-02-13, value 1024569000.0000, https://www.sec.gov/Archives/edgar/data/1596532/000159653224000043/0001596532-24-000043-index.htm
- Statement line: balance sheet, "accounts receivable" (AccountsReceivableNetCurrent), period ending 2023-12-31, filed 2025-02-19, value 1034398000.0000, https://www.sec.gov/Archives/edgar/data/1596532/000159653225000028/0001596532-25-000028-index.htm
- Statement line: balance sheet, "accounts receivable" (AccountsReceivableNetCurrent), period ending 2022-12-31, filed 2023-02-14, value 923096000.0000, https://www.sec.gov/Archives/edgar/data/1596532/000159653223000016/0001596532-23-000016-index.htm
- Statement line: income statement, "revenue" (RevenueFromContractWithCustomerExcludingAssessedTax), period ending 2023-12-31, filed 2024-02-13, value 5860168000.0000, https://www.sec.gov/Archives/edgar/data/1596532/000159653224000043/0001596532-24-000043-index.htm
- Statement line: income statement, "revenue" (RevenueFromContractWithCustomerExcludingAssessedTax), period ending 2023-12-31, filed 2026-02-17, value 5860200000.0000, https://www.sec.gov/Archives/edgar/data/1596532/000159653226000013/0001596532-26-000013-index.htm
- Verdict: pending

### 27. av2-C5-019 (C5)
- Question: What was PACCAR Inc's capex intensity in fiscal 2023? I need the actual number.
- SQL value: capital expenditures / revenue (default) = 0.0197851250 ratio
- Statement line: cash flow statement, "capital expenditures" (PaymentsToAcquirePropertyPlantAndEquipment), period ending 2023-12-31, filed 2024-02-21, value 695000000.0000, https://www.sec.gov/Archives/edgar/data/75362/000095017024017900/0000950170-24-017900-index.htm
- Statement line: income statement, "revenue" (Revenues), period ending 2023-12-31, filed 2024-02-21, value 35127400000.0000, https://www.sec.gov/Archives/edgar/data/75362/000095017024017900/0000950170-24-017900-index.htm
- Verdict: pending

### 28. av2-D1-005 (D1)
- Question: For fiscal year 2022, whose cost of revenue was larger, Extra Space Storage Inc. or Arthur J. Gallagher & Co., and what was the difference?
- SQL value: highest cost_of_revenue: Extra Space Storage Inc.; cost_of_revenue = 412442000.0000 USD
- Statement line: income statement, "cost of revenue" (CostOfRevenue), period ending 2022-12-31, filed 2023-02-28, value 435342000.0000, https://www.sec.gov/Archives/edgar/data/1289490/000162828023005628/0001628280-23-005628-index.htm
- Statement line: income statement, "cost of revenue" (CostOfGoodsAndServicesSold), period ending 2022-12-31, filed 2023-02-10, value 22900000.0000, https://www.sec.gov/Archives/edgar/data/354190/000095017023002456/0000950170-23-002456-index.htm
- Verdict: pending

### 29. av2-D2-006 (D2)
- Question: Can you tell me how Otis Worldwide Corp, HP Inc, International Flavors & Fragrances Inc, Coca-Cola Co and Insulet Corp rank from lowest to highest by current portion of debt at the end of fiscal year 2022?
- SQL value: ascending: INSULET CORP (27500000.0000) > HP INC (218000000.0000) > COCA COLA CO (399000000.0000) > INTERNATIONAL FLAVORS & FRAGRANCES INC (410000000.0000) > Otis Worldwide Corp (670000000.0000)
- Statement line: balance sheet, "current portion of debt" (LongTermDebtCurrent), period ending 2022-12-31, filed 2023-02-21, value 399000000.0000, https://www.sec.gov/Archives/edgar/data/21344/000002134423000011/0000021344-23-000011-index.htm
- Statement line: balance sheet, "current portion of debt" (LongTermDebtCurrent), period ending 2022-12-31, filed 2023-02-24, value 27500000.0000, https://www.sec.gov/Archives/edgar/data/1145197/000114519723000020/0001145197-23-000020-index.htm
- Statement line: balance sheet, "current portion of debt" (DebtCurrent), period ending 2022-10-31, filed 2022-12-06, value 218000000.0000, https://www.sec.gov/Archives/edgar/data/47217/000004721722000068/0000047217-22-000068-index.htm
- Statement line: balance sheet, "current portion of debt" (DebtCurrent), period ending 2022-12-31, filed 2023-02-27, value 410000000.0000, https://www.sec.gov/Archives/edgar/data/51253/000005125323000009/0000051253-23-000009-index.htm
- Statement line: balance sheet, "current portion of debt" (DebtCurrent), period ending 2022-12-31, filed 2023-02-03, value 670000000.0000, https://www.sec.gov/Archives/edgar/data/1781335/000178133523000009/0001781335-23-000009-index.htm
- Verdict: pending

### 30. av2-D3-015 (D3)
- Question: Of FREEPORT-MCMORAN INC, DEVON ENERGY CORP/DE and OCCIDENTAL PETROLEUM CORP /DE/, find the one with the highest net cash provided by operating activities in fiscal year 2021. What was its total assets at the end of fiscal year 2021?
- SQL value: highest operating_cash_flow: OCCIDENTAL PETROLEUM CORP /DE/; total_assets = 75036000000.0000 USD
- Statement line: cash flow statement, "net cash provided by operating activities" (NetCashProvidedByUsedInOperatingActivities), period ending 2021-12-31, filed 2022-02-15, value 7715000000.0000, https://www.sec.gov/Archives/edgar/data/831259/000083125922000009/0000831259-22-000009-index.htm
- Statement line: cash flow statement, "net cash provided by operating activities" (NetCashProvidedByUsedInOperatingActivities), period ending 2021-12-31, filed 2022-02-24, value 10434000000.0000, https://www.sec.gov/Archives/edgar/data/797468/000079746822000008/0000797468-22-000008-index.htm
- Statement line: cash flow statement, "net cash provided by operating activities" (NetCashProvidedByUsedInOperatingActivities), period ending 2021-12-31, filed 2024-02-28, value 4899000000.0000, https://www.sec.gov/Archives/edgar/data/1090012/000095017024021781/0000950170-24-021781-index.htm
- Statement line: balance sheet, "total assets" (Assets), period ending 2021-12-31, filed 2022-02-24, value 75036000000.0000, https://www.sec.gov/Archives/edgar/data/797468/000079746822000008/0000797468-22-000008-index.htm
- Verdict: pending

## F1 missing-fact check (5 rows)

The gold for these rows is that the filing does not report the item. Open the filing and read the balance sheet, the income statement and the cash flow statement. Set the `Verdict:` line to `agree` if no line on any of them is the item (under any label, including a line that uses the company's own tag), else `disagree`. Every F1 row should agree; a disagreement means the generator's absence rule has a hole and goes back for a fix.

### F1-1. av2-F1-014 (F1)
- Question: How much research and development expense did MCDONALDS CORP report for fiscal year 2021?
- Gold: not reported (No fact tagged ResearchAndDevelopmentExpense, ResearchAndDevelopmentExpenseExcludingAcquiredInProcessCost, ResearchAndDevelopmentInProcess (or 1 related tags) exists for this company in the facts view or in SEC companyfacts; no face-statement line is labelled like the item)
- Filing: fiscal year 2021, https://www.sec.gov/Archives/edgar/data/63908/000006390822000011/0000063908-22-000011-index.htm
- Statement line to look for: "research and development expense" or a line worded like 'research and development', 'research development', 'r d', 'product development', 'research and development expense', 'research'
- Verdict: pending

### F1-2. av2-F1-023 (F1)
- Question: Blackstone cost of revenue FY2021?
- Gold: not reported (No fact tagged CostOfRevenue, CostOfGoodsAndServicesSold, CostOfGoodsSold (or 1 related tags) exists for this company in the facts view or in SEC companyfacts; no face-statement line is labelled like the item)
- Filing: fiscal year 2021, https://www.sec.gov/Archives/edgar/data/1393818/000119312522054433/0001193125-22-054433-index.htm
- Statement line to look for: "cost of revenue" or a line worded like 'cost of revenue', 'cost of revenues', 'costs of revenue', 'cost of sales', 'cost of goods sold', 'cost of products'
- Verdict: pending

### F1-3. av2-F1-017 (F1)
- Question: Verisk inventory FY2022? terse
- Gold: not reported (No fact tagged InventoryNet, InventoryFinishedGoods, InventoryFinishedGoodsNetOfReserves (or 5 related tags) exists for this company in the facts view or in SEC companyfacts; no face-statement line is labelled like the item)
- Filing: fiscal year 2022, https://www.sec.gov/Archives/edgar/data/1442145/000143774923004945/0001437749-23-004945-index.htm
- Statement line to look for: "inventory" or a line worded like 'inventory', 'inventories', 'merchandise', 'finished goods', 'inventor'
- Verdict: pending

### F1-4. av2-F1-005 (F1)
- Question: What was Coinbase Global, Inc.'s gross profit in fiscal year 2020?
- Gold: not reported (No fact tagged GrossProfit exists for this company in the facts view or in SEC companyfacts; no face-statement line is labelled like the item)
- Filing: fiscal year 2020, https://www.sec.gov/Archives/edgar/data/1679788/000167978822000031/0001679788-22-000031-index.htm, https://www.sec.gov/Archives/edgar/data/1679788/000167978823000031/0001679788-23-000031-index.htm
- Statement line to look for: "gross profit" or a line worded like 'gross profit', 'gross margin', 'gross income', 'gross'
- Verdict: pending

### F1-5. av2-F1-020 (F1)
- Question: PG&E: R&D expense FY2022?
- Gold: not reported (No fact tagged ResearchAndDevelopmentExpense, ResearchAndDevelopmentExpenseExcludingAcquiredInProcessCost, ResearchAndDevelopmentInProcess (or 1 related tags) exists for this company in the facts view or in SEC companyfacts; no face-statement line is labelled like the item)
- Filing: fiscal year 2022, https://www.sec.gov/Archives/edgar/data/1004980/000100498023000029/0001004980-23-000029-index.htm
- Statement line to look for: "research and development expense" or a line worded like 'research and development', 'research development', 'r d', 'product development', 'research and development expense', 'research'
- Verdict: pending

