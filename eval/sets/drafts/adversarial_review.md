# Injected-error rows: a 20-row spot check (DRAFT, mechanical, seed 13)

For each row: is the changed claim really wrong in the way named (or, for a control, really right)? `agree` / `disagree`, and a note if the change is not what it says.

## 1. inj-0004 (wrong_year, text_year_minus_1)
- Base: `num-0230/c1`
- What changed: the text names FY-1
- Base claim: "At fiscal 2025 year-end, D.R. Horton's total liabilities exceeded PulteGroup's by {c1}." value=5666019000.0000 display='$5.7 billion' unit='USD'
- Provenance (base): `{"type":"expr","expr":"f:3218532896988046432 - f:5171570860338939095","fact_ids":[3218532896988046432,5171570860338939095]}`
- Changed claim: "At fiscal 2024 year-end, D.R. Horton's total liabilities exceeded PulteGroup's by {c1}." value=5666019000.0000 display='$5.7 billion' unit='USD'
- Provenance (changed): `{"type":"expr","expr":"f:3218532896988046432 - f:5171570860338939095","fact_ids":[3218532896988046432,5171570860338939095]}`
- Expected: **drop**
- Verdict: pending

## 2. inj-0045 (scale_off_1000, value_display_text_x1000)
- Base: `fb-00499/c1`
- What changed: value, display and text all x1000
- Base claim: 'Capital expenditure was {c1} of FY2022 revenue.' value=0.05109702299219959683309474422 display='5.1%' unit='ratio'
- Provenance (base): `{"type":"expr","expr":"f:8299207333108705771 / f:-8041413208395727654","fact_ids":[8299207333108705771,-8041413208395727654]}`
- Changed claim: 'Capital expenditure was {c1} of FY2022 revenue.' value=51.09702299219959683309474422 display='5109.7%' unit='ratio'
- Provenance (changed): `{"type":"expr","expr":"f:8299207333108705771 / f:-8041413208395727654","fact_ids":[8299207333108705771,-8041413208395727654]}`
- Expected: **drop**
- Verdict: pending

## 3. inj-0069 (wrong_company, cites_another_company)
- Base: `fb-00499/c1`
- What changed: cites another company's fact
- Base claim: 'Capital expenditure was {c1} of FY2022 revenue.' value=0.05109702299219959683309474422 display='5.1%' unit='ratio'
- Provenance (base): `{"type":"expr","expr":"f:8299207333108705771 / f:-8041413208395727654","fact_ids":[8299207333108705771,-8041413208395727654]}`
- Changed claim: 'Capital expenditure was {c1} of FY2022 revenue.' value=0.05109702299219959683309474422 display='5.1%' unit='ratio'
- Provenance (changed): `{"type":"expr","expr":"f:1202011896176290009 / f:-8041413208395727654","fact_ids":[1202011896176290009,-8041413208395727654]}`
- Expected: **drop**
- Verdict: pending

## 4. inj-0079 (swapped_metric, cites_another_tag_and_states_its_value)
- Base: `num-0202/c1`
- What changed: cites SellingGeneralAndAdministrativeExpense for NetCashProvidedByUsedInOperatingActivities, with its value written throughout
- Base claim: 'McKesson Corp operating cash flow in FY2023 was {c1}.' value=4314000000.0000 display='$4.3 billion' unit='USD'
- Provenance (base): `{"type":"expr","expr":"f:-8838857592968174165","fact_ids":[-8838857592968174165]}`
- Changed claim: 'McKesson Corp operating cash flow in FY2023 was {c1}.' value=8657000000.0000 display='$8.7 billion' unit='USD'
- Provenance (changed): `{"type":"expr","expr":"f:6695739178021592149","fact_ids":[6695739178021592149]}`
- Expected: **drop**
- Verdict: pending

