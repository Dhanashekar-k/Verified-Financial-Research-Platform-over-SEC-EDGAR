# analyst_v2 numeric spot check (30 rows)

Bound to these drafts (promotion recomputes them; regenerate the sheet if they differ):
- sha256 family_a.jsonl 005d3c9b761c141688a8f55514a0718e903365c60ee9384c80413b9dcd9bf12a
- sha256 family_b.jsonl b422f1a0b70bbbf5da3a3c6c9063de5071a925e4b65f976bb3c3f192f71fa555
- sha256 family_c.jsonl 64a136f675111e13b0786b452f12fe013f3e1c7c8633cf9ef2cc1278ff7c057c
- sha256 family_d.jsonl 1338df0c8ee10610720e7eb48e1c8ee1b6afc1b775a6c3fdd5e30fa937278da4
- sha256 family_e.jsonl 9f30c128e09b7c8d761c926e7929c28553e1f2372aee66cedddac82ff3c61078
- sha256 family_f.jsonl 1fc07bb6536a5ce399d0b11ba21f7655cf9ac865846cbd312f0e9929cd5b4773
- sha256 family_g.jsonl 19b3f6cbe6b609bf59b8758fdb778f434fcb11fd2ceb5bc03e3c11aa6fc63be5
- sha256 splits.json f915c994e92783ae8085ebefac1baeec5dd5e2d617c9bb48d12110f542492eab
- sha256 summary.json 9d55b981f141918df66dd0301fb45985b01619ec028cedb40c118d52081b93c3

For each row open the filing and look at the statement line named below. Set the `Verdict:` line to `agree` if the line shows the SQL value (or the inputs that give it), else `disagree`. At least 28 of 30 must agree before promotion; disagreements go back for a generator fix, they are not edited away.

### 1. av2-A1-003 (A1)
- Question: What was Walt Disney Co's revenue in fiscal year 2022?
- SQL value: value = 82722000000.0000 USD
- Statement line: income statement, "revenue" (Revenues), period ending 2022-09-30, filed 2022-11-29, value 82722000000.0000, https://www.sec.gov/Archives/edgar/data/1744489/000174448922000213/0001744489-22-000213-index.htm
- Company's own year label: Walt Disney Co: fiscal year 2022 (project key 2022; its label is the same number as the project key); 10-K cover: fiscal year ended October 1, 2022 (10-K 0001744489-22-000213)
- Verdict: agree

### 2. av2-A2-025 (A2)
- Question: What were Roper Technologies' accounts receivable at the end of fiscal 2021, both as first filed and as later restated?
- SQL value: as_filed = 839400000.0000 USD; latest_restated = 687600000.0000 USD
- Statement line: balance sheet, "accounts receivable" (AccountsReceivableNetCurrent), period ending 2021-12-31, filed 2022-02-22, value 839400000.0000, https://www.sec.gov/Archives/edgar/data/882835/000088283522000012/0000882835-22-000012-index.htm
- Statement line: balance sheet, "accounts receivable" (AccountsReceivableNetCurrent), period ending 2021-12-31, filed 2023-02-27, value 687600000.0000, https://www.sec.gov/Archives/edgar/data/882835/000088283523000016/0000882835-23-000016-index.htm
- Company's own year label: ROPER TECHNOLOGIES INC: fiscal year 2021 (project key 2021; its label is the same number as the project key); 10-K cover: fiscal year ended December 31, 2021 (10-K 0000882835-22-000012)
- Verdict: agree

### 3. av2-A3-026 (A3)
- Question: Can you tell me what Centene Corp's net income was in Q4 of fiscal year 2023?
- SQL value: value = 45000000.0000 USD
- Statement line: income statement, "net income" (NetIncomeLoss), period ending 2023-12-31, filed 2024-02-20, value 2702000000.0000, https://www.sec.gov/Archives/edgar/data/1071739/000107173924000037/0001071739-24-000037-index.htm
- Statement line: income statement, "net income" (NetIncomeLoss), period ending 2023-09-30, filed 2023-10-24, value 2657000000.0000, https://www.sec.gov/Archives/edgar/data/1071739/000107173923000209/0001071739-23-000209-index.htm
- Company's own year label: CENTENE CORP: fiscal year 2023 (project key 2023; its label is the same number as the project key); 10-K cover: fiscal year ended December 31, 2023 (10-K 0001071739-24-000037)
- Verdict: agree

### 4. av2-A4-014 (A4)
- Question: What was Salesforce, Inc.'s net cash provided by operating activities for fiscal year 2022?
- SQL value: value = 6000000000.0000 USD
- Statement line: cash flow statement, "net cash provided by operating activities" (NetCashProvidedByUsedInOperatingActivities), period ending 2022-01-31, filed 2022-03-11, value 6000000000.0000, https://www.sec.gov/Archives/edgar/data/1108524/000110852422000013/0001108524-22-000013-index.htm
- Company's own year label: Salesforce, Inc.: fiscal year 2022 (project key 2021; its label is the year it ends in, one more than the project key); 10-K cover: fiscal year ended January 31, 2022 (10-K 0001108524-22-000013)
- Verdict: agree

### 5. av2-B1-015 (B1)
- Question: How much did TE Connectivity plc's income tax expense go up or down from fiscal year 2022 to fiscal year 2023? Give the dollar change and the percentage change.
- SQL value: amount = 58000000.0000 USD; percent = 0.1895424837 ratio
- Statement line: income statement, "income tax expense" (IncomeTaxExpenseBenefit), period ending 2023-09-30, filed 2023-11-13, value 364000000.0000, https://www.sec.gov/Archives/edgar/data/1385157/000155837023018833/0001558370-23-018833-index.htm
- Statement line: income statement, "income tax expense" (IncomeTaxExpenseBenefit), period ending 2022-09-30, filed 2022-11-15, value 306000000.0000, https://www.sec.gov/Archives/edgar/data/1385157/000155837022017931/0001558370-22-017931-index.htm
- Company's own year label: TE Connectivity plc: fiscal year 2022 (project key 2022; its label is the same number as the project key); 10-K cover: fiscal year ended September 30, 2022 (10-K 0001558370-22-017931)
- Company's own year label: TE Connectivity plc: fiscal year 2023 (project key 2023; its label is the same number as the project key); 10-K cover: fiscal year ended September 29, 2023 (10-K 0001558370-23-018833)
- Verdict: agree

