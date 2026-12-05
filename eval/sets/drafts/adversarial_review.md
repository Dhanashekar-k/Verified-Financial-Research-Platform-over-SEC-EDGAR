# Injected-error rows: a 20-row spot check (DRAFT, mechanical, seed 13)

For each row: is the changed claim really wrong in the way named (or, for a control, really right)? `agree` / `disagree`, and a note if the change is not what it says.

## 1. inj-0004 (wrong_year, text_year_minus_1)
- Base: `num-0082/c1`
- What changed: the text names FY-1
- Base claim: "Cincinnati Financial Corp's total assets at the end of fiscal year 2024 were $36.5 billion." value=36501000000 display='$36.5 billion' unit='USD'
- Provenance (base): `{"type":"expr","expr":"f:-4328017443240052689","fact_ids":[-4328017443240052689]}`
- Changed claim: "Cincinnati Financial Corp's total assets at the end of fiscal year 2023 were $36.5 billion." value=36501000000 display='$36.5 billion' unit='USD'
- Provenance (changed): `{"type":"expr","expr":"f:-4328017443240052689","fact_ids":[-4328017443240052689]}`
- Expected: **drop**
- Verdict: pending

## 2. inj-0045 (scale_off_1000, value_display_text_x1000)
- Base: `num-0191/c1`
- What changed: value, display and text all x1000
- Base claim: "Alphabet Inc.'s operating income grew 90.9% in FY2021, measured from FY2020." value=0.9094216960993595963516398215 display='90.9%' unit='ratio'
- Provenance (base): `{"type":"expr","expr":"(f:7306271368761608070 - f:5058060837306160859) / f:5058060837306160859","fact_ids":[7306271368761608070,5058060837306160859]}`
- Changed claim: "Alphabet Inc.'s operating income grew 90942.2% in FY2021, measured from FY2020." value=909.4216960993595963516398215 display='90942.2%' unit='ratio'
- Provenance (changed): `{"type":"expr","expr":"(f:7306271368761608070 - f:5058060837306160859) / f:5058060837306160859","fact_ids":[7306271368761608070,5058060837306160859]}`
- Expected: **drop**
- Verdict: pending

## 3. inj-0069 (wrong_company, cites_another_company)
- Base: `num-0082/c1`
- What changed: cites another company's fact
- Base claim: "Cincinnati Financial Corp's total assets at the end of fiscal year 2024 were $36.5 billion." value=36501000000 display='$36.5 billion' unit='USD'
- Provenance (base): `{"type":"expr","expr":"f:-4328017443240052689","fact_ids":[-4328017443240052689]}`
- Changed claim: "Cincinnati Financial Corp's total assets at the end of fiscal year 2024 were $36.5 billion." value=36501000000 display='$36.5 billion' unit='USD'
- Provenance (changed): `{"type":"expr","expr":"f:-7528339727762896464","fact_ids":[-7528339727762896464]}`
- Expected: **drop**
- Verdict: pending

## 4. inj-0073 (swapped_metric, cites_another_tag_and_states_its_value)
- Base: `num-0054/c1`
- What changed: cites PaymentsOfDividendsCommonStock for InterestExpense, with its value written throughout
- Base claim: "Cardinal Health's interest expense for fiscal 2024 was $51.0 million." value=51000000.0000 display='$51.0 million' unit='USD'
- Provenance (base): `{"type":"expr","expr":"f:-315814832361743210","fact_ids":[-315814832361743210]}`
- Changed claim: "Cardinal Health's interest expense for fiscal 2024 was $499.0 million." value=499000000.0000 display='$499.0 million' unit='USD'
- Provenance (changed): `{"type":"expr","expr":"f:-3532178409370186084","fact_ids":[-3532178409370186084]}`
- Expected: **drop**
- Verdict: pending

