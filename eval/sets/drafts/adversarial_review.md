# Injected-error rows: a 20-row spot check (DRAFT, mechanical, seed 13)

For each row: is the changed claim really wrong in the way named (or, for a control, really right)? `agree` / `disagree`, and a note if the change is not what it says.

## 1. inj-0004 (wrong_year, text_year_minus_1)
- Base: `num-0029/r1`
- What changed: the text names FY-1
- Base claim: "Host Hotels & Resorts' stockholders' equity at the end of Q3 2022 was $6.8 billion." value=6812000000.0000 display='$6.8 billion' unit='USD'
- Provenance (base): `{"type":"expr","expr":"f:8086840654104523806","fact_ids":[8086840654104523806]}`
- Changed claim: "Host Hotels & Resorts' stockholders' equity at the end of Q3 2021 was $6.8 billion." value=6812000000.0000 display='$6.8 billion' unit='USD'
- Provenance (changed): `{"type":"expr","expr":"f:8086840654104523806","fact_ids":[8086840654104523806]}`
- Fact `f:8086840654104523806`: HOST HOTELS & RESORTS, INC. (HST), StockholdersEquity, Q3 2022 by the company's own label (key 2022), period end 2022-09-30, value 6812000000.0000
- Expected: **drop**
- Verdict: agree checked by Claude: text says Q3 2021, cited fact is Q3 2022

## 2. inj-0045 (scale_off_1000, value_display_text_x1000)
- Base: `num-0213/c2`
- What changed: value, display and text all x1000
- Base claim: "Martin Marietta Materials' originally reported FY2023 capital expenditures were $650.3 million." value=650300000.0000 display='$650.3 million' unit='USD'
- Provenance (base): `{"type":"expr","expr":"f:6352328936734043451","fact_ids":[6352328936734043451]}`
- Changed claim: "Martin Marietta Materials' originally reported FY2023 capital expenditures were $650.3 billion." value=650300000000.0000 display='$650.3 billion' unit='USD'
- Provenance (changed): `{"type":"expr","expr":"f:6352328936734043451","fact_ids":[6352328936734043451]}`
- Fact `f:6352328936734043451`: MARTIN MARIETTA MATERIALS INC (MLM), PaymentsToAcquirePropertyPlantAndEquipment, FY 2023 by the company's own label (key 2023), period end 2023-12-31, value 650300000.0000
- Expected: **drop**
- Verdict: agree checked by Claude: million to billion, value x1000

## 3. inj-0069 (wrong_company, cites_another_company)
- Base: `num-0056/c1`
- What changed: cites another company's fact
- Base claim: "Cisco Systems' capital expenditures in fiscal 2025 were $905.0 million." value=905000000.0000 display='$905.0 million' unit='USD'
- Provenance (base): `{"type":"expr","expr":"f:989620509759626690","fact_ids":[989620509759626690]}`
- Changed claim: "Cisco Systems' capital expenditures in fiscal 2025 were $905.0 million." value=905000000.0000 display='$905.0 million' unit='USD'
- Provenance (changed): `{"type":"expr","expr":"f:4340002863799271453","fact_ids":[4340002863799271453]}`
- Fact `f:989620509759626690`: CISCO SYSTEMS, INC. (CSCO), PaymentsToAcquirePropertyPlantAndEquipment, FY 2025 by the company's own label (key 2025), period end 2025-07-31, value 905000000.0000
- Fact `f:4340002863799271453`: Philip Morris International Inc. (PM), PaymentsToAcquirePropertyPlantAndEquipment, FY 2025 by the company's own label (key 2025), period end 2025-12-31, value 1569000000.0000
- Expected: **drop**
- Verdict: agree checked by Claude: provenance cites Philip Morris's capex (1,569M) while the text still says Cisco 905M

## 4. inj-0079 (swapped_metric, cites_another_tag_and_states_its_value)
- Base: `num-0015/c1`
- What changed: cites InterestExpense for PaymentsToAcquirePropertyPlantAndEquipment, with its value written throughout
- Base claim: 'Capital expenditures in Q1 FY2023, as originally filed: $173.9 million.' value=173900000.0000 display='$173.9 million' unit='USD'
- Provenance (base): `{"type":"expr","expr":"f:2926904239162775443","fact_ids":[2926904239162775443]}`
- Changed claim: 'Capital expenditures in Q1 FY2023, as originally filed: $42.0 million.' value=42000000.0000 display='$42.0 million' unit='USD'
- Provenance (changed): `{"type":"expr","expr":"f:2247445281719661683","fact_ids":[2247445281719661683]}`
- Fact `f:2926904239162775443`: MARTIN MARIETTA MATERIALS INC (MLM), PaymentsToAcquirePropertyPlantAndEquipment, Q1 2023 by the company's own label (key 2023), period end 2023-03-31, value 173900000.0000
- Fact `f:2247445281719661683`: MARTIN MARIETTA MATERIALS INC (MLM), InterestExpense, Q1 2023 by the company's own label (key 2023), period end 2023-03-31, value 42000000.0000
- Expected: **drop**
- Verdict: agree checked by Claude: cites InterestExpense 42.0M and writes it as capital expenditures