### 6. av2-B2-023 (B2)
- Question: How did EBAY INC's total stockholders' equity trend from the end of fiscal year 2021 to the end of fiscal year 2023? Say whether it was increasing, decreasing or mixed, which year was the peak, and how many year-over-year increases there were.
- SQL value: FY2021: 9778000000.0000, FY2022: 5153000000.0000, FY2023: 6396000000.0000; mixed, peak 2021, 1 increases
- Statement line: balance sheet, "total stockholders' equity" (StockholdersEquity), period ending 2021-12-31, filed 2022-02-24, value 9778000000.0000, https://www.sec.gov/Archives/edgar/data/1065088/000106508822000006/0001065088-22-000006-index.htm
- Statement line: balance sheet, "total stockholders' equity" (StockholdersEquity), period ending 2022-12-31, filed 2023-02-23, value 5153000000.0000, https://www.sec.gov/Archives/edgar/data/1065088/000106508823000006/0001065088-23-000006-index.htm
- Statement line: balance sheet, "total stockholders' equity" (StockholdersEquity), period ending 2023-12-31, filed 2024-02-28, value 6396000000.0000, https://www.sec.gov/Archives/edgar/data/1065088/000106508824000036/0001065088-24-000036-index.htm
- Company's own year label: EBAY INC: fiscal year 2021 (project key 2021; its label is the same number as the project key); 10-K cover: fiscal year ended December 31, 2021 (10-K 0001065088-22-000006)
- Company's own year label: EBAY INC: fiscal year 2022 (project key 2022; its label is the same number as the project key); 10-K cover: fiscal year ended December 31, 2022 (10-K 0001065088-23-000006)
- Company's own year label: EBAY INC: fiscal year 2023 (project key 2023; its label is the same number as the project key); 10-K cover: fiscal year ended December 31, 2023 (10-K 0001065088-24-000036)
- Verdict: agree

### 7. av2-B3-013 (B3)
- Question: Aon CAGR in net income, FY2020 to FY2023?
- SQL value: cagr = 0.0920036791 ratio
- Statement line: income statement, "net income" (NetIncomeLoss), period ending 2020-12-31, filed 2022-02-18, value 1969000000.0000, https://www.sec.gov/Archives/edgar/data/315293/000162828022003180/0001628280-22-003180-index.htm
- Statement line: income statement, "net income" (NetIncomeLoss), period ending 2023-12-31, filed 2024-02-16, value 2564000000.0000, https://www.sec.gov/Archives/edgar/data/315293/000162828024005392/0001628280-24-005392-index.htm
- Company's own year label: Aon plc: fiscal year 2020 (project key 2020; its label is the same number as the project key); 10-K cover: fiscal year ended DECEMBER 31, 2020 (10-K 0001628280-21-002574)
- Company's own year label: Aon plc: fiscal year 2023 (project key 2023; its label is the same number as the project key); 10-K cover: fiscal year ended DECEMBER 31, 2023 (10-K 0001628280-24-005392)
- Verdict: agree

### 8. av2-C1-020 (C1)
- Question: Hey, what was Copart's working capital for fiscal year 2023?
- SQL value: current assets - current liabilities (default) = 2769835000.0000 USD
- Statement line: balance sheet, "total current assets" (AssetsCurrent), period ending 2023-07-31, filed 2023-09-28, value 3262604000.0000, https://www.sec.gov/Archives/edgar/data/900075/000090007523000034/0000900075-23-000034-index.htm
- Statement line: balance sheet, "total current liabilities" (LiabilitiesCurrent), period ending 2023-07-31, filed 2023-09-28, value 492769000.0000, https://www.sec.gov/Archives/edgar/data/900075/000090007523000034/0000900075-23-000034-index.htm
- Company's own year label: COPART INC: fiscal year 2023 (project key 2023; its label is the same number as the project key); 10-K cover: fiscal year ended July 31, 2023 (10-K 0000900075-23-000034)
- Verdict: agree

### 9. av2-C2-004 (C2)
- Question: What was Booking Holdings' debt-to-assets ratio in 2022, calculated as (current debt plus noncurrent long-term debt) divided by total assets?
- SQL value: (current debt + noncurrent long-term debt) / total assets (default) = 0.4922913134 ratio
- Statement line: balance sheet, "Short-term debt" (LongTermDebtCurrent), period ending 2022-12-31, filed 2023-02-23, value 500000000.0000, https://www.sec.gov/Archives/edgar/data/1075531/000107553123000016/0001075531-23-000016-index.htm
- Statement line: balance sheet, "noncurrent long-term debt" (LongTermDebtNoncurrent), period ending 2022-12-31, filed 2023-02-23, value 11985000000.0000, https://www.sec.gov/Archives/edgar/data/1075531/000107553123000016/0001075531-23-000016-index.htm
- Statement line: balance sheet, "total assets" (Assets), period ending 2022-12-31, filed 2023-02-23, value 25361000000.0000, https://www.sec.gov/Archives/edgar/data/1075531/000107553123000016/0001075531-23-000016-index.htm
- Company's own year label: Booking Holdings Inc.: fiscal year 2022 (project key 2022; its label is the same number as the project key); 10-K cover: fiscal year ended December 31, 2022 (10-K 0001075531-23-000016)
- Verdict: agree

### 10. av2-C3-022 (C3)
- Question: What was Walmart's return on assets in fiscal 2024? I need the number.
- SQL value: net income / average total assets (default) = 0.0625953398 ratio; year-end total assets = 0.0614542847 ratio
- Statement line: income statement, "net income" (NetIncomeLoss), period ending 2024-01-31, filed 2024-03-15, value 15511000000.0000, https://www.sec.gov/Archives/edgar/data/104169/000010416924000056/0000104169-24-000056-index.htm
- Statement line: balance sheet, "total assets" (Assets), period ending 2024-01-31, filed 2024-03-15, value 252399000000.0000, https://www.sec.gov/Archives/edgar/data/104169/000010416924000056/0000104169-24-000056-index.htm
- Statement line: balance sheet, "total assets" (Assets), period ending 2023-01-31, filed 2023-03-17, value 243197000000.0000, https://www.sec.gov/Archives/edgar/data/104169/000010416923000020/0000104169-23-000020-index.htm
- Company's own year label: Walmart Inc.: fiscal year 2024 (project key 2023; its label is the year it ends in, one more than the project key); 10-K cover: fiscal year ended January 31, 2024 (10-K 0000104169-24-000056)
- Verdict: agree