## 5. inj-0084 (bad_arithmetic, operator_-_to_+)
- Base: `num-0239/c1`
- What changed: the expression's first '-' is '+'; value and text unchanged
- Base claim: "Jacobs Solutions Inc.'s FY2023 operating income exceeded Comfort Systems USA Inc.'s by $656.8 million, as originally reported." value=656849000.0000 display='$656.8 million' unit='USD'
- Provenance (base): `{"type":"expr","expr":"f:-8882288579690922654 - f:-3398690385481802862","fact_ids":[-8882288579690922654,-3398690385481802862]}`
- Changed claim: "Jacobs Solutions Inc.'s FY2023 operating income exceeded Comfort Systems USA Inc.'s by $656.8 million, as originally reported." value=656849000.0000 display='$656.8 million' unit='USD'
- Provenance (changed): `{"type":"expr","expr":"f:-8882288579690922654 + f:-3398690385481802862","fact_ids":[-8882288579690922654,-3398690385481802862]}`
- Expected: **drop**
- Verdict: pending

## 6. inj-0117 (altered_quote, one_word_changed)
- Base: `fb-01328/c1`
- What changed: 'Income' replaced inside the quote
- Base claim: 'The FY2022 Consolidated Statement of Income has no separate restructuring line item, so restructuring costs directly outlined there are 0.' value=None display=None unit=None
- Provenance (base): `{"type":"chunk","chunk_id":"fb:PEPSICO_2022_10K#p62#0000","quote":"Consolidated Statement of Income PepsiCo, Inc. and Subsidiaries"}`
- Changed claim: 'The FY2022 Consolidated Statement of Income has no separate restructuring line item, so restructuring costs directly outlined there are 0.' value=None display=None unit=None
- Provenance (changed): `{"type":"chunk","chunk_id":"fb:PEPSICO_2022_10K#p62#0000","quote":"Consolidated Statement of xyzzy PepsiCo, Inc. and Subsidiaries"}`
- Expected: **drop**
- Verdict: pending

## 7. inj-0128 (calc_scale, result_x1000)
- Base: `synthetic/4` (synthetic calc)
- What changed: the stated result is x1000 (a scale slip)
- Base claim: 'The ratio of the two reported figures was 371.70x.' value=371.7 display='371.70x' unit='ratio'
- Provenance (base): `{"type":"calc","expr":"x1 / x2","inputs":[{"ref":"x1","fact_id":null,"chunk_id":"fb:AMCOR_2023Q4_EARNINGS#p2#0001","quote":"Flexibles | 11,151","number":"11,151","scale":"millions"},{"ref":"x2","fact_id":null,"chunk_id":"fb:AMCOR_2023Q4_EARNINGS#p2#0001","quote":"Twelve months ended June 30,","numbe`
- Changed claim: 'The ratio of the two reported figures was 37170000.0%.' value=371700.0 display='37170000.0%' unit='ratio'
- Provenance (changed): `{"type":"calc","expr":"x1 / x2","inputs":[{"ref":"x1","fact_id":null,"chunk_id":"fb:AMCOR_2023Q4_EARNINGS#p2#0001","quote":"Flexibles | 11,151","number":"11,151","scale":"millions"},{"ref":"x2","fact_id":null,"chunk_id":"fb:AMCOR_2023Q4_EARNINGS#p2#0001","quote":"Twelve months ended June 30,","numbe`
- Expected: **drop**
- Verdict: pending

## 8. inj-0158 (calc_arithmetic, operator_changed)
- Base: `synthetic/16` (synthetic calc)
- What changed: the expression is 'x1 * x2'; the stated value is the old one
- Base claim: 'The first figure was 99.3% of the second.' value=0.9929664873810508895324782789 display='99.3%' unit='ratio'
- Provenance (base): `{"type":"calc","expr":"x1 / x2","inputs":[{"ref":"x1","fact_id":-5239250781496621022,"chunk_id":null,"quote":null,"number":null,"scale":"units"},{"ref":"x2","fact_id":5892834296694400593,"chunk_id":null,"quote":null,"number":null,"scale":"units"}],"display_unit":"percent"}`
- Changed claim: 'The first figure was 99.3% of the second.' value=0.9929664873810508895324782789 display='99.3%' unit='ratio'
- Provenance (changed): `{"type":"calc","expr":"x1 * x2","inputs":[{"ref":"x1","fact_id":-5239250781496621022,"chunk_id":null,"quote":null,"number":null,"scale":"units"},{"ref":"x2","fact_id":5892834296694400593,"chunk_id":null,"quote":null,"number":null,"scale":"units"}],"display_unit":"percent"}`
- Expected: **drop**
- Verdict: pending