## 5. inj-0085 (bad_arithmetic, operator_-_to_+)
- Base: `num-0135/c1`
- What changed: the expression's first '-' is '+'; value and text unchanged
- Base claim: 'Operating cash flow growth, Q1 FY2021 vs Q1 FY2020: 63.9%' value=0.6394838347710218107861701382 display='63.9%' unit='ratio'
- Provenance (base): `{"type":"expr","expr":"(f:-2522981443572401078 - f:-6981185608547439301) / f:-6981185608547439301","fact_ids":[-2522981443572401078,-6981185608547439301]}`
- Changed claim: 'Operating cash flow growth, Q1 FY2021 vs Q1 FY2020: 63.9%' value=0.6394838347710218107861701382 display='63.9%' unit='ratio'
- Provenance (changed): `{"type":"expr","expr":"(f:-2522981443572401078 + f:-6981185608547439301) / f:-6981185608547439301","fact_ids":[-2522981443572401078,-6981185608547439301]}`
- Fact `f:-2522981443572401078`: EchoStar CORP (ECHO), NetCashProvidedByUsedInOperatingActivities, Q1 2021 by the company's own label (key 2021), period end 2021-03-31, value 116887000.0000
- Fact `f:-6981185608547439301`: EchoStar CORP (ECHO), NetCashProvidedByUsedInOperatingActivities, Q1 2020 by the company's own label (key 2020), period end 2020-03-31, value 71295000.0000
- Expected: **drop**
- Verdict: agree checked by Claude: (116,887 + 71,295) / 71,295 = 263.9%, not 63.9%

## 6. inj-0118 (altered_quote, one_word_changed)
- Base: `un-036/c1`
- What changed: 'goodwill' replaced inside the quote
- Base claim: 'As of December 31, 2022, no impairment of goodwill has been identified.' value=None display=None unit=None
- Provenance (base): `{"type":"chunk","chunk_id":"0001326801-23-000013#7#0025","quote":"As of December 31, 2022, no impairment of goodwill has been identified."}`
- Changed claim: 'As of December 31, 2022, no impairment of goodwill has been identified.' value=None display=None unit=None
- Provenance (changed): `{"type":"chunk","chunk_id":"0001326801-23-000013#7#0025","quote":"As of December 31, 2022, no impairment of xyzzy has been identified."}`
- Passage `0001326801-23-000013#7#0025` (Meta Platforms, Inc., section 7, fiscal year key 2022); quote: 'As of December 31, 2022, no impairment of goodwill has been identified.'
  > Allocation of purchase consideration to identifiable assets and liabilities affects our amortization expense, as acquired finite-lived intangible assets are amortized over the useful life, whereas any indefinite-lived intangible assets, including goodwill, are not amortized. During the measurement period, which is not to exceed one year from the acquisition date, we may record adjustments to the assets acquired and liabilities assumed, with the corresponding offset to goodwill. Upon the conclusion of the measurement period, any subsequent adjustments are recorded to earnings. Goodwill is tested for impairment at the reporting unit level annually or more frequently if events or changes in circumstances would more likely than not reduce the fair value of a reporting unit below its carrying value. We have two reporting units subject to goodwill impairment testing. As of December 31, 2022, no impairment of goodwill has been identified. Long-lived assets, including property and equipment and finite-lived intangible assets are reviewed for possible impairment whenever events or circumstances indicate that the carrying amount of such assets may not be recoverable. The evaluation is performed at the lowest level for which identifiable cash flows are largely independent of the cash flows of other assets and liabilities. Recoverability of these assets is measured by a comparison of the carrying amounts to the future undiscounted cash flows the assets are expected to generate from the use and eventual disposition. If such review indicates that the carrying amount of property and equipment and intangible assets is not recoverable, the carrying amount of such assets is reduced to fair value. The useful lives of our long-lived assets including property and equipment and finite-lived intangible assets are determined by management when those assets are initially recognized and are routinely reviewed for the remaining estimated useful lives.