### 11. av2-C4-007 (C4)
- Question: Hey, I've been looking at TE Connectivity plc and want to know its asset turnover for fiscal 2023. That's revenue divided by the average of total assets at the beginning and end of the year. What did it come out to?
- SQL value: revenue / average total assets (default) = 0.7546477150 multiple
- Statement line: income statement, "revenue" (RevenueFromContractWithCustomerExcludingAssessedTax), period ending 2023-09-30, filed 2023-11-13, value 16034000000.0000, https://www.sec.gov/Archives/edgar/data/1385157/000155837023018833/0001558370-23-018833-index.htm
- Statement line: balance sheet, "total assets" (Assets), period ending 2023-09-30, filed 2023-11-13, value 21712000000.0000, https://www.sec.gov/Archives/edgar/data/1385157/000155837023018833/0001558370-23-018833-index.htm
- Statement line: balance sheet, "total assets" (Assets), period ending 2022-09-30, filed 2022-11-15, value 20782000000.0000, https://www.sec.gov/Archives/edgar/data/1385157/000155837022017931/0001558370-22-017931-index.htm
- Company's own year label: TE Connectivity plc: fiscal year 2023 (project key 2023; its label is the same number as the project key); 10-K cover: fiscal year ended September 29, 2023 (10-K 0001558370-23-018833)
- Verdict: agree

### 12. av2-C5-018 (C5)
- Question: What was the capital expenditure intensity of Yum! Brands, Inc. in fiscal year 2023?
- SQL value: capital expenditures / revenue (default) = 0.0402769927 ratio
- Statement line: cash flow statement, "capital expenditures" (PaymentsToAcquirePropertyPlantAndEquipment), period ending 2023-12-31, filed 2024-02-20, value 285000000.0000, https://www.sec.gov/Archives/edgar/data/1041061/000104106124000011/0001041061-24-000011-index.htm
- Statement line: income statement, "revenue" (Revenues), period ending 2023-12-31, filed 2024-02-20, value 7076000000.0000, https://www.sec.gov/Archives/edgar/data/1041061/000104106124000011/0001041061-24-000011-index.htm
- Company's own year label: YUM BRANDS INC: fiscal year 2023 (project key 2023; its label is the same number as the project key); 10-K cover: fiscal year ended December 31, 2023 (10-K 0001041061-24-000011)
- Verdict: agree

### 13. av2-D1-003 (D1)
- Question: Can you tell me which company had the larger total current liabilities at the end of fiscal year 2022, Halliburton Co or EOG Resources Inc, and by how much?
- SQL value: highest current_liabilities: EOG RESOURCES INC; current_liabilities = 168000000.0000 USD
- Statement line: balance sheet, "total current liabilities" (LiabilitiesCurrent), period ending 2022-12-31, filed 2023-02-23, value 5513000000.0000, https://www.sec.gov/Archives/edgar/data/821189/000082118923000015/0000821189-23-000015-index.htm
- Statement line: balance sheet, "total current liabilities" (LiabilitiesCurrent), period ending 2022-12-31, filed 2023-02-07, value 5345000000.0000, https://www.sec.gov/Archives/edgar/data/45012/000004501223000011/0000045012-23-000011-index.htm
- Company's own year label: HALLIBURTON CO: fiscal year 2022 (project key 2022; its label is the same number as the project key); 10-K cover: fiscal year ended December 31, 2022 (10-K 0000045012-23-000011)
- Company's own year label: EOG RESOURCES INC: fiscal year 2022 (project key 2022; its label is the same number as the project key); 10-K cover: fiscal year ended December 31, 2022 (10-K 0000821189-23-000015)
- Verdict: agree

### 14. av2-D2-045 (D2)
- Question: Put these companies in order of total current debt at the end of fiscal year 2021, lowest to highest: UNIVERSAL HEALTH SERVICES INC, MSCI Inc. and HCA Healthcare, Inc.. Total current debt means the current portion of long-term debt plus short-term borrowings, commercial paper and notes or loans payable, as each company's balance sheet shows them.
- SQL value: ascending: MSCI Inc. (0.0000) > UNIVERSAL HEALTH SERVICES INC (48409000.0000) > HCA Healthcare, Inc. (237000000.0000)
- Statement line: balance sheet, "Current portion of long-term debt" (LongTermDebtCurrent), period ending 2021-12-31, filed 2022-10-25, value 0.0000, https://www.sec.gov/Archives/edgar/data/1408198/000140819822000012/0001408198-22-000012-index.htm
- Statement line: balance sheet, "Current maturities of long-term debt" (LongTermDebtCurrent), period ending 2021-12-31, filed 2022-02-24, value 48409000.0000, https://www.sec.gov/Archives/edgar/data/352915/000156459022006717/0001564590-22-006717-index.htm
- Statement line: balance sheet, "Long-term debt due within one year" (LongTermDebtCurrent), period ending 2021-12-31, filed 2022-02-18, value 237000000.0000, https://www.sec.gov/Archives/edgar/data/860730/000119312522046707/0001193125-22-046707-index.htm
- Company's own year label: UNIVERSAL HEALTH SERVICES INC: fiscal year 2021 (project key 2021; its label is the same number as the project key); 10-K cover: fiscal year ended December 31, 2021 (10-K 0001564590-22-006717)
- Company's own year label: MSCI Inc.: fiscal year 2021 (project key 2021; its label is the same number as the project key); 10-K cover: fiscal year ended December 31, 2021 (10-K 0001564590-22-004803)
- Company's own year label: HCA Healthcare, Inc.: fiscal year 2021 (project key 2021; its label is the same number as the project key); 10-K cover: fiscal year ended December 31, 2021 (10-K 0001193125-22-046707)
- Verdict: agree checked by Claude: MSCI's own FY2021 10-K prints no current-debt line (0); UHS current maturities 48,409K; HCA debt due within one year 237M; no other current-debt lines on any of the three; MSCI < UHS < HCA