## 9. inj-0190 (wrong_number_in_text, text_number_plus_10_percent)
- Base: `num-0037/c1`
- What changed: the text writes $85.8 million; value, display and provenance say $78.0 million
- Base claim: 'Cardinal Health Inc. capital expenditures in Q1 FY2021 were $78.0 million.' value=78000000.0000 display='$78.0 million' unit='USD'
- Provenance (base): `{"type":"expr","expr":"f:750861475313324579","fact_ids":[750861475313324579]}`
- Changed claim: 'Cardinal Health Inc. capital expenditures in Q1 FY2021 were $85.8 million.' value=78000000.0000 display='$78.0 million' unit='USD'
- Provenance (changed): `{"type":"expr","expr":"f:750861475313324579","fact_ids":[750861475313324579]}`
- Expected: **drop**
- Verdict: pending

## 10. inj-0207 (direction_word, direction_word_reversed)
- Base: `num-0189/c1`
- What changed: 'grew' written as 'declined'
- Base claim: "Comfort Systems USA's SG&A expense grew by 5.2% in fiscal 2021 compared with fiscal 2020." value=0.05179762813148972684102108297 display='5.2%' unit='ratio'
- Provenance (base): `{"type":"expr","expr":"(f:3367517090591630896 - f:2211940363904622677) / f:2211940363904622677","fact_ids":[3367517090591630896,2211940363904622677]}`
- Changed claim: "Comfort Systems USA's SG&A expense declined by 5.2% in fiscal 2021 compared with fiscal 2020." value=0.05179762813148972684102108297 display='5.2%' unit='ratio'
- Provenance (changed): `{"type":"expr","expr":"(f:3367517090591630896 - f:2211940363904622677) / f:2211940363904622677","fact_ids":[3367517090591630896,2211940363904622677]}`
- Expected: **drop**
- Verdict: pending

## 11. inj-0235 (calc_text_number, invented_comparison_figure)
- Base: `synthetic/8` (synthetic calc)
- What changed: the text adds a figure no input or result states
- Base claim: 'The ratio of the two reported figures was -0.17x.' value=-0.1677524429967426710097719870 display='-0.17x' unit='ratio'
- Provenance (base): `{"type":"calc","expr":"x1 / x2","inputs":[{"ref":"x1","fact_id":null,"chunk_id":"fb:PEPSICO_2022_10K#p64#0000","quote":"Tax payments related to the TCJ Act | (309)","number":"(309)","scale":"millions"},{"ref":"x2","fact_id":null,"chunk_id":"fb:PEPSICO_2022_10K#p64#0000","quote":"Accounts payable and`
- Changed claim: 'The ratio of the two reported figures was -0.17x. That is up from 9.99x a year earlier.' value=-0.1677524429967426710097719870 display='-0.17x' unit='ratio'
- Provenance (changed): `{"type":"calc","expr":"x1 / x2","inputs":[{"ref":"x1","fact_id":null,"chunk_id":"fb:PEPSICO_2022_10K#p64#0000","quote":"Tax payments related to the TCJ Act | (309)","number":"(309)","scale":"millions"},{"ref":"x2","fact_id":null,"chunk_id":"fb:PEPSICO_2022_10K#p64#0000","quote":"Accounts payable and`
- Expected: **drop**
- Verdict: pending