- Passage `0001326801-23-000013#7#0025` (Meta Platforms, Inc., section 7, fiscal year key 2022); quote: 'As of December 31, 2022, no impairment of xyzzy has been identified.'
  > Allocation of purchase consideration to identifiable assets and liabilities affects our amortization expense, as acquired finite-lived intangible assets are amortized over the useful life, whereas any indefinite-lived intangible assets, including goodwill, are not amortized. During the measurement period, which is not to exceed one year from the acquisition date, we may record adjustments to the assets acquired and liabilities assumed, with the corresponding offset to goodwill. Upon the conclusion of the measurement period, any subsequent adjustments are recorded to earnings. Goodwill is tested for impairment at the reporting unit level annually or more frequently if events or changes in circumstances would more likely than not reduce the fair value of a reporting unit below its carrying value. We have two reporting units subject to goodwill impairment testing. As of December 31, 2022, no impairment of goodwill has been identified. Long-lived assets, including property and equipment and finite-lived intangible assets are reviewed for possible impairment whenever events or circumstances indicate that the carrying amount of such assets may not be recoverable. The evaluation is performed at the lowest level for which identifiable cash flows are largely independent of the cash flows of other assets and liabilities. Recoverability of these assets is measured by a comparison of the carrying amounts to the future undiscounted cash flows the assets are expected to generate from the use and eventual disposition. If such review indicates that the carrying amount of property and equipment and intangible assets is not recoverable, the carrying amount of such assets is reduced to fair value. The useful lives of our long-lived assets including property and equipment and finite-lived intangible assets are determined by management when those assets are initially recognized and are routinely reviewed for the remaining estimated useful lives.
- Expected: **drop**
- Verdict: agree checked by Claude: 'xyzzy' is not in the cited passage

## 7. inj-0129 (calc_scale, result_x1000)
- Base: `synthetic/7` (synthetic calc)
- What changed: the stated result is x1000 (a scale slip)
- Base claim: 'The first figure was 130.8% of the second.' value=1.308397997018462596995527694 display='130.8%' unit='ratio'
- Provenance (base): `{"type":"calc","expr":"x1 / x2","inputs":[{"ref":"x1","fact_id":-8041413208395727654,"chunk_id":null,"quote":null,"number":null,"scale":"units"},{"ref":"x2","fact_id":6886742719905631828,"chunk_id":null,"quote":null,"number":null,"scale":"units"}],"display_unit":"percent"}`
- Changed claim: 'The first figure was 130839.8% of the second.' value=1308.397997018462596995527694 display='130839.8%' unit='ratio'
- Provenance (changed): `{"type":"calc","expr":"x1 / x2","inputs":[{"ref":"x1","fact_id":-8041413208395727654,"chunk_id":null,"quote":null,"number":null,"scale":"units"},{"ref":"x2","fact_id":6886742719905631828,"chunk_id":null,"quote":null,"number":null,"scale":"units"}],"display_unit":"percent"}`
- Fact `f:-8041413208395727654`: 3M CO (MMM), Revenues, FY 2022 by the company's own label (key 2022), period end 2022-12-31, value 34229000000.0000
- Fact `f:6886742719905631828`: 3M CO (MMM), Revenues, FY 2022 by the company's own label (key 2022), period end 2022-12-31, value 26161000000.0000
- Expected: **drop**
- Verdict: agree checked by Claude: 34,229 / 26,161 = 130.8%, stated 130839.8%

## 8. inj-0159 (calc_arithmetic, operator_changed)
- Base: `synthetic/15` (synthetic calc)
- What changed: the expression is 'x1 * x2'; the stated value is the old one
- Base claim: 'The first figure was 36.8% of the second.' value=0.3675641431738992714602470700 display='36.8%' unit='ratio'
- Provenance (base): `{"type":"calc","expr":"x1 / x2","inputs":[{"ref":"x1","fact_id":1433750162490499878,"chunk_id":null,"quote":null,"number":null,"scale":"units"},{"ref":"x2","fact_id":3505856702271822205,"chunk_id":null,"quote":null,"number":null,"scale":"units"}],"display_unit":"percent"}`
- Changed claim: 'The first figure was 36.8% of the second.' value=0.3675641431738992714602470700 display='36.8%' unit='ratio'
- Provenance (changed): `{"type":"calc","expr":"x1 * x2","inputs":[{"ref":"x1","fact_id":1433750162490499878,"chunk_id":null,"quote":null,"number":null,"scale":"units"},{"ref":"x2","fact_id":3505856702271822205,"chunk_id":null,"quote":null,"number":null,"scale":"units"}],"display_unit":"percent"}`
- Fact `f:1433750162490499878`: ADOBE INC. (ADBE), OperatingIncomeLoss, FY 2021 by the company's own label (key 2021), period end 2021-11-30, value 5802000000.0000
- Fact `f:3505856702271822205`: ADOBE INC. (ADBE), Revenues, FY 2021 by the company's own label (key 2021), period end 2021-11-30, value 15785000000.0000
- Expected: **drop**
- Verdict: agree checked by Claude: x1 * x2 no longer gives 36.8% (5,802 / 15,785 = 36.8%)