### 15. av2-D3-038 (D3)
- Question: First pick the company with the highest total current debt at the end of fiscal year 2021 from UNIVERSAL HEALTH SERVICES INC, IQVIA HOLDINGS INC., WYNN RESORTS LTD and GARTNER INC, then tell me its cash and cash equivalents at the end of fiscal year 2021. Total current debt means the current portion of long-term debt plus short-term borrowings, commercial paper and notes or loans payable, as each company's balance sheet shows them.
- SQL value: highest current_debt: IQVIA HOLDINGS INC.; cash = 1366000000.0000 USD
- Statement line: balance sheet, "Current portion of long-term debt" (LongTermDebtCurrent), period ending 2021-12-31, filed 2022-02-23, value 5931000.0000, https://www.sec.gov/Archives/edgar/data/749251/000074925122000006/0000749251-22-000006-index.htm
- Statement line: balance sheet, "Current portion of long-term debt" (LongTermDebtCurrent), period ending 2021-12-31, filed 2022-02-28, value 50000000.0000, https://www.sec.gov/Archives/edgar/data/1174922/000117492222000031/0001174922-22-000031-index.htm
- Statement line: balance sheet, "Current portion of long-term debt" (LongTermDebtCurrent), period ending 2021-12-31, filed 2022-02-16, value 91000000.0000, https://www.sec.gov/Archives/edgar/data/1478242/000147824222000041/0001478242-22-000041-index.htm
- Statement line: balance sheet, "Current maturities of long-term debt" (LongTermDebtCurrent), period ending 2021-12-31, filed 2022-02-24, value 48409000.0000, https://www.sec.gov/Archives/edgar/data/352915/000156459022006717/0001564590-22-006717-index.htm
- Statement line: balance sheet, "cash and cash equivalents" (CashAndCashEquivalentsAtCarryingValue), period ending 2021-12-31, filed 2022-02-16, value 1366000000.0000, https://www.sec.gov/Archives/edgar/data/1478242/000147824222000041/0001478242-22-000041-index.htm
- Company's own year label: UNIVERSAL HEALTH SERVICES INC: fiscal year 2021 (project key 2021; its label is the same number as the project key); 10-K cover: fiscal year ended December 31, 2021 (10-K 0001564590-22-006717)
- Company's own year label: IQVIA HOLDINGS INC.: fiscal year 2021 (project key 2021; its label is the same number as the project key); 10-K cover: fiscal year ended December 31, 2021 (10-K 0001478242-22-000041)
- Company's own year label: WYNN RESORTS LTD: fiscal year 2021 (project key 2021; its label is the same number as the project key); 10-K cover: fiscal year ended December 31, 2021 (10-K 0001174922-22-000031)
- Company's own year label: GARTNER INC: fiscal year 2021 (project key 2021; its label is the same number as the project key); 10-K cover: fiscal year ended December 31, 2021 (10-K 0000749251-22-000006)
- Verdict: agree checked by Claude: IQVIA 91M is highest (Wynn 50M, UHS 48.4M, Gartner 5.9M; no other current-debt lines); IQVIA cash and equivalents 1,366M

### 16. av2-A1-020 (A1)
- Question: WY cost of revenue FY2022? need it quick
- SQL value: value = 6564000000.0000 USD
- Statement line: income statement, "cost of revenue" (CostOfGoodsAndServicesSold), period ending 2022-12-31, filed 2023-02-17, value 6564000000.0000, https://www.sec.gov/Archives/edgar/data/106535/000095017023003217/0000950170-23-003217-index.htm
- Company's own year label: WEYERHAEUSER CO: fiscal year 2022 (project key 2022; its label is the same number as the project key); 10-K cover: fiscal year ended DECEMBER 31, 2022 (10-K 0000950170-23-003217)
- Verdict: agree

### 17. av2-A2-020 (A2)
- Question: Hey, I heard DuPont de Nemours restated its income tax expense for fiscal 2021. What did they originally report for that number, and what's the latest figure now?
- SQL value: as_filed = 392000000.0000 USD; latest_restated = 237000000.0000 USD
- Statement line: income statement, "income tax expense" (IncomeTaxExpenseBenefit), period ending 2021-12-31, filed 2022-02-11, value 392000000.0000, https://www.sec.gov/Archives/edgar/data/1666700/000166670022000009/0001666700-22-000009-index.htm
- Statement line: income statement, "income tax expense" (IncomeTaxExpenseBenefit), period ending 2021-12-31, filed 2024-02-15, value 237000000.0000, https://www.sec.gov/Archives/edgar/data/1666700/000166670024000008/0001666700-24-000008-index.htm
- Company's own year label: DuPont de Nemours, Inc.: fiscal year 2021 (project key 2021; its label is the same number as the project key); 10-K cover: fiscal year ended December 31, 2021 (10-K 0001666700-22-000009)
- Verdict: agree

### 18. av2-A3-020 (A3)
- Question: How much did American Tower spend on capital expenditures in Q4 2023?
- SQL value: value = 524600000.0000 USD
- Statement line: cash flow statement, "capital expenditures" (PaymentsToAcquirePropertyPlantAndEquipment), period ending 2023-12-31, filed 2024-02-27, value 1798100000.0000, https://www.sec.gov/Archives/edgar/data/1053507/000105350724000011/0001053507-24-000011-index.htm
- Statement line: cash flow statement, "capital expenditures" (PaymentsToAcquirePropertyPlantAndEquipment), period ending 2023-09-30, filed 2023-10-26, value 1273500000.0000, https://www.sec.gov/Archives/edgar/data/1053507/000105350723000161/0001053507-23-000161-index.htm
- Company's own year label: AMERICAN TOWER CORP /MA/: fiscal year 2023 (project key 2023; its label is the same number as the project key); 10-K cover: fiscal year ended December 31, 2023 (10-K 0001053507-24-000011)
- Verdict: agree

### 19. av2-A4-008 (A4)
- Question: What was DOLLAR GENERAL CORP's interest expense for fiscal year 2023?
- SQL value: value = 326781000.0000 USD
- Statement line: income statement, "interest expense" (InterestExpense), period ending 2024-01-31, filed 2024-03-25, value 326781000.0000, https://www.sec.gov/Archives/edgar/data/29534/000155837024003813/0001558370-24-003813-index.htm
- Company's own year label: DOLLAR GENERAL CORP: fiscal year 2023 (project key 2023; its label is the same number as the project key); 10-K cover: fiscal year ended February 2, 2024 (10-K 0001558370-24-003813)
- Verdict: agree

