# Injected-error rows: a 20-row spot check (DRAFT, mechanical, seed 13)

For each row: is the changed claim really wrong in the way named (or, for a control, really right)? `agree` / `disagree`, and a note if the change is not what it says.

## 1. inj-0004 (wrong_year, text_year_minus_1)
- Base: `num-0029/r1`
- What changed: the text names FY-1
- Base claim: "Host Hotels & Resorts' stockholders' equity at the end of Q3 2022 was $6.8 billion." value=6812000000.0000 display='$6.8 billion' unit='USD'
- Provenance (base): `{"type":"expr","expr":"f:8086840654104523806","fact_ids":[8086840654104523806]}`
- Changed claim: "Host Hotels & Resorts' stockholders' equity at the end of Q3 2021 was $6.8 billion." value=6812000000.0000 display='$6.8 billion' unit='USD'
- Provenance (changed): `{"type":"expr","expr":"f:8086840654104523806","fact_ids":[8086840654104523806]}`
- Expected: **drop**
- Verdict: pending

## 2. inj-0045 (scale_off_1000, value_display_text_x1000)
- Base: `num-0213/c2`
- What changed: value, display and text all x1000
- Base claim: "Martin Marietta Materials' originally reported FY2023 capital expenditures were $650.3 million." value=650300000.0000 display='$650.3 million' unit='USD'
- Provenance (base): `{"type":"expr","expr":"f:6352328936734043451","fact_ids":[6352328936734043451]}`
- Changed claim: "Martin Marietta Materials' originally reported FY2023 capital expenditures were $650.3 billion." value=650300000000.0000 display='$650.3 billion' unit='USD'
- Provenance (changed): `{"type":"expr","expr":"f:6352328936734043451","fact_ids":[6352328936734043451]}`
- Expected: **drop**
- Verdict: pending

## 3. inj-0069 (wrong_company, cites_another_company)
- Base: `num-0056/c1`
- What changed: cites another company's fact
- Base claim: "Cisco Systems' capital expenditures in fiscal 2025 were $905.0 million." value=905000000.0000 display='$905.0 million' unit='USD'
- Provenance (base): `{"type":"expr","expr":"f:989620509759626690","fact_ids":[989620509759626690]}`
- Changed claim: "Cisco Systems' capital expenditures in fiscal 2025 were $905.0 million." value=905000000.0000 display='$905.0 million' unit='USD'
- Provenance (changed): `{"type":"expr","expr":"f:4340002863799271453","fact_ids":[4340002863799271453]}`
- Expected: **drop**
- Verdict: pending

## 4. inj-0079 (swapped_metric, cites_another_tag_and_states_its_value)
- Base: `num-0015/c1`
- What changed: cites InterestExpense for PaymentsToAcquirePropertyPlantAndEquipment, with its value written throughout
- Base claim: 'Capital expenditures in Q1 FY2023, as originally filed: $173.9 million.' value=173900000.0000 display='$173.9 million' unit='USD'
- Provenance (base): `{"type":"expr","expr":"f:2926904239162775443","fact_ids":[2926904239162775443]}`
- Changed claim: 'Capital expenditures in Q1 FY2023, as originally filed: $42.0 million.' value=42000000.0000 display='$42.0 million' unit='USD'
- Provenance (changed): `{"type":"expr","expr":"f:2247445281719661683","fact_ids":[2247445281719661683]}`
- Expected: **drop**
- Verdict: pending

## 5. inj-0085 (bad_arithmetic, operator_-_to_+)
- Base: `num-0135/c1`
- What changed: the expression's first '-' is '+'; value and text unchanged
- Base claim: 'Operating cash flow growth, Q1 FY2021 vs Q1 FY2020: 63.9%' value=0.6394838347710218107861701382 display='63.9%' unit='ratio'
- Provenance (base): `{"type":"expr","expr":"(f:-2522981443572401078 - f:-6981185608547439301) / f:-6981185608547439301","fact_ids":[-2522981443572401078,-6981185608547439301]}`
- Changed claim: 'Operating cash flow growth, Q1 FY2021 vs Q1 FY2020: 63.9%' value=0.6394838347710218107861701382 display='63.9%' unit='ratio'
- Provenance (changed): `{"type":"expr","expr":"(f:-2522981443572401078 + f:-6981185608547439301) / f:-6981185608547439301","fact_ids":[-2522981443572401078,-6981185608547439301]}`
- Expected: **drop**
- Verdict: pending