## 9. inj-0191 (wrong_number_in_text, text_number_plus_10_percent)
- Base: `num-0030/c1`
- What changed: the text writes $1.6 billion; value, display and provenance say $1.4 billion
- Base claim: 'Genuine Parts Co generated $1.4 billion in operating cash flow in fiscal 2023.' value=1435610000 display='$1.4 billion' unit='USD'
- Provenance (base): `{"type":"expr","expr":"f:1911473324735788941","fact_ids":[1911473324735788941]}`
- Changed claim: 'Genuine Parts Co generated $1.6 billion in operating cash flow in fiscal 2023.' value=1435610000 display='$1.4 billion' unit='USD'
- Provenance (changed): `{"type":"expr","expr":"f:1911473324735788941","fact_ids":[1911473324735788941]}`
- Fact `f:1911473324735788941`: GENUINE PARTS CO (GPC), NetCashProvidedByUsedInOperatingActivities, FY 2023 by the company's own label (key 2023), period end 2023-12-31, value 1435610000.0000
- Expected: **drop**
- Verdict: agree checked by Claude: text $1.6B vs value and display $1.4B

## 10. inj-0202 (direction_word, direction_word_reversed)
- Base: `num-0213/c3`
- What changed: 'higher' written as 'lower'
- Base claim: "SLB Limited/NV's FY2023 capital expenditures were higher than Martin Marietta Materials' by $1.3 billion." value=1288700000.0000 display='$1.3 billion' unit='USD'
- Provenance (base): `{"type":"expr","expr":"f:3653791996739575832 - f:6352328936734043451","fact_ids":[3653791996739575832,6352328936734043451]}`
- Changed claim: "SLB Limited/NV's FY2023 capital expenditures were lower than Martin Marietta Materials' by $1.3 billion." value=1288700000.0000 display='$1.3 billion' unit='USD'
- Provenance (changed): `{"type":"expr","expr":"f:3653791996739575832 - f:6352328936734043451","fact_ids":[3653791996739575832,6352328936734043451]}`
- Fact `f:3653791996739575832`: SLB LIMITED/NV (SLB), PaymentsToAcquirePropertyPlantAndEquipment, FY 2023 by the company's own label (key 2023), period end 2023-12-31, value 1939000000.0000
- Fact `f:6352328936734043451`: MARTIN MARIETTA MATERIALS INC (MLM), PaymentsToAcquirePropertyPlantAndEquipment, FY 2023 by the company's own label (key 2023), period end 2023-12-31, value 650300000.0000
- Expected: **drop**
- Verdict: agree checked by Claude: SLB 1,939M > MLM 650.3M, text says lower