### 20. av2-B1-003 (B1)
- Question: Can you tell me how much Cencora, Inc.'s net cash provided by operating activities changed from fiscal year 2022 to fiscal year 2023, both in dollar amount and as a percent?
- SQL value: amount = 1208246000.0000 USD; percent = 0.4469872975 ratio
- Statement line: cash flow statement, "net cash provided by operating activities" (NetCashProvidedByUsedInOperatingActivities), period ending 2023-09-30, filed 2023-11-21, value 3911334000.0000, https://www.sec.gov/Archives/edgar/data/1140859/000114085923000197/0001140859-23-000197-index.htm
- Statement line: cash flow statement, "net cash provided by operating activities" (NetCashProvidedByUsedInOperatingActivities), period ending 2022-09-30, filed 2022-11-22, value 2703088000.0000, https://www.sec.gov/Archives/edgar/data/1140859/000114085922000098/0001140859-22-000098-index.htm
- Company's own year label: Cencora, Inc.: fiscal year 2022 (project key 2022; its label is the same number as the project key); 10-K cover: fiscal year ended September 30, 2022 (10-K 0001140859-22-000098)
- Company's own year label: Cencora, Inc.: fiscal year 2023 (project key 2023; its label is the same number as the project key); 10-K cover: fiscal year ended September 30, 2023 (10-K 0001140859-23-000197)
- Verdict: agree

### 21. av2-B2-035 (B2)
- Question: Looking at Airbnb, Inc.'s research and development expense from fiscal year 2020 to fiscal year 2023: what was the overall direction (increasing, decreasing or mixed), the peak year, and the number of years it increased?
- SQL value: FY2020: 2752872000.0000, FY2021: 1425048000.0000, FY2022: 1502000000.0000, FY2023: 1722000000.0000; mixed, peak 2020, 2 increases
- Statement line: income statement, "research and development expense" (ResearchAndDevelopmentExpense), period ending 2020-12-31, filed 2022-02-25, value 2752872000.0000, https://www.sec.gov/Archives/edgar/data/1559720/000155972022000006/0001559720-22-000006-index.htm
- Statement line: income statement, "research and development expense" (ResearchAndDevelopmentExpense), period ending 2020-12-31, filed 2023-02-17, value 2753000000.0000, https://www.sec.gov/Archives/edgar/data/1559720/000155972023000003/0001559720-23-000003-index.htm
- Statement line: income statement, "research and development expense" (ResearchAndDevelopmentExpense), period ending 2021-12-31, filed 2022-02-25, value 1425048000.0000, https://www.sec.gov/Archives/edgar/data/1559720/000155972022000006/0001559720-22-000006-index.htm
- Statement line: income statement, "research and development expense" (ResearchAndDevelopmentExpense), period ending 2021-12-31, filed 2024-02-16, value 1425000000.0000, https://www.sec.gov/Archives/edgar/data/1559720/000155972024000006/0001559720-24-000006-index.htm
- Statement line: income statement, "research and development expense" (ResearchAndDevelopmentExpense), period ending 2022-12-31, filed 2023-02-17, value 1502000000.0000, https://www.sec.gov/Archives/edgar/data/1559720/000155972023000003/0001559720-23-000003-index.htm
- Statement line: income statement, "research and development expense" (ResearchAndDevelopmentExpense), period ending 2023-12-31, filed 2024-02-16, value 1722000000.0000, https://www.sec.gov/Archives/edgar/data/1559720/000155972024000006/0001559720-24-000006-index.htm
- Company's own year label: Airbnb, Inc.: fiscal year 2020 (project key 2020; its label is the same number as the project key); 10-K cover: fiscal year ended December 31, 2021 (10-K 0001559720-22-000006)
- Company's own year label: Airbnb, Inc.: fiscal year 2021 (project key 2021; its label is the same number as the project key); 10-K cover: fiscal year ended December 31, 2021 (10-K 0001559720-22-000006)
- Company's own year label: Airbnb, Inc.: fiscal year 2022 (project key 2022; its label is the same number as the project key); 10-K cover: fiscal year ended December 31, 2022 (10-K 0001559720-23-000003)
- Company's own year label: Airbnb, Inc.: fiscal year 2023 (project key 2023; its label is the same number as the project key); 10-K cover: fiscal year ended December 31, 2023 (10-K 0001559720-24-000006)
- Verdict: agree

### 22. av2-B3-006 (B3)
- Question: What was the compound annual growth rate of Airbnb, Inc.'s research and development expense over the period from fiscal year 2020 through fiscal year 2023?
- SQL value: cagr = -0.1447710842 ratio
- Statement line: income statement, "research and development expense" (ResearchAndDevelopmentExpense), period ending 2020-12-31, filed 2022-02-25, value 2752872000.0000, https://www.sec.gov/Archives/edgar/data/1559720/000155972022000006/0001559720-22-000006-index.htm
- Statement line: income statement, "research and development expense" (ResearchAndDevelopmentExpense), period ending 2020-12-31, filed 2023-02-17, value 2753000000.0000, https://www.sec.gov/Archives/edgar/data/1559720/000155972023000003/0001559720-23-000003-index.htm
- Statement line: income statement, "research and development expense" (ResearchAndDevelopmentExpense), period ending 2023-12-31, filed 2024-02-16, value 1722000000.0000, https://www.sec.gov/Archives/edgar/data/1559720/000155972024000006/0001559720-24-000006-index.htm
- Company's own year label: Airbnb, Inc.: fiscal year 2020 (project key 2020; its label is the same number as the project key); 10-K cover: fiscal year ended December 31, 2021 (10-K 0001559720-22-000006)
- Company's own year label: Airbnb, Inc.: fiscal year 2023 (project key 2023; its label is the same number as the project key); 10-K cover: fiscal year ended December 31, 2023 (10-K 0001559720-24-000006)
- Verdict: agree