## 6. inj-0118 (altered_quote, one_word_changed)
- Base: `un-036/c1`
- What changed: 'goodwill' replaced inside the quote
- Base claim: 'As of December 31, 2022, no impairment of goodwill has been identified.' value=None display=None unit=None
- Provenance (base): `{"type":"chunk","chunk_id":"0001326801-23-000013#7#0025","quote":"As of December 31, 2022, no impairment of goodwill has been identified."}`
- Changed claim: 'As of December 31, 2022, no impairment of goodwill has been identified.' value=None display=None unit=None
- Provenance (changed): `{"type":"chunk","chunk_id":"0001326801-23-000013#7#0025","quote":"As of December 31, 2022, no impairment of xyzzy has been identified."}`
- Expected: **drop**
- Verdict: pending

## 7. inj-0129 (calc_scale, result_x1000)
- Base: `synthetic/7` (synthetic calc)
- What changed: the stated result is x1000 (a scale slip)
- Base claim: 'The first figure was 130.8% of the second.' value=1.308397997018462596995527694 display='130.8%' unit='ratio'
- Provenance (base): `{"type":"calc","expr":"x1 / x2","inputs":[{"ref":"x1","fact_id":-8041413208395727654,"chunk_id":null,"quote":null,"number":null,"scale":"units"},{"ref":"x2","fact_id":6886742719905631828,"chunk_id":null,"quote":null,"number":null,"scale":"units"}],"display_unit":"percent"}`
- Changed claim: 'The first figure was 130839.8% of the second.' value=1308.397997018462596995527694 display='130839.8%' unit='ratio'
- Provenance (changed): `{"type":"calc","expr":"x1 / x2","inputs":[{"ref":"x1","fact_id":-8041413208395727654,"chunk_id":null,"quote":null,"number":null,"scale":"units"},{"ref":"x2","fact_id":6886742719905631828,"chunk_id":null,"quote":null,"number":null,"scale":"units"}],"display_unit":"percent"}`
- Expected: **drop**
- Verdict: pending

## 8. inj-0159 (calc_arithmetic, operator_changed)
- Base: `synthetic/15` (synthetic calc)
- What changed: the expression is 'x1 * x2'; the stated value is the old one
- Base claim: 'The first figure was 36.8% of the second.' value=0.3675641431738992714602470700 display='36.8%' unit='ratio'
- Provenance (base): `{"type":"calc","expr":"x1 / x2","inputs":[{"ref":"x1","fact_id":1433750162490499878,"chunk_id":null,"quote":null,"number":null,"scale":"units"},{"ref":"x2","fact_id":3505856702271822205,"chunk_id":null,"quote":null,"number":null,"scale":"units"}],"display_unit":"percent"}`
- Changed claim: 'The first figure was 36.8% of the second.' value=0.3675641431738992714602470700 display='36.8%' unit='ratio'
- Provenance (changed): `{"type":"calc","expr":"x1 * x2","inputs":[{"ref":"x1","fact_id":1433750162490499878,"chunk_id":null,"quote":null,"number":null,"scale":"units"},{"ref":"x2","fact_id":3505856702271822205,"chunk_id":null,"quote":null,"number":null,"scale":"units"}],"display_unit":"percent"}`
- Expected: **drop**
- Verdict: pending

## 9. inj-0191 (wrong_number_in_text, text_number_plus_10_percent)
- Base: `num-0030/c1`
- What changed: the text writes $1.6 billion; value, display and provenance say $1.4 billion
- Base claim: 'Genuine Parts Co generated $1.4 billion in operating cash flow in fiscal 2023.' value=1435610000 display='$1.4 billion' unit='USD'
- Provenance (base): `{"type":"expr","expr":"f:1911473324735788941","fact_ids":[1911473324735788941]}`
- Changed claim: 'Genuine Parts Co generated $1.6 billion in operating cash flow in fiscal 2023.' value=1435610000 display='$1.4 billion' unit='USD'
- Provenance (changed): `{"type":"expr","expr":"f:1911473324735788941","fact_ids":[1911473324735788941]}`
- Expected: **drop**
- Verdict: pending

## 10. inj-0202 (direction_word, direction_word_reversed)
- Base: `num-0213/c3`
- What changed: 'higher' written as 'lower'
- Base claim: "SLB Limited/NV's FY2023 capital expenditures were higher than Martin Marietta Materials' by $1.3 billion." value=1288700000.0000 display='$1.3 billion' unit='USD'
- Provenance (base): `{"type":"expr","expr":"f:3653791996739575832 - f:6352328936734043451","fact_ids":[3653791996739575832,6352328936734043451]}`
- Changed claim: "SLB Limited/NV's FY2023 capital expenditures were lower than Martin Marietta Materials' by $1.3 billion." value=1288700000.0000 display='$1.3 billion' unit='USD'
- Provenance (changed): `{"type":"expr","expr":"f:3653791996739575832 - f:6352328936734043451","fact_ids":[3653791996739575832,6352328936734043451]}`
- Expected: **drop**
- Verdict: pending