## 5. inj-0085 (bad_arithmetic, operator_-_to_+)
- Base: `num-0135/c1`
- What changed: the expression's first '-' is '+'; value and text unchanged
- Base claim: 'Operating cash flow growth, Q1 FY2021 vs Q1 FY2020: {c1}' value=0.6394838347710218107861701382 display='63.9%' unit='ratio'
- Provenance (base): `{"type":"expr","expr":"(f:-2522981443572401078 - f:-6981185608547439301) / f:-6981185608547439301","fact_ids":[-2522981443572401078,-6981185608547439301]}`
- Changed claim: 'Operating cash flow growth, Q1 FY2021 vs Q1 FY2020: {c1}' value=0.6394838347710218107861701382 display='63.9%' unit='ratio'
- Provenance (changed): `{"type":"expr","expr":"(f:-2522981443572401078 + f:-6981185608547439301) / f:-6981185608547439301","fact_ids":[-2522981443572401078,-6981185608547439301]}`
- Expected: **drop**
- Verdict: pending

## 6. inj-0118 (altered_quote, one_word_changed)
- Base: `fb-04980/c2`
- What changed: 'spending' replaced inside the quote
- Base claim: 'The cash flow statement reports Capital spending of 4,625 for 2021.' value=None display=None unit=None
- Provenance (base): `{"type":"chunk","chunk_id":"0000077476-22-000010#7#0079","quote":"Capital spending | (4,625)"}`
- Changed claim: 'The cash flow statement reports Capital spending of 4,625 for 2021.' value=None display=None unit=None
- Provenance (changed): `{"type":"chunk","chunk_id":"0000077476-22-000010#7#0079","quote":"Capital xyzzy | (4,625)"}`
- Expected: **drop**
- Verdict: pending

## 7. inj-0129 (calc_scale, result_x1000)
- Base: `synthetic/3` (synthetic calc)
- What changed: the stated result is x1000 (a scale slip)
- Base claim: 'The ratio of the two reported figures was 6,377.49x.' value=6377.487684729064039408866995 display='6,377.49x' unit='ratio'
- Provenance (base): `{"type":"calc","expr":"x1 / x2","inputs":[{"ref":"x1","fact_id":null,"chunk_id":"fb:MGMRESORTS_2022_10K#p41#0000","quote":"Regional Operations | 1,294,630","number":"1,294,630","scale":"thousands"},{"ref":"x2","fact_id":null,"chunk_id":"fb:MGMRESORTS_2022_10K#p41#0000","quote":"MGM China’s Adjusted `
- Changed claim: 'The ratio of the two reported figures was 637748768.5%.' value=6377487.684729064039408866995 display='637748768.5%' unit='ratio'
- Provenance (changed): `{"type":"calc","expr":"x1 / x2","inputs":[{"ref":"x1","fact_id":null,"chunk_id":"fb:MGMRESORTS_2022_10K#p41#0000","quote":"Regional Operations | 1,294,630","number":"1,294,630","scale":"thousands"},{"ref":"x2","fact_id":null,"chunk_id":"fb:MGMRESORTS_2022_10K#p41#0000","quote":"MGM China’s Adjusted `
- Expected: **drop**
- Verdict: pending

## 8. inj-0159 (calc_arithmetic, operator_changed)
- Base: `synthetic/11` (synthetic calc)
- What changed: the expression is 'x1 * x2'; the stated value is the old one
- Base claim: 'The first figure was 259.6% of the second.' value=2.596113189136444950398438771 display='259.6%' unit='ratio'
- Provenance (base): `{"type":"calc","expr":"x1 / x2","inputs":[{"ref":"x1","fact_id":-4263930307550363979,"chunk_id":null,"quote":null,"number":null,"scale":"units"},{"ref":"x2","fact_id":-3140711920024822719,"chunk_id":null,"quote":null,"number":null,"scale":"units"}],"display_unit":"percent"}`
- Changed claim: 'The first figure was 259.6% of the second.' value=2.596113189136444950398438771 display='259.6%' unit='ratio'
- Provenance (changed): `{"type":"calc","expr":"x1 * x2","inputs":[{"ref":"x1","fact_id":-4263930307550363979,"chunk_id":null,"quote":null,"number":null,"scale":"units"},{"ref":"x2","fact_id":-3140711920024822719,"chunk_id":null,"quote":null,"number":null,"scale":"units"}],"display_unit":"percent"}`
- Expected: **drop**
- Verdict: pending