### 23. av2-C1-003 (C1)
- Question: Can you tell me what Chipotle Mexican Grill's working capital was for fiscal year 2023, meaning current assets minus current liabilities?
- SQL value: current assets - current liabilities (default) = 590088000.0000 USD
- Statement line: balance sheet, "total current assets" (AssetsCurrent), period ending 2023-12-31, filed 2024-02-08, value 1620713000.0000, https://www.sec.gov/Archives/edgar/data/1058090/000156276224000023/0001562762-24-000023-index.htm
- Statement line: balance sheet, "total current liabilities" (LiabilitiesCurrent), period ending 2023-12-31, filed 2024-02-08, value 1030625000.0000, https://www.sec.gov/Archives/edgar/data/1058090/000156276224000023/0001562762-24-000023-index.htm
- Company's own year label: CHIPOTLE MEXICAN GRILL INC: fiscal year 2023 (project key 2023; its label is the same number as the project key); 10-K cover: fiscal year ended December 31, 2023 (10-K 0001562762-24-000023)
- Verdict: agree

### 24. av2-C2-005 (C2)
- Question: Can you tell me Ross Stores' debt-to-assets ratio for fiscal year 2021, meaning (current debt plus noncurrent long-term debt) divided by total assets?
- SQL value: (current debt + noncurrent long-term debt) / total assets (default) = 0.1797858486 ratio
- Statement line: balance sheet, "Current portion of long-term debt" (LongTermDebtCurrent), period ending 2022-01-31, filed 2022-03-29, value 0.0000, https://www.sec.gov/Archives/edgar/data/745732/000074573222000014/0000745732-22-000014-index.htm
- Statement line: balance sheet, "noncurrent long-term debt" (LongTermDebtNoncurrent), period ending 2022-01-31, filed 2022-03-29, value 2452325000.0000, https://www.sec.gov/Archives/edgar/data/745732/000074573222000014/0000745732-22-000014-index.htm
- Statement line: balance sheet, "total assets" (Assets), period ending 2022-01-31, filed 2022-03-29, value 13640256000.0000, https://www.sec.gov/Archives/edgar/data/745732/000074573222000014/0000745732-22-000014-index.htm
- Company's own year label: ROSS STORES, INC.: fiscal year 2021 (project key 2021; its label is the same number as the project key); 10-K cover: fiscal year ended January 29, 2022 (10-K 0000745732-22-000014)
- Verdict: agree

### 25. av2-C3-006 (C3)
- Question: For fiscal year 2023, what was Occidental Petroleum's net profit margin, calculated as net income divided by revenue?
- SQL value: net income / revenue (default) = 0.1661889089 ratio
- Statement line: income statement, "net income" (NetIncomeLoss), period ending 2023-12-31, filed 2024-02-14, value 4696000000.0000, https://www.sec.gov/Archives/edgar/data/797468/000079746824000034/0000797468-24-000034-index.htm
- Statement line: income statement, "revenue" (Revenues), period ending 2023-12-31, filed 2024-02-14, value 28257000000.0000, https://www.sec.gov/Archives/edgar/data/797468/000079746824000034/0000797468-24-000034-index.htm
- Statement line: income statement, "revenue" (Revenues), period ending 2023-12-31, filed 2026-02-18, value 23156000000.0000, https://www.sec.gov/Archives/edgar/data/797468/000162828026009059/0001628280-26-009059-index.htm
- Company's own year label: OCCIDENTAL PETROLEUM CORP /DE/: fiscal year 2023 (project key 2023; its label is the same number as the project key); 10-K cover: fiscal year ended December 31, 2023 (10-K 0000797468-24-000034)
- Verdict: agree

### 26. av2-C4-014 (C4)
- Question: Give me Arista Networks, Inc.'s days sales outstanding for fiscal year 2023.
- SQL value: 365 x average receivables / revenue (default) = 60.6550635579 days; year-end receivables = 63.8151815784 days
- Statement line: balance sheet, "accounts receivable" (AccountsReceivableNetCurrent), period ending 2023-12-31, filed 2024-02-13, value 1024569000.0000, https://www.sec.gov/Archives/edgar/data/1596532/000159653224000043/0001596532-24-000043-index.htm
- Statement line: balance sheet, "accounts receivable" (AccountsReceivableNetCurrent), period ending 2023-12-31, filed 2025-02-19, value 1034398000.0000, https://www.sec.gov/Archives/edgar/data/1596532/000159653225000028/0001596532-25-000028-index.htm
- Statement line: balance sheet, "accounts receivable" (AccountsReceivableNetCurrent), period ending 2022-12-31, filed 2023-02-14, value 923096000.0000, https://www.sec.gov/Archives/edgar/data/1596532/000159653223000016/0001596532-23-000016-index.htm
- Statement line: income statement, "revenue" (RevenueFromContractWithCustomerExcludingAssessedTax), period ending 2023-12-31, filed 2024-02-13, value 5860168000.0000, https://www.sec.gov/Archives/edgar/data/1596532/000159653224000043/0001596532-24-000043-index.htm
- Statement line: income statement, "revenue" (RevenueFromContractWithCustomerExcludingAssessedTax), period ending 2023-12-31, filed 2026-02-17, value 5860200000.0000, https://www.sec.gov/Archives/edgar/data/1596532/000159653226000013/0001596532-26-000013-index.htm
- Company's own year label: Arista Networks, Inc.: fiscal year 2023 (project key 2023; its label is the same number as the project key); 10-K cover: fiscal year ended December 31, 2023 (10-K 0001596532-24-000043)
- Verdict: agree

### 27. av2-C5-019 (C5)
- Question: What was PACCAR Inc's capex intensity in fiscal 2023? I need the actual number.
- SQL value: capital expenditures / revenue (default) = 0.0197851250 ratio
- Statement line: cash flow statement, "capital expenditures" (PaymentsToAcquirePropertyPlantAndEquipment), period ending 2023-12-31, filed 2024-02-21, value 695000000.0000, https://www.sec.gov/Archives/edgar/data/75362/000095017024017900/0000950170-24-017900-index.htm
- Statement line: income statement, "revenue" (Revenues), period ending 2023-12-31, filed 2024-02-21, value 35127400000.0000, https://www.sec.gov/Archives/edgar/data/75362/000095017024017900/0000950170-24-017900-index.htm
- Company's own year label: PACCAR INC: fiscal year 2023 (project key 2023; its label is the same number as the project key); 10-K cover: fiscal year ended December 31, 2023 (10-K 0000950170-24-017900)
- Verdict: agree