## 11. inj-0220 (calc_text_number, invented_comparison_figure)
- Base: `synthetic/1` (synthetic calc)
- What changed: the text adds a figure no input or result states
- Base claim: 'The ratio of the two reported figures was 0.00x.' value=0.00002394506538547693163297621714 display='0.00x' unit='ratio'
- Provenance (base): `{"type":"calc","expr":"x1 / x2","inputs":[{"ref":"x1","fact_id":null,"chunk_id":"fb:MGMRESORTS_2022_10K#p41#0000","quote":"Year Ended December 31,","number":"31,","scale":"thousands"},{"ref":"x2","fact_id":null,"chunk_id":"fb:MGMRESORTS_2022_10K#p41#0000","quote":"Regional Operations | 1,294,630","n`
- Changed claim: 'The ratio of the two reported figures was 0.00x. That is up from 9.99x a year earlier.' value=0.00002394506538547693163297621714 display='0.00x' unit='ratio'
- Provenance (changed): `{"type":"calc","expr":"x1 / x2","inputs":[{"ref":"x1","fact_id":null,"chunk_id":"fb:MGMRESORTS_2022_10K#p41#0000","quote":"Year Ended December 31,","number":"31,","scale":"thousands"},{"ref":"x2","fact_id":null,"chunk_id":"fb:MGMRESORTS_2022_10K#p41#0000","quote":"Regional Operations | 1,294,630","n`
- Expected: **drop**
- Verdict: pending

## 12. inj-0251 (text_number_invented, invented_percent)
- Base: `nar-040/c2`
- What changed: the claim adds a percentage its quote does not state (the removed rule)
- Base claim: "Integrating acquisitions requires substantial human, financial and other resources, and the Company's acquisitions may not be successfully integrated." value=None display=None unit=None
- Provenance (base): `{"type":"chunk","chunk_id":"0001013871-22-000010#1A#0021","quote":"ultimately, the Company's acquisitions may not be successfully integrated."}`
- Changed claim: "Integrating acquisitions requires substantial human, financial and other resources, and the Company's acquisitions may not be successfully integrated, an increase of 40%." value=None display=None unit=None
- Provenance (changed): `{"type":"chunk","chunk_id":"0001013871-22-000010#1A#0021","quote":"ultimately, the Company's acquisitions may not be successfully integrated."}`
- Expected: **drop**
- Verdict: pending

## 13. inj-0304 (correct, unchanged_calc)
- Base: `synthetic/14` (synthetic calc)
- What changed: a calc claim built from the dev trace's real passage or facts
- Base claim: 'The first figure was 4.8% of the second.' value=0.04759721751609495525303462159 display='4.8%' unit='ratio'
- Provenance (base): `{"type":"calc","expr":"x1 / x2","inputs":[{"ref":"x1","fact_id":-5886184041546148252,"chunk_id":null,"quote":null,"number":null,"scale":"units"},{"ref":"x2","fact_id":715822258991750435,"chunk_id":null,"quote":null,"number":null,"scale":"units"}],"display_unit":"percent"}`
- Changed claim: 'The first figure was 4.8% of the second.' value=0.04759721751609495525303462159 display='4.8%' unit='ratio'
- Provenance (changed): `{"type":"calc","expr":"x1 / x2","inputs":[{"ref":"x1","fact_id":-5886184041546148252,"chunk_id":null,"quote":null,"number":null,"scale":"units"},{"ref":"x2","fact_id":715822258991750435,"chunk_id":null,"quote":null,"number":null,"scale":"units"}],"display_unit":"percent"}`
- Expected: **keep**
- Verdict: pending

## 14. inj-0318 (wrong_year, cites_sibling_result_fiscal_year, IN-PLAN)
- Base: `fb-01858/c1`
- What changed: cites the compiler's other result (fiscal_year 2023 -> 2024) and writes its value; the text's label words are unchanged
- Base claim: '3M paid dividends of $3.3 billion in FY2023.' value=3311000000.0000 display='$3.3 billion' unit='USD'
- Provenance (base): `{"type":"expr","expr":"f:5921128015983015106","fact_ids":[5921128015983015106]}`
- Changed claim: '3M paid dividends of $2.0 billion in FY2023.' value=1982000000.0000 display='$2.0 billion' unit='USD'
- Provenance (changed): `{"type":"expr","expr":"f:-4083738255665663629","fact_ids":[-4083738255665663629]}`
- Expected: **drop**
- Verdict: pending

## 15. inj-0328 (wrong_company, cites_sibling_result_cik, IN-PLAN)
- Base: `num-0213/c2`
- What changed: cites the compiler's other result (cik 916076 -> 87347) and writes its value; the text's label words are unchanged
- Base claim: "Martin Marietta Materials' originally reported FY2023 capital expenditures were $650.3 million." value=650300000.0000 display='$650.3 million' unit='USD'
- Provenance (base): `{"type":"expr","expr":"f:6352328936734043451","fact_ids":[6352328936734043451]}`
- Changed claim: "Martin Marietta Materials' originally reported FY2023 capital expenditures were $1.9 billion." value=1939000000.0000 display='$1.9 billion' unit='USD'
- Provenance (changed): `{"type":"expr","expr":"f:3653791996739575832","fact_ids":[3653791996739575832]}`
- Expected: **drop**
- Verdict: pending