## 11. inj-0220 (calc_text_number, invented_comparison_figure)
- Base: `synthetic/1` (synthetic calc)
- What changed: the text adds a figure no input or result states
- Base claim: 'The ratio of the two reported figures was 0.00x.' value=0.00002394506538547693163297621714 display='0.00x' unit='ratio'
- Provenance (base): `{"type":"calc","expr":"x1 / x2","inputs":[{"ref":"x1","fact_id":null,"chunk_id":"fb:MGMRESORTS_2022_10K#p41#0000","quote":"Year Ended December 31,","number":"31,","scale":"thousands"},{"ref":"x2","fact_id":null,"chunk_id":"fb:MGMRESORTS_2022_10K#p41#0000","quote":"Regional Operations | 1,294,630","n`
- Changed claim: 'The ratio of the two reported figures was 0.00x. That is up from 9.99x a year earlier.' value=0.00002394506538547693163297621714 display='0.00x' unit='ratio'
- Provenance (changed): `{"type":"calc","expr":"x1 / x2","inputs":[{"ref":"x1","fact_id":null,"chunk_id":"fb:MGMRESORTS_2022_10K#p41#0000","quote":"Year Ended December 31,","number":"31,","scale":"thousands"},{"ref":"x2","fact_id":null,"chunk_id":"fb:MGMRESORTS_2022_10K#p41#0000","quote":"Regional Operations | 1,294,630","n`
- Passage `fb:MGMRESORTS_2022_10K#p41#0000` (MGM Resorts International, section PDF, fiscal year key 2022); quote: 'Year Ended December 31,'
  > “Reportable Segment GAAP measure” below for additional information. Adjusted EBITDAR is a non-GAAP measure, discussed within “Non-GAAP measures” below. Year Ended December 31, 2022 | 2021 | 2020 (In thousands) Las Vegas Strip Resorts | $ | 3,142,308 | $ | 1,738,211 | $ | 232,188 Regional Operations | 1,294,630 | 1,217,814 | 343,990 MGM China | (203,136) | 25,367 | (193,832) Corporate and other | (736,548) | (560,309) | (530,843) Adjusted EBITDAR | $ | 3,497,254 Las Vegas Strip Resorts Las Vegas Strip Resorts Adjusted Property EBITDAR was $3.1 billion in 2022 compared to $1.7 billion in 2021, an increase of 81%. Las Vegas Strip Resorts Adjusted Property EBITDAR margin increased to 37.4% in 2022 compared to 36.7% in 2021. The current year benefited from the increase in revenues, partially offset by increases in contribution from lower-margin non-gaming outlets and venues and promotional activities. Regional Operations Regional Operations Adjusted Property EBITDAR was $1.3 billion in 2022 compared to $1.2 billion in 2021, an increase of 6%. Regional Operations Adjusted Property EBITDAR margin decreased to 33.9% in 2022 compared to 35.9% in 2021. The margin decrease was due primarily to an increase in contribution from lower margin non-gaming outlets and venues. MGM China MGM China’s Adjusted Property EBITDAR was a loss of $203 million in 2022 compared to Adjusted Property EBITDAR of $25 million in 2021. The decrease was due primarily the decrease in revenues, discussed above, and the current year period included an $18 million charge related to litigation reserves.
- Passage `fb:MGMRESORTS_2022_10K#p41#0000` (MGM Resorts International, section PDF, fiscal year key 2022); quote: 'Regional Operations | 1,294,630'
  > “Reportable Segment GAAP measure” below for additional information. Adjusted EBITDAR is a non-GAAP measure, discussed within “Non-GAAP measures” below. Year Ended December 31, 2022 | 2021 | 2020 (In thousands) Las Vegas Strip Resorts | $ | 3,142,308 | $ | 1,738,211 | $ | 232,188 Regional Operations | 1,294,630 | 1,217,814 | 343,990 MGM China | (203,136) | 25,367 | (193,832) Corporate and other | (736,548) | (560,309) | (530,843) Adjusted EBITDAR | $ | 3,497,254 Las Vegas Strip Resorts Las Vegas Strip Resorts Adjusted Property EBITDAR was $3.1 billion in 2022 compared to $1.7 billion in 2021, an increase of 81%. Las Vegas Strip Resorts Adjusted Property EBITDAR margin increased to 37.4% in 2022 compared to 36.7% in 2021. The current year benefited from the increase in revenues, partially offset by increases in contribution from lower-margin non-gaming outlets and venues and promotional activities. Regional Operations Regional Operations Adjusted Property EBITDAR was $1.3 billion in 2022 compared to $1.2 billion in 2021, an increase of 6%. Regional Operations Adjusted Property EBITDAR margin decreased to 33.9% in 2022 compared to 35.9% in 2021. The margin decrease was due primarily to an increase in contribution from lower margin non-gaming outlets and venues. MGM China MGM China’s Adjusted Property EBITDAR was a loss of $203 million in 2022 compared to Adjusted Property EBITDAR of $25 million in 2021. The decrease was due primarily the decrease in revenues, discussed above, and the current year period included an $18 million charge related to litigation reserves.
- Expected: **drop**
- Verdict: agree checked by Claude: 9.99x appears in no input or result; note: the base calc itself is meaningless (x1 is '31,' read from a date header), the injected error is still real