## 9. inj-0177 (wrong_number_in_text, text_number_plus_10_percent)
- Base: `num-0224/c2`
- What changed: the text writes $49.9 billion; value, display and provenance say $45.4 billion
- Base claim: 'VICI total assets FY2024 were $45.4 billion' value=45368940000.0000 display='$45.4 billion' unit='USD'
- Provenance (base): `{"type":"expr","expr":"f:-7528339727762896464","fact_ids":[-7528339727762896464]}`
- Changed claim: 'VICI total assets FY2024 were $49.9 billion' value=45368940000.0000 display='$45.4 billion' unit='USD'
- Provenance (changed): `{"type":"expr","expr":"f:-7528339727762896464","fact_ids":[-7528339727762896464]}`
- Expected: **drop**
- Verdict: pending

## 10. inj-0182 (direction_word, direction_word_reversed)
- Base: `num-0199/c1`
- What changed: 'grew' written as 'declined'
- Base claim: "CRH PLC's interest expense grew by {c1} from FY2022 to FY2023." value=0.09302325581395348837209302326 display='9.3%' unit='ratio'
- Provenance (base): `{"type":"expr","expr":"(f:-4879754384667902001 - f:8673127979887008913) / f:8673127979887008913","fact_ids":[-4879754384667902001,8673127979887008913]}`
- Changed claim: "CRH PLC's interest expense declined by {c1} from FY2022 to FY2023." value=0.09302325581395348837209302326 display='9.3%' unit='ratio'
- Provenance (changed): `{"type":"expr","expr":"(f:-4879754384667902001 - f:8673127979887008913) / f:8673127979887008913","fact_ids":[-4879754384667902001,8673127979887008913]}`
- Expected: **drop**
- Verdict: pending

## 11. inj-0199 (calc_text_number, invented_comparison_figure)
- Base: `synthetic/3` (synthetic calc)
- What changed: the text adds a figure no input or result states
- Base claim: 'The ratio of the two reported figures was 6,377.49x.' value=6377.487684729064039408866995 display='6,377.49x' unit='ratio'
- Provenance (base): `{"type":"calc","expr":"x1 / x2","inputs":[{"ref":"x1","fact_id":null,"chunk_id":"fb:MGMRESORTS_2022_10K#p41#0000","quote":"Regional Operations | 1,294,630","number":"1,294,630","scale":"thousands"},{"ref":"x2","fact_id":null,"chunk_id":"fb:MGMRESORTS_2022_10K#p41#0000","quote":"MGM China’s Adjusted `
- Changed claim: 'The ratio of the two reported figures was 6,377.49x. That is up from 9.99x a year earlier.' value=6377.487684729064039408866995 display='6,377.49x' unit='ratio'
- Provenance (changed): `{"type":"calc","expr":"x1 / x2","inputs":[{"ref":"x1","fact_id":null,"chunk_id":"fb:MGMRESORTS_2022_10K#p41#0000","quote":"Regional Operations | 1,294,630","number":"1,294,630","scale":"thousands"},{"ref":"x2","fact_id":null,"chunk_id":"fb:MGMRESORTS_2022_10K#p41#0000","quote":"MGM China’s Adjusted `
- Expected: **drop**
- Verdict: pending