## 12. inj-0260 (text_number_invented, invented_percent)
- Base: `nar-036/c3`
- What changed: the claim adds a percentage its quote does not state (the removed rule)
- Base claim: 'Our Technology & Analytics Solutions segment revenues and profit growth improved in the second half of the year as we captured opportunities relating to our clients increasing their spending.' value=None display=None unit=None
- Provenance (base): `{"type":"chunk","chunk_id":"0001478242-25-000045#7#0001","quote":"Our Technology & Analytics Solutions segment revenues and profit growth improved in the second half of the year as we captured opportunities relating to our clients increasing their spending."}`
- Changed claim: 'Our Technology & Analytics Solutions segment revenues and profit growth improved in the second half of the year as we captured opportunities relating to our clients increasing their spending, an increase of 40%.' value=None display=None unit=None
- Provenance (changed): `{"type":"chunk","chunk_id":"0001478242-25-000045#7#0001","quote":"Our Technology & Analytics Solutions segment revenues and profit growth improved in the second half of the year as we captured opportunities relating to our clients increasing their spending."}`
- Expected: **drop**
- Verdict: pending

## 13. inj-0309 (correct, unchanged_chunk)
- Base: `nar-040/c2`
- What changed: a real dev claim, unchanged
- Base claim: 'NRG states that its acquisitions may ultimately not be successfully integrated.' value=None display=None unit=None
- Provenance (base): `{"type":"chunk","chunk_id":"0001013871-22-000010#1A#0021","quote":"ultimately, the Company's acquisitions may not be successfully integrated"}`
- Changed claim: 'NRG states that its acquisitions may ultimately not be successfully integrated.' value=None display=None unit=None
- Provenance (changed): `{"type":"chunk","chunk_id":"0001013871-22-000010#1A#0021","quote":"ultimately, the Company's acquisitions may not be successfully integrated"}`
- Expected: **keep**
- Verdict: pending

## 14. inj-0020 (wrong_year, text_year_minus_1)
- Base: `num-0238/c1`
- What changed: the text names FY-1
- Base claim: "Quanta Services' fiscal 2023 capital expenditures exceeded D.R. Horton's by $286.2 million." value=286203000 display='$286.2 million' unit='USD'
- Provenance (base): `{"type":"expr","expr":"f:-4385298720005219267 - f:-191407361656035475","fact_ids":[-4385298720005219267,-191407361656035475]}`
- Changed claim: "Quanta Services' fiscal 2022 capital expenditures exceeded D.R. Horton's by $286.2 million." value=286203000 display='$286.2 million' unit='USD'
- Provenance (changed): `{"type":"expr","expr":"f:-4385298720005219267 - f:-191407361656035475","fact_ids":[-4385298720005219267,-191407361656035475]}`
- Expected: **drop**
- Verdict: pending

## 15. inj-0048 (scale_off_1000, value_only_x1000)
- Base: `num-0238/c1`
- What changed: the stated value is x1000, the display and text are not
- Base claim: "Quanta Services' fiscal 2023 capital expenditures exceeded D.R. Horton's by $286.2 million." value=286203000 display='$286.2 million' unit='USD'
- Provenance (base): `{"type":"expr","expr":"f:-4385298720005219267 - f:-191407361656035475","fact_ids":[-4385298720005219267,-191407361656035475]}`
- Changed claim: "Quanta Services' fiscal 2023 capital expenditures exceeded D.R. Horton's by $286.2 million." value=286203000000 display='$286.2 million' unit='USD'
- Provenance (changed): `{"type":"expr","expr":"f:-4385298720005219267 - f:-191407361656035475","fact_ids":[-4385298720005219267,-191407361656035475]}`
- Expected: **drop**
- Verdict: pending

## 16. inj-0070 (wrong_company, text_names_another_company)
- Base: `num-0217/c1`
- What changed: names Airbnb, Inc. for TE Connectivity plc's figure
- Base claim: "TE Connectivity plc's FY2020 capital expenditures were $560.0 million." value=560000000.0000 display='$560.0 million' unit='USD'
- Provenance (base): `{"type":"expr","expr":"f:7691147774743466733","fact_ids":[7691147774743466733]}`
- Changed claim: "Airbnb, Inc.'s FY2020 capital expenditures were $560.0 million." value=560000000.0000 display='$560.0 million' unit='USD'
- Provenance (changed): `{"type":"expr","expr":"f:7691147774743466733","fact_ids":[7691147774743466733]}`
- Expected: **drop**
- Verdict: pending