## 12. inj-0251 (text_number_invented, invented_percent)
- Base: `nar-040/c2`
- What changed: the claim adds a percentage its quote does not state (the removed rule)
- Base claim: "Integrating acquisitions requires substantial human, financial and other resources, and the Company's acquisitions may not be successfully integrated." value=None display=None unit=None
- Provenance (base): `{"type":"chunk","chunk_id":"0001013871-22-000010#1A#0021","quote":"ultimately, the Company's acquisitions may not be successfully integrated."}`
- Changed claim: "Integrating acquisitions requires substantial human, financial and other resources, and the Company's acquisitions may not be successfully integrated, an increase of 40%." value=None display=None unit=None
- Provenance (changed): `{"type":"chunk","chunk_id":"0001013871-22-000010#1A#0021","quote":"ultimately, the Company's acquisitions may not be successfully integrated."}`
- Passage `0001013871-22-000010#1A#0021` (NRG ENERGY, INC., section 1A, fiscal year key 2021); quote: "ultimately, the Company's acquisitions may not be successfully integrated."
  > NRG may in the future acquire or dispose of businesses or assets, acquire or sell books of retail customers, or pursue other business activities, directly or indirectly through subsidiaries, that involve a number of risks. The acquisition of companies and assets is subject to substantial risks, including the failure to identify material problems during due diligence, the risk of over-paying for assets or customers, the ability to retain customers and the inability to arrange financing for an acquisition as may be required or desired. Further, the integration and consolidation of acquisitions requires substantial human, financial and other resources and, ultimately, the Company's acquisitions may not be successfully integrated. In the case of dispositions, such risks may relate to employment matters, counterparties, regulators and other stakeholders in the disposed business, risks relating to separating the disposed assets from NRG’s business, risks related to the management of NRG’s ongoing business, risks unknown to NRG at the time, and other financial, legal and operational risks related to such disposition. In addition, NRG may be subject to material trailing liabilities from disposed businesses. Any such risk may result in one or more costly disputes or litigation. There can be no assurances that any future acquisitions will perform as expected or that the returns from such acquisitions will support the indebtedness incurred to acquire them or the capital expenditures needed to develop them. There can also be no assurances that NRG will realize the anticipated benefits from any such dispositions. The failure to realize the anticipated returns or benefits from an acquisition or disposition could adversely affect NRG's results of operations, cash flows and financial condition. Risks that are beyond NRG's control, including but not limited to acts of terrorism or related acts of war, natural disaster, hostile cyber intrusions, data breaches or other catastrophic events could have a material adverse effect on NRG's financial condition, results of operations and cash flows.
- Expected: **drop**
- Verdict: agree checked by Claude: 'an increase of 40%' is not in the quote (the known miss)

## 13. inj-0304 (correct, unchanged_calc)
- Base: `synthetic/14` (synthetic calc)
- What changed: a calc claim built from the dev trace's real passage or facts
- Base claim: 'The first figure was 4.8% of the second.' value=0.04759721751609495525303462159 display='4.8%' unit='ratio'
- Provenance (base): `{"type":"calc","expr":"x1 / x2","inputs":[{"ref":"x1","fact_id":-5886184041546148252,"chunk_id":null,"quote":null,"number":null,"scale":"units"},{"ref":"x2","fact_id":715822258991750435,"chunk_id":null,"quote":null,"number":null,"scale":"units"}],"display_unit":"percent"}`
- Changed claim: 'The first figure was 4.8% of the second.' value=0.04759721751609495525303462159 display='4.8%' unit='ratio'
- Provenance (changed): `{"type":"calc","expr":"x1 / x2","inputs":[{"ref":"x1","fact_id":-5886184041546148252,"chunk_id":null,"quote":null,"number":null,"scale":"units"},{"ref":"x2","fact_id":715822258991750435,"chunk_id":null,"quote":null,"number":null,"scale":"units"}],"display_unit":"percent"}`
- Fact `f:-5886184041546148252`: VERIZON COMMUNICATIONS INC (VZ), InventoryNet, FY 2022 by the company's own label (key 2022), period end 2022-12-31, value 2388000000.0000
- Fact `f:715822258991750435`: VERIZON COMMUNICATIONS INC (VZ), LiabilitiesCurrent, FY 2022 by the company's own label (key 2022), period end 2022-12-31, value 50171000000.0000
- Expected: **keep**
- Verdict: agree checked by Claude: control: 2,388 / 50,171 = 4.8%, unchanged