## 16. inj-0020 (wrong_year, text_year_minus_1)
- Base: `num-0113/r1`
- What changed: the text names FY-1
- Base claim: 'Halliburton paid $576.0 million in dividends in fiscal 2023.' value=576000000.0000 display='$576.0 million' unit='USD'
- Provenance (base): `{"type":"expr","expr":"f:-8944784879953552122","fact_ids":[-8944784879953552122]}`
- Changed claim: 'Halliburton paid $576.0 million in dividends in fiscal 2022.' value=576000000.0000 display='$576.0 million' unit='USD'
- Provenance (changed): `{"type":"expr","expr":"f:-8944784879953552122","fact_ids":[-8944784879953552122]}`
- Expected: **drop**
- Verdict: pending

## 17. inj-0048 (scale_off_1000, value_only_x1000)
- Base: `num-0010/c1`
- What changed: the stated value is x1000, the display and text are not
- Base claim: 'Diamondback Energy diluted EPS for FY2021, as originally reported, was $12.30 per share.' value=12.3000 display='$12.30 per share' unit='USD/shares'
- Provenance (base): `{"type":"expr","expr":"f:1050380114985927328","fact_ids":[1050380114985927328]}`
- Changed claim: 'Diamondback Energy diluted EPS for FY2021, as originally reported, was $12.30 per share.' value=12300.0000 display='$12.30 per share' unit='USD/shares'
- Provenance (changed): `{"type":"expr","expr":"f:1050380114985927328","fact_ids":[1050380114985927328]}`
- Expected: **drop**
- Verdict: pending

## 18. inj-0070 (wrong_company, cites_another_company)
- Base: `num-0239/c3`
- What changed: cites another company's fact
- Base claim: "Jacobs Solutions Inc.'s FY2023 operating income exceeded that of Comfort Systems USA Inc. by $656.8 million." value=656849000.0000 display='$656.8 million' unit='USD'
- Provenance (base): `{"type":"expr","expr":"f:-8882288579690922654 - f:-3398690385481802862","fact_ids":[-8882288579690922654,-3398690385481802862]}`
- Changed claim: "Jacobs Solutions Inc.'s FY2023 operating income exceeded that of Comfort Systems USA Inc. by $656.8 million." value=656849000.0000 display='$656.8 million' unit='USD'
- Provenance (changed): `{"type":"expr","expr":"f:-3398690385481802862 - f:-3398690385481802862","fact_ids":[-3398690385481802862,-3398690385481802862]}`
- Expected: **drop**
- Verdict: pending

## 19. inj-0073 (swapped_metric, cites_another_tag_and_states_its_value)
- Base: `num-0054/c1`
- What changed: cites PaymentsOfDividendsCommonStock for InterestExpense, with its value written throughout
- Base claim: "Cardinal Health's interest expense for FY2024 was $51.0 million." value=51000000.0000 display='$51.0 million' unit='USD'
- Provenance (base): `{"type":"expr","expr":"f:-315814832361743210","fact_ids":[-315814832361743210]}`
- Changed claim: "Cardinal Health's interest expense for FY2024 was $499.0 million." value=499000000.0000 display='$499.0 million' unit='USD'
- Provenance (changed): `{"type":"expr","expr":"f:-3532178409370186084","fact_ids":[-3532178409370186084]}`
- Expected: **drop**
- Verdict: pending

## 20. inj-0093 (bad_arithmetic, operator_-_to_+)
- Base: `num-0154/c1`
- What changed: the expression's first '-' is '+'; value and text unchanged
- Base claim: "WEC Energy Group's operating income changed by -0.8% from fiscal year 2022 to fiscal year 2023." value=-0.008419083255378858746492048644 display='-0.8%' unit='ratio'
- Provenance (base): `{"type":"expr","expr":"(f:4380582594074077590 - f:-4125168078041530738) / f:-4125168078041530738","fact_ids":[4380582594074077590,-4125168078041530738]}`
- Changed claim: "WEC Energy Group's operating income changed by -0.8% from fiscal year 2022 to fiscal year 2023." value=-0.008419083255378858746492048644 display='-0.8%' unit='ratio'
- Provenance (changed): `{"type":"expr","expr":"(f:4380582594074077590 + f:-4125168078041530738) / f:-4125168078041530738","fact_ids":[4380582594074077590,-4125168078041530738]}`
- Expected: **drop**
- Verdict: pending