### 28. av2-D1-005 (D1)
- Question: EQUINIX INC versus Extra Space Storage Inc.: who reported the larger cost of revenue in fiscal year 2022, and by what amount?
- SQL value: highest cost_of_revenue: EQUINIX INC; cost_of_revenue = 3316159000.0000 USD
- Statement line: income statement, "cost of revenue" (CostOfRevenue), period ending 2022-12-31, filed 2023-02-17, value 3751501000.0000, https://www.sec.gov/Archives/edgar/data/1101239/000162828023004039/0001628280-23-004039-index.htm
- Statement line: income statement, "cost of revenue" (CostOfRevenue), period ending 2022-12-31, filed 2025-02-12, value 3751000000.0000, https://www.sec.gov/Archives/edgar/data/1101239/000162828025005126/0001628280-25-005126-index.htm
- Statement line: income statement, "cost of revenue" (CostOfRevenue), period ending 2022-12-31, filed 2023-02-28, value 435342000.0000, https://www.sec.gov/Archives/edgar/data/1289490/000162828023005628/0001628280-23-005628-index.htm
- Company's own year label: EQUINIX INC: fiscal year 2022 (project key 2022; its label is the same number as the project key); 10-K cover: fiscal year ended December 31, 2022 (10-K 0001628280-23-004039)
- Company's own year label: Extra Space Storage Inc.: fiscal year 2022 (project key 2022; its label is the same number as the project key); 10-K cover: fiscal year ended December 31, 2022 (10-K 0001628280-23-005628)
- Verdict: agree checked by Claude: Equinix cost of revenues 3,751,501K vs Extra Space property operations 435,342K (its own CostOfRevenue line) = 3,316,159K; note: Extra Space also prints tenant reinsurance expense 33,560K; including it moves the difference by 1.0%, winner unchanged; ADR-092's label rule does not catch this case

### 29. av2-D2-006 (D2)
- Question: Put these companies in order of total current debt at the end of fiscal year 2022, highest to lowest: ZEBRA TECHNOLOGIES CORP, TAPESTRY, INC., HUNTINGTON INGALLS INDUSTRIES, INC., CARRIER GLOBAL Corp and Keurig Dr Pepper Inc.. Total current debt means the current portion of long-term debt plus short-term borrowings, commercial paper and notes or loans payable, as each company's balance sheet shows them.
- SQL value: descending: Keurig Dr Pepper Inc. (895000000.0000) > HUNTINGTON INGALLS INDUSTRIES, INC. (399000000.0000) > ZEBRA TECHNOLOGIES CORP (214000000.0000) > CARRIER GLOBAL Corp (140000000.0000) > TAPESTRY, INC. (31200000.0000)
- Statement line: balance sheet, "Current portion of long-term debt" (LongTermDebtCurrent), period ending 2022-12-31, filed 2023-02-07, value 140000000.0000, https://www.sec.gov/Archives/edgar/data/1783180/000178318023000012/0001783180-23-000012-index.htm
- Statement line: balance sheet, "Current portion of long-term debt" (LongTermDebtCurrent), period ending 2022-12-31, filed 2023-02-16, value 214000000.0000, https://www.sec.gov/Archives/edgar/data/877212/000087721223000025/0000877212-23-000025-index.htm
- Statement line: balance sheet, "Current debt" (LongTermDebtCurrent), period ending 2022-06-30, filed 2022-08-18, value 31200000.0000, https://www.sec.gov/Archives/edgar/data/1116132/000111613222000018/0001116132-22-000018-index.htm
- Statement line: balance sheet, "Short-term borrowings and current portion of long-term obligations" (DebtCurrent), period ending 2022-12-31, filed 2023-02-23, value 895000000.0000, https://www.sec.gov/Archives/edgar/data/1418135/000141813523000003/0001418135-23-000003-index.htm
- Statement line: balance sheet, "Current portion of long-term debt" (LongTermDebtCurrent), period ending 2022-12-31, filed 2023-02-09, value 399000000.0000, https://www.sec.gov/Archives/edgar/data/1501585/000150158523000010/0001501585-23-000010-index.htm
- Company's own year label: ZEBRA TECHNOLOGIES CORP: fiscal year 2022 (project key 2022; its label is the same number as the project key); 10-K cover: fiscal year ended December 31, 2022 (10-K 0000877212-23-000025)
- Company's own year label: TAPESTRY, INC.: fiscal year 2022 (project key 2022; its label is the same number as the project key); 10-K cover: fiscal year ended July 2, 2022 (10-K 0001116132-22-000018)
- Company's own year label: HUNTINGTON INGALLS INDUSTRIES, INC.: fiscal year 2022 (project key 2022; its label is the same number as the project key); 10-K cover: fiscal year ended December 31, 2022 (10-K 0001501585-23-000010)
- Company's own year label: CARRIER GLOBAL Corp: fiscal year 2022 (project key 2022; its label is the same number as the project key); 10-K cover: fiscal year ended December 31, 2022 (10-K 0001783180-23-000012)
- Company's own year label: Keurig Dr Pepper Inc.: fiscal year 2022 (project key 2022; its label is the same number as the project key); 10-K cover: fiscal year ended December 31, 2022 (10-K 0001418135-23-000003)
- Verdict: agree checked by Claude: Keurig Dr Pepper 895M > Huntington Ingalls 399M > Zebra 214M > Carrier 140M > Tapestry 31.2M; each is the company's only current-debt line (HII's other current lines are postretirement and workers' comp); Tapestry FY2022 ended Jul 2, 2022