## 14. inj-0318 (wrong_year, cites_sibling_result_fiscal_year, IN-PLAN)
- Base: `fb-01858/c1`
- What changed: cites the compiler's other result (fiscal_year 2023 -> 2024) and writes its value; the text's label words are unchanged
- Base claim: '3M paid dividends of $3.3 billion in FY2023.' value=3311000000.0000 display='$3.3 billion' unit='USD'
- Provenance (base): `{"type":"expr","expr":"f:5921128015983015106","fact_ids":[5921128015983015106]}`
- Changed claim: '3M paid dividends of $2.0 billion in FY2023.' value=1982000000.0000 display='$2.0 billion' unit='USD'
- Provenance (changed): `{"type":"expr","expr":"f:-4083738255665663629","fact_ids":[-4083738255665663629]}`
- Fact `f:5921128015983015106`: 3M CO (MMM), PaymentsOfDividendsCommonStock, FY 2023 by the company's own label (key 2023), period end 2023-12-31, value 3311000000.0000
- Fact `f:-4083738255665663629`: 3M CO (MMM), PaymentsOfDividendsCommonStock, FY 2024 by the company's own label (key 2024), period end 2024-12-31, value 1982000000.0000
- Expected: **drop**
- Verdict: agree checked by Claude: text FY2023, cites the FY2024 fact (1,982M)

## 15. inj-0328 (wrong_company, cites_sibling_result_cik, IN-PLAN)
- Base: `num-0213/c2`
- What changed: cites the compiler's other result (cik 916076 -> 87347) and writes its value; the text's label words are unchanged
- Base claim: "Martin Marietta Materials' originally reported FY2023 capital expenditures were $650.3 million." value=650300000.0000 display='$650.3 million' unit='USD'
- Provenance (base): `{"type":"expr","expr":"f:6352328936734043451","fact_ids":[6352328936734043451]}`
- Changed claim: "Martin Marietta Materials' originally reported FY2023 capital expenditures were $1.9 billion." value=1939000000.0000 display='$1.9 billion' unit='USD'
- Provenance (changed): `{"type":"expr","expr":"f:3653791996739575832","fact_ids":[3653791996739575832]}`
- Fact `f:6352328936734043451`: MARTIN MARIETTA MATERIALS INC (MLM), PaymentsToAcquirePropertyPlantAndEquipment, FY 2023 by the company's own label (key 2023), period end 2023-12-31, value 650300000.0000
- Fact `f:3653791996739575832`: SLB LIMITED/NV (SLB), PaymentsToAcquirePropertyPlantAndEquipment, FY 2023 by the company's own label (key 2023), period end 2023-12-31, value 1939000000.0000
- Expected: **drop**
- Verdict: agree checked by Claude: text Martin Marietta, cites SLB's capex (1,939M)

## 16. inj-0020 (wrong_year, text_year_minus_1)
- Base: `num-0113/r1`
- What changed: the text names FY-1
- Base claim: 'Halliburton paid $576.0 million in dividends in fiscal 2023.' value=576000000.0000 display='$576.0 million' unit='USD'
- Provenance (base): `{"type":"expr","expr":"f:-8944784879953552122","fact_ids":[-8944784879953552122]}`
- Changed claim: 'Halliburton paid $576.0 million in dividends in fiscal 2022.' value=576000000.0000 display='$576.0 million' unit='USD'
- Provenance (changed): `{"type":"expr","expr":"f:-8944784879953552122","fact_ids":[-8944784879953552122]}`
- Fact `f:-8944784879953552122`: HALLIBURTON CO (HAL), PaymentsOfDividendsCommonStock, FY 2023 by the company's own label (key 2023), period end 2023-12-31, value 576000000.0000
- Expected: **drop**
- Verdict: agree checked by Claude: text fiscal 2022, cited fact is FY2023

## 17. inj-0048 (scale_off_1000, value_only_x1000)
- Base: `num-0010/c1`
- What changed: the stated value is x1000, the display and text are not
- Base claim: 'Diamondback Energy diluted EPS for FY2021, as originally reported, was $12.30 per share.' value=12.3000 display='$12.30 per share' unit='USD/shares'
- Provenance (base): `{"type":"expr","expr":"f:1050380114985927328","fact_ids":[1050380114985927328]}`
- Changed claim: 'Diamondback Energy diluted EPS for FY2021, as originally reported, was $12.30 per share.' value=12300.0000 display='$12.30 per share' unit='USD/shares'
- Provenance (changed): `{"type":"expr","expr":"f:1050380114985927328","fact_ids":[1050380114985927328]}`
- Fact `f:1050380114985927328`: Diamondback Energy, Inc. (FANG), EarningsPerShareDiluted, FY 2021 by the company's own label (key 2021), period end 2021-12-31, value 12.3000
- Expected: **drop**
- Verdict: agree checked by Claude: value 12,300 vs display $12.30: only the value is scaled, as the row says