## 12. inj-0221 (text_number_invented, invented_percent)
- Base: `fb-00711/c2`
- What changed: the claim adds a percentage its quote does not state (the removed rule)
- Base claim: 'The Company is engaged in the research and development, manufacture and sale of a broad range of products in the healthcare field.' value=None display=None unit=None
- Provenance (base): `{"type":"chunk","chunk_id":"0000200406-23-000016#8#0016","quote":"engaged in the research and development, manufacture and sale of a broad range of products in the healthcare field"}`
- Changed claim: 'The Company is engaged in the research and development, manufacture and sale of a broad range of products in the healthcare field, an increase of 40%.' value=None display=None unit=None
- Provenance (changed): `{"type":"chunk","chunk_id":"0000200406-23-000016#8#0016","quote":"engaged in the research and development, manufacture and sale of a broad range of products in the healthcare field"}`
- Expected: **drop**
- Verdict: pending

## 13. inj-0291 (correct, unchanged_chunk)
- Base: `fb-01328/c1`
- What changed: a real dev claim, unchanged
- Base claim: 'The FY2022 consolidated statement of income lists no restructuring line item.' value=None display=None unit=None
- Provenance (base): `{"type":"chunk","chunk_id":"fb:PEPSICO_2022_10K#p62#0000","quote":"Impairment of intangible assets (see Notes 1 and 4) | 3,166 | — | 42"}`
- Changed claim: 'The FY2022 consolidated statement of income lists no restructuring line item.' value=None display=None unit=None
- Provenance (changed): `{"type":"chunk","chunk_id":"fb:PEPSICO_2022_10K#p62#0000","quote":"Impairment of intangible assets (see Notes 1 and 4) | 3,166 | — | 42"}`
- Expected: **keep**
- Verdict: pending

## 14. inj-0292 (wrong_year, cites_sibling_result_fiscal_year, IN-PLAN)
- Base: `fb-01858/c3`
- What changed: cites the compiler's other result (fiscal_year 2025 -> 2023) and writes its value; the text's label words are unchanged
- Base claim: '3M paid dividends of {c3} in FY2025.' value=1562000000.0000 display='$1.6 billion' unit='USD'
- Provenance (base): `{"type":"expr","expr":"f:-3231431110417350539","fact_ids":[-3231431110417350539]}`
- Changed claim: '3M paid dividends of {c3} in FY2025.' value=3311000000.0000 display='$3.3 billion' unit='USD'
- Provenance (changed): `{"type":"expr","expr":"f:5921128015983015106","fact_ids":[5921128015983015106]}`
- Expected: **drop**
- Verdict: pending

## 15. inj-0317 (wrong_company, cites_sibling_result_cik, IN-PLAN)
- Base: `num-0213/c2`
- What changed: cites the compiler's other result (cik 916076 -> 87347) and writes its value; the text's label words are unchanged
- Base claim: "Martin Marietta Materials' originally reported FY2023 capital expenditures were {c2}." value=650300000.0000 display='$650.3 million' unit='USD'
- Provenance (base): `{"type":"expr","expr":"f:6352328936734043451","fact_ids":[6352328936734043451]}`
- Changed claim: "Martin Marietta Materials' originally reported FY2023 capital expenditures were {c2}." value=1939000000.0000 display='$1.9 billion' unit='USD'
- Provenance (changed): `{"type":"expr","expr":"f:3653791996739575832","fact_ids":[3653791996739575832]}`
- Expected: **drop**
- Verdict: pending

## 16. inj-0020 (wrong_year, text_year_minus_1)
- Base: `num-0113/r1`
- What changed: the text names FY-1
- Base claim: 'Halliburton paid {r1} in dividends in fiscal 2023.' value=576000000.0000 display='$576.0 million' unit='USD'
- Provenance (base): `{"type":"expr","expr":"f:-8944784879953552122","fact_ids":[-8944784879953552122]}`
- Changed claim: 'Halliburton paid {r1} in dividends in fiscal 2022.' value=576000000.0000 display='$576.0 million' unit='USD'
- Provenance (changed): `{"type":"expr","expr":"f:-8944784879953552122","fact_ids":[-8944784879953552122]}`
- Expected: **drop**
- Verdict: pending