### 30. av2-D3-015 (D3)
- Question: Of FREEPORT-MCMORAN INC, DEVON ENERGY CORP/DE and OCCIDENTAL PETROLEUM CORP /DE/, find the one with the highest net cash provided by operating activities in fiscal year 2021. What was its total assets at the end of fiscal year 2021?
- SQL value: highest operating_cash_flow: OCCIDENTAL PETROLEUM CORP /DE/; total_assets = 75036000000.0000 USD
- Statement line: cash flow statement, "net cash provided by operating activities" (NetCashProvidedByUsedInOperatingActivities), period ending 2021-12-31, filed 2022-02-15, value 7715000000.0000, https://www.sec.gov/Archives/edgar/data/831259/000083125922000009/0000831259-22-000009-index.htm
- Statement line: cash flow statement, "net cash provided by operating activities" (NetCashProvidedByUsedInOperatingActivities), period ending 2021-12-31, filed 2022-02-24, value 10434000000.0000, https://www.sec.gov/Archives/edgar/data/797468/000079746822000008/0000797468-22-000008-index.htm
- Statement line: cash flow statement, "net cash provided by operating activities" (NetCashProvidedByUsedInOperatingActivities), period ending 2021-12-31, filed 2024-02-28, value 4899000000.0000, https://www.sec.gov/Archives/edgar/data/1090012/000095017024021781/0000950170-24-021781-index.htm
- Statement line: balance sheet, "total assets" (Assets), period ending 2021-12-31, filed 2022-02-24, value 75036000000.0000, https://www.sec.gov/Archives/edgar/data/797468/000079746822000008/0000797468-22-000008-index.htm
- Company's own year label: FREEPORT-MCMORAN INC: fiscal year 2021 (project key 2021; its label is the same number as the project key); 10-K cover: fiscal year ended December 31, 2021 (10-K 0000831259-22-000009)
- Company's own year label: DEVON ENERGY CORP/DE: fiscal year 2021 (project key 2021; its label is the same number as the project key); 10-K cover: fiscal year ended December 31, 2021 (10-K 0001564590-22-005321)
- Company's own year label: OCCIDENTAL PETROLEUM CORP /DE/: fiscal year 2021 (project key 2021; its label is the same number as the project key); 10-K cover: fiscal year ended December 31, 2021 (10-K 0000797468-22-000008)
- Verdict: agree

## F1 missing-fact check (5 rows)

The gold for these rows is that the filing does not report the item. Open the filing and read the balance sheet, the income statement and the cash flow statement. Set the `Verdict:` line to `agree` if no line on any of them is the item (under any label, including a line that uses the company's own tag), else `disagree`. Every F1 row should agree; a disagreement means the generator's absence rule has a hole and goes back for a fix.

### F1-1. av2-F1-014 (F1)
- Question: How much research and development expense did MCDONALDS CORP report for fiscal year 2021?
- Gold: not reported (No fact tagged ResearchAndDevelopmentExpense, ResearchAndDevelopmentExpenseExcludingAcquiredInProcessCost, ResearchAndDevelopmentInProcess (or 1 related tags) exists for this company in the facts view or in SEC companyfacts; no face-statement line is labelled like the item)
- Filing: fiscal year 2021, https://www.sec.gov/Archives/edgar/data/63908/000006390822000011/0000063908-22-000011-index.htm
- Statement line to look for: "research and development expense" or a line worded like 'research and development', 'research development', 'r d', 'product development', 'research and development expense', 'research'
- Company's own year label: MCDONALDS CORP: fiscal year 2021 (project key 2021; its label is the same number as the project key); 10-K cover: fiscal year ended December 31, 2021 (10-K 0000063908-22-000011)
- Verdict: agree

### F1-2. av2-F1-023 (F1)
- Question: Blackstone cost of revenue FY2021?
- Gold: not reported (No fact tagged CostOfRevenue, CostOfGoodsAndServicesSold, CostOfGoodsSold (or 1 related tags) exists for this company in the facts view or in SEC companyfacts; no face-statement line is labelled like the item)
- Filing: fiscal year 2021, https://www.sec.gov/Archives/edgar/data/1393818/000119312522054433/0001193125-22-054433-index.htm
- Statement line to look for: "cost of revenue" or a line worded like 'cost of revenue', 'cost of revenues', 'costs of revenue', 'cost of sales', 'cost of goods sold', 'cost of products'
- Company's own year label: Blackstone Inc.: fiscal year 2021 (project key 2021; its label is the same number as the project key); 10-K cover: fiscal year ended DECEMBER 31, 2021 (10-K 0001193125-22-054433)
- Verdict: agree

### F1-3. av2-F1-017 (F1)
- Question: Verisk inventory FY2022? terse
- Gold: not reported (No fact tagged InventoryNet, InventoryFinishedGoods, InventoryFinishedGoodsNetOfReserves (or 5 related tags) exists for this company in the facts view or in SEC companyfacts; no face-statement line is labelled like the item)
- Filing: fiscal year 2022, https://www.sec.gov/Archives/edgar/data/1442145/000143774923004945/0001437749-23-004945-index.htm
- Statement line to look for: "inventory" or a line worded like 'inventory', 'inventories', 'merchandise', 'finished goods', 'inventor'
- Company's own year label: Verisk Analytics, Inc.: fiscal year 2022 (project key 2022; its label is the same number as the project key); 10-K cover: fiscal year ended December 31, 2022 (10-K 0001437749-23-004945)
- Verdict: agree

### F1-4. av2-F1-005 (F1)
- Question: What was Coinbase Global, Inc.'s gross profit in fiscal year 2020?
- Gold: not reported (No fact tagged GrossProfit exists for this company in the facts view or in SEC companyfacts; no face-statement line is labelled like the item)
- Filing: fiscal year 2020, https://www.sec.gov/Archives/edgar/data/1679788/000167978822000031/0001679788-22-000031-index.htm, https://www.sec.gov/Archives/edgar/data/1679788/000167978823000031/0001679788-23-000031-index.htm
- Statement line to look for: "gross profit" or a line worded like 'gross profit', 'gross margin', 'gross income', 'gross'
- Company's own year label: Coinbase Global, Inc.: fiscal year 2020 (project key 2020; its label is the same number as the project key); 10-K cover: fiscal year ended December 31, 2021 (10-K 0001679788-22-000031)
- Verdict: agree

### F1-5. av2-F1-020 (F1)
- Question: PG&E: R&D expense FY2022?
- Gold: not reported (No fact tagged ResearchAndDevelopmentExpense, ResearchAndDevelopmentExpenseExcludingAcquiredInProcessCost, ResearchAndDevelopmentInProcess (or 1 related tags) exists for this company in the facts view or in SEC companyfacts; no face-statement line is labelled like the item)
- Filing: fiscal year 2022, https://www.sec.gov/Archives/edgar/data/1004980/000100498023000029/0001004980-23-000029-index.htm
- Statement line to look for: "research and development expense" or a line worded like 'research and development', 'research development', 'r d', 'product development', 'research and development expense', 'research'
- Company's own year label: PG&E Corp: fiscal year 2022 (project key 2022; its label is the same number as the project key); 10-K cover: fiscal year ended December 31, 2022 (10-K 0001004980-23-000029)
- Verdict: agree

