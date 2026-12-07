# Legacy gold: year labels under ADR-087 (review)

Only the year label of each question changes, to the company's own. Set each `Decision:` to `accept` (use the corrected question), `edit` (change the `Corrected question:` line first) or `reject` (leave the gold as it is). Then YOU run `uv run python -m eval.gen.legacy_relabel promote --verified-by "<your name>"` (or `make promote-legacy-relabel VERIFIED_BY="<your name>"`); it refuses while any decision is `pending`. The gold values, fact ids and every other field never change.

Gold files read (not changed): numeric_auto.jsonl dbb21af9c98b, narrative.jsonl 8a4a844ee6ac.

### num-0067 (numeric_auto.jsonl, dev)
- Current question: What was the net cash provided by operating activities for Salesforce, Inc. in fiscal year 2022?
- Corrected question: What was the net cash provided by operating activities for Salesforce, Inc. in fiscal year 2023?
- Period end (gold): 2023-01-31 (FY)
- Company's own year label: Salesforce, Inc.: fiscal year 2023 (project key 2022; its label is the year it ends in, one more than the project key); 10-K cover: fiscal year ended January 31, 2023 (10-K 0001108524-23-000011)
- Filing: https://www.sec.gov/Archives/edgar/data/1108524/000110852423000011/ (0001108524-23-000011)
- Gold value (unchanged): 7111000000 USD
- Checked by: Claude (the cited 10-K's own fiscal-year focus and period end match the corrected label)
- Decision: accept

### num-0202 (numeric_auto.jsonl, dev)
- Current question: In fiscal year 2023, how much more net cash from operating activities did McKesson Corp generate compared with TE Connectivity plc?
- Corrected question: In fiscal year 2024 (McKesson Corp) and fiscal year 2023 (TE Connectivity plc), how much more net cash from operating activities did McKesson Corp generate compared with TE Connectivity plc?
- Period end (gold): 2024-03-31 (FY)
- Company's own year label: MCKESSON CORP: fiscal year 2024 (project key 2023; its label is the year it ends in, one more than the project key); 10-K cover: fiscal year ended March 31, 2024 (10-K 0000927653-24-000035)
- Company's own year label: TE Connectivity plc: fiscal year 2023 (project key 2023; its label is the same number as the project key); 10-K cover: fiscal year ended September 29, 2023 (10-K 0001558370-23-018833)
- Filing: https://www.sec.gov/Archives/edgar/data/927653/000092765324000035/ (0000927653-24-000035)
- Filing: https://www.sec.gov/Archives/edgar/data/1385157/000155837023018833/ (0001558370-23-018833)
- Gold value (unchanged): 1182000000 USD
- Checked by: Claude (the cited 10-K's own fiscal-year focus and period end match the corrected label)
- Decision: accept

### num-0206 (numeric_auto.jsonl, dev)
- Current question: MCK vs CAH SG&A FY2023 as originally reported: how much higher was McKesson's?
- Corrected question: MCK FY2024 vs CAH FY2023 SG&A as originally reported: how much higher was McKesson's?
- Period end (gold): 2024-03-31 (FY)
- Company's own year label: MCKESSON CORP: fiscal year 2024 (project key 2023; its label is the year it ends in, one more than the project key); 10-K cover: fiscal year ended March 31, 2024 (10-K 0000927653-24-000035)
- Company's own year label: CARDINAL HEALTH INC: fiscal year 2023 (project key 2023; its label is the same number as the project key); 10-K cover: fiscal year ended June 30, 2023 (10-K 0000721371-23-000060)
- Filing: https://www.sec.gov/Archives/edgar/data/927653/000092765324000035/ (0000927653-24-000035)
- Filing: https://www.sec.gov/Archives/edgar/data/721371/000072137123000060/ (0000721371-23-000060)
- Gold value (unchanged): 3823000000 USD
- Checked by: Claude (the cited 10-K's own fiscal-year focus and period end match the corrected label)
- Decision: accept

### nar-033 (narrative.jsonl, dev)
- Current question: In Salesforce's fiscal 2021 10-K risk factors, what financial-market, investment, and equity-compensation related factors does the company say could cause its quarterly operating results to vary widely, and what could happen to its stock price if it misses expectations?
- Corrected question: In Salesforce's fiscal 2022 10-K risk factors, what financial-market, investment, and equity-compensation related factors does the company say could cause its quarterly operating results to vary widely, and what could happen to its stock price if it misses expectations?
- Period end (gold): not recorded (a narrative row; its gold is a 10-K passage)
- Company's own year label: Salesforce, Inc.: fiscal year 2022 (project key 2021; its label is the year it ends in, one more than the project key); 10-K cover: fiscal year ended January 31, 2022 (10-K 0001108524-22-000013)
- Filing: https://www.sec.gov/Archives/edgar/data/1108524/000110852422000013/ (0001108524-22-000013)
- Gold: gold points (unchanged)
- Checked by: Claude (the cited 10-K's own fiscal-year focus and period end match the corrected label)
- Decision: accept

### num-0008 (numeric_auto.jsonl, test)
- Current question: What were the capital expenditures of TJX Companies Inc /DE/ in the first quarter (Q1) of fiscal year 2022, as originally reported?
- Corrected question: What were the capital expenditures of TJX Companies Inc /DE/ in the first quarter (Q1) of fiscal year 2023, as originally reported?
- Period end (gold): 2022-04-30 (Q1)
- Company's own year label: TJX COMPANIES INC /DE/: fiscal year 2023 (project key 2022; its label is the year it ends in, one more than the project key); 10-K cover: fiscal year ended January 28, 2023 (10-K 0000109198-23-000004)
- Filing: https://www.sec.gov/Archives/edgar/data/109198/000010919823000004/ (0000109198-23-000004)
- Gold value (unchanged): 314351000 USD
- Checked by: Claude (the cited 10-K's own fiscal-year focus and period end match the corrected label)
- Decision: accept

### num-0016 (numeric_auto.jsonl, test)
- Current question: What was Marvell Technology's noncurrent long-term debt at the end of fiscal 2021, as originally reported?
- Corrected question: What was Marvell Technology's noncurrent long-term debt at the end of fiscal 2022, as originally reported?
- Period end (gold): 2022-01-31 (FY)
- Company's own year label: Marvell Technology, Inc.: fiscal year 2022 (project key 2021; its label is the year it ends in, one more than the project key); 10-K cover: fiscal year ended January 29, 2022 (10-K 0001835632-22-000016)
- Filing: https://www.sec.gov/Archives/edgar/data/1835632/000183563222000016/ (0001835632-22-000016)
- Gold value (unchanged): 4484811000 USD
- Checked by: Claude (the cited 10-K's own fiscal-year focus and period end match the corrected label)
- Decision: accept

### num-0042 (numeric_auto.jsonl, test)
- Current question: What was the interest expense reported by McKesson Corporation for the second quarter (Q2) of fiscal year 2021?
- Corrected question: What was the interest expense reported by McKesson Corporation for the second quarter (Q2) of fiscal year 2022?
- Period end (gold): 2021-09-30 (Q2)
- Company's own year label: MCKESSON CORP: fiscal year 2022 (project key 2021; its label is the year it ends in, one more than the project key); 10-K cover: fiscal year ended March 31, 2022 (10-K 0000927653-22-000051)
- Filing: https://www.sec.gov/Archives/edgar/data/927653/000092765322000051/ (0000927653-22-000051)
- Gold value (unchanged): 45000000 USD
- Checked by: Claude (the cited 10-K's own fiscal-year focus and period end match the corrected label)
- Decision: accept

### num-0074 (numeric_auto.jsonl, test)
- Current question: What were Best Buy Co., Inc.'s capital expenditures for fiscal year 2021?
- Corrected question: What were Best Buy Co., Inc.'s capital expenditures for fiscal year 2022?
- Period end (gold): 2022-01-31 (FY)
- Company's own year label: BEST BUY CO INC: fiscal year 2022 (project key 2021; its label is the year it ends in, one more than the project key); 10-K cover: fiscal year ended January 29, 2022 (10-K 0000764478-22-000008)
- Filing: https://www.sec.gov/Archives/edgar/data/764478/000076447822000008/ (0000764478-22-000008)
- Gold value (unchanged): 737000000 USD
- Checked by: Claude (the cited 10-K's own fiscal-year focus and period end match the corrected label)
- Decision: accept

### num-0084 (numeric_auto.jsonl, test)
- Current question: Workday Q2 FY2022 operating cash flow?
- Corrected question: Workday Q2 FY2023 operating cash flow?
- Period end (gold): 2022-07-31 (Q2)
- Company's own year label: Workday, Inc.: fiscal year 2023 (project key 2022; its label is the year it ends in, one more than the project key); 10-K cover: fiscal year ended January 31, 2023 (10-K 0001327811-23-000024)
- Filing: https://www.sec.gov/Archives/edgar/data/1327811/000132781123000024/ (0001327811-23-000024)
- Gold value (unchanged): 114358000 USD
- Checked by: Claude (the cited 10-K's own fiscal-year focus and period end match the corrected label)
- Decision: accept

### num-0103 (numeric_auto.jsonl, test)
- Current question: How much cash and cash equivalents did McKesson have at the end of Q2 2023?
- Corrected question: How much cash and cash equivalents did McKesson have at the end of Q2 2024?
- Period end (gold): 2023-09-30 (Q2)
- Company's own year label: MCKESSON CORP: fiscal year 2024 (project key 2023; its label is the year it ends in, one more than the project key); 10-K cover: fiscal year ended March 31, 2024 (10-K 0000927653-24-000035)
- Filing: https://www.sec.gov/Archives/edgar/data/927653/000092765324000035/ (0000927653-24-000035)
- Gold value (unchanged): 2524000000 USD
- Checked by: Claude (the cited 10-K's own fiscal-year focus and period end match the corrected label)
- Decision: accept

### num-0129 (numeric_auto.jsonl, test)
- Current question: McKesson capex % chg Q1 FY2020 to Q1 FY2021?
- Corrected question: McKesson capex % chg Q1 FY2021 to Q1 FY2022?
- Period end (gold): 2021-06-30 (Q1)
- Company's own year label: MCKESSON CORP: fiscal year 2021 (project key 2020; its label is the year it ends in, one more than the project key); 10-K cover: fiscal year ended March 31, 2021 (10-K 0000927653-21-000039)
- Company's own year label: MCKESSON CORP: fiscal year 2022 (project key 2021; its label is the year it ends in, one more than the project key); 10-K cover: fiscal year ended March 31, 2022 (10-K 0000927653-22-000051)
- Filing: https://www.sec.gov/Archives/edgar/data/927653/000092765321000039/ (0000927653-21-000039)
- Filing: https://www.sec.gov/Archives/edgar/data/927653/000092765322000051/ (0000927653-22-000051)
- Gold value (unchanged): 0.2916666667 ratio
- Checked by: Claude (the cited 10-K's own fiscal-year focus and period end match the corrected label)
- Decision: accept

### num-0198 (numeric_auto.jsonl, test)
- Current question: How much did McKesson's interest expense change in percentage terms between fiscal 2021 and fiscal 2022?
- Corrected question: How much did McKesson's interest expense change in percentage terms between fiscal 2022 and fiscal 2023?
- Period end (gold): 2023-03-31 (FY)
- Company's own year label: MCKESSON CORP: fiscal year 2022 (project key 2021; its label is the year it ends in, one more than the project key); 10-K cover: fiscal year ended March 31, 2022 (10-K 0000927653-22-000051)
- Company's own year label: MCKESSON CORP: fiscal year 2023 (project key 2022; its label is the year it ends in, one more than the project key); 10-K cover: fiscal year ended March 31, 2023 (10-K 0000927653-23-000038)
- Filing: https://www.sec.gov/Archives/edgar/data/927653/000092765322000051/ (0000927653-22-000051)
- Filing: https://www.sec.gov/Archives/edgar/data/927653/000092765323000038/ (0000927653-23-000038)
- Gold value (unchanged): 0.393258427 ratio
- Checked by: Claude (the cited 10-K's own fiscal-year focus and period end match the corrected label)
- Decision: accept

### num-0209 (numeric_auto.jsonl, test)
- Current question: Flex vs Dover: noncurrent LT debt gap at FY2021 end, how much higher is Flex's?
- Corrected question: Flex FY2022 vs Dover FY2021: noncurrent LT debt gap at year end, how much higher is Flex's?
- Period end (gold): 2022-03-31 (FY)
- Company's own year label: FLEX LTD.: fiscal year 2022 (project key 2021; its label is the year it ends in, one more than the project key); 10-K cover: fiscal year ended March 31, 2022 (10-K 0000866374-22-000035)
- Company's own year label: DOVER Corp: fiscal year 2021 (project key 2021; its label is the same number as the project key); 10-K cover: fiscal year ended December 31, 2021 (10-K 0000029905-22-000009)
- Filing: https://www.sec.gov/Archives/edgar/data/866374/000086637422000035/ (0000866374-22-000035)
- Filing: https://www.sec.gov/Archives/edgar/data/29905/000002990522000009/ (0000029905-22-000009)
- Gold value (unchanged): 229286000 USD
- Checked by: Claude (the cited 10-K's own fiscal-year focus and period end match the corrected label)
- Decision: accept

### nar-030 (narrative.jsonl, test)
- Current question: In Best Buy's fiscal 2021 10-K critical accounting estimates, what judgments does management cite in estimating vendor allowances, and how stable is the vendor funding deferral?
- Corrected question: In Best Buy's fiscal 2022 10-K critical accounting estimates, what judgments does management cite in estimating vendor allowances, and how stable is the vendor funding deferral?
- Period end (gold): not recorded (a narrative row; its gold is a 10-K passage)
- Company's own year label: BEST BUY CO INC: fiscal year 2022 (project key 2021; its label is the year it ends in, one more than the project key); 10-K cover: fiscal year ended January 29, 2022 (10-K 0000764478-22-000008)
- Filing: https://www.sec.gov/Archives/edgar/data/764478/000076447822000008/ (0000764478-22-000008)
- Gold: gold points (unchanged)
- Checked by: Claude (the cited 10-K's own fiscal-year focus and period end match the corrected label)
- Decision: accept