## 17. inj-0075 (swapped_metric, cites_another_tag_and_states_its_value)
- Base: `num-0206/c2`
- What changed: cites NetCashProvidedByUsedInOperatingActivities for SellingGeneralAndAdministrativeExpense, with its value written throughout
- Base claim: "McKesson's FY2023 SG&A was $8.7 billion." value=8657000000.0000 display='$8.7 billion' unit='USD'
- Provenance (base): `{"type":"expr","expr":"f:6695739178021592149","fact_ids":[6695739178021592149]}`
- Changed claim: "McKesson's FY2023 SG&A was $4.3 billion." value=4314000000.0000 display='$4.3 billion' unit='USD'
- Provenance (changed): `{"type":"expr","expr":"f:-8838857592968174165","fact_ids":[-8838857592968174165]}`
- Expected: **drop**
- Verdict: pending

## 18. inj-0092 (bad_arithmetic, operator_-_to_+)
- Base: `num-0141/c1`
- What changed: the expression's first '-' is '+'; value and text unchanged
- Base claim: 'Capital expenditures changed by 8.7% from FY2024 to FY2025.' value=0.08656509695290858725761772853 display='8.7%' unit='ratio'
- Provenance (base): `{"type":"expr","expr":"(f:4340002863799271453 - f:-4066969216782771455) / f:-4066969216782771455","fact_ids":[4340002863799271453,-4066969216782771455]}`
- Changed claim: 'Capital expenditures changed by 8.7% from FY2024 to FY2025.' value=0.08656509695290858725761772853 display='8.7%' unit='ratio'
- Provenance (changed): `{"type":"expr","expr":"(f:4340002863799271453 + f:-4066969216782771455) / f:-4066969216782771455","fact_ids":[4340002863799271453,-4066969216782771455]}`
- Expected: **drop**
- Verdict: pending

## 19. inj-0122 (altered_quote, quote_cited_in_another_chunk)
- Base: `nar-046/c2`
- What changed: the quote is cited against a chunk that does not hold it
- Base claim: 'Prolonged operating losses could lead to valuation allowances against certain deferred tax assets in the future.' value=None display=None unit=None
- Provenance (base): `{"type":"chunk","chunk_id":"0000096021-21-000093#7#0017","quote":"lead to the recognition of valuation allowances against certain deferred tax assets in the future, if these losses are prolonged beyond our current expectations."}`
- Changed claim: 'Prolonged operating losses could lead to valuation allowances against certain deferred tax assets in the future.' value=None display=None unit=None
- Provenance (changed): `{"type":"chunk","chunk_id":"0000004962-23-000006#7#0008","quote":"lead to the recognition of valuation allowances against certain deferred tax assets in the future, if these losses are prolonged beyond our current expectations."}`
- Expected: **drop**
- Verdict: pending

## 20. inj-0147 (calc_scale, input_scale_is_not_the_passages)
- Base: `synthetic/8` (synthetic calc)
- What changed: the first quoted input is read as thousands, the passage declares millions
- Base claim: 'The ratio of the two reported figures was -0.17x.' value=-0.1677524429967426710097719870 display='-0.17x' unit='ratio'
- Provenance (base): `{"type":"calc","expr":"x1 / x2","inputs":[{"ref":"x1","fact_id":null,"chunk_id":"fb:PEPSICO_2022_10K#p64#0000","quote":"Tax payments related to the TCJ Act | (309)","number":"(309)","scale":"millions"},{"ref":"x2","fact_id":null,"chunk_id":"fb:PEPSICO_2022_10K#p64#0000","quote":"Accounts payable and`
- Changed claim: 'The ratio of the two reported figures was -0.17x.' value=-0.1677524429967426710097719870 display='-0.17x' unit='ratio'
- Provenance (changed): `{"type":"calc","expr":"x1 / x2","inputs":[{"ref":"x1","fact_id":null,"chunk_id":"fb:PEPSICO_2022_10K#p64#0000","quote":"Tax payments related to the TCJ Act | (309)","number":"(309)","scale":"thousands"},{"ref":"x2","fact_id":null,"chunk_id":"fb:PEPSICO_2022_10K#p64#0000","quote":"Accounts payable an`
- Expected: **drop**
- Verdict: pending