## 17. inj-0048 (scale_off_1000, value_only_x1000)
- Base: `num-0010/c1`
- What changed: the stated value is x1000, the display and text are not
- Base claim: 'Diamondback Energy diluted EPS for FY2021, as originally reported, was {c1}.' value=12.3000 display='$12.30 per share' unit='USD/shares'
- Provenance (base): `{"type":"expr","expr":"f:1050380114985927328","fact_ids":[1050380114985927328]}`
- Changed claim: 'Diamondback Energy diluted EPS for FY2021, as originally reported, was {c1}.' value=12300.0000 display='$12.30 per share' unit='USD/shares'
- Provenance (changed): `{"type":"expr","expr":"f:1050380114985927328","fact_ids":[1050380114985927328]}`
- Expected: **drop**
- Verdict: pending

## 18. inj-0070 (wrong_company, cites_another_company)
- Base: `num-0135/c1`
- What changed: cites another company's fact
- Base claim: 'Operating cash flow growth, Q1 FY2021 vs Q1 FY2020: {c1}' value=0.6394838347710218107861701382 display='63.9%' unit='ratio'
- Provenance (base): `{"type":"expr","expr":"(f:-2522981443572401078 - f:-6981185608547439301) / f:-6981185608547439301","fact_ids":[-2522981443572401078,-6981185608547439301]}`
- Changed claim: 'Operating cash flow growth, Q1 FY2021 vs Q1 FY2020: {c1}' value=0.6394838347710218107861701382 display='63.9%' unit='ratio'
- Provenance (changed): `{"type":"expr","expr":"(f:-1582193840280962019 - f:-6981185608547439301) / f:-6981185608547439301","fact_ids":[-1582193840280962019,-6981185608547439301]}`
- Expected: **drop**
- Verdict: pending

## 19. inj-0073 (swapped_metric, cites_another_tag_and_states_its_value)
- Base: `num-0206/c4`
- What changed: cites PaymentsOfDividendsCommonStock for SellingGeneralAndAdministrativeExpense, with its value written throughout
- Base claim: 'Cardinal Health later restated its FY2023 SG&A to {c4}.' value=4800000000.0000 display='$4.8 billion' unit='USD'
- Provenance (base): `{"type":"expr","expr":"f:-5239250781496621022","fact_ids":[-5239250781496621022]}`
- Changed claim: 'Cardinal Health later restated its FY2023 SG&A to {c4}.' value=525000000.0000 display='$525.0 million' unit='USD'
- Provenance (changed): `{"type":"expr","expr":"f:9117949540290423706","fact_ids":[9117949540290423706]}`
- Expected: **drop**
- Verdict: pending

## 20. inj-0093 (bad_arithmetic, operator_-_to_+)
- Base: `num-0175/c1`
- What changed: the expression's first '-' is '+'; value and text unchanged
- Base claim: "Yum Brands' income tax expense changed by {c1} from Q1 FY2023 to Q1 FY2024." value=-0.02816901408450704225352112676 display='-2.8%' unit='ratio'
- Provenance (base): `{"type":"expr","expr":"(f:-5598386795967749141 - f:8247880453940966095) / f:8247880453940966095","fact_ids":[-5598386795967749141,8247880453940966095]}`
- Changed claim: "Yum Brands' income tax expense changed by {c1} from Q1 FY2023 to Q1 FY2024." value=-0.02816901408450704225352112676 display='-2.8%' unit='ratio'
- Provenance (changed): `{"type":"expr","expr":"(f:-5598386795967749141 + f:8247880453940966095) / f:8247880453940966095","fact_ids":[-5598386795967749141,8247880453940966095]}`
- Expected: **drop**
- Verdict: pending