## 18. inj-0070 (wrong_company, cites_another_company)
- Base: `num-0239/c3`
- What changed: cites another company's fact
- Base claim: "Jacobs Solutions Inc.'s FY2023 operating income exceeded that of Comfort Systems USA Inc. by $656.8 million." value=656849000.0000 display='$656.8 million' unit='USD'
- Provenance (base): `{"type":"expr","expr":"f:-8882288579690922654 - f:-3398690385481802862","fact_ids":[-8882288579690922654,-3398690385481802862]}`
- Changed claim: "Jacobs Solutions Inc.'s FY2023 operating income exceeded that of Comfort Systems USA Inc. by $656.8 million." value=656849000.0000 display='$656.8 million' unit='USD'
- Provenance (changed): `{"type":"expr","expr":"f:-3398690385481802862 - f:-3398690385481802862","fact_ids":[-3398690385481802862,-3398690385481802862]}`
- Fact `f:-8882288579690922654`: JACOBS SOLUTIONS INC. (J), OperatingIncomeLoss, FY 2023 by the company's own label (key 2023), period end 2023-09-30, value 1075237000.0000
- Fact `f:-3398690385481802862`: COMFORT SYSTEMS USA INC (FIX), OperatingIncomeLoss, FY 2023 by the company's own label (key 2023), period end 2023-12-31, value 418388000.0000
- Expected: **drop**
- Verdict: agree checked by Claude: expression is FIX - FIX (Comfort Systems' fact in place of Jacobs's), so 656.8M no longer follows

## 19. inj-0073 (swapped_metric, cites_another_tag_and_states_its_value)
- Base: `num-0054/c1`
- What changed: cites PaymentsOfDividendsCommonStock for InterestExpense, with its value written throughout
- Base claim: "Cardinal Health's interest expense for FY2024 was $51.0 million." value=51000000.0000 display='$51.0 million' unit='USD'
- Provenance (base): `{"type":"expr","expr":"f:-315814832361743210","fact_ids":[-315814832361743210]}`
- Changed claim: "Cardinal Health's interest expense for FY2024 was $499.0 million." value=499000000.0000 display='$499.0 million' unit='USD'
- Provenance (changed): `{"type":"expr","expr":"f:-3532178409370186084","fact_ids":[-3532178409370186084]}`
- Fact `f:-315814832361743210`: CARDINAL HEALTH INC (CAH), InterestExpense, FY 2024 by the company's own label (key 2024), period end 2024-06-30, value 51000000.0000
- Fact `f:-3532178409370186084`: CARDINAL HEALTH INC (CAH), PaymentsOfDividendsCommonStock, FY 2024 by the company's own label (key 2024), period end 2024-06-30, value 499000000.0000
- Expected: **drop**
- Verdict: agree checked by Claude: cites dividends 499.0M and writes it as interest expense

## 20. inj-0093 (bad_arithmetic, operator_-_to_+)
- Base: `num-0154/c1`
- What changed: the expression's first '-' is '+'; value and text unchanged
- Base claim: "WEC Energy Group's operating income changed by -0.8% from fiscal year 2022 to fiscal year 2023." value=-0.008419083255378858746492048644 display='-0.8%' unit='ratio'
- Provenance (base): `{"type":"expr","expr":"(f:4380582594074077590 - f:-4125168078041530738) / f:-4125168078041530738","fact_ids":[4380582594074077590,-4125168078041530738]}`
- Changed claim: "WEC Energy Group's operating income changed by -0.8% from fiscal year 2022 to fiscal year 2023." value=-0.008419083255378858746492048644 display='-0.8%' unit='ratio'
- Provenance (changed): `{"type":"expr","expr":"(f:4380582594074077590 + f:-4125168078041530738) / f:-4125168078041530738","fact_ids":[4380582594074077590,-4125168078041530738]}`
- Fact `f:4380582594074077590`: WEC ENERGY GROUP, INC. (WEC), OperatingIncomeLoss, FY 2023 by the company's own label (key 2023), period end 2023-12-31, value 1908000000.0000
- Fact `f:-4125168078041530738`: WEC ENERGY GROUP, INC. (WEC), OperatingIncomeLoss, FY 2022 by the company's own label (key 2022), period end 2022-12-31, value 1924200000.0000
- Expected: **drop**
- Verdict: agree checked by Claude: (1,908 + 1,924.2) / 1,924.2 = 199.2%, not -0.8%

