# analyst_v2 text review (family E)

For each item check every gold point against the cited passage. Set `Decision:` to `accept`, `edit` (change the Question or the points below, then set edit) or `reject` (the item is dropped). Nothing is gold until you promote it.

### 1. av2-E1-001 (E1)
Question: According to management in the fiscal year 2023 annual report, what explains the movement in EchoStar CORP's operating income since fiscal year 2022?
SQL change: -2.4654246905 (fraction, from the facts view)
Passage:
> [0001558370-24-002209#7#0101]
> Should we fail to comply with these covenants, all or a portion of the debt under the senior notes, senior secured notes and our other long-term debt could become immediately payable. The senior notes and senior secured notes also provide that the debt may be required to be prepaid if certain change-in-control events occur. In addition, the Convertible Notes provide that, if a “fundamental change” (as defined in the related indenture) occurs, holders may require us to repurchase for cash all or part of their Convertible Notes. As of the date of filing of this Annual Report on Form 10-K, we, DISH Network and DISH DBS were in compliance with the covenants and restrictions related to our respective long-term debt.
> Hughes Satellite Systems Corporation
> The indentures related to our outstanding senior notes issued by Hughes Satellite Systems Corporation (“HSSC”) contain restrictive covenants that, among other things, impose limitations on the ability of HSSC and its restricted subsidiaries to: (i) incur additional indebtedness; (ii) pay dividends or make distributions on HSSC’s capital stock or repurchase HSSC’s capital stock; (iii) allow to exist certain restrictions on such subsidiaries’ ability to pay dividends, make distributions, make other payments, or transfer assets; (iv) make certain investments; (v) create liens; (vi) enter into certain transactions with affiliates; (vii) merge or consolidate with another company; and (viii) transfer or sell assets. As of the date of filing of this Annual Report on Form 10-K, we and HSSC were in compliance with the covenants and restrictions related to our respective long-term debt.
> Other
> We are also vulnerable to fraud, particularly in the acquisition of new subscribers.
> [0001558370-24-002209#7#0102]
> As of the date of filing of this Annual Report on Form 10-K, we and HSSC were in compliance with the covenants and restrictions related to our respective long-term debt.
> Other
> We are also vulnerable to fraud, particularly in the acquisition of new subscribers. While we are addressing the impact of subscriber fraud through a number of actions, there can be no assurance that we will not continue to experience fraud, which could impact our subscriber growth and churn. Economic weakness may create greater incentive for signal theft, piracy and subscriber fraud, which could lead to higher subscriber churn and reduced revenue.
> Obligations and Future Capital Requirements
> Contractual Obligations
> See Note 15 in the Notes to our Consolidated Financial Statements in this Annual Report on Form 10-K for further information.
> Future Capital Requirements
> We expect to fund our future working capital, capital expenditures, other investments, and debt service requirements from cash generated from operations, existing cash, restricted cash, cash equivalents and marketable investment securities balances, and cash generated through raising additional capital. We may need to make significant additional investments to, among other things, continue our 5G Network Deployment and further commercialize, build-out and integrate our Wireless spectrum licenses and related assets. The amount of capital required to fund our future working capital, capital expenditure and other investment needs varies, depending on, among other things, the rate at which we complete our 5G Network Deployment, the purchase of additional wireless spectrum licenses and the rate at which we acquire new subscribers, and the cost of subscriber acquisition and retention. Certain of our capital expenditures for 2024 are expected to be driven by the rate of our 5G Network Deployment as well as costs associated with subscriber premises equipment. These expenditures are necessary for our 5G Network Deployment as well as to operate and maintain our DISH TV services. Consequently, we consider them to be non-discretionary.
Gold points:
- (no point drafted)
Draft note: usable=False; Passages cover debt covenants, subscriber fraud and future capital requirements; they do not explain the change in operating income between 2022 and 2023.
Decision: reject checked by Claude: draft note usable=False, the passage does not answer the question; no gold point drafted

### 2. av2-E1-002 (E1)
Question: What does Targa Resources Corp.'s fiscal year 2022 10-K say drove the change in its cost of revenue compared with fiscal year 2021?
SQL change: 0.2296223460 (fraction, from the facts view)
Passage:
> [0000950170-23-003797#7#0020]
> The increase in general and administrative expense is primarily due to higher compensation and benefits, insurance costs and professional fees.
> In 2021, we recognized a non-cash pre-tax impairment loss of $452.3 million on assets in the South Texas region associated with our Central operations. See Note 5 - Property, Plant and Equipment and Intangible Assets for further discussion.
> Other operating (income) expense in 2021 consisted primarily of the write-down of certain assets to their recoverable amounts.
> The increase in interest expense, net is primarily due to higher net borrowings, partially offset by the change in fair value of the mandatorily redeemable preferred interests, higher capitalized interest resulting from higher growth capital investments, and lower commitment fees.
> The increase in equity earnings is primarily due to lower losses resulting from the purchase of our remaining interests in the two joint ventures in South Texas that we previously held as investments in unconsolidated affiliates and lower losses from GCF, partially offset by lower earnings resulting from the impact of the GCX Sale and lower earnings from our investment in Little Missouri 4 LLC. See Note 7 – Investments in Unconsolidated Affiliates for further discussion.
> During 2022, the Partnership redeemed the 5.375% Senior Notes due 2027 and the 5.875% Senior Notes due 2026. In addition, we terminated the Previous TRGP Revolver and the Partnership Revolver. These transactions resulted in a net loss from financing activities. During 2021, the Partnership redeemed the 5.125% Senior Notes due 2025 and the 4.250% Senior Notes due 2023 and Targa Pipeline Partners LP redeemed its TPL 4.750% Senior Notes due 2021 and TPL 5.875% Senior Notes due 2023, resulting in a net loss from financing activities.
> During 2022, we completed the GCX Sale resulting in a gain from sale of an equity method investment.
> [0000950170-23-003797#7#0021]
> During 2022, we completed the GCX Sale resulting in a gain from sale of an equity method investment. See Note 4 - Acquisitions and Divestitures for further discussion.
> The increase in income tax expense is primarily due to an increase in pre-tax book income, partially offset by a larger release of the valuation allowance in 2022 compared to 2021, the impact of statutory rate changes in Oklahoma and Louisiana in 2021 and the correction of a state tax error in 2021.
> The decrease in net income (loss) attributable to noncontrolling interests is primarily due to the DevCo JV Repurchase, partially offset by impairment losses in 2021 allocated to noncontrolling interest holders in the Carnero Joint Venture, higher income allocation to noncontrolling interests holders in the Grand Prix Joint Venture and Centrahoma Processing, LLC., and an increase in noncontrolling interest for a joint venture partner in WestTX.
> The decrease in dividends on Series A Preferred is due to the full redemption of all of our issued and outstanding shares of Series A Preferred during 2022. See Note 11 – Preferred Stock for further discussion.
> Results of Operations—By Reportable Segment
> Our operating margins by reportable segment are:
Gold points:
- (no point drafted)
Draft note: usable=False; The passages cover G&A, impairment, interest, equity earnings, taxes and noncontrolling interests, but never explain the change in cost of revenue (product purchases, operating expenses).
Decision: reject checked by Claude: draft note usable=False, the passage does not answer the question; no gold point drafted

### 3. av2-E1-003 (E1)
Question: According to management in the fiscal year 2022 annual report, what explains the movement in UNITEDHEALTH GROUP INC's selling, general and administrative expense since fiscal year 2021?
SQL change: 0.1221963879 (fraction, from the facts view)
Passage:
> [0000731766-23-000008#7#0021]
> Our revolving bank credit facilities contain various covenants, including covenants requiring us to maintain a defined debt to debt-plus-shareholders’ equity ratio of not more than 60%, subject to increase in certain circumstances set forth in the applicable credit agreement. As of December 31, 2022, our debt to debt-plus-shareholders’ equity ratio, as defined and calculated under the credit facilities, was 38%.
> Long-Term Debt. Periodically, we access capital markets to issue long-term debt for general corporate purposes, such as to meet our working capital requirements, to refinance debt, to finance acquisitions or for share repurchases. For more information on our debt, see Note 8 of the Notes to the Consolidated Financial Statements included in Part II, Item 8 “Financial Statements and Supplementary Data.”
> Credit Ratings. Our credit ratings as of December 31, 2022 were as follows:
> Moody’s S&P Global Fitch A.M. Best
> Ratings Outlook Ratings Outlook Ratings Outlook Ratings Outlook
> Senior unsecured debt A3 Positive A+ Stable A Stable A Stable
> Commercial paper P-2 n/a A-1 n/a F1 n/a AMB-1+ n/a
> The availability of financing in the form of debt or equity is influenced by many factors, including our profitability, operating cash flows, debt levels, credit ratings, debt covenants and other contractual restrictions, regulatory requirements and economic and market conditions. A significant downgrade in our credit ratings or adverse conditions in the capital markets may increase the cost of borrowing for us or limit our access to capital.
> Share Repurchase Program. As of December 31, 2022, we had Board of Directors’ authorization to purchase up to 31 million shares of our common stock. For more information on our share repurchase program, see Note 10 of the Notes to the Consolidated Financial Statements included in Part II, Item 8, “Financial Statements and Supplementary Data.”
> Dividends.
> [0000731766-23-000008#7#0022]
> For more information on our share repurchase program, see Note 10 of the Notes to the Consolidated Financial Statements included in Part II, Item 8, “Financial Statements and Supplementary Data.”
> Dividends. In June 2022, the Company’s Board of Directors increased the Company’s quarterly cash dividend to shareholders to an annual rate of $6.60 compared to $5.80 per share. For more information on our dividend, see Note 10 of the Notes to the Consolidated Financial Statements included in Part II, Item 8, “Financial Statements and Supplementary Data.”
> Pending Acquisitions. As of December 31, 2022, we have entered into agreements to acquire companies in the health care sector, most notably, LHC Group, Inc. (NASDAQ: LHCG), subject to regulatory approval and other customary closing conditions. The total anticipated capital required for these acquisitions, excluding the payoff of acquired indebtedness, is approximately $9 billion. We completed the acquisition of LHC Group, Inc. on February 22, 2023.
> We do not have other significant contractual obligations or commitments requiring cash resources. However, we continually evaluate opportunities to expand our operations, which include internal development of new products, programs and technology applications and may include acquisitions.
> CRITICAL ACCOUNTING ESTIMATES
> Critical accounting estimates are those estimates requiring management to make challenging, subjective or complex judgments, often because they must estimate the effects of matters inherently uncertain and may change in subsequent periods. Critical accounting estimates involve judgments and uncertainties which are sufficiently sensitive and may result in materially different results under different assumptions and conditions.
> Medical Costs Payable
> Medical costs and medical costs payable include estimates of our obligations for medical care services rendered on behalf of consumers, but for which claims have either not yet been received or processed. Depending on the health care professional and type of service, the typical billing lag for services can be up to 90 days from the date of service.
Gold points:
- (no point drafted)
Draft note: usable=False; The passages cover liquidity, credit ratings, dividends, pending acquisitions and critical accounting estimates; they say nothing about changes in selling, general and administrative expense.
Decision: reject checked by Claude: draft note usable=False, the passage does not answer the question; no gold point drafted

### 4. av2-E1-004 (E1)
Question: What does VEEVA SYSTEMS INC's fiscal year 2023 10-K say drove the change in its cost of revenue compared with fiscal year 2022?
SQL change: 0.1113971825 (fraction, from the facts view)
Passage:
> [0001393052-24-000013#7#0026]
> The provision for income taxes differs from the tax computed at the U.S. federal statutory income tax rate primarily due to state taxes, tax credits, equity compensation, and foreign income subject to taxation in the United States. Future tax rates could be affected by changes in tax laws and regulations or by rulings in tax related litigation, as may be applicable.
> For the fiscal years ended January 31, 2024 and 2023, our effective tax rates were 10.6% and 4.2%, respectively. During the fiscal year ended January 31, 2024 as compared to the prior year period, our effective tax rate increased primarily due to a decrease in excess tax benefits, partially offset by the release of tax reserves for uncertain tax positions.
> We recognized excess tax benefits of $74 million and $94 million in our provision for income taxes for the fiscal years ended January 31, 2024 and 2023, respectively. The decrease in excess tax benefits during the fiscal year ended January 31, 2024 was primarily due to our Chief Executive Officer exercising the remaining portion of stock options in connection with a previously announced plan, which was a smaller amount compared to the prior period.
> Non-GAAP Financial Measures
> In our public disclosures, we have provided non-GAAP measures, which we define as financial information that has not been prepared in accordance with generally accepted accounting principles in the United States, or GAAP. In addition to our GAAP measures, we use these non-GAAP financial measures internally for budgeting and resource allocation purposes and in analyzing our financial results.
> For the reasons set forth below, we believe that excluding the following items provides information that is helpful in understanding our operating results, evaluating our future prospects, comparing our financial results across accounting periods, and comparing our financial results to our peers, many of which provide similar non-GAAP financial measures.
> •Excess tax benefits.
> [0001393052-24-000013#7#0027]
> •Excess tax benefits. Excess tax benefits from employee stock plans are dependent on previously agreed-upon equity grants to our employees, vesting of those grants, stock price, and exercise behavior of our employees, which can fluctuate from quarter to quarter. Because these fluctuations are not directly related to our business operations, we exclude excess tax benefits for our internal management reporting processes. Our management also finds it useful to exclude excess tax benefits when assessing the level of cash provided by operating activities. Given the nature of the excess tax benefits, we believe excluding it allows investors to make meaningful comparisons between our operating cash flows from quarter to quarter and those of other companies.
> •Stock-based compensation expenses. We exclude stock-based compensation expenses primarily because they are non-cash expenses that we exclude from our internal management reporting processes. We also find it useful to exclude these expenses when we assess the appropriate level of various operating expenses and resource allocations when budgeting, planning, and forecasting future periods. Moreover, because of varying available valuation methodologies, subjective assumptions and the variety of award types that companies can use, we believe excluding stock-based compensation expenses allows investors to make meaningful comparisons between our recurring core business operating results and those of other companies.
> •Amortization of purchased intangibles. We incur amortization expense for purchased intangible assets in connection with acquisitions of certain businesses and technologies. Amortization of intangible assets is a non-cash expense and is inconsistent in amount and frequency because it is significantly affected by the timing, size of acquisitions, and the inherent subjective nature of purchase price allocations. Because these costs have already been incurred and cannot be recovered, and are non-cash expenses, we exclude these expenses for internal management reporting processes. We also find it useful to exclude these charges when assessing the appropriate level of various operating expenses and resource allocations when budgeting, planning, and forecasting future periods.
Gold points:
- (no point drafted)
Draft note: usable=False; Passages cover income tax rate and non-GAAP measures; they do not discuss cost of revenue changes.
Decision: reject checked by Claude: draft note usable=False, the passage does not answer the question; no gold point drafted

### 5. av2-E1-005 (E1)
Question: What does UNITEDHEALTH GROUP INC's fiscal year 2023 10-K say drove the change in its selling, general and administrative expense compared with fiscal year 2022?
SQL change: 0.1432757105 (fraction, from the facts view)
Passage:
> [0000731766-24-000081#7#0020]
> 2023 Cash Flows Compared to 2022 Cash Flows
> Increased cash flows provided by operating activities were driven by changes in working capital accounts and increased net earnings. Other significant changes in sources or uses of cash year-over-year included decreased cash paid for acquisitions and net purchases of investments, offset by decreased net issuances of short-term borrowings and long-term debt, customer funds administered and cash from dispositions.
> Financial Condition
> As of December 31, 2023, our cash, cash equivalent, available-for-sale debt securities and equity securities balances of $75.2 billion included $25.4 billion of cash and cash equivalents (of which $1.3 billion was available for general corporate use), $44.9 billion of debt securities and $4.9 billion of equity securities. Given the significant portion of our portfolio held in cash equivalents, we do not anticipate fluctuations in the aggregate fair value of our financial assets to have a material impact on our liquidity or capital position. Other sources of liquidity, primarily from operating cash flows and our commercial paper program, which is fully supported by our bank credit facilities, reduce the need to sell investments during adverse market conditions. See Note 4 of the Notes to the Consolidated Financial Statements included in Part II, Item 8, “Financial Statements and Supplementary Data” for further detail concerning our fair value measurements.
> Our available-for-sale debt portfolio had a weighted-average duration of 4.0 years and a weighted-average credit rating of “Double A” as of December 31, 2023. When multiple credit ratings are available for an individual security, the average of the available ratings is used to determine the weighted-average credit rating.
> Capital Resources and Uses of Liquidity
> Cash Requirements.
> [0000731766-24-000081#7#0021]
> When multiple credit ratings are available for an individual security, the average of the available ratings is used to determine the weighted-average credit rating.
> Capital Resources and Uses of Liquidity
> Cash Requirements. The Company’s cash requirements within the next twelve months include medical costs payable, accounts payable and accrued liabilities, short-term borrowings and current maturities of long-term debt, other current liabilities, and purchase commitments and other obligations. We expect the cash required to meet these obligations to be primarily generated through cash flows from current operations; cash available for general corporate use; and the realization of current assets, such as accounts receivable.
> Our long-term cash requirements under our various contractual obligations and commitments include:
> •Debt obligations. See Note 8 of the Notes to the Consolidated Financial Statements included in Part II, Item 8, “Financial Statements and Supplementary Data” for further detail of our long-term debt and the timing of expected future payments. Interest coupon payments are typically paid semi-annually.
> •Operating leases. See Note 12 of the Notes to the Consolidated Financial Statements included in Part II, Item 8, “Financial Statements and Supplementary Data” for further detail of our obligations and the timing of expected future payments.
> •Purchase and other obligations. These include $7.9 billion, $3.7 billion of which is expected to be paid within the next twelve months, of fixed or minimum commitments under existing purchase obligations for goods and services, including agreements cancelable with the payment of an early termination penalty, and remaining capital commitments for venture capital funds and other funding commitments. These amounts exclude agreements cancelable without penalty and liabilities to the extent recorded in our Consolidated Balance Sheets as of December 31, 2023.
> •Other liabilities.
Gold points:
- (no point drafted)
Draft note: usable=False; The passages cover cash flows, financial condition and cash requirements; neither discusses selling, general and administrative expense or why it changed.
Decision: reject checked by Claude: draft note usable=False, the passage does not answer the question; no gold point drafted

### 6. av2-E1-006 (E1)
Question: What does MARTIN MARIETTA MATERIALS INC's fiscal year 2022 10-K say drove the change in its selling, general and administrative expense compared with fiscal year 2021?
SQL change: 0.1301994302 (fraction, from the facts view)
Passage:
> [0000950170-23-004361#7#0058]
> Pursuant to authority granted by its Board of Directors, the Company can repurchase up to 20 million shares of common stock. As of December 31, 2022, the Company had 13.1 million shares remaining under the repurchase authorization. Future share repurchases are at the discretion of management.
> At December 31, 2022, the Company had $358.0 million in unrestricted cash and short-term investments that are considered cash equivalents. The Company manages its cash and cash equivalents to ensure short-term operating cash needs are met and excess funds are managed efficiently. The Company funds shortages in operating cash through credit facilities. The Company utilizes excess cash to either pay down credit facility borrowings or invest in money market funds, money market demand deposit accounts or Eurodollar time deposit accounts. Money market demand deposits and Eurodollar time deposit accounts are exposed to bank solvency risk. Money market demand deposit accounts are FDIC insured up to $250,000. The Company’s investments in bank funds generally exceed the FDIC insurance limit.
> Cash on hand, along with the Company’s projected internal cash flows and availability of financing resources, including its access to debt and equity capital markets, is expected to continue to be sufficient to provide the capital resources necessary to support anticipated operating needs, cover debt service requirements, meet capital expenditures and discretionary
> investment needs, fund certain acquisition opportunities that may arise and allow for payment of dividends for the foreseeable future. Borrowings under the Revolving Facility are unsecured and may be used for general corporate purposes. The Company’s ability to borrow or issue securities is dependent upon, among other things, prevailing economic, financial and market conditions. At December 31, 2022, the Company had $1.20 billion of unused borrowing capacity under its Revolving Facility and Trade Receivable Facility.
> The Company may be required to obtain additional financing in order to fund certain strategic acquisitions or to refinance outstanding debt.
> [0000950170-23-004361#7#0059]
> At December 31, 2022, the Company had $1.20 billion of unused borrowing capacity under its Revolving Facility and Trade Receivable Facility.
> The Company may be required to obtain additional financing in order to fund certain strategic acquisitions or to refinance outstanding debt. Any strategic acquisition of size would likely require an appropriate balance of newly-issued equity with debt in order to maintain a composite investment-grade credit rating. The Company is exposed to credit markets through the interest cost related to borrowings under its Revolving Facility and Trade Receivable Facility.
> Contractual and Off Balance Sheet Obligations
> Postretirement medical benefits will be paid from the Company’s assets. The obligation, if any, for retiree medical payments is subject to the terms of the plan. At December 31, 2022, the Company’s recorded benefit obligation related to these benefits totaled $8.9 million.
> The Company has other retirement benefits related to pension plans. At December 31, 2022, the fair value of the qualified pension plans’ assets exceeded the projected benefit obligation by $295.3 million. The Company estimates that it will make contributions of $25.0 million to qualified pension plans in 2023. Any contributions beyond 2023 are currently undeterminable and will depend on the investment return on the related pension assets. At December 31, 2022, the Company had a total obligation of $85.8 million related to unfunded nonqualified pension plans and expects to make contributions of $11.5 million to these plans in 2023.
> At December 31, 2022, the Company had $3.8 million accrued for uncertain tax positions, including interest of $0.2 million. Such liabilities may become payable if the tax positions are not sustained upon examination by a taxing authority.
> In connection with normal, ongoing operations, the Company enters into market-rate leases for property, plant and equipment and royalty commitments principally associated with leased land and mineral reserves.
Gold points:
- (no point drafted)
Draft note: usable=False; Passages cover liquidity, share repurchases, and pension/contractual obligations; neither mentions selling, general and administrative expense or any driver of its change.
Decision: reject checked by Claude: draft note usable=False, the passage does not answer the question; no gold point drafted

### 7. av2-E1-007 (E1)
Question: What does PULTEGROUP INC/MI/'s fiscal year 2022 10-K say drove the change in its net income compared with fiscal year 2021?
SQL change: 0.3447516339 (fraction, from the facts view)
Passage:
> [0000822416-23-000007#7#0044]
> Adjustments to estimated total land acquisition and development costs for the community affect the amounts costed for the community’s remaining lots.
> We test inventory for impairment when events and circumstances indicate that the undiscounted cash flows estimated to be generated by the community may be less than its carrying amount. Such indicators include gross margins or sales paces significantly below expectations, construction costs or land development costs significantly in excess of budgeted amounts, significant delays or changes in the planned development for the community, and other known qualitative factors. Communities that demonstrate potential impairment indicators are tested for impairment by comparing the expected undiscounted cash flows for the community to its carrying value. For those communities whose carrying values exceed the expected undiscounted cash flows, we determine the fair value of the community and impairment charges are recorded if the fair value of the community’s inventory is less than its carrying value.
> We generally determine the fair value of each community using a combination of discounted cash flow models and market comparable transactions, where available. These estimated cash flows are significantly impacted by estimates related to expected average selling prices, expected sales paces, expected land development and construction timelines, and anticipated land development, construction, and overhead costs. The assumptions used in the discounted cash flow models are specific to each community. Due to uncertainties in the estimation process, the significant volatility in demand for new housing, the long life cycles of many communities, and potential changes in our strategy related to certain communities, actual results could differ significantly from such estimates.
> Generally, a community must have projected gross margin percentages in the single digits or lower to potentially fail the undiscounted cash flow step and proceed to the fair value step. Our overall gross margin realized during 2022 and our average gross margin in backlog at December 31, 2022 both exceeded 25%, and we have only a small minority of communities with gross margins below 10%.
> [0000822416-23-000007#7#0045]
> Our overall gross margin realized during 2022 and our average gross margin in backlog at December 31, 2022 both exceeded 25%, and we have only a small minority of communities with gross margins below 10%. However, in the event of an extended economic slowdown that leads to moderate or significant decreases in the price of new homes in certain geographic or buyer submarkets, we could have a larger number of communities that begin to approach these levels such that more detailed impairment analyses would be necessary, and the resulting impairments could be material. Additionally, we have $478.8 million of deposits and pre-acquisition costs at December 31, 2022 related to option agreements to acquire additional land. In the event of an extended economic slowdown, we could elect to
> cancel a large portion of such land option agreements, which would generally result in the write-off of the related deposits and pre-acquisition costs.
> Self-insured risks
> At any point in time, we are managing numerous individual claims related to general liability, property, errors and omission, workers compensation, and other business insurance coverage. We reserve for costs associated with such claims (including expected claims management expenses) on an undiscounted basis at the time product revenue is recognized for each home closing and periodically evaluate the recorded liabilities based on actuarial analyses of our historical claims. The actuarial analyses calculate estimates of the ultimate cost of all unpaid losses, including estimates for incurred but not reported losses ("IBNR"). IBNR represents losses related to claims incurred but not yet reported plus development on reported claims.
> Our recorded reserves for all such claims totaled $635.9 million and $627.1 million at December 31, 2022 and 2021, respectively, the vast majority of which relate to general liability claims. The recorded reserves include loss estimates related to both (i) existing claims and related claim expenses and (ii) IBNR and related claim expenses.
Gold points:
- (no point drafted)
Draft note: usable=False; Passages cover critical accounting policies (inventory impairment, self-insured risks) and do not explain the change in net income between 2022 and 2021.
Decision: reject checked by Claude: draft note usable=False, the passage does not answer the question; no gold point drafted

### 8. av2-E1-008 (E1)
Question: What does Coinbase Global, Inc.'s fiscal year 2021 10-K say drove the change in its net income compared with fiscal year 2020?
SQL change: 10.2439616899 (fraction, from the facts view)
Passage:
> [0001679788-22-000031#7#0040]
> Our material cash requirements and contractual obligations arising in the normal course of business primarily consist of operating lease commitments, non-cancelable purchase obligations, long-term debt and related interest payments, and income taxes. With respect to operating lease commitments, which consists of operating leases for corporate offices, the total amount of lease payments due is $114.0 million, with $36.3 million due prior to December 31, 2022. With respect to non-cancelable purchase obligations, which consists of committed spend relating to advertising and technology infrastructure, the total amount due is $269.2 million, with $133.6 million due prior to December 31, 2022. See Notes 6. Leases, 11. Indebtedness and 17. Income Taxes to the consolidated financial statements included in Part II, Item 8 of this Annual Report on Form 10-K for further information pertaining to leases, debt, and income taxes as of December 31, 2021.
> Cash flows
> The following table shows a summary of our cash flows for the periods presented:
> [0001679788-22-000031#7#0041]
> Year Ended December 31,
> 2021 | 2020 | 2019
> (in thousands)
> Net cash provided by (used in) operating activities | $10,730,031 | $3,004,070 | $(80,594)
> Net cash (used in) provided by investing activities | (1,124,740) | 50,822 | (105,353)
> Net cash provided by (used in) financing activities | 3,284,225 | 18,801 | (16,605)
> Net increase in cash, cash equivalents, and restricted cash | $12,889,516 | $3,073,693 | $(202,552)
> Effect of exchange rates on cash | $(64,883) | $(2,081) | $(170)
> Change in customer custodial funds | $6,762,841 | $2,562,042 | $(94,795)
Gold points:
- (no point drafted)
Draft note: usable=False; The passages cover cash requirements and cash flow figures only; they do not discuss net income or give any drivers for its change between 2020 and 2021.
Decision: reject checked by Claude: draft note usable=False, the passage does not answer the question; no gold point drafted

### 9. av2-E1-009 (E1)
Question: According to management in the fiscal year 2023 annual report, what explains the movement in Live Nation Entertainment, Inc.'s operating income since fiscal year 2022?
SQL change: 0.4563267124 (fraction, from the facts view)
Passage:
> [0001335258-24-000017#7#0002]
> Growth in amphitheater, stadium and arena fan count drove the majority of the increase in show attendance. In particular, stadium fan count increased by almost 11 million fans to over 29 million fans globally. Some of the larger acts touring globally in the year included Beyoncé, Harry Styles, Karol G, The Weeknd and RBD, reflecting the global diversified base of our artists.
> Concerts AOI for the year increased by $156 million, or nearly double, compared to 2022, from $170 million to $325 million. Our ancillary revenue spending at our United States amphitheater shows was nearly $41 per fan for the year, a 10% growth over 2022, driven by higher food and beverage spending as well as increased upsells. In our theaters and clubs across the United States and the United Kingdom, we also saw strong growth in APF revenue. We also experienced double-digit growth with concessions, merchandise and upsells in our expanding owned or operated arena network, which includes the Moody Center arena.
> Our Ticketing segment revenue for the year increased by $721 million, or 32%, compared to 2022, from $2.2 billion to $3.0 billion. The improvement resulted from an increase in ticket sales, upward pricing momentum due to higher fan demand and higher non-service fee revenue. We sold 329 million fee-bearing tickets in 2023 compared to 281 million tickets last year, an increase of 17%. North America increased total fee-bearing GTV by 26% while International rose by 42% compared to last year. Pricing on our fee-bearing tickets increased by double-digits, reflecting strong consumer demand, particularly for premium seats and VIP experiences.
> Ticketing AOI for the year improved by $288 million, or 35%, compared to 2022, from $828 million to $1.1 billion. We signed 21.4 million net new tickets in 2023.
> [0001335258-24-000017#7#0003]
> Ticketing AOI for the year improved by $288 million, or 35%, compared to 2022, from $828 million to $1.1 billion. We signed 21.4 million net new tickets in 2023. 16.9 million of the net new tickets, or roughly 80%, are from clients outside of North America, highlighting the significance of our international operations and our global expansion opportunity. This gives us confidence that our ticketing platforms’ features and functionalities will continue to fuel growth going forward.
> Our Sponsorship & Advertising segment revenue for the year increased by $127 million, or 13%, compared to 2022 from $968 million to $1.1 billion. The increase was largely driven by our United States business with new strategic deals, expanded deals across our ticket access and venue assets, and the addition of the Moody Center arena in Austin. We also added new marketing partners in Mexico. Sponsorship & Advertising AOI increased by $83 million, or 14%, compared to 2022, from $592 million to $675 million.
> We are optimistic about the long-term potential of our Company and are focused on the key elements of our business model: expanding our concerts platform with more shows and fans in both existing and new markets as well as improving the on-site experience for our fans by enhancing food and beverage products and premium service offerings. We will drive ticket sales through development of innovative products for fans, with a focus on reducing friction in the ticket purchase experience and creating additional revenue opportunities. In addition, we continue to grow our sponsorship and advertising partnerships, enabling our clients to reach customers via the powerful connection that live shows create with ardent fans.
> Consolidated Results of Operations
Gold points:
- Growth in amphitheater, stadium and arena fan count increased show attendance
- Higher ancillary spending per fan, including food and beverage and upsells
- Ticketing growth from more tickets sold and higher pricing on fee-bearing tickets
- Sponsorship & Advertising growth from new and expanded deals and the Moody Center arena
Draft note: usable=False; Passages explain segment revenue and AOI growth, not consolidated operating income directly; the consolidated results discussion is not included.
Decision: reject checked by Claude: draft note usable=False, the passage does not answer the question

### 10. av2-E1-010 (E1)
Question: Why did CDW Corp's cost of revenue change from fiscal year 2021 to fiscal year 2022, according to its 10-K?
SQL change: 0.1049019551 (fraction, from the facts view)
Passage:
> [0001402057-23-000052#7#0009]
> Net sales
> Total Net sales for the year ended December 31, 2022 increased $2,928 million, or 14.1%, to $23,749 million compared to the prior year. All operating segments contributed to the Net sales growth. For additional information, see the “Segment Results of Operations” below.
> Gross profit
> Gross profit was $4,687 million for the year ended December 31, 2022, an increase of $1,118 million, or 31.3%, compared to $3,569 million for the year ended December 31, 2021. As a percentage of Net sales, Gross profit margin increased 260 basis points to 19.7% for the year ended December 31, 2022. The increase in Gross profit margin was primarily driven by more favorable product mix and rate and higher mix of netted down revenue, as well as increased Net sales and margins on services as a result of the recent business acquisitions.
> Selling and administrative expenses
> Selling and administrative expenses increased $802 million, or 37.3%, to $2,951 million for the year ended December 31, 2022, compared to $2,150 million for the year ended December 31, 2021. The increase was primarily driven by higher payroll expenses consistent with higher Gross profit and higher coworker count, including the impact of the acquisition of Sirius, and higher intangible asset amortization expense from the acquisition of Sirius.
> Operating income
> Operating income was $1,735 million for the year ended December 31, 2022, an increase of $316 million, or 22.3%, compared to $1,419 million for the year ended December 31, 2021. Operating income increased primarily due to higher Gross profit dollars, partially offset by higher payroll expenses and higher intangible asset amortization from the acquisition of Sirius.
> Interest expense, net
> [0001402057-23-000052#7#0010]
> Operating income increased primarily due to higher Gross profit dollars, partially offset by higher payroll expenses and higher intangible asset amortization from the acquisition of Sirius.
> Interest expense, net
> Interest expense, net was $236 million for the year ended December 31, 2022, an increase of $85 million, or 56.2%, compared to $151 million for the year ended December 31, 2021. This increase was primarily driven by additional interest expense from the $2.5 billion aggregate principal amount of unsecured senior notes issued on December 1, 2021, the net proceeds of which were used to fund the acquisition of Sirius.
> Other (expense) income, net
> During the year ended December 31, 2021, we sold all ownership interests in an equity method investment and recognized a $36 million gain, with no similar activity in 2022.
> Income tax expense
> Income tax expense was $373 million in 2022, compared to $309 million in 2021. The effective income tax rate, expressed by calculating income tax expense as a percentage of Income before income taxes, was 25.1% and 23.8% for 2022 and 2021, respectively.
> For 2022, the effective tax rate differed from the US federal statutory rate primarily due to state and local income taxes, partially offset by excess tax benefits on equity-based compensation. For 2021, the effective tax rate differed from the US federal statutory rate primarily due to state and local income taxes and a discrete deferred tax expense as a result of an increase in the UK corporate tax rate effective in 2023, partially offset by excess tax benefits on equity-based compensation.
> The 2022 effective tax rate was higher than 2021 primarily attributable to lower excess tax benefits on equity-based compensation, partially offset by a prior year discrete deferred tax expense as a result of an increase in the UK corporate tax rate effective in 2023.
> Segment Results of Operations
Gold points:
- Net sales grew 14.1% across all operating segments
- More favorable product mix and rate improved margins
- Higher mix of netted down revenue
- Increased Net sales and margins on services from recent business acquisitions
Draft note: usable=False; Passages never discuss cost of revenue directly; drivers are inferred from net sales and gross profit explanations.
Decision: reject checked by Claude: draft note usable=False, the passage does not answer the question

### 11. av2-E1-011 (E1)
Question: According to management in the fiscal year 2022 annual report, what explains the movement in Elevance Health, Inc.'s cost of revenue since fiscal year 2021?
SQL change: 0.1964203763 (fraction, from the facts view)
Passage:
> [0001156039-23-000007#7#0058]
> Factors such as past market performance, the long-term relationship between fixed maturity and equity securities, interest rates, inflation and asset allocations are considered in the assumption. The assumption includes an estimate of the additional return expected from active management of the investment portfolio. Peer data and an average of historical returns are also reviewed for appropriateness of the selected assumption. We believe our assumption of future returns is reasonable. However, if we lower our expected long-term return on plan assets, future contributions to the pension plan and pension expense would likely increase.
> This assumed long-term rate of return on assets is applied to a calculated value of plan assets, which recognizes changes in the fair value of plan assets in a systematic manner over three years, producing the expected return on plan assets that is
> included in the determination of pension expense. We apply a corridor approach to amortize unrecognized actuarial gains or losses. Under this approach, only accumulated net actuarial gains or losses in excess of 10% of the greater of the projected benefit obligation or the fair value of plan assets are amortized over the average remaining service or lifetime of the workforce as a component of pension expense. The net deferral of past asset gains or losses affects the calculated value of plan assets and, ultimately, future pension expense.
> The discount rate reflects the current rate at which the pension liabilities could be effectively settled at the end of the year based on our most recent measurement date. We use the annual spot rate approach for setting our discount rate. Under the spot rate approach, individual spot rates from a full yield curve of published rates are used to discount each plan’s cash flows to determine the plan’s obligation. At the December 31, 2022 measurement date, the weighted-average discount rate under the annual spot rate approach was 5.18%, compared to 2.70% at the December 31, 2021 measurement date.
> [0001156039-23-000007#7#0059]
> At the December 31, 2022 measurement date, the weighted-average discount rate under the annual spot rate approach was 5.18%, compared to 2.70% at the December 31, 2021 measurement date. The net effect of changes in the discount rate, as well as the net effect of other changes in actuarial assumptions and experience, have been deferred and amortized as a component of pension expense in accordance with FASB guidance.
> In managing the plan assets, our objective is to be a responsible fiduciary while minimizing financial risk. Plan assets include a diversified mix of equity securities, investment grade fixed maturity securities and other types of investments across a range of sectors and levels of capitalization to maximize long-term return for a prudent level of risk. In addition to producing a reasonable return, the investment strategy seeks to minimize the volatility in our expense and cash flow.
> Other Postretirement Benefits
> We provide some associates with certain medical, vision and dental benefits upon retirement. We use various actuarial assumptions, including a discount rate and the expected trend in healthcare costs, to estimate the costs and benefit obligations for our retiree benefits.
> At our December 31, 2022 measurement date, the selected discount rate for all plans was 5.12%, compared to a discount rate of 2.49% at the December 31, 2021 measurement rate. We developed this rate using the annual spot rate approach as described above.
> The assumed healthcare cost trend rates used to measure the expected cost of pre-Medicare (those who are not currently eligible for Medicare benefits) other benefits at our December 31, 2022 measurement date was 8.00% for 2023 with a gradual decline to 4.50% by the year 2035.
Gold points:
- (no point drafted)
Draft note: usable=False; Passages cover pension and postretirement benefit assumptions (discount rates, return on plan assets), not drivers of cost of revenue changes.
Decision: reject checked by Claude: draft note usable=False, the passage does not answer the question; no gold point drafted

### 12. av2-E1-012 (E1)
Question: Why did NEXTERA ENERGY INC's operating income change from fiscal year 2022 to fiscal year 2023, according to its 10-K?
SQL change: 1.5084538103 (fraction, from the facts view)
Passage:
> [0000753308-24-000008#7#0028]
> ______________________
> (a) Provide for the funding of loans up to the amount of the credit facility and the issuance of letters of credit up to $3,200 million ($450 million for FPL and $2,750 million for NEECH). The entire amount of the credit facilities is available for general corporate purposes and to provide additional liquidity in the event of a loss to the companies’ or their subsidiaries’ operating facilities (including, in the case of FPL, a transmission and distribution property loss). FPL’s syndicated revolving credit facilities are also available to support the purchase of $1,319 million of pollution control, solid waste disposal and industrial development revenue bonds in the event they are tendered by individual bondholders and not remarketed prior to maturity as well as the repayment of approximately $1,812 million of floating rate notes in the event an individual noteholder requires repayment at specified dates prior to maturity. As of December 31, 2023, approximately $3,311 million of NEECH's syndicated revolving credit facilities expire over the next 12 months.
> (b) Only available for the funding of loans. As of December 31, 2023, approximately $205 million of FPL's and $650 million of NEECH's bilateral revolving credit facilities expire over the next 12 months. See Note 13 regarding increases in capacity and borrowings subsequent to December 31, 2023.
> (c) Only available for the issuance of letters of credit. As of December 31, 2023, approximately $500 million of the letter of credit facilities expire over the next 12 months.
> Approximately 71 banks, located globally, participate in FPL’s and NEECH’s revolving credit facilities, with no one bank providing more than 5% of the combined revolving credit facilities.
> [0000753308-24-000008#7#0029]
> Approximately 71 banks, located globally, participate in FPL’s and NEECH’s revolving credit facilities, with no one bank providing more than 5% of the combined revolving credit facilities. Pursuant to a 1998 guarantee agreement, NEE guarantees the payment of NEECH’s debt obligations under its revolving credit facilities. In order for FPL or NEECH to borrow or to have letters of credit issued under the terms of their respective revolving credit facilities and, also for NEECH, its letter of credit facilities, FPL, in the case of FPL, and NEE, in the case of NEECH, are required, among other things, to maintain a ratio of funded debt to total capitalization that does not exceed a stated ratio. The FPL and NEECH revolving credit facilities also contain default and related acceleration provisions relating to, among other things, failure of FPL and NEE, as the case may be, to maintain the respective ratio of funded debt to total capitalization at or below the specified ratio. At December 31, 2023, each of NEE and FPL was in compliance with its required ratio.
> Capital Support
> Guarantees, Letters of Credit, Surety Bonds and Indemnifications (Guarantee Arrangements)
> Certain subsidiaries of NEE issue guarantees and obtain letters of credit and surety bonds, as well as provide indemnities, to facilitate commercial transactions with third parties and financings. Substantially all of the guarantee arrangements are on behalf of NEE’s consolidated subsidiaries, as discussed in more detail below. See Note 8 regarding guarantees of obligations on behalf of NEP subsidiaries. NEE is not required to recognize liabilities associated with guarantee arrangements issued on behalf of its consolidated subsidiaries unless it becomes probable that they will be required to perform. At December 31, 2023, NEE believes that there is no material exposure related to these guarantee arrangements.
Gold points:
- (no point drafted)
Draft note: usable=False; Passages cover credit facilities, covenants and guarantee arrangements; they give no drivers for the change in operating income.
Decision: reject checked by Claude: draft note usable=False, the passage does not answer the question; no gold point drafted

### 13. av2-E1-013 (E1)
Question: Why did ONEOK INC /NEW/'s cost of revenue change from fiscal year 2021 to fiscal year 2022, according to its 10-K?
SQL change: 0.4612360387 (fraction, from the facts view)
Passage:
> [0001039684-23-000016#7#0015]
> (a) - Includes volumes for consolidated entities only.
> (b) - Includes volumes we processed at company-owned and third-party facilities.
> 2022 vs. 2021 - Our natural gas gathered and natural gas processed volumes increased due primarily to increased producer activity in the Rocky Mountain and Mid-Continent regions, offset partially by the unfavorable impact of winter weather in the Rocky Mountain region in the second and fourth quarters of 2022.
> Our average fee rate increased due primarily to increased contribution of volumes on higher fee contracts in the Williston Basin and inflation-based escalators in our contracts. Also, for certain fee with POP contracts, our contractual fees increased due to production volumes, delivery pressures, or commodity prices relative to specified contractual thresholds.
> Commodity Price Risk - See discussion regarding our commodity price risk under “Commodity Price Risk” in Item 7A, Quantitative and Qualitative Disclosures about Market Risk.
> Natural Gas Liquids
> Growth Projects - Our Natural Gas Liquids segment invests in projects to transport, fractionate, store and deliver to market centers NGL supply from shale and other resource development areas. Our growth strategy is focused around connecting
> diversified supply basins from the Rocky Mountain region through the Mid-Continent region and the Permian Basin with purity NGLs demand from the petrochemical and refining industries and NGL export demand in the Gulf Coast. See “Growth Projects” in the “Recent Developments” section for discussion of our capital-growth projects.
> In 2022, we connected one third-party natural gas processing plant in the Permian Basin and one raw feed truck terminal in the Mid-Continent region to our NGL system. In addition, one third-party natural gas processing plant in the Permian Basin connected to our system was expanded.
> For a discussion of our capital expenditure financing, see “Capital Expenditures” in the “Liquidity and Capital Resources” section.
> [0001039684-23-000016#7#0016]
> In addition, one third-party natural gas processing plant in the Permian Basin connected to our system was expanded.
> For a discussion of our capital expenditure financing, see “Capital Expenditures” in the “Liquidity and Capital Resources” section.
> Selected Financial Results and Operating Information - The following tables set forth certain selected financial results and operating information for our Natural Gas Liquids segment for the periods indicated:
Gold points:
- (no point drafted)
Draft note: usable=False; The passages cover volumes, fee rates and growth projects but never explain a change in cost of revenue (cost of sales and fuel) between 2021 and 2022.
Decision: reject checked by Claude: draft note usable=False, the passage does not answer the question; no gold point drafted

### 14. av2-E1-014 (E1)
Question: What does COMFORT SYSTEMS USA INC's fiscal year 2023 10-K say drove the change in its operating income compared with fiscal year 2022?
SQL change: 0.6481766720 (fraction, from the facts view)
Passage:
> [0001558370-24-001529#7#0008]
> We have generated positive free cash flow in each of the last twenty-five calendar years and will continue our emphasis in this area. We believe that the relative size and strength of our Balance Sheet and surety relationships, as compared to most companies in our industry, represent competitive advantages for us.
> As discussed at greater length in “Results of Operations” below, we expect price competition to continue as local and regional industry participants compete for customers. We will continue to invest in our service business, to pursue the more active sectors in our markets, and to emphasize our regional and national account business.
> Critical Accounting Estimates
> Management’s discussion and analysis of financial condition and results of operations are based upon our consolidated financial statements, which have been prepared in accordance with U.S. generally accepted accounting principles. The preparation of these consolidated financial statements requires us to make estimates, judgments and assumptions that can have a meaningful effect on the amounts reported within our consolidated financial statements. Note 2, “Summary of Significant Accounting Policies and Estimates” of the Notes to Consolidated Financial Statements in Part II, Item 8 of this Form 10-K describes the significant accounting policies and methods used in the preparation of the Company’s consolidated financial statements. Management bases its estimates on historical experience and on various other assumptions it believes to be reasonable under the circumstances. The Company has identified the following as its critical accounting estimates:
> Revenue Recognition – The Company recognizes revenue based on the extent of progress towards completion of the performance obligation using the cost-to-cost input method of accounting, as it best depicts the transfer of assets to the customer that occurs as we incur costs on our contracts. Under the cost-to-cost measure of progress, the extent of progress towards completion is measured based on the ratio of costs incurred to date to the total estimated costs at completion of the performance obligation. The cost-to-cost input method of accounting is also affected by changes in job performance, job conditions, and final contract settlements.
> [0001558370-24-001529#7#0009]
> The cost-to-cost input method of accounting is also affected by changes in job performance, job conditions, and final contract settlements. These factors may result in revisions to estimated costs and, therefore, revenue. Such revisions are frequently based on further estimates and subjective assessments. Variations from estimated project costs could have a significant impact on our operating results, depending on project size, and the recoverability of the variation from change orders collected from customers.
> Accounting for Self-Insurance Liabilities – We are substantially self-insured for workers’ compensation, employer’s liability, auto liability, general liability and employee group health claims, in view of the relatively high per-incident deductibles we absorb under our insurance arrangements for these risks. Losses are estimated and accrued based upon known facts, historical trends and industry averages. Insurance liabilities are difficult to estimate due to various required judgements, including the severity of an injury, the determination of our liability in proportion to other parties, timely reporting of occurrences, ongoing treatment or loss mitigation, general trends in litigation recovery outcomes and the effectiveness of safety and risk management programs.
> Accounting for Income Taxes – Our provision for income taxes, deferred tax assets and liabilities, and liabilities for uncertain tax positions reflect management’s best estimate of current and future taxes to be paid. Significant judgments and estimates are required in the determination of our income taxes, including the ability to recover our
> deferred tax assets based on assumptions about future taxable income. We record liabilities for uncertain tax positions when we determine whether it is more likely than not that the positions will be sustained based on their technical merits, and we recognize tax benefits that are more than 50 percent likely to be realized upon ultimate settlement with the relevant taxing authority.
> Acquisitions – We recognize assets acquired and liabilities assumed in business combinations based on fair value estimates as of the date of acquisition.
Gold points:
- (no point drafted)
Draft note: usable=False; Passages cover only critical accounting estimates and general outlook; they give no drivers for the change in operating income versus 2022.
Decision: reject checked by Claude: draft note usable=False, the passage does not answer the question; no gold point drafted

### 15. av2-E1-015 (E1)
Question: Why did LOWES COMPANIES INC's selling, general and administrative expense change from fiscal year 2021 to fiscal year 2022, according to its 10-K?
SQL change: 0.1109775422 (fraction, from the facts view)
Passage:
> [0000060667-23-000034#7#0031]
> Judgments and uncertainties involved in the estimate
> We do not believe that our merchandise inventories are subject to significant risk of obsolescence in the near term, and we have the ability to adjust purchasing practices based on anticipated sales trends and general economic conditions. However, changes in consumer purchasing patterns or a deterioration in product quality could result in the need for additional reserves. Likewise, changes in the estimated shrink reserve may be necessary, based on the timing and results of physical inventories. We also apply judgment in the determination of levels of obsolete inventory and assumptions about net realizable value.
> For vendor funds, we develop accrual rates based on the provisions of the agreements in place. Due to the diversity of the individual vendor agreements, we perform analyses and review historical purchase trends and volumes throughout the year, adjust accrual rates as appropriate and confirm actual amounts with select vendors to ensure the amounts earned are appropriately recorded. Amounts accrued throughout the year could be impacted if actual purchase volumes differ from projected purchase volumes, especially in the case of programs that provide for increased funding when graduated purchase volumes are met.
> Effect if actual results differ from assumptions
> We have not made any material changes in the methodology used to establish our inventory valuation or the related reserves for obsolete inventory or inventory shrinkage during the past three fiscal years. We believe that we have sufficient current and historical knowledge to record reasonable estimates for both of these inventory reserves. However, it is possible that actual results could differ from recorded reserves. A 10% change in either the amount of products considered obsolete or the weighted average estimated loss rate used in the calculation of our obsolete inventory reserve would each have affected net earnings by approximately $10 million for 2022. A 10% change in the estimated shrinkage rate included in the calculation of our inventory shrink reserve would have affected net earnings by approximately $32 million for 2022.
> We have not made any material changes in the methodology used to recognize vendor funds during the past three fiscal years.
> [0000060667-23-000034#7#0032]
> A 10% change in the estimated shrinkage rate included in the calculation of our inventory shrink reserve would have affected net earnings by approximately $32 million for 2022.
> We have not made any material changes in the methodology used to recognize vendor funds during the past three fiscal years. If actual results are not consistent with the assumptions and estimates used, we could be exposed to additional adjustments that could positively or negatively impact gross margin and inventory. However, substantially all receivables associated with these activities do not require subjective long-term estimates because they are collected within the following fiscal year. Adjustments to gross margin and inventory in the following fiscal year have historically not been material.
> Long-Lived Asset Impairment
> Description
> We review the carrying amounts of long-lived assets whenever certain events or changes in circumstances indicate that the carrying amounts may not be recoverable. When evaluating long-lived assets for impairment, our asset group is generally at an individual location level, as that is the lowest level for which cash flows are identifiable. Cash flows for individual locations do not include an allocation of corporate overhead.
> We evaluate locations for triggering events relating to long-lived asset impairment on a quarterly basis to determine when a location’s assets may not be recoverable. For operating locations, our primary indicator that assets may not be recoverable is
> consistently negative cash flow for a twelve month period for those locations that have been open in the same location for a sufficient period of time to allow for meaningful analysis of ongoing operating results. Management also monitors other factors when evaluating operating locations for impairment, including individual locations’ execution of their operating plans and local market conditions, including incursion, which is the opening of either other Lowe’s locations or those of a direct competitor within the same market. We also consider there to be a triggering event when there is a current expectation that it is more likely than not that a given location will be closed or otherwise disposed of significantly before the end of its previously estimated useful life.
Gold points:
- (no point drafted)
Draft note: usable=False; The passages cover critical accounting estimates (inventory valuation, vendor funds, long-lived asset impairment) and say nothing about why SG&A changed between fiscal 2021 and 2022.
Decision: reject checked by Claude: draft note usable=False, the passage does not answer the question; no gold point drafted

### 16. av2-E1-016 (E1)
Question: Why did ROLLINS INC's operating income change from fiscal year 2020 to fiscal year 2021, according to its 10-K?
SQL change: 0.1953234517 (fraction, from the facts view)
Passage:
> [0000084839-22-000011#7#0012]
> After adjustments for stock splits, the total authorized shares under the share repurchase plan are 16.9 million shares. The Company did not purchase shares on the open market during the years ended December 31, 2021, 2020 and 2019. There remain 11.4 million shares authorized to be repurchased under prior Board approval. The Company repurchased $10.7 million, $8.3 million, and $10.0 million of common stock for the years ended December 31, 2021, 2020 and 2019, respectively, from employees for the payment of taxes on vesting restricted shares.
> The Company’s $105.3 million of total cash at December 31, 2021 is primarily cash held at various banking institutions. Approximately $78.1 million is held in cash accounts at international bank institutions and the remaining $27.2 million is primarily held in Federal Deposit Insurance Corporation (“FDIC”) insured non-interest-bearing accounts at various domestic banks which at times may exceed federally insured amounts.
> The Company’s international business is expanding, and we intend to continue to grow the business in foreign markets in the future through reinvestment of foreign deposits and future earnings as well as acquisitions of unrelated companies. Repatriation of cash from the Company’s international subsidiaries is not a part of the Company’s current business plan.
> Rollins maintains adequate liquidity and capital resources, without regard to its foreign deposits, that are directed to finance domestic operations and obligations and to fund expansion of its domestic business. In order to comply with applicable debt covenants, the Company is required to maintain at all times a leverage ratio of not greater than 3.00:1.00. The leverage ratio is calculated as of the last day of the fiscal quarter most recently ended. The Company remained in compliance with applicable debt covenants at December 31, 2021 and expects to maintain compliance throughout 2022.
> [0000084839-22-000011#7#0013]
> The leverage ratio is calculated as of the last day of the fiscal quarter most recently ended. The Company remained in compliance with applicable debt covenants at December 31, 2021 and expects to maintain compliance throughout 2022.
> For Information regarding our Revolving Credit Agreement see Note 4 – Debt of the Notes to Financial Statements (Part II, Item 8 of this Form 10-K).
> Litigation
> For discussion on the Company’s legal contingencies, see Note 13 – Commitments and Contingencies to the accompanying financial statements, and Part I, Item 3, Legal Proceedings.
> Contractual Obligations and Contingent Liabilities and Commitments
> The impact that the Company’s contractual obligations as of December 31, 2021 are expected to have on our liquidity and cash flow in future periods is as follows:
Gold points:
- (no point drafted)
Draft note: usable=False; Passages cover share repurchases, cash, debt covenants and contractual obligations; they do not explain the change in operating income.
Decision: reject checked by Claude: draft note usable=False, the passage does not answer the question; no gold point drafted

### 17. av2-E1-017 (E1)
Question: What does Aon plc's fiscal year 2021 10-K say drove the change in its net income compared with fiscal year 2020?
SQL change: -0.3626206196 (fraction, from the facts view)
Passage:
> [0001628280-22-003180#7#0003]
> •Human Capital, which was previously reported within Retirement Solutions, is included within Health Solutions’ revenue and organic revenue results.
> •Wealth Solutions includes revenue and organic revenue results for all businesses previously reported within Retirement Solutions, excluding Human Capital.
> The changes in the solution line structure affects only the manner in which our revenue and organic revenue results for our principal service lines were previously reported and have no impact our previously reported Consolidated Financial Statements, results of operations, or total organic revenue growth. We continue to operate as one segment that includes all of our operations. See the “Principal Products and Services” section in Part I, Item 1 of this report for information on each of the four principal service lines.
> TERMINATION OF BUSINESS COMBINATION AGREEMENT
> On March 9, 2020, we and WTW entered into a Business Combination Agreement with respect to a combination of the parties (the “Combination”). The parties’ respective shareholders approved the Combination on August 26, 2020.
> On June 16, 2021, the DOJ filed a civil antitrust lawsuit against the Company and WTW in the United States District Court for the District of Columbia seeking to enjoin the Combination. On July 26, 2021, the Company and WTW mutually agreed to terminate the Business Combination Agreement (the “Termination Agreement”). Pursuant to the Termination Agreement, the Business Combination Agreement was terminated and a termination fee of $1 billion (the “Termination Fee”) was paid to WTW. Following the termination, the lawsuit by the DOJ was dismissed.
> Aon Corporation, a subsidiary of Aon plc, paid the Termination Fee to WTW on July 27, 2021, reflecting that U.S. business services provided by Aon Corporation and its subsidiaries were the primary focus of the DOJ’s challenge to our proposed combination.
> [0001628280-22-003180#7#0004]
> Aon Corporation, a subsidiary of Aon plc, paid the Termination Fee to WTW on July 27, 2021, reflecting that U.S. business services provided by Aon Corporation and its subsidiaries were the primary focus of the DOJ’s challenge to our proposed combination. The Termination Fee was paid to defend the existing U.S. business of Aon Corporation and to avoid additional remedy divestitures of critical Aon Corporation business segments in the U.S. and the continuing delay and uncertainty in completing the combination.
> COVID-19 PANDEMIC
> The outbreak of the coronavirus, which causes COVID-19, was declared by the World Health Organization to be a pandemic and has impacted almost all countries, in varying degrees, creating significant public health concerns, and significant volatility, uncertainty, and economic disruption in every region in which we operate. The COVID-19 pandemic has resulted, and may continue to result, in significant economic disruption and volatility, although in recent months progress has been made in the development and distribution of vaccines, contributing to overall improved economic conditions globally, despite recent developments as a result of the Delta and Omicron variants. We continue to closely monitor the situation and its impacts on our business, liquidity, and capital planning initiatives. We continue to be fully operational and to reoccupy certain offices in phases, where deemed appropriate and in compliance with governmental restrictions considering the impact on health and safety of our colleagues, their families, and our clients, and we have restricted or minimized access to offices where appropriate to support the health and safety of our colleagues. We continue to deploy business continuity protocols to facilitate remote working capabilities to ensure the health and safety of our colleagues and to comply with public health and travel guidelines and restrictions.
Gold points:
- Aon paid a $1 billion termination fee to WTW after the business combination was terminated
- The DOJ antitrust lawsuit led to termination of the WTW Business Combination Agreement in July 2021
- Fee paid to defend Aon Corporation's U.S. business and avoid divestitures and continued delay
Draft note: usable=False; Passages describe the $1 billion termination fee but do not explicitly tie it to the net income change or discuss net income directly.
Decision: reject checked by Claude: draft note usable=False, the passage does not answer the question

### 18. av2-E1-018 (E1)
Question: According to management in the fiscal year 2023 annual report, what explains the movement in LyondellBasell Industries N.V.'s cost of revenue since fiscal year 2022?
SQL change: -0.1824070062 (fraction, from the facts view)
Passage:
> [0001489393-24-000012#7#0036]
> When it is determined such a loss in value is other than temporary, an impairment charge is recognized for the difference between the investment’s carrying value and its estimated fair value. When determining whether a decline in value is other than temporary, management considers factors such as the duration and extent of the decline, the investee’s financial condition and near-term prospects, and our ability and intention to retain our investment for a period that will be sufficient to allow for any anticipated recovery in the value of the investment. Management’s estimate of fair value of an investment is based on the income approach and/or market approach. For the income approach, the fair value is typically based on the present value of expected future cash flows using discount rates believed to be consistent with those used by principal market participants. For the market approach, since quoted market prices are usually not available, we utilize market multiples of revenue and earnings derived from comparable publicly-traded industrial gases companies.
> During the fourth quarter of 2023, a trend of adverse financial performance triggered an impairment analysis of our investment in our European PO joint venture. We concluded the asset was impaired and recorded a non-cash impairment charge of $192 million. The fair value of our investment in the joint venture was determined using an income approach which utilized unobservable inputs, which generally consist of market information provided by unrelated third parties. Our fair value estimate was based on significant assumptions including management’s best estimates of the expected future cash flows. These estimates required considerable judgment and are sensitive to changes in underlying assumptions such as future commodity prices and PO/SM margins. As a result, there can be no assurance that the estimates and assumptions made for purposes of our impairment determination will prove to be an accurate prediction of the future.
> An estimate of the sensitivity to net income resulting from impairment calculations is not practicable, given the numerous assumptions, including pricing, volumes, discount rates, and market information provided by unrelated third parties that can materially affect our estimates.
> [0001489393-24-000012#7#0037]
> An estimate of the sensitivity to net income resulting from impairment calculations is not practicable, given the numerous assumptions, including pricing, volumes, discount rates, and market information provided by unrelated third parties that can materially affect our estimates. That is, unfavorable adjustments to some of the above listed assumptions may be offset by favorable adjustments in other assumptions.
> In response to challenging market conditions in China, during 2023, we assessed our equity method investment in Bora LyondellBasell Petrochemical Co. Ltd. (“BLYB”) for impairment and concluded that our $231 million investment in BLYB is not impaired. However, certain circumstances beyond our control could change in the near-term resulting in the need to recognize a non-cash impairment in subsequent periods.
> Goodwill—As of December 31, 2023, we had goodwill of $1,647 million, primarily relating to the acquisition of A. Schulman Inc. in 2018 and the tax effect of the differences between the tax and book basis of our assets and liabilities resulting from the revaluation of those assets and liabilities to fair value in connection with the Company’s emergence from bankruptcy and fresh-start accounting in 2010.
> Effective January 1, 2023, our Catalloy and polybutene-1 businesses were moved from our APS segment and reintegrated into our O&P-Americas and O&P-EAI segments. When moved, a portion of the APS reporting unit’s goodwill was allocated to the O&P-Americas and O&P-EAI segments based on the fair values of the businesses that were reintegrated relative to the fair value of the APS segment. In the first quarter of 2023, we evaluated goodwill for impairment immediately before and after the transfer of these businesses. Our evaluation resulted in the recognition of a non-cash goodwill impairment of $252 million recognized in our APS segment.
Gold points:
- (no point drafted)
Draft note: usable=False; Passages cover impairment testing of the PO joint venture, BLYB and goodwill; they do not discuss cost of revenue or why it changed from 2022 to 2023.
Decision: reject checked by Claude: draft note usable=False, the passage does not answer the question; no gold point drafted

### 19. av2-E1-019 (E1)
Question: What does Ares Management Corp's fiscal year 2021 10-K say drove the change in its selling, general and administrative expense compared with fiscal year 2020?
SQL change: 0.7149795945 (fraction, from the facts view)
Passage:
> [0001628280-22-004289#7#0094]
> Realized net performance income and realized net investment income for the year ended December 31, 2021 was primarily attributable to realizations from monetization of ACOF IV’s investment in Farrow & Ball following the sale of the company and to realizations from partial sales of ACOF IV’s position in AZEK. Realized net investment income for the year ended December 31, 2021 was also attributable to the monetization of various assets in an infrastructure and power fund and a special opportunities fund, offset by a realized loss recognized in connection with an Asian corporate private equity fund’s sale of its investment in a dairy farm company.
> Realized net performance income and realized net investment income for the year ended December 31, 2020 were primarily attributable to realizations from the sale of ACOF III's remaining position in Floor & Decor Holdings, Inc., from the partial sale of ACOF IV's position in AZEK and from the monetization of ACOF IV's investment in National Veterinary Associates, Valet Living and a healthcare services company. Realized net investment income for the year ended December 31, 2020 was also attributable to the monetization of an infrastructure and power fund's investment in a wind project. Realized net investment income for the year ended December 31, 2020 included realized losses from ACOF III and ACOF IV due to its investment in a luxury retailer undergoing a reorganization and from the corporate private equity continuation fund due to its investment in a retail portfolio company exacerbated by the impact of the COVID-19 pandemic on the sector.
> Private Equity Group—Performance Income
> The following table presents the accrued carried interest, also referred to as accrued performance income, and related performance compensation for the Private Equity Group ($ in thousands):
> [0001628280-22-004289#7#0095]
> As of December 31,
> 2021 | 2020
> Accrued Performance Income | Accrued Performance Compensation | Accrued Net Performance Income | Accrued Performance Income | Accrued Performance Compensation | Accrued Net Performance Income
> ACOF III | $43,510 | $34,808 | $8,702 | $55,022 | $44,018 | $11,004
> ACOF IV | 387,901 | 310,321 | 77,580 | 345,748 | 276,598 | 69,150
> ACOF V | 666,074 | 532,859 | 133,215 | — | — | —
> ACOF VI | 73,261 | 58,608 | 14,653 | 2,624 | 2,099 | 525
> ASOF | 338,857 | 237,200 | 101,657 | 113,313 | 79,319 | 33,994
> EIF V | 62,592 | 46,787 | 15,805 | 54,086 | 40,429 | 13,657
> Other funds | 37,837 | 24,790 | 13,047 | 175 | 175 | —
> Total Private Equity Group | $1,610,032 | $1,245,373 | $364,659 | $570,968 | $442,638 | $128,330
Gold points:
- (no point drafted)
Draft note: usable=False; The passages cover Private Equity Group realized performance income and accrued carried interest; they say nothing about selling, general and administrative expense or what drove its change.
Decision: reject checked by Claude: draft note usable=False, the passage does not answer the question; no gold point drafted

### 20. av2-E1-020 (E1)
Question: According to management in the fiscal year 2023 annual report, what explains the movement in CARVANA CO.'s selling, general and administrative expense since fiscal year 2022?
SQL change: -0.3435672515 (fraction, from the facts view)
Passage:
> [0001690820-24-000093#7#0033]
> (1) For the year ended December 31, 2022, includes $28 million of lease termination fees, net of amounts written off for the corresponding operating lease right-of-use assets and operating lease liabilities which were terminated, $26 million of expenses associated with the workforce reductions, of which $7 million was recorded to cost of sales, and $3 million of other restructuring-related costs.
> Liquidity and Capital Resources
> General
> We generate cash from the sale of retail vehicles, the sale of wholesale vehicles, proceeds from the sale of finance receivables originated in connection with the sale of retail vehicles, and sales of ancillary products such as VSCs and GAP waiver coverage. We generate additional cash flows through our financing activities including our short-term revolving inventory and finance receivable facilities and real estate and equipment financing, the issuance of long-term notes, and new issuances of equity. Historically, cash generated from financing activities has funded growth and expansion into new markets and strategic initiatives and we expect this to continue in the future.
> In response to the macroeconomic environment in 2022 and 2023, we increased focus on driving profitability through initiatives to better conform our expense structure to unit volume levels. We expect our primary sources of cash to continue to be sufficient to fund our operating activities and cash commitments for investing and financing activities for at least the next 12 months.
> Our ability to service our debt and fund working capital, capital expenditures, and business development efforts in the long-term will depend on our ability to generate cash from operating and financing activities, which is subject to our future operating performance, as well as to general economic, financial, competitive, legislative, regulatory, and other conditions, some of which may be beyond our control.
> [0001690820-24-000093#7#0034]
> Our future capital requirements will depend on many factors, including our ability to refinance indebtedness, our ability to obtain supplemental liquidity through additional debt, equity, including the issuance of equity pursuant to the ATM Program discussed below, strategic relationships or other arrangements on terms available or acceptable to us, our rate of revenue growth, our construction of IRCs and vending machines, the timing and extent of our spending to support our technology and software development efforts, our advertising spend, and increased population coverage. If we need to obtain supplemental liquidity, there can be no assurance that financing alternatives will be available in sufficient amounts or on terms acceptable to us in the future.
> On July 19, 2023, the Company entered into an agreement (the "Distribution Agreement"), pursuant to which the Company may offer and sell from time to time up to the greater of (i) shares of Class A common stock representing an aggregate offering price of $1.0 billion, or (ii) an aggregate number of 35 million shares of Class A common stock pursuant to one or more "at-the-market offerings," as defined in Rule 415(a)(4) promulgated under the Securities Act of 1933, as amended (the "ATM Program"). In the fiscal year ended December 31, 2023, we issued 7.2 million shares of Class A common stock at a weighted-average issuance price per share of $46.94, for gross proceeds of $336 million, which we are using for general corporate purposes. However, there can be no assurance that we will sell further shares of Class A common stock through the ATM Program, or otherwise.
Gold points:
- (no point drafted)
Draft note: usable=False; Passages cover liquidity, restructuring footnote and ATM program; they do not explain the change in SG&A expense between 2022 and 2023.
Decision: reject checked by Claude: draft note usable=False, the passage does not answer the question; no gold point drafted

### 21. av2-E1-021 (E1)
Question: What does THERMO FISHER SCIENTIFIC INC.'s fiscal year 2022 10-K say drove the change in its selling, general and administrative expense compared with fiscal year 2021?
SQL change: 0.1231422505 (fraction, from the facts view)
Passage:
> [0000097745-23-000008#7#0036]
> The reporting units consisting of the legacy PPD businesses had $13.41 billion of goodwill, and an overall carrying value of $19.30 billion as of December 31, 2022.
> Definite-lived Intangible Assets
> Definite-lived intangible assets totaled $16.21 billion at December 31, 2022 (see Note 1 for additional information). Certain definite-lived intangible assets have largely independent cash flows. The company reviews these definite-lived intangible assets for impairment individually when indication of potential impairment exists, such as a significant reduction in cash flows associated with the assets. Actual cash flows arising from a particular intangible asset could vary from projected cash flows, which could imply different carrying values from those established at the dates of acquisition and which could result in impairment of such asset. Most of the company’s definite-lived intangible assets are used in conjunction with other assets, such as property, plant and equipment and operating lease right-of-use assets. In these situations, the company considers
> THERMO FISHER SCIENTIFIC INC.
> the asset groups to be the units of account for impairment testing. The company recorded impairments of $0.12 billion in 2021 (see Note 16).
> Income Taxes
> Unrecognized Tax Benefits
> In the ordinary course of business there is inherent uncertainty in quantifying the company’s income tax positions. The company assesses income tax positions and records tax benefits for all years subject to examination based upon management’s evaluation of the facts, circumstances and information available at the reporting date. For those tax positions where it is more likely than not that a tax benefit will be sustained, the company has recorded the largest amount of tax benefit with a greater than 50 percent likelihood of being realized upon ultimate settlement with a taxing authority that has full knowledge of all relevant information.
> [0000097745-23-000008#7#0037]
> For those tax positions where it is more likely than not that a tax benefit will be sustained, the company has recorded the largest amount of tax benefit with a greater than 50 percent likelihood of being realized upon ultimate settlement with a taxing authority that has full knowledge of all relevant information. For those income tax positions where it is not more likely than not that a tax benefit will be sustained, no tax benefit has been recognized in the financial statements. Should tax return positions that the company expects are sustainable not be sustained upon audit, the company could be required to record an incremental tax provision for such taxes. The company’s liability for these unrecognized tax benefits totaled $0.57 billion at December 31, 2022, compared to $1.12 billion at December 31, 2021, primarily as a result of an audit settlement (see Note 8).
> The company operates in numerous countries under many legal forms and, as a result, is subject to the jurisdiction of numerous domestic and non-U.S. tax authorities, as well as to tax agreements and treaties among these governments. Determination of taxable income in any jurisdiction requires the company to interpret the related tax laws and regulations and the use of estimates and assumptions regarding significant future events, such as the amount, timing and character of deductions, permissible revenue recognition methods under the tax law and the sources and character of income and tax credits. Changes in tax laws, regulations, agreements and treaties, currency exchange restrictions or the company’s level of operations or profitability in each taxing jurisdiction could have an impact upon the amount of current and deferred tax balances and hence the company’s net income.
> Valuation Allowances
> The company estimates the degree to which tax assets will result in a benefit, after consideration of all positive and negative evidence, and provides a valuation allowance for tax assets that it believes will more likely than not go unused.
Gold points:
- (no point drafted)
Draft note: usable=False; The passages cover critical accounting estimates (goodwill, intangible assets, unrecognized tax benefits) and say nothing about drivers of the change in SG&A expense.
Decision: reject checked by Claude: draft note usable=False, the passage does not answer the question; no gold point drafted

### 22. av2-E1-022 (E1)
Question: What does Vertiv Holdings Co's fiscal year 2021 10-K say drove the change in its operating income compared with fiscal year 2020?
SQL change: 0.2173302108 (fraction, from the facts view)
Passage:
> [0001628280-22-004533#7#0024]
> Significant assumptions utilized in the impairment analysis performed during the fourth quarter of 2021 included the weighted-average cost of capital, ranging between 10.5% and 12.0%, and terminal growth rates of 3.0%.
> Tangible assets
> The Company reviews property, plant and equipment asset groups for impairment whenever events or changes in circumstances indicate the carrying amount of an asset may not be recoverable. The Company monitors these changes and events on at least a quarterly basis. Examples of events or changes in circumstances could include, but are not limited to, a prolonged economic downturn, current period operating or cash flow losses combined with a history of losses or a forecast of continuing losses associated with the use of an asset group, or a current expectation that an asset group will be sold or disposed of before the end of its previously estimated useful life. Recoverability is based upon projections of anticipated future undiscounted cash flows associated with the use and eventual disposal of the property, plant and equipment asset groups, as well as specific appraisals in certain instances. Reviews occur at the lowest level for which identifiable cash flows are largely independent of cash flows associated with other property, plant and equipment asset groups. If the future undiscounted cash flows result in a value that is less than the carrying value, then the long-lived asset is considered impaired and a loss is recognized based on the amount by which the carrying amount exceeds the estimated fair value. Various factors that the Company uses in determining the impact of these assessments include the expected useful lives of long-lived assets and the ability to realize any undiscounted cash flows in excess of the carrying amounts of such asset groups, and are affected primarily by changes in the expected use of the assets, changes in technology or development of alternative assets, changes in economic conditions, changes in operating performance and changes in expected future cash flows.
> [0001628280-22-004533#7#0025]
> Because judgment is involved in determining the fair value of property, plant and equipment asset groups, there is risk that the carrying value of these assets may require adjustment in future periods.
> Finite-lived intangible assets
> Finite-lived intangible assets principally consist of certain customer relationships, developed technology, capitalized software and trademarks. These intangible assets are amortized on a straight-line basis over their estimated useful lives. The cost of customer relationships is amortized principally over 10 to 13 years, developed technology over 5 to 10 years, capitalized software over 5 years, and trademarks over 5 to 10 years. The Company reviews finite-lived intangible assets for impairment whenever events or changes in circumstances indicate the carrying amount of an asset may not be recoverable. The Company monitors these changes and events on at least a quarterly basis.
> Amortization expense recognized on finite-lived intangible assets was $157.9 for 2021, $142.8 for 2020, and $145.8 for 2019.
> Other indefinite-lived intangible assets
> Other indefinite-lived intangible assets include certain trademarks. The Company reviews these intangible assets for possible impairment annually in the fourth quarter or whenever events or changes in circumstances indicate that carrying amounts may not be recoverable. If the carrying value of an individual indefinite-lived intangible asset exceeds its fair value, the asset is written down to its fair value and the amount of the write down is the impairment charge. Similar to its annual assessment for goodwill, the Company performs a quantitative test for impairment.
> When a quantitative analysis is performed, the Company tests these assets using a “relief-from-royalty” valuation method to determine the fair value. Significant assumptions inherent in the valuation methodologies include, but are not limited to, future projected business results, growth rates, the discount rate for a market participant, and royalty rates.
Gold points:
- (no point drafted)
Draft note: usable=False; Passages cover impairment testing and intangible amortization policies; they do not explain the change in operating income between 2020 and 2021.
Decision: reject checked by Claude: draft note usable=False, the passage does not answer the question; no gold point drafted

### 23. av2-E1-023 (E1)
Question: What does INCYTE CORP's fiscal year 2022 10-K say drove the change in its net income compared with fiscal year 2021?
SQL change: -0.6408741056 (fraction, from the facts view)
Passage:
> [0000879169-23-000008#7#0029]
> Under the collaboration and license agreement with MorphoSys, which was executed in March 2020, we and MorphoSys are both responsible for the commercialization efforts of tafasitamab in the United States and will share equally the profits and losses from the co-commercialization efforts. For the year ended December 31, 2022 and 2021, our 50% share of the costs for tafasitamab was $8.0 million and $37.0 million, respectively, as recorded in (profit) and loss sharing under collaboration agreements on the consolidated statement of operations.
> Other income (expense), net
> Other income (expense), net. Other income (expense), net, for the years ended December 31, 2022 and 2021 was $39.9 million and $10.6 million, respectively. The increase in other income (expense), net primarily relates to an increase in interest income.
> Unrealized gain (loss) on long term investments. Unrealized gains and losses on long term investments will fluctuate from period to period, based on the change in fair value of the securities we hold in our publicly held collaboration partners. The following table provides a summary of those unrealized gains and (losses):
> [0000879169-23-000008#7#0030]
> For the Years Ended, December 31,
> 2022 | 2021
> (in millions)
> Agenus | $(9.9) | $4.6
> Calithera | (0.9) | (7.3)
> Merus | (58.0) | 48.1
> MorphoSys | (21.2) | (68.7)
> Syndax | 5.1 | 6.3
> Syros | (2.7) | (7.1)
> Total unrealized loss on long term investments | $(87.6) | $(24.1)
Gold points:
- Other income (expense), net rose to $39.9 million from $10.6 million, mainly on higher interest income
- Unrealized loss on long term investments widened to $(87.6) million from $(24.1) million
- Merus investment swung to a $(58.0) million unrealized loss from a $48.1 million gain
- Our 50% share of tafasitamab costs fell to $8.0 million from $37.0 million
Draft note: usable=False; Passages cover only non-operating items (other income, unrealized losses, tafasitamab cost sharing) and never state net income or explain its overall change.
Decision: reject checked by Claude: draft note usable=False, the passage does not answer the question

### 24. av2-E1-024 (E1)
Question: According to management in the fiscal year 2022 annual report, what explains the movement in REPUBLIC SERVICES, INC.'s net income since fiscal year 2021?
SQL change: 0.1528055145 (fraction, from the facts view)
Passage:
> [0001060391-23-000008#7#0044]
> Total available disposal capacity represents the sum of estimated permitted airspace plus an estimate of probable expansion airspace. Engineers develop these estimates at least annually using information provided by annual aerial surveys. Before airspace included in an expansion area is determined to be probable expansion airspace and, therefore, included in our calculation of total available disposal capacity, it must meet all of our expansion criteria. See Note 2, Summary of Significant Accounting Policies, and Note 8, Landfill and Environmental Costs, of the notes to our audited consolidated financial statements in Item 8 of this Annual Report on Form 10-K for further information. Also see our Critical Accounting Judgments and Estimates section of this Management's Discussion and Analysis of Financial Condition and Results of Operations.
> As of December 31, 2022, 13 of our landfills met all of our criteria for including their probable expansion airspace in their total available disposal capacity. At projected annual volumes, these 13 landfills have an estimated remaining average site life of 32 years, including probable expansion airspace. The average estimated remaining life of all of our landfills is 58 years. We have other expansion opportunities that are not included in our total available airspace because they do not meet all of our criteria for treatment as probable expansion airspace.
> The following table reflects the estimated operating lives of our active landfill sites based on available and probable disposal capacity using current annual volumes as of December 31, 2022:
> [0001060391-23-000008#7#0045]
> Number of Sites without Probable Expansion Airspace | Number of Sites with Probable Expansion Airspace | Total Sites | Percent of Total
> 0 to 5 years | 23 | — | 23 | 11.2%
> 6 to 10 years | 20 | — | 20 | 9.7
> 11 to 20 years | 27 | 4 | 31 | 15.0
> 21 to 40 years | 51 | 4 | 55 | 26.7
> 41+ years | 72 | 5 | 77 | 37.4
> Total | 193 | 13 | 206 | 100.0%
Gold points:
- (no point drafted)
Draft note: usable=False; Passages cover landfill disposal capacity and site life, not net income; no drivers of the net income change are given.
Decision: reject checked by Claude: draft note usable=False, the passage does not answer the question; no gold point drafted

### 25. av2-E1-025 (E1)
Question: Why did DEVON ENERGY CORP/DE's net income change from fiscal year 2021 to fiscal year 2022, according to its 10-K?
SQL change: 1.1382865268 (fraction, from the facts view)
Passage:
> [0000950170-23-002852#7#0047]
> In the past five years, annual revisions other than price to our proved reserve estimates, which have been both increases and decreases in individual years, have averaged approximately 5% of the previous year’s estimate. However, there can be no assurance that more significant revisions will not be necessary in the future. For example, revisions may be driven broadly by economic factors such as significant changes in operating costs, or they may be more focused such as in a given area or reservoir. The data for a given reservoir may change substantially over time as a result of numerous factors, including, but not limited to, additional development activity, evolving production history and continual reassessment of the viability of production under varying economic conditions.
> Valuation of Long-Lived Assets
> Long-lived assets used in operations, including proved and unproved oil and gas properties, are depreciated and assessed for impairment annually or whenever changes in facts and circumstances indicate a possible significant deterioration in future cash flows is expected to be generated by an asset group. For DD&A calculations and impairment assessments, management groups individual assets based on a judgmental assessment of the lowest level (“common operating field”) for which there are identifiable cash flows that are largely independent of the cash flows of other groups of assets. The determination of common operating fields is largely based on geological structural features or stratigraphic condition, which requires judgment. Management also considers the nature of
> Index to Financial Statements
> production, common infrastructure, common sales points, common processing plants, common regulation and management oversight to make common operating field determinations. These determinations impact the amount of DD&A recognized each period and could impact the determination and measurement of a potential asset impairment.
> Management evaluates assets for impairment through an established process in which changes to significant assumptions such as prices, volumes and future development plans are reviewed.
> [0000950170-23-002852#7#0048]
> These determinations impact the amount of DD&A recognized each period and could impact the determination and measurement of a potential asset impairment.
> Management evaluates assets for impairment through an established process in which changes to significant assumptions such as prices, volumes and future development plans are reviewed. If, upon review, the sum of the undiscounted pre-tax cash flows is less than the carrying value of the asset group, the carrying value is written down to estimated fair value. Because there usually is a lack of quoted market prices for long-lived assets, the fair value of impaired assets is typically determined based on the present values of expected future cash flows using discount rates believed to be consistent with those used by principal market participants. The expected future cash flows used for impairment reviews and related fair value calculations are typically based on judgmental assessments of future production volumes, commodity prices, operating costs and capital investment plans, considering all available information at the date of review. The expected future cash flows used for impairment reviews include future production volumes associated with proved producing and risk-adjusted proved undeveloped reserves, and when needed, probable and possible reserves.
> Besides the risk-adjusted estimates of reserves and future production volumes, future commodity prices are the largest driver in the variability of undiscounted pre-tax cash flows. For our impairment determinations, we utilize NYMEX forward strip prices and incorporate internally generated price forecasts along with price forecasts published by reputable investment banks and reservoir engineering firms to estimate our future revenues.
> We also estimate and escalate or de-escalate future capital and operating costs by using a method that correlates cost movements to price movements similar to recent history. To measure indicated impairments, we use a market-based weighted-average cost of capital to discount the future net cash flows.
Gold points:
- (no point drafted)
Draft note: usable=False; Passages cover reserve revisions and long-lived asset impairment accounting policy; they give no reasons for the change in net income between 2021 and 2022.
Decision: reject checked by Claude: draft note usable=False, the passage does not answer the question; no gold point drafted

### 26. av2-E1-026 (E1)
Question: Why did LOWES COMPANIES INC's operating income change from fiscal year 2021 to fiscal year 2022, according to its 10-K?
SQL change: -0.1599272306 (fraction, from the facts view)
Passage:
> [0000060667-23-000034#7#0031]
> Judgments and uncertainties involved in the estimate
> We do not believe that our merchandise inventories are subject to significant risk of obsolescence in the near term, and we have the ability to adjust purchasing practices based on anticipated sales trends and general economic conditions. However, changes in consumer purchasing patterns or a deterioration in product quality could result in the need for additional reserves. Likewise, changes in the estimated shrink reserve may be necessary, based on the timing and results of physical inventories. We also apply judgment in the determination of levels of obsolete inventory and assumptions about net realizable value.
> For vendor funds, we develop accrual rates based on the provisions of the agreements in place. Due to the diversity of the individual vendor agreements, we perform analyses and review historical purchase trends and volumes throughout the year, adjust accrual rates as appropriate and confirm actual amounts with select vendors to ensure the amounts earned are appropriately recorded. Amounts accrued throughout the year could be impacted if actual purchase volumes differ from projected purchase volumes, especially in the case of programs that provide for increased funding when graduated purchase volumes are met.
> Effect if actual results differ from assumptions
> We have not made any material changes in the methodology used to establish our inventory valuation or the related reserves for obsolete inventory or inventory shrinkage during the past three fiscal years. We believe that we have sufficient current and historical knowledge to record reasonable estimates for both of these inventory reserves. However, it is possible that actual results could differ from recorded reserves. A 10% change in either the amount of products considered obsolete or the weighted average estimated loss rate used in the calculation of our obsolete inventory reserve would each have affected net earnings by approximately $10 million for 2022. A 10% change in the estimated shrinkage rate included in the calculation of our inventory shrink reserve would have affected net earnings by approximately $32 million for 2022.
> We have not made any material changes in the methodology used to recognize vendor funds during the past three fiscal years.
> [0000060667-23-000034#7#0032]
> A 10% change in the estimated shrinkage rate included in the calculation of our inventory shrink reserve would have affected net earnings by approximately $32 million for 2022.
> We have not made any material changes in the methodology used to recognize vendor funds during the past three fiscal years. If actual results are not consistent with the assumptions and estimates used, we could be exposed to additional adjustments that could positively or negatively impact gross margin and inventory. However, substantially all receivables associated with these activities do not require subjective long-term estimates because they are collected within the following fiscal year. Adjustments to gross margin and inventory in the following fiscal year have historically not been material.
> Long-Lived Asset Impairment
> Description
> We review the carrying amounts of long-lived assets whenever certain events or changes in circumstances indicate that the carrying amounts may not be recoverable. When evaluating long-lived assets for impairment, our asset group is generally at an individual location level, as that is the lowest level for which cash flows are identifiable. Cash flows for individual locations do not include an allocation of corporate overhead.
> We evaluate locations for triggering events relating to long-lived asset impairment on a quarterly basis to determine when a location’s assets may not be recoverable. For operating locations, our primary indicator that assets may not be recoverable is
> consistently negative cash flow for a twelve month period for those locations that have been open in the same location for a sufficient period of time to allow for meaningful analysis of ongoing operating results. Management also monitors other factors when evaluating operating locations for impairment, including individual locations’ execution of their operating plans and local market conditions, including incursion, which is the opening of either other Lowe’s locations or those of a direct competitor within the same market. We also consider there to be a triggering event when there is a current expectation that it is more likely than not that a given location will be closed or otherwise disposed of significantly before the end of its previously estimated useful life.
Gold points:
- (no point drafted)
Draft note: usable=False; The passages cover critical accounting estimates (inventory, vendor funds, long-lived asset impairment) and say nothing about why operating income changed between 2021 and 2022.
Decision: reject checked by Claude: draft note usable=False, the passage does not answer the question; no gold point drafted

### 27. av2-E1-027 (E1)
Question: Why did WESTINGHOUSE AIR BRAKE TECHNOLOGIES CORP's selling, general and administrative expense change from fiscal year 2022 to fiscal year 2023, according to its 10-K?
SQL change: 0.1068999028 (fraction, from the facts view)
Passage:
> [0001628280-24-004774#7#0026]
> Guarantor Summarized Financial Information
> The obligations under the US Notes issued by Westinghouse Air Brake Technologies Corporation (the "Parent Company") have been fully and unconditionally guaranteed by certain of the Parent Company's U.S. subsidiaries ("Guarantor Subsidiaries"). Each guarantor is 100% owned by the Parent Company, with the exception of GE Transportation, a Wabtec Company, which has 15,000 shares outstanding of Class A Non-Voting Preferred Stock held by General Electric Company. The Euro Notes are issued by Wabtec Transportation Netherlands B.V. ("Wabtec Netherlands") and are fully and unconditionally guaranteed by the Parent Company.
> The following tables present summarized financial information of the Parent Company and the guarantor subsidiaries on a combined basis. The combined summarized financial information eliminates intercompany balances and transactions among the Parent Company and guarantor subsidiaries and equity in earnings and investments in any guarantor subsidiaries or non-guarantor subsidiaries. The summarized financial information is provided in accordance with the reporting requirements of Rule 13-01 under SEC Regulation S-X for the issuer and guarantor subsidiaries.
> Summarized Statement of Income
> [0001628280-24-004774#7#0027]
> Unaudited
> Parent Company and Guarantor Subsidiaries
> In millions | Year Ended December 31, 2023
> Net sales | $5,742
> Gross profit | $1,454
> Net income attributable to Wabtec shareholders | $481
Gold points:
- (no point drafted)
Draft note: usable=False; Passages cover only guarantor summarized financial information; they say nothing about why SG&A changed between 2022 and 2023.
Decision: reject checked by Claude: draft note usable=False, the passage does not answer the question; no gold point drafted

### 28. av2-E1-028 (E1)
Question: Why did Constellation Energy Corp's net income change from fiscal year 2020 to fiscal year 2021, according to its 10-K?
SQL change: -1.3480475382 (fraction, from the facts view)
Passage:
> [0001868275-22-000020#7#0073]
> __________
> (a)The senior notes are legacy mirror debt that were previously held at Exelon and Constellation. As part of the 2012 merger, Exelon and Constellation assumed intercompany loan agreements that mirrored the terms and amounts of external
> obligations held by Exelon, resulting in notes payable to related parties in the Consolidated Balance Sheets. See Note 17 — Debt and Credit Agreements of the Notes to Consolidated Financial Statements for additional information on the mirror debt.
> (b)See Note 17 — Debt and Credit Agreements of the Notes to Consolidated Financial Statements for additional information of nonrecourse debt.
> From time to time and as market conditions warrant, we may engage in long-term debt retirements via tender offers, open market repurchases or other viable options to reduce debt.
> Credit Matters and Cash Requirements
> We fund liquidity needs for capital expenditures, working capital, energy hedging and other financial commitments through cash flows from continuing operations, public debt offerings, commercial paper markets and large, diversified credit facilities. As of December 31, 2021, our credit facilities included $6.6 billion in aggregate total commitments of which $3.4 billion was available to support additional commercial paper and of which no financial institution has more than 8% of the aggregate commitments. In connection with our separation from Exelon, we entered into two new credit agreements that replaced our syndicated revolving credit facility. Under the new agreements, we have access to credit facilities with aggregate bank commitments of $5.7 billion. We had access to the commercial paper markets and had availability under our revolving credit facilities during 2021 to fund our short-term liquidity needs, when necessary. We used our available credit facilities to manage short-term liquidity needs as a result of the impacts of the February 2021 extreme cold weather event.
> [0001868275-22-000020#7#0074]
> We had access to the commercial paper markets and had availability under our revolving credit facilities during 2021 to fund our short-term liquidity needs, when necessary. We used our available credit facilities to manage short-term liquidity needs as a result of the impacts of the February 2021 extreme cold weather event. We routinely review the sufficiency of our liquidity position, including appropriate sizing of credit facility commitments, by performing various stress test scenarios, such as commodity price movements, increases in margin-related transactions, changes in hedging levels, and the impacts of hypothetical credit downgrades. We closely monitor events in the financial markets and the financial institutions associated with the credit facilities, including monitoring credit ratings and outlooks, credit default swap levels, capital raising, and merger activity. See PART I, ITEM 1A. RISK FACTORS for additional information regarding the effects of uncertainty in the capital and credit markets.
> We believe our cash flow from operating activities, access to credit markets and our credit facilities provide sufficient liquidity to support the estimated future cash requirements discussed below.
> If we lost our investment grade credit rating as of December 31, 2021, we would have been required to provide incremental collateral of approximately $2.1 billion to meet collateral obligations for derivatives, non-derivatives, NPNS, and applicable payables and receivables, net of the contractual right of offset under master netting agreements, which was well within the $3.4 billion of available credit capacity of our revolver as of December 31, 2021. See Note 16 — Derivative Financial Instruments and Note 17 — Debt and Credit Agreements of the Notes to Consolidated Financial Statements for additional information.
> Capital Expenditures
> Our most recent estimate of capital expenditures for plant additions and improvements is approximately $1.7 billion for 2022 and approximately $2.9 billion for the period from 2023 to 2024. Projected capital expenditures and other investments are subject to periodic review and revision to reflect changes in economic conditions and other factors.
Gold points:
- (no point drafted)
Draft note: usable=False; Passages cover liquidity, credit facilities, and capital expenditures only; they give no drivers for the change in net income between 2020 and 2021.
Decision: reject checked by Claude: draft note usable=False, the passage does not answer the question; no gold point drafted

### 29. av2-E1-029 (E1)
Question: According to management in the fiscal year 2023 annual report, what explains the movement in LAS VEGAS SANDS CORP's selling, general and administrative expense since fiscal year 2022?
SQL change: 0.1826923077 (fraction, from the facts view)
Passage:
> [0001300514-24-000048#7#0034]
> ____________________
> Note: This table excludes the results of our mall operations at Sands Macao.
> (1) Minimum rents include base rents and straight-line adjustments of base rents.
> (2) Commercial property that generates rental income is exempt from property tax for the first six years for newly constructed buildings in Cotai. If the property also qualifies for Tourism Utility Status, the property tax exemption can be extended to twelve years with effect from the opening of the property. To date, The Venetian Macao, The Plaza Macao and Four Seasons Macao, The Londoner Macao and The Parisian Macao have obtained an extended exemption. The exemption for The Venetian Macao and The Plaza Macao and Four Seasons Macao expired in August 2019 and August 2020, respectively, and the exemption for The Londoner Macao and The Parisian Macao will be expiring in December 2027 and September 2028, respectively.
> (3) Mall-related expenses consist of CAM, marketing fees and other direct operating expenses, property taxes and provision for credit losses, but excludes depreciation and amortization and general and administrative costs.
> (4) Rent concessions were provided to tenants as a result of the COVID-19 pandemic and the related impact on mall operations.
> It is common in the mall operating industry for companies to disclose mall net operating income (“NOI”) as a useful supplemental measure of a mall's operating performance.
> [0001300514-24-000048#7#0035]
> It is common in the mall operating industry for companies to disclose mall net operating income (“NOI”) as a useful supplemental measure of a mall's operating performance. Because NOI excludes general and administrative expenses, interest expense, impairment losses, depreciation and amortization, gains and losses from property dispositions, allocations to noncontrolling interests and provision for income taxes, it provides a performance measure that, when compared year over year, reflects the revenues and expenses directly associated with owning and operating commercial real estate properties and the impact on operations from trends in occupancy rates, rental rates and operating costs.
> In the table above, we believe taking total mall revenues less mall-related expenses provides an operating performance measure for our malls. Other mall operating companies may use different methodologies for deriving mall-related expenses. As such, this calculation may not be comparable to the NOI of other mall operating companies.
> Year Ended December 31, 2022 Compared to the Year Ended December 31, 2021
> A discussion of changes in our results of operations between 2022 and 2021 has been omitted from this Form 10-K and can be found in “Item 7 — Management's Discussion and Analysis of Financial Condition and Results of Operations — Year Ended December 31, 2022 Compared to the Year Ended December 31, 2021” of the Company's Annual Report on Form 10-K for the fiscal year ended December 31, 2022.
> Liquidity and Capital Resources
> Cash Flows — Summary
> Our cash flows consisted of the following:
Gold points:
- (no point drafted)
Draft note: usable=False; Passages cover mall NOI definitions and a pointer to the prior-year 10-K; they give no drivers for the change in SG&A expense.
Decision: reject checked by Claude: draft note usable=False, the passage does not answer the question; no gold point drafted

### 30. av2-E1-030 (E1)
Question: What does DIGITAL REALTY TRUST, INC.'s fiscal year 2023 10-K say drove the change in its operating income compared with fiscal year 2022?
SQL change: -0.1110348358 (fraction, from the facts view)
Passage:
> [0001558370-24-001575#7#0061]
> We also believe that, as a widely recognized measure of the performance of REITs, FFO will be used by investors as a basis to compare our operating performance with that of other REITs. However, because FFO excludes depreciation and amortization and captures neither the changes in the value of our data centers that result from use or market conditions, nor the level of capital expenditures and capitalized leasing commissions necessary to maintain the operating performance of our data centers, all of which have real economic effect and could materially impact our financial condition and results from operations, the utility of FFO as a measure of our performance is limited. Other REITs may not calculate FFO in accordance with the Nareit definition and, accordingly, our FFO may not be comparable to other REITs’ FFO. FFO should be considered only as a supplement to net income computed in accordance with GAAP as a measure of our performance.
> Index to Financial Statements
> Reconciliation of Net Income Available to Common Stockholders to Funds From Operations (FFO)
> (in thousands, except per share and unit data)
> (unaudited)
> [0001558370-24-001575#7#0062]
> Year Ended December 31,
> 2023 | 2022 | 2021
> GAAP Net Income Available to Common Stockholders | $908,114 | $336,960 | $1,681,498
> Non-GAAP Adjustments:
> Net income attributable to non-controlling interests in operating partnership | 20,710 | 7,914 | 39,100
> Real estate related depreciation and amortization (1) | 1,657,240 | 1,547,865 | 1,463,512
> Depreciation related to non-controlling interests | (57,477) | (22,110) | —
> Unconsolidated JV real estate related depreciation and amortization | 177,153 | 123,099 | 85,800
> Gain from the disposition of real estate assets | (908,356) | (177,332) | (1,445,229)
> Provision for impairment | 118,363 | 3,000 | 18,291
> FFO available to common stockholders and unitholders (2) | $1,915,747 | $1,819,396 | $1,842,971
> Basic FFO per share and unit | $6.29 | $6.23 | $6.37
> Diluted FFO per share and unit (2)(3) | $6.20 | $6.03 | $6.36
> Weighted average common stock and units outstanding
> Basic | 304,651 | 292,123 | 289,165
> Diluted (2)(3) | 315,113 | 303,708 | 289,912
> (1) Real estate related depreciation and amortization was computed as follows:
Gold points:
- (no point drafted)
Draft note: usable=False; Passages only contain the FFO definition and an FFO reconciliation table; they never discuss operating income or explain what drove its change.
Decision: reject checked by Claude: draft note usable=False, the passage does not answer the question; no gold point drafted

### 31. av2-E1-031 (E1)
Question: Why did GARMIN LTD's net income change from fiscal year 2022 to fiscal year 2023, according to its 10-K?
SQL change: 0.3246259957 (fraction, from the facts view)
Passage:
> [0000950170-24-017559#7#0024]
> As a result of the increases in the combined Switzerland tax rates and the impact of implementation of global minimum tax requirements, we expect our effective tax rate to be higher in the future, beginning with the 2024 tax year, when compared to fiscal years 2023, 2022, and 2021.
> Additionally, we initiated an intercompany transaction in 2020 which migrates ownership of certain intellectual property from Switzerland to the United States, which is the primary location of research, development, and executive management. At the end of this migration, a higher percentage of income will be recognized in the U.S.
> Net Income
> As a result of the various factors noted above net income increased 32% to $1,289.6 million from $973.6 million in the prior year.
> Liquidity and Capital Resources
> We primarily use cash flow from operations, and expect that future cash requirements may be used, to fund our capital expenditures, support our working capital requirements, pay dividends, fund share repurchases, and fund strategic acquisitions. We believe that our existing cash balances and cash flow from operations will be sufficient to meet our short- and long-term projected working capital needs, capital expenditures, and other cash requirements.
> Cash, Cash Equivalents, and Marketable Securities
> As of December 30, 2023, we had approximately $3.1 billion of cash, cash equivalents and marketable securities. Management invests idle or surplus cash in accordance with the investment policy, which has been approved by the Company’s Board of Directors. The investment policy’s primary objectives are to preserve capital, maintain an acceptable degree of liquidity, and maximize yield within the constraint of low credit risk. Garmin’s average interest rate returns on cash and investments during fiscal 2023 and 2022 were 2.7% and 1.4%, respectively.
> [0000950170-24-017559#7#0025]
> Garmin’s average interest rate returns on cash and investments during fiscal 2023 and 2022 were 2.7% and 1.4%, respectively. The fair value of our securities varies from period to period due to changes in interest rates, in the performance of the underlying collateral, and in the credit performance of the underlying issuer, among other factors. See Note 4 in the Notes to the Consolidated Financial Statements for additional information regarding marketable securities.
> Cash Flows
> Cash provided by operating activities totaled $1,376.3 million for fiscal 2023, compared to $788.3 million for fiscal 2022. The increase was primarily due to a lower use of cash on purchases of inventory, partially offset by a decrease in collections of accounts receivable in fiscal 2023 when compared to fiscal 2022.
> Cash used in investing activities totaled $333.0 million for fiscal 2023, compared to $145.1 million for fiscal 2022. The increase was primarily due to an increase in cash used for acquisitions and a decrease in net redemptions of marketable securities in fiscal 2023 compared to fiscal 2022. These were partially offset by a decrease in cash used for the purchase of property and equipment in fiscal 2023 compared to fiscal 2022.
> Cash used in financing activities totaled $636.5 million for fiscal 2023, compared to $840.6 million for fiscal 2022. This decrease was primarily due to lower purchases of treasury shares under the share repurchase plan and lower cash dividend payments in fiscal 2023 compared to fiscal 2022. Fiscal 2023 included four dividend payments compared to five dividend payments in fiscal 2022 due to the timing of dividend dates and our fiscal period end dates.
> Uses of Cash
> Operating Leases
> The Company has lease arrangements for certain real estate properties, vehicles, and equipment. Leased properties are typically used for office space, distribution, and retail.
Gold points:
- Net income rose 32% to $1,289.6 million from $973.6 million, due to 'various factors noted above'
- Average interest rate returns on cash and investments rose to 2.7% from 1.4%
- Effective tax rate expected to be higher from 2024 than in 2021-2023 (not a driver of the 2023 change)
Draft note: usable=False; Passages only attribute the net income increase to 'various factors noted above' (earlier text not provided); only interest returns are a partial driver.
Decision: reject checked by Claude: draft note usable=False, the passage does not answer the question

### 32. av2-E1-032 (E1)
Question: Why did METTLER TOLEDO INTERNATIONAL INC/'s net income change from fiscal year 2021 to fiscal year 2022, according to its 10-K?
SQL change: 0.1346151095 (fraction, from the facts view)
Passage:
> [0001037646-23-000005#7#0009]
> In 2022, we experienced strong growth in most businesses and regions with particularly strong growth in China and the Americas. We continue to benefit from the execution of our global sales and marketing programs, our innovative product portfolio, and investments in our field organization, particularly surrounding digital tools and techniques. However, there is uncertainty in the economic environment, including the risk of recession in some countries. Uncertainties and challenges also continue relating to ongoing developments related to Ukraine, COVID-19 (particularly in China), inflation, and supply chain challenges, and market conditions may change quickly.
> In 2022, our net sales by geographic destination increased in U.S. dollars compared to 2021 by 11% in the Americas and 7% in Asia/Rest of World and decreased 5% in Europe. In local currencies, our net sales by geographic destination increased in 2022 by 12% in the Americas, 6% in Europe, and 13% in Asia/Rest of World, with 14% growth in China. Suspending shipments in Russia reduced our local
> currency sales in Europe by approximately 3% in 2022. The PendoTECH acquisition contributed approximately 1% to net sales in the Americas during 2022. A discussion of sales by operating segment is included below.
> As described in Note 3 to our consolidated financial statements, our net sales comprise product sales of precision instruments and related services. Service revenues are primarily derived from repair and other services, including regulatory compliance qualification, calibration, certification, preventative maintenance, and spare parts.
> Net sales of products increased 5% in U.S. dollars and 10% in local currencies during 2022 and increased 23% in U.S. dollars and 20% in local currencies in 2021. Service revenue (including spare parts) increased 6% in U.S. dollars and 12% in local currencies in 2022 and increased 11% in U.S. dollars and 8% in local currencies in 2021.
> [0001037646-23-000005#7#0010]
> Service revenue (including spare parts) increased 6% in U.S. dollars and 12% in local currencies in 2022 and increased 11% in U.S. dollars and 8% in local currencies in 2021.
> Net sales of our laboratory products and services, which represented approximately 57% of our total net sales in 2022, increased 7% in U.S. dollars and 12% in local currencies during 2022. The local currency increase in net sales of our laboratory-related products during 2022 includes very strong growth in most product categories. Net sales of our laboratory products also benefited approximately 1% from the PendoTECH acquisition.
> Net sales of our industrial products and services, which represented approximately 38% of our total net sales in 2022, increased 4% in U.S. dollars and 9% in local currencies during 2022. The local currency increase in net sales of our industrial-related products during 2022 includes strong growth in most product categories, especially in core industrial.
> Net sales of our food retailing products and services, which represented approximately 5% of our total net sales in 2022, decreased 5% in U.S. dollars and increased 1% in local currencies during 2022. The local currency increase includes improved project activity in the Americas, offset in part by weak market conditions in China.
> Gross profit
> Gross profit as a percentage of net sales was 58.9% for 2022 and 58.4% for both 2021 and 2020.
> Gross profit as a percentage of net sales for products was 60.6% for 2022, compared to 60.1% for 2021 and 60.3% for 2020. Gross profit as a percentage of net sales for services (including spare parts) was 52.0% for 2022, compared to 51.8% for 2021 and 51.6% for 2020.
Gold points:
- Strong sales growth in most businesses and regions, especially China and the Americas
- Local currency net sales growth of 10% for products and 12% for services
- PendoTECH acquisition added to net sales
- Gross profit margin improved to 58.9% from 58.4%
Draft note: usable=False; Passages explain net sales and gross margin drivers but never discuss net income directly, so the explanation is only indirect.
Decision: reject checked by Claude: draft note usable=False, the passage does not answer the question

### 33. av2-E1-033 (E1)
Question: What does WILLIAMS SONOMA INC's fiscal year 2023 10-K say drove the change in its operating income compared with fiscal year 2022?
SQL change: -0.1696644870 (fraction, from the facts view)
Passage:
> [0001628280-24-012221#7#0015]
> 1Includes occupancy expenses of $814.3 million, $785.4 million and $728.0 million in fiscal 2023, fiscal 2022 and fiscal 2021, respectively.
> Gross profit is equal to our net revenues less costs of goods sold. Cost of goods sold includes (i) cost of goods, which consists of cost of merchandise, inbound freight expenses, freight-to-store expenses and other inventory related costs such as replacements, damages, obsolescence and shrinkage; (ii) occupancy expenses, which consists of rent, other occupancy costs (including property taxes, common area maintenance and utilities) and depreciation; and (iii) shipping costs, which consists of third-party delivery services and shipping materials. Selling margin is our gross profit before occupancy costs.
> Our classification of expenses in gross profit may not be comparable to other public companies, as we do not include non-occupancy-related costs associated with our distribution network in cost of goods sold. These costs, which include distribution network employment, third-party warehouse management and other distribution-related administrative expenses, are recorded in selling, general and administrative expenses ("SG&A").
> Fiscal 2023 vs. Fiscal 2022
> Gross profit decreased $374.1 million, or 10.2%, compared to fiscal 2022. Gross margin increased to 42.6% from 42.4% in fiscal 2022. The 20 basis point expansion in gross margin was driven by (i) improvement in selling margin due to higher merchandise margins from lower input costs resulting from decreased ocean freight, detention and demurrage costs in the second half of fiscal 2023 and reduced promotional activity, partially offset by (ii) higher occupancy costs resulting from our new distribution centers on the West Coast to support our long-term growth.
> Fiscal 2022 vs. Fiscal 2021
> [0001628280-24-012221#7#0016]
> Fiscal 2022 vs. Fiscal 2021
> Gross profit increased $45.8 million, or 1.3%, compared to fiscal 2021. Gross margin decreased to 42.4% from 44.0% in fiscal 2021. The 160 basis point decline in gross margin was driven by deterioration in selling margin due to (i) lower merchandise margins from higher input costs as we absorbed higher product costs, ocean freight, detention and demurrage due to the impact of supply chain disruption and global inflation pressures, (ii) higher outbound customer shipping costs due to out-of-market shipping and shipping multiple times for multi-unit orders, and (iii) higher occupancy costs resulting from incremental costs from our new distribution centers on the East and West Coasts to support our long-term growth, which was partially offset by (iv) our retail store optimization initiatives.
> SELLING, GENERAL AND ADMINISTRATIVE EXPENSES
Gold points:
- Gross margin expanded 20 basis points to 42.6% from 42.4%
- Higher merchandise margins from lower ocean freight, detention and demurrage costs in second half
- Reduced promotional activity improved selling margin
- Higher occupancy costs from new West Coast distribution centers partially offset gains
Draft note: usable=False; Passages explain gross profit/margin changes only, not operating income directly; SG&A discussion and operating income figures are absent.
Decision: reject checked by Claude: draft note usable=False, the passage does not answer the question

### 34. av2-E1-034 (E1)
Question: According to management in the fiscal year 2023 annual report, what explains the movement in CVS HEALTH Corp's cost of revenue since fiscal year 2022?
SQL change: 0.1026247892 (fraction, from the facts view)
Passage:
> [0000064803-24-000007#7#0065]
> In December 2023, the Board authorized an increase of approximately 10% in the quarterly cash dividend to $0.665 per share effective in 2024. CVS Health Corporation has paid cash dividends every quarter since becoming a public company. Future dividend payments will depend on the Company’s earnings, capital requirements, financial condition and other factors considered relevant by the Board.
> Future Cash Requirements
> The following table summarizes certain estimated future cash requirements under the Company’s various contractual obligations at December 31, 2023, in total and disaggregated into current and long-term obligations. The table below does not include future payments of claims to health care providers or pharmacies because certain terms of these payments are not determinable at December 31, 2023 (for example, the timing and volume of future services provided under fee-for-service arrangements and future membership levels for capitated arrangements).
> [0000064803-24-000007#7#0066]
> In millions | Total | Current | Long-Term
> Operating lease liabilities (1) | $22,853 | $2,716 | $20,137
> Finance lease liabilities (1) | 2,108 | 143 | 1,965
> Contractual lease obligations with Target (2) | 2,086 | — | 2,086
> Commercial paper (3) | 200 | 200 | —
> Long-term debt (3) | 60,569 | 2,705 | 57,864
> Interest payments on long-term debt (3) | 36,208 | 2,596 | 33,612
> Opioid litigation settlement agreements (4) | 5,128 | 415 | 4,713
> Other long-term liabilities on the consolidated balance sheets (5)
> Future policy benefits (6) | 5,018 | 393 | 4,625
> Unpaid claims (6) | 1,119 | 285 | 834
> Policyholders’ funds (6) (7) | 1,681 | 1,268 | 413
> Total | $136,970 | $10,721 | $126,249
Gold points:
- (no point drafted)
Draft note: usable=False; Passages cover dividends and future cash requirements (contractual obligations table); they say nothing about cost of revenue or why it changed.
Decision: reject checked by Claude: draft note usable=False, the passage does not answer the question; no gold point drafted

### 35. av2-E1-035 (E1)
Question: Why did EMCOR Group, Inc.'s net income change from fiscal year 2022 to fiscal year 2023, according to its 10-K?
SQL change: 0.5586301653 (fraction, from the facts view)
Passage:
> [0000105634-24-000006#7#0018]
> The largest increases in gross profit and gross profit margin were recognized within the network and communications market sector, the commercial market sector, and the healthcare market sector. Although we continue to experience supply chain disruptions and delays, which are impacting project delivery in various ways, market conditions surrounding equipment availability steadily improved over the last year and our management teams continued to adapt to this environment. Such developments led to improved job-site and labor productivity as well as more normalized project sequencing, resulting in fewer project write-downs when compared to the prior year. For example, based on an evaluation of individual projects that had revisions to total estimated costs or anticipated contract value, which resulted in a reduction of profitability in excess of $1.0 million, the operating results of our United States electrical construction and facilities services segment were negatively impacted by approximately $12.5 million during the year ended December 31, 2023, compared to $33.5 million during the year ended December 31, 2022. While these reductions in estimated project profitability negatively affected operating margin of this segment by 40 basis points for 2023, the impact in 2022 was 140 basis points. Partially offsetting the year-over-year improvements in gross profit and gross profit margin were increased selling, general and administrative expenses and SG&A margin, largely as a result of greater incentive compensation expense recognized by several operating subsidiaries of this segment given improvements in profitability year-over-year.
> Our United States mechanical construction and facilities services segment’s operating income for the year ended December 31, 2023 was $530.6 million, a $200.3 million increase compared to operating income of $330.3 million for the year ended December 31, 2022. Operating margin of this segment for the year ended December 31, 2023 was 10.5%, a 280 basis point improvement over its operating margin for the year ended December 31, 2022 of 7.7%.
> [0000105634-24-000006#7#0019]
> Operating margin of this segment for the year ended December 31, 2023 was 10.5%, a 280 basis point improvement over its operating margin for the year ended December 31, 2022 of 7.7%. This increased annual operating performance was primarily a result of contribution from projects within: (a) the high-tech manufacturing market sector, including certain mechanical construction or fire protection projects for customers: (i) engaged in either the design or manufacturing of semiconductors or the production and development of electric vehicles and/or lithium batteries, and (ii) within the biotech, life-sciences, and pharmaceutical industries, (b) the commercial market sector, including various fire protection projects, and (c) the manufacturing and industrial market sector, which continues to benefit from customer initiatives to re-shore their critical supply chain. Operating income and operating margin of this segment were also favorably impacted as a result of the successful close-out of certain projects during 2023 and improved productivity, due in part to investments in building information modeling, prefabrication, and digital tools. Similar to our United States electrical construction and facilities services segment, the results of this segment in the prior year were negatively impacted by external market conditions, which manifested themselves through price escalations, particularly for materials and commodities, such as copper and steel, that are used in our mechanical and fire protection operations. Although there remains volatility in the pricing of these commodities, more favorable pricing year-over-year has resulted in improved profitability of this segment during 2023. Increased gross profit and gross profit margin of this segment were partially offset by higher selling, general and administrative expenses and a slight increase in SG&A margin, given greater: (a) incentive compensation expense, due to improved operating results for certain of the operating subsidiaries within this segment, and (b) salaries and related employment costs, largely as a result of additional headcount to support current and anticipated organic revenue growth.
Gold points:
- Higher gross profit and margin in electrical segment from network/communications, commercial, healthcare sectors
- Fewer project write-downs as supply chain and equipment availability improved
- Mechanical segment gains from high-tech manufacturing, commercial, and manufacturing/industrial projects
- Improved productivity and favorable commodity pricing, partly offset by higher SG&A and incentive compensation
Draft note: usable=True; Passages explain segment operating income drivers, which underlie net income change, though net income is not discussed directly.
Decision: reject checked by Claude: the question asks about net income but the passage and points cover segment operating income drivers; rewording the question would desync the item's net_income metric and fact ids

### 36. av2-E2-001 (E2)
Question: For fiscal year 2021, how did Southern Company describe the effect of the EPA's Holistic Approach to Closure rule and the CCR Rule on the traditional electric operating companies' ash pond closure plans and ARO estimates?
Passage:
> [0000092122-22-000003#7A#0129]
> In 2019, the State of Georgia received partial approval from the EPA for its state CCR permitting program. The State of Mississippi has not developed a state CCR permit program.
> The Holistic Approach to Closure: Part A rule, finalized in August 2020, revised the deadline to stop sending CCR and non-CCR wastes to unlined surface impoundments to April 11, 2021 and established a process for the EPA to approve extensions to the deadline. The traditional electric operating companies stopped sending CCR and non-CCR wastes to their unlined impoundments prior to April 11, 2021 and, therefore, did not submit requests for extensions. On January 11, 2022, the EPA proposed determinations on deadline extension requests for other non-affiliated facilities, which reflected its positions on a variety of CCR Rule compliance requirements including closure standards, groundwater monitoring, and corrective action. The traditional electric operating companies are in the process of reviewing these determinations to determine how the EPA's current positions may
> Table of Contents Index to Financial Statements
> COMBINED MANAGEMENT'S DISCUSSION AND ANALYSIS (continued)
> impact their closure plans and groundwater monitoring efforts. The ultimate impact of the EPA's announced positions on the traditional electric operating companies cannot be determined at this time, but may be material.
> Based on requirements for closure and monitoring of landfills and ash ponds pursuant to the CCR Rule and applicable state rules, the traditional electric operating companies have periodically updated, and expect to continue periodically updating, their related cost estimates and ARO liabilities for each CCR unit as additional information related to closure methodologies, schedules, and/or costs becomes available. Some of these updates have been, and future updates may be, material. Additionally, the closure designs and plans in the States of Alabama and Georgia are subject to approval by environmental regulatory agencies.
> [0000092122-22-000003#7A#0130]
> Some of these updates have been, and future updates may be, material. Additionally, the closure designs and plans in the States of Alabama and Georgia are subject to approval by environmental regulatory agencies. Absent continued recovery of ARO costs through regulated rates, results of operations, cash flows, and financial condition for Southern Company and the traditional electric operating companies could be materially impacted. See FINANCIAL CONDITION AND LIQUIDITY – "Cash Requirements," Note 2 to the financial statements under "Georgia Power – Rate Plans," and Note 6 to the financial statements for additional information.
> Environmental Remediation
> The Southern Company system must comply with environmental laws and regulations governing the handling and disposal of waste and releases of hazardous substances. Under these various laws and regulations, the Southern Company system could incur substantial costs to clean up affected sites. The traditional electric operating companies and Southern Company Gas conduct studies to determine the extent of any required cleanup and have recognized the estimated costs to clean up known impacted sites in their financial statements. Amounts for cleanup and ongoing monitoring costs were not material for any year presented. The traditional electric operating companies and the natural gas distribution utilities in Illinois and Georgia (which represent substantially all of Southern Company Gas' accrued remediation costs) have all received authority from their respective state PSCs or other applicable state regulatory agencies to recover approved environmental remediation costs through regulatory mechanisms. These regulatory mechanisms are adjusted annually or as necessary within limits approved by the state PSCs or other applicable state regulatory agencies. The traditional electric operating companies and Southern Company Gas may be liable for some or all required cleanup costs for additional sites that may require environmental remediation. See Note 3 to the financial statements under "Environmental Remediation" for additional information.
> Global Climate Issues
> In 2019, the EPA published the final Affordable Clean Energy rule (ACE Rule), which would have required states to develop unit-specific CO2 emission rate standards for existing coal-fired units based on heat-rate efficiency improvements.
Gold points:
- Traditional electric operating companies stopped sending waste to unlined impoundments before April 11, 2021 and sought no extensions
- EPA's January 2022 proposed determinations for other facilities are under review; impact may be material
- Closure cost estimates and ARO liabilities are updated periodically, with some updates material
- Absent continued recovery of ARO costs through regulated rates, results could be materially impacted
Draft note: usable=True; Second chunk adds the rate recovery caveat; the first chunk covers the remaining points.
Decision: accept checked by Claude: right company and fiscal year; every point is stated in the passage and answers the question

### 37. av2-E2-002 (E2)
Question: In Hilton Worldwide Holdings' fiscal 2021 10-K, how does the company describe its two reportable segments and the ways each one earns revenue?
Passage:
> [0001585689-22-000013#7#0002]
> Overview
> Our Business
> Hilton is one of the largest hospitality companies in the world, with 6,837 properties comprising 1,074,791 rooms in 122 countries and territories as of December 31, 2021. Our premier brand portfolio includes: our luxury hotel brands, Waldorf Astoria Hotels & Resorts, LXR Hotels & Resorts and Conrad Hotels & Resorts; our emerging lifestyle hotel brands, Canopy by Hilton, Tempo by Hilton and Motto by Hilton; our full service hotel brands, Signia by Hilton, Hilton Hotels & Resorts, Curio Collection by Hilton, DoubleTree by Hilton and Tapestry Collection by Hilton; our focused service hotel brands, Hilton Garden Inn, Hampton by Hilton and Tru by Hilton; our all-suites hotel brands, Embassy Suites by Hilton, Homewood Suites by Hilton and Home2 Suites by Hilton; and our timeshare brand, Hilton Grand Vacations. As of December 31, 2021, we had 128 million members in our award-winning guest loyalty program, Hilton Honors, a 13 percent increase from December 31, 2020.
> Segments and Regions
> We analyze our operations and business by both operating segments and geographic regions. Our operations consist of two reportable segments that are based on similar products or services: (i) management and franchise and (ii) ownership. The management and franchise segment provides services, including hotel management and licensing of our IP. This segment generates its revenue from: (i) management and franchise fees charged to third-party hotel owners; (ii) licensing fees from HGV and strategic partnerships, including co-branded credit card arrangements, for the right to use our IP; and (iii) fees for managing hotels in our ownership segment. As a manager of hotels, we typically are responsible for supervising or operating the hotel in
> exchange for management fees.
> [0001585689-22-000013#7#0003]
> As a manager of hotels, we typically are responsible for supervising or operating the hotel in
> exchange for management fees. As a franchisor of hotels, we charge franchise fees in exchange for the use of one of our brand names and related commercial services, such as our reservation system, marketing and information technology services, while a third party manages or operates such franchised hotels. The ownership segment primarily derives earnings from providing nightly hotel room sales, food and beverage sales and other services at our consolidated owned and leased hotels.
> Geographically, we conduct business through three distinct geographic regions: (i) the Americas; (ii) EMEA; and (iii) Asia Pacific. The Americas region includes North America, South America and Central America, including all Caribbean nations. Although the U.S., which represented 70 percent of our system-wide hotel rooms as of December 31, 2021, is included in the Americas region, it is often analyzed separately and apart from the Americas region and, as such, it is presented separately within the analysis herein. The EMEA region includes Europe, which represents the western-most peninsula of Eurasia stretching from Iceland in the west to Russia in the east, and the Middle East and Africa ("MEA"), which represents the Middle East region and all African nations, including the Indian Ocean island nations. Europe and MEA are often analyzed separately and, as such, are presented separately within the analysis herein. The Asia Pacific region includes the eastern and southeastern nations of Asia, as well as India, Australia, New Zealand and the Pacific Island nations.
> System Growth and Development Pipeline
> Our strategic objectives include the continued expansion of our global portfolio and fee-based business.
Gold points:
- Two reportable segments: management and franchise, and ownership
- Management and franchise earns fees from third-party owners, licensing fees from HGV and partnerships, and fees for managing owned hotels
- Franchise fees are charged for brand use and services like reservations, marketing and IT
- Ownership segment earns from room sales, food and beverage, and other services at owned and leased hotels
Draft note: usable=True; The segment description starts in the first chunk and finishes in the second, so both are needed for a complete answer.
Decision: accept checked by Claude: right company and fiscal year; every point is stated in the passage and answers the question

### 38. av2-E2-003 (E2)
Question: In Sherwin-Williams' fiscal 2020 10-K, how was the California Department of Pesticide Regulation matter resolved, and what disclosure threshold did the company use for environmental proceedings involving governmental authorities?
Passage:
> [0000089800-21-000010#3#0000]
> As previously disclosed in the Company’s Quarterly Report on Form 10-Q for the quarterly period ended September 30, 2020, on July 1, 2020, the Company was notified by the California Department of Pesticide Regulation (“DPR”), alleging that the Company engaged in the delivery and/or sale of misbranded and/or unregistered pesticides in violation of the California Food and Agricultural Code. DPR offered to settle the allegations for approximately $134,000. Subsequently, the Company provided DPR with information in support of a reduction of the settlement amount. On December 31, 2020, the Company and DPR reached a final settlement to resolve the matter, pursuant to which the Company agreed to pay a penalty of $90,401.
> The Securities and Exchange Commission regulations require disclosure of certain environmental matters when a governmental authority is a party to the proceedings and such proceedings involve potential monetary sanctions that the Company reasonably believes will exceed a specified threshold. Pursuant to recent Securities and Exchange Commission amendments to this requirement that were not in effect prior to the filing of the Company’s most recent Quarterly Report on Form 10-Q, the Company will be using a threshold of $1 million for such proceedings. Applying this threshold, there are no new environmental matters to disclose for this period.
> For information regarding certain other environmental-related matters and other legal proceedings, see the information included under the captions titled “Other Long-Term Liabilities” and “Litigation” of “Management’s Discussion and Analysis of Financial Condition and Results of Operations” and Notes 1, 9, 10 and 18 to the “Notes to Consolidated Financial Statements” in Item 8. The information contained in Note 10 to the Consolidated Financial Statements is incorporated herein by reference.
Gold points:
- DPR alleged misbranded or unregistered pesticide sales in violation of California Food and Agricultural Code
- Final settlement reached December 31, 2020 with penalty of $90,401, down from about $134,000 offered
- Company used a $1 million threshold for environmental proceeding disclosure
- No new environmental matters to disclose for the period
Draft note: usable=True; Single passage from Item 3 covers the DPR settlement and the SEC threshold disclosure well.
Decision: accept checked by Claude: right company and fiscal year; every point is stated in the passage and answers the question

### 39. av2-E2-004 (E2)
Question: In Halliburton's 2020 10-K, how does the company test long-lived assets other than goodwill for impairment, and how does that differ from its approach to goodwill impairment testing?
Passage:
> [0000045012-21-000009#7#0027]
> For other matters for which the liability is not probable and reasonably estimable, we have not accrued any amounts. Attorneys in our legal department monitor and manage all claims filed against us and review all pending investigations. Generally, the estimate of probable costs related to these matters is developed in consultation with internal and outside legal counsel representing us. Our estimates are based upon an analysis of potential results, assuming a combination of litigation and settlement strategies. The accuracy of these estimates is impacted by, among other things, the complexity of the issues and the amount of due diligence we have been able to perform. We attempt to resolve these matters through settlements, mediation, and arbitration proceedings when possible. If the actual settlement costs, final judgments or fines, after appeals, differ from our estimates, there may be a material adverse effect on our future financial results. We have in the past recorded significant adjustments to our initial estimates of these types of contingencies.
> Value of long-lived assets, including intangible assets and goodwill
> We carry a variety of long-lived assets on our balance sheet including property, plant and equipment, goodwill, and other intangibles. Impairment is the condition that exists when the carrying amount of a long-lived asset exceeds its fair value, and any impairment charge that we record reduces our operating income. Goodwill is the excess of the cost of an acquired entity over the net of the amounts assigned to assets acquired and liabilities assumed. We conduct impairment tests on goodwill annually, during the third quarter, or more frequently whenever events or changes in circumstances indicate an impairment may exist. We conduct impairment tests on long-lived assets, other than goodwill, whenever events or changes in circumstances indicate that the carrying value may not be recoverable.
> When conducting an impairment test on long-lived assets, other than goodwill, we first group individual assets based on the lowest level for which identifiable cash flows are largely independent of the cash flows from other assets. This requires some judgment.
> [0000045012-21-000009#7#0028]
> When conducting an impairment test on long-lived assets, other than goodwill, we first group individual assets based on the lowest level for which identifiable cash flows are largely independent of the cash flows from other assets. This requires some judgment. We then compare estimated future undiscounted cash flows expected to result from the use and eventual disposition of the asset group to its carrying amount. If the undiscounted cash flows are less than the asset group’s carrying amount, we then determine the asset group's fair value by using a discounted cash flow analysis. This analysis is based on estimates such as management’s short-term and long-term forecast of operating performance, including revenue growth rates and expected profitability margins, estimates of the remaining useful life and service potential of the assets within the asset group, and a discount rate based on our weighted average cost of capital. An impairment loss is measured and recorded as the amount by which the asset group's carrying amount exceeds its fair value. See Note 2 to the consolidated financial statements for impairments and other charges recorded during the year ended December 31, 2020.
> Table of Contents Item 7 | Critical Accounting Estimates
> We perform our goodwill impairment assessment for each reporting unit, which is the same as our reportable segments, the Completion and Production division and the Drilling and Evaluation division, comparing the estimated fair value of each reporting unit to the reporting unit’s carrying value, including goodwill. We estimate the fair value for each reporting unit using a discounted cash flow analysis based on management’s short-term and long-term forecast of operating performance. This analysis includes significant assumptions regarding discount rates, revenue growth rates, expected profitability margins, forecasted capital expenditures and the timing of expected future cash flows based on market conditions. If the estimated fair value of a reporting unit exceeds its carrying amount, goodwill of the reporting unit is not considered impaired.
Gold points:
- Long-lived assets are grouped at lowest level with largely independent cash flows
- Undiscounted cash flows compared to carrying amount; if lower, fair value via discounted cash flow
- Goodwill tested annually in Q3 by reporting unit (Completion and Production, Drilling and Evaluation)
- Goodwill fair value uses discounted cash flow with assumptions on discount rates, growth, margins, capex
Draft note: usable=True; Chunk 0028 covers the long-lived asset test and goodwill reporting-unit test; the annual Q3 timing appears in chunk 0027, so that gold point is only partly supported by 0028 alone.
Decision: accept checked by Claude: right company and fiscal year; every point is stated in the passage and answers the question

### 40. av2-E2-005 (E2)
Question: In Coca-Cola's fiscal 2021 10-K, how does the Company explain its dispute with the IRS over the 2015 Notice of Deficiency, and why did it end up litigating in Tax Court instead of resolving it with the IRS?
Passage:
> [0000021344-22-000009#3#0004]
> The trial court granted summary judgment in favor of the Company and Aqua-Chem on that one open issue and entered a final appealable judgment to that effect following the parties’ settlement. On January 23, 2013, the Chartis insurers filed a notice of appeal of the trial court’s summary judgment ruling. On October 29, 2013, the Wisconsin Court of Appeals affirmed the grant of summary judgment in favor of the Company and Aqua-Chem. On November 27, 2013, the Chartis insurers filed a petition for review in the Supreme Court of Wisconsin, and on December 11, 2013, the Company filed its opposition to that petition. On April 16, 2014, the Supreme Court of Wisconsin denied the Chartis insurers’ petition for review.
> The Georgia Case remains subject to the stay agreed to in 2004.
> U.S. Federal Income Tax Dispute
> On September 17, 2015, the Company received a Statutory Notice of Deficiency (“Notice”) from the IRS seeking approximately $3.3 billion of additional federal income tax for years 2007 through 2009. In the Notice, the IRS stated its intent to reallocate over $9 billion of income to the U.S. parent company from certain of its foreign affiliates that the U.S. parent company licensed to manufacture, distribute, sell, market and promote its products in certain non-U.S. markets.
> The Notice concerned the Company’s transfer pricing between its U.S. parent company and certain of its foreign affiliates. IRS rules governing transfer pricing require arm’s-length pricing of transactions between related parties such as the Company’s U.S. parent and its foreign affiliates.
> To resolve the same transfer pricing issue for the tax years 1987 through 1995, the Company and the IRS had agreed in 1996 on an arm’s-length methodology for determining the amount of U.S. taxable income that the U.S. parent company would report as
> compensation from its foreign licensees.
> [0000021344-22-000009#3#0005]
> compensation from its foreign licensees. The Company and the IRS memorialized this accord in a closing agreement resolving that dispute (“Closing Agreement”). The Closing Agreement provided that, absent a change in material facts or circumstances or relevant federal tax law, in calculating the Company’s income taxes going forward, the Company would not be assessed penalties by the IRS for using the agreed-upon tax calculation methodology that the Company and the IRS agreed would be used for the 1987 through 1995 tax years.
> The IRS audited and confirmed the Company’s compliance with the agreed-upon Closing Agreement methodology in five successive audit cycles for tax years 1996 through 2006.
> The September 17, 2015 Notice from the IRS retroactively rejected the previously agreed-upon methodology for the 2007 through 2009 tax years in favor of an entirely different methodology, without prior notice to the Company. Using the new tax calculation methodology, the IRS reallocated over $9 billion of income to the U.S. parent company from its foreign licensees for tax years 2007 through 2009. Consistent with the Closing Agreement, the IRS did not assert penalties, and it has yet to do so.
> The IRS designated the Company’s matter for litigation on October 15, 2015. Litigation designation is an IRS determination that forecloses to a company any and all alternative means for resolution of a tax dispute. As a result of the IRS’ designation of the Company’s matter for litigation, the Company was forced to either accept the IRS’ newly imposed tax assessment and pay the full amount of the asserted tax or litigate the matter in the federal courts. The matter remains subject to the IRS’ litigation designation, preventing the Company from any attempt to settle or otherwise mutually resolve the matter with the IRS.
> The Company consequently initiated litigation by filing a petition in the Tax Court in December 2015, challenging the tax adjustments enumerated in the Notice.
Gold points:
- IRS Notice sought about $3.3 billion additional tax for 2007-2009, reallocating over $9 billion of income
- Notice retroactively rejected the methodology agreed in the 1996 Closing Agreement, without prior notice
- IRS designated the matter for litigation, foreclosing settlement or other alternative resolution
- Company filed a Tax Court petition in December 2015
Draft note: usable=True; The first chunk covers the Notice and transfer pricing background; the second covers the Closing Agreement, litigation designation and Tax Court filing, so both are needed.
Decision: accept checked by Claude: right company and fiscal year; every point is stated in the passage and answers the question

### 41. av2-E2-006 (E2)
Question: How did the COVID-19 pandemic affect Super Micro Computer's manufacturing operations and logistics, as described in its fiscal 2022 10-K risk factors?
Passage:
> [0001375365-22-000103#1A#0003]
> Legal and Regulatory Risks
> •Because our products and services may store, process and use data, some of which contains personal information, we are subject to complex and evolving laws and regulations regarding privacy, data protection and other matters.
> •Our operations could involve the use of regulated materials, and we must comply with environmental, health and safety laws and regulations, which can be expensive.
> •If we are unable to maintain effective internal control over financial reporting, investors may lose confidence in the accuracy and completeness of our financial reports and the market price of our common stock may decrease.
> •Failure to comply with the U.S. Foreign Corrupt Practices Act, other applicable anti-corruption and anti-bribery laws, and applicable trade control laws could subject us to penalties and other adverse consequences.
> •Any failure to protect our intellectual property could impair our brand and our competitiveness.
> •Resolution of claims that we have violated or may violate the intellectual property rights of others could require us to indemnify others or pay significant royalties to third parties.
> •Provisions of our governance documents and Delaware law might discourage, delay or prevent a change of control of our company or changes in our management.
> Financial Risks
> •We incurred significant expenses related to the matters that led to the delay in the filing of our 2017 10-K and may incur additional expenses related to resulting litigation.
> •Our R&D expenditures, as a percentage of our net sales, are considerably higher than many of our competitors.
> •Our future effective income tax rates could be affected by changes in the relative mix of our operations and income among different geographic regions and by changes in domestic and foreign income tax laws.
> •Backlog does not provide a substantial portion of our net sales in any quarter.
> Risks Related to Owning our Common Stock
> •The trading price of our common stock is likely to be volatile.
> •Future sales of shares by existing stockholders could cause our stock price to decline.
> [0001375365-22-000103#1A#0004]
> •Backlog does not provide a substantial portion of our net sales in any quarter.
> Risks Related to Owning our Common Stock
> •The trading price of our common stock is likely to be volatile.
> •Future sales of shares by existing stockholders could cause our stock price to decline.
> •The concentration of our capital stock ownership with insiders likely limits your ability to influence corporate matters.
> •We do not expect to pay any cash dividends for the foreseeable future.
> General Risks
> •Our products may not be viewed as supporting climate change mitigation in the IT sector.
> •Our business and operations may be impacted by natural disaster events, including those brought on by climate change.
> Operational and Execution Risks
> The effects of the COVID-19 pandemic and other macroeconomic factors exacerbated by the COVID-19 pandemic adversely affected our business operations, financial condition and results of operations, and there are no assurances adverse effects will not continue.
> The novel strain of the coronavirus identified in Wuhan, China in late 2019 (COVID-19) spread throughout the world and resulted in authorities imposing, and businesses and individuals implementing, numerous unprecedented measures to try to contain the virus, including travel bans and restrictions, quarantines, shelter-in-place/stay-at-home and social distancing orders, and shutdowns. These measures impacted and may continue to impact our business operations, the operations of our customers, and those of our respective vendors, suppliers, and partners.
> During the COVID-19 pandemic, we continued our manufacturing operations and customers’ orders processing and services, although our productivity at times slowed, especially in the United States and in the Netherlands. Logistics has continued to be a challenge during the COVID-19 pandemic as the global transportation industry, and particularly ocean transportation, has been constrained by shortages of containers, labor, truckers and crowded ports.
Gold points:
- Manufacturing and order processing continued during the pandemic
- Productivity at times slowed, especially in the United States and the Netherlands
- Logistics remained a challenge due to constrained ocean transportation
- Shortages of containers, labor, truckers and crowded ports
Draft note: usable=True; The COVID-19 operational risk discussion in chunk 0004 answers the question; chunk 0003 is only a summary list of risk headings.
Decision: accept checked by Claude: right company and fiscal year; every point is stated in the passage and answers the question

### 42. av2-E2-007 (E2)
Question: In EchoStar's fiscal 2020 10-K, what risks does the company describe relating to its satellite capacity needs and its commitments for satellite capacity?
Passage:
> [0001415404-21-000005#1A#0002]
> •the diversion of our management’s attention away from our existing business onto a strategic initiative;
> •possible adverse effects on our and our targets’ and partners’ business, financial condition or operating results during the integration process;
> •exposure to significant financial losses if the strategic initiatives are not successful;
> •the inability to obtain regulatory approvals in the anticipated time frame, or at all;
> •the risks associated with complying with regulations applicable to the acquired or developed business or technologies which may cause us to incur substantial expenses;
> •the disruption of relationships with employees, vendors or customers; and
> •the risks associated with foreign and international operations and/or investments or dispositions.
> New strategic initiatives may require the commitment of significant capital that would otherwise have been directed to investments in our existing businesses or distributed to shareholders.
> We could face decreased demand and increased pricing pressure with respect to our products and services due to competition.
> Our business operates in an intensely competitive, consumer- and enterprise-driven and rapidly changing environment and competes with a growing number of companies that provide similar products and services to consumer and enterprise customers. There can be no assurance that we will be able to effectively compete against our competitors due to their significant resources and operating history. Material competitive risks to our business include, but are not limited to, the following:
> •Competition from new or different technology compared to our offerings;
> •Competition from existing or new competitors entering the same markets we serve;
> •Government funding for competing products and services, reducing demand for our products and services; and
> •Competitive pressures to provide enhanced functionality for the same or lower price with each new generation of technology.
> Our business will be negatively impacted if we fail to adequately anticipate our satellite capacity needs or are unable to obtain satellite capacity.
> We have made substantial contractual commitments for satellite capacity based on our existing customer contracts and backlog. If our existing customer contracts were to be terminated prior to their respective expiration dates, we may have insufficient revenue to cover our satellite capacity costs.
> [0001415404-21-000005#1A#0003]
> We have made substantial contractual commitments for satellite capacity based on our existing customer contracts and backlog. If our existing customer contracts were to be terminated prior to their respective expiration dates, we may have insufficient revenue to cover our satellite capacity costs. On the other hand, we may not have sufficient satellite capacity available to meet increases in demand and we may not be able to quickly or easily adjust our capacity to such changes in demand. At present, until the launch and operation of additional satellites that our systems can utilize, there is limited additional capacity in North America, including within our own fleet of satellites, which could materially and adversely affect our ability to provide services to customers and grow our revenue and business. Our business could be adversely affected if we are not able to renew our capacity leases at economically viable rates, or if sufficient capacity is not available to us.
> We are dependent upon third-party providers for components, manufacturing, installation services and customer support services, and our results of operations may be materially adversely affected if any of these third-party providers fail to appropriately deliver the contracted goods or services.
> Our dependence upon third-party providers causes certain risks to our business, including the following:
> •Components. A limited number of suppliers manufacture, and in some cases a single supplier manufactures, some of the key components required to build our products. We do not generally maintain long-term agreements with our suppliers or subcontractors for our products. If we change or lose suppliers, we could experience a delay in manufacturing our products, or we may be unable to produce our products at competitive prices and we may be unable to satisfy demand from our customers.
> •Commodity Price Risk. Fluctuations in pricing of raw materials can affect our product costs and we may not be able to pass on the increased costs to our customers.
> •Manufacturing. While we develop and manufacture prototypes for certain of our products, we use contract manufacturers to produce a significant portion of our hardware.
Gold points:
- Substantial contractual capacity commitments rest on existing customer contracts and backlog
- Early contract termination could leave insufficient revenue to cover capacity costs
- Limited additional capacity in North America until new satellites launch could hinder growth
- Failure to renew capacity leases at viable rates could harm the business
Draft note: usable=True; The satellite capacity risk factor begins at the end of chunk 0002 and continues in chunk 0003, so both are needed for full coverage.
Decision: accept checked by Claude: right company and fiscal year; every point is stated in the passage and answers the question

### 43. av2-E2-008 (E2)
Question: In Kroger's fiscal 2021 10-K market risk disclosures, how does the company manage its exposure to commodity price risk, and what is its derivative position for commodities?
Passage:
> [0001558370-22-004595#7A#0004]
> Based on our year-end 2021 variable rate debt levels, a 10 percent change in interest rates would be immaterial. See Note 6 to the Consolidated Financial Statements for further discussion of derivatives and hedging policies.
> Commodity Price Risk
> We are subject to commodity price risk generated by our purchases of meat, seafood and dairy products, among other food items. We purchase, manufacture and sell various commodity related food products and risk arises from the price volatility of these commodities. The price and availability of these commodities directly impacts our results of operations. To help manage or minimize the effect of commodity price risk exposure on our operations, we use a combination of pricing features embedded within supply contracts, such as fixed-price and price-to-be-fixed contracts, and have the ability to increase or decrease retail prices to our customers as commodity prices change.
> We are exposed to changes in the prices of diesel and unleaded fuel. The majority of our fuel contracts utilize index-based pricing formulas plus or minus a fixed locational/supplier differential. We expect to take delivery of these commitments in the normal course of business, and, as a result, these contracts qualify as normal purchases. While many of the indices are aligned, each index may fluctuate at a different pace, driving variability in the prices paid for fuel. Because of this, our operating results may be affected should the market price of fuel suddenly change by a significant amount, which can affect our operating results either positively or negatively in the short-term.
> We have entered into fixed price contracts to purchase electricity and natural gas for a portion of our energy needs. We expect to take delivery of these commitments in the normal course of business, and, as a result, these contracts qualify as normal purchases.
> As of January 29, 2022 and January 30, 2021, we had no commodity derivative contracts outstanding.
> Equity Investment Risk
> [0001558370-22-004595#7A#0005]
> We expect to take delivery of these commitments in the normal course of business, and, as a result, these contracts qualify as normal purchases.
> As of January 29, 2022 and January 30, 2021, we had no commodity derivative contracts outstanding.
> Equity Investment Risk
> We are exposed to market price volatility for our investment in Ocado Group plc (“Ocado”), which is measured at fair value through net earnings. Fair value adjustments flow through “(Loss) gain on investments” in the Company’s Consolidated Statements of Operations. The change in fair value of this investment resulted in an unrealized (loss) gain on investments of ($821) million in 2021, $1.0 billion in 2020 and $157 million in 2019. As of January 29, 2022, the value of our investment in Ocado was $987 million. As of January 29, 2022, a 10% change in the fair value of this investment would be approximately $100 million. For additional details on this investment, see Note 7 to the Consolidated Financial Statements.
> Company-Sponsored Benefit Plans
> We sponsor defined benefit pension plans and post-retirement healthcare plans for certain eligible employees. Changes in interest rates affect our liabilities associated with these retirement plans, as well as the amount of expense recognized for these retirement plans. Increased interest rates could result in a lower fair value of plan assets and increased pension expense in the following years. The target plan asset allocations are established based on our LDI strategy. An LDI strategy focuses on maintaining a close to fully-funded status over the long-term with minimal funded status risk. This is achieved by investing more of the plan assets in fixed income instruments to more closely match the duration of the plan liability. As of January 29, 2022, our defined benefit pension plans had total investment assets of $3.1 billion.
Gold points:
- Uses fixed-price and price-to-be-fixed supply contracts to manage commodity price exposure
- Can raise or lower retail prices as commodity prices change
- Fuel contracts use index-based pricing and qualify as normal purchases
- No commodity derivative contracts outstanding as of January 29, 2022 and January 30, 2021
Draft note: usable=True; Commodity price risk section is fully contained in the first chunk; the second chunk only repeats the tail.
Decision: accept checked by Claude: right company and fiscal year; every point is stated in the passage and answers the question

### 44. av2-E2-009 (E2)
Question: In NRG Energy's fiscal 2021 10-K, what risks does the company identify in connection with acquiring or disposing of businesses, assets, or retail customer books, and what could result if the expected benefits are not realized?
Passage:
> [0001013871-22-000010#1A#0021]
> NRG may in the future acquire or dispose of businesses or assets, acquire or sell books of retail customers, or pursue other business activities, directly or indirectly through subsidiaries, that involve a number of risks. The acquisition of companies and assets is subject to substantial risks, including the failure to identify material problems during due diligence, the risk of over-paying for assets or customers, the ability to retain customers and the inability to arrange financing for an acquisition as may be required or desired. Further, the integration and consolidation of acquisitions requires substantial human, financial and other
> resources and, ultimately, the Company's acquisitions may not be successfully integrated. In the case of dispositions, such risks may relate to employment matters, counterparties, regulators and other stakeholders in the disposed business, risks relating to separating the disposed assets from NRG’s business, risks related to the management of NRG’s ongoing business, risks unknown to NRG at the time, and other financial, legal and operational risks related to such disposition. In addition, NRG may be subject to material trailing liabilities from disposed businesses. Any such risk may result in one or more costly disputes or litigation. There can be no assurances that any future acquisitions will perform as expected or that the returns from such acquisitions will support the indebtedness incurred to acquire them or the capital expenditures needed to develop them. There can also be no assurances that NRG will realize the anticipated benefits from any such dispositions. The failure to realize the anticipated returns or benefits from an acquisition or disposition could adversely affect NRG's results of operations, cash flows and financial condition.
> Risks that are beyond NRG's control, including but not limited to acts of terrorism or related acts of war, natural disaster, hostile cyber intrusions, data breaches or other catastrophic events could have a material adverse effect on NRG's financial condition, results of operations and cash flows.
> [0001013871-22-000010#1A#0022]
> Risks that are beyond NRG's control, including but not limited to acts of terrorism or related acts of war, natural disaster, hostile cyber intrusions, data breaches or other catastrophic events could have a material adverse effect on NRG's financial condition, results of operations and cash flows.
> NRG's generation facilities and the facilities of third parties on which they rely may be targets of terrorist activities, as well as events occurring in response to or in connection with such activities, all of which could cause environmental repercussions and/or result in full or partial disruption of the facilities ability to generate, transmit, transport or distribute electricity or natural gas. Strategic targets, such as energy-related facilities, may be at greater risk of future terrorist activities than other domestic targets. Any such environmental repercussions or disruption could result in a significant decrease in revenues or significant reconstruction or remediation costs beyond what could be recovered through insurance policies, which could have a material adverse effect on the Company's financial condition, results of operations and cash flows. In addition, significant weather events or terrorist actions could damage or shut down the power or gas transmission and distribution facilities upon which the Company is dependent, which may reduce retail volume for extended periods of time. Power or gas supply may be sold at a loss if these events cause a significant loss of retail customer demand.
> Numerous functions affecting the efficient operation of NRG’s businesses depend on the secure and reliable storage, processing and communication of electronic data and the use of sophisticated computer hardware and software systems. Hostile cyber intrusions, including those targeting information systems, as well as electronic control systems used at the generation facilities and for the distribution systems, could severely disrupt business operations and result in loss of service to customers, as well as significant expense to repair security breaches or system damage.
Gold points:
- Acquisition risks include due diligence failures, overpaying, customer retention, and financing inability
- Integration requires substantial resources and may not succeed
- Disposition risks include trailing liabilities, separation difficulties, and costly disputes or litigation
- Failure to realize returns could adversely affect results of operations, cash flows and financial condition
Draft note: usable=True; First chunk fully covers the M&A risk factor; second chunk covers a separate topic (terrorism/cyber) and is not needed.
Decision: accept checked by Claude: right company and fiscal year; every point is stated in the passage and answers the question

### 45. av2-E2-010 (E2)
Question: In Phillips 66's fiscal 2025 10-K, why does the company say that competitors with their own crude production or extensive retail outlets may be better positioned than Phillips 66 during depressed refining margins?
Passage:
> [0001534701-26-000006#1A#0008]
> As we cannot predict the duration or scope of any future public health crisis, epidemic or pandemic, the negative financial impact to our results cannot be reasonably estimated and could be material. Factors that will influence the impact on our business and operations include the duration and extent of such events, including the virulence of the infection, the timing of vaccine development and distribution across the world and its impact on economic recovery, the extent of imposed or recommended containment and mitigation measures, including travel restrictions, and their impact on our operations, and the general economic consequences of public health crises, epidemics and pandemics.
> To the extent any public health crisis, epidemic or pandemic adversely affected or affects our business and financial results, it may also have the effect of heightening many of the other risks that could adversely affect our business described in this Annual Report, such as risks associated with industry capacity utilization, volatility in the price and availability of raw materials, supply chain interruptions, material adverse changes in customer relationships including any failure of a customer to perform its obligations under agreements with us, and risks associated with worldwide or regional economic conditions.
> Competition Risks
> Refining, midstream and marketing competitors that produce their own feedstocks, have more extensive retail outlets, or have greater financial resources may have a competitive advantage.
> Our industry is highly competitive with respect to both feedstock supply and refined petroleum product markets. We compete with many companies for available supplies of crude oil and other feedstocks and for outlets for our refined products. We do not produce any of our crude oil feedstocks. Some of our competitors, however, obtain a portion of their feedstocks from their own production and some have more extensive retail outlets than we have.
> [0001534701-26-000006#1A#0009]
> We do not produce any of our crude oil feedstocks. Some of our competitors, however, obtain a portion of their feedstocks from their own production and some have more extensive retail outlets than we have. Competitors that have their own production or extensive retail outlets, including those with greater brand-name recognition, are at times able to offset losses from refining operations with profits from producing or retailing operations, and may be better positioned to withstand periods of depressed refining margins or feedstock shortages.
> Some of our competitors also have materially greater financial and other resources than we have. Such competitors have a greater ability to bear the economic risks inherent in all aspects of our business. In addition, we compete with other industries that provide alternative means to satisfy the energy and fuel requirements of our industrial, commercial and individual customers.
> Our Midstream segment competes for natural gas supplies with other companies that provide midstream gathering and processing, transportation, fractionation and terminaling services, and a failure to grow or maintain throughput levels may negatively impact the results of operations of our business.
> In order to maintain or increase throughput levels on our natural gas gathering and transportation pipeline systems and NGL pipelines and the asset utilization rates at our natural gas processing plants, we must continually obtain new supplies. The level of successful drilling activity and prices of, and demand for, natural gas and crude oil, as well as producers’ desire and ability to obtain necessary permits are some of the factors that may affect new supplies of natural gas and NGLs. If we are not able to obtain new supplies of natural gas and NGLs to replace the natural decline in volumes from existing wells or because of competition, throughput on our pipelines and the utilization rates of our treating and processing facilities would decline. This could have a material adverse effect on our business, results of operations, financial position and cash flows.
Gold points:
- Phillips 66 does not produce any of its crude oil feedstocks
- Competitors with their own production or extensive retail outlets can at times offset refining losses with profits from producing or retailing
- Such competitors may be better positioned to withstand periods of depressed refining margins or feedstock shortages
Draft note: usable=True; Competition risk factor is fully answered by the second chunk; the first chunk only overlaps with its opening sentences.
Decision: edit checked by Claude: dropped the point about competitors' greater financial resources (a different advantage than the one asked about); 'are' softened to 'may be' to match the passage

### 46. av2-E2-011 (E2)
Question: In Fortinet's fiscal 2023 10-K, how does the company describe the risks and costs that investor ESG expectations and related climate disclosure rules could create for its business?
Passage:
> [0001262039-24-000014#1A#0083]
> To date, our expenditures for environmental compliance have not had a material impact on our operating results or cash flows, and, although we cannot predict the future impact of such laws or regulations, they will likely result in additional costs. New laws may result in increased penalties associated with violations or require us to change the content of our products or how they are manufactured, which could have a material adverse effect on our business, operating results and financial condition.
> Investors’ expectations of our performance relating to environmental, social and governance factors may impose additional costs and expose us to new risks.
> There is an increasing focus from certain investors, employees, customers and other stakeholders concerning corporate responsibility, specifically related to ESG matters. Some investors may use these non-financial performance factors to guide their investment strategies and, in some cases, may choose not to invest in us if they believe our policies and actions relating to corporate responsibility are inadequate. The growing investor demand for measurement of non-financial performance is addressed by third-party providers of sustainability assessment and ratings on companies. The criteria by which our corporate
> responsibility practices are assessed may change due to the constant evolution of the sustainability landscape, which could result in greater expectations of us and cause us to undertake costly initiatives to satisfy such new criteria. For example, in 2023, California passed three separate climate bills governing disclosure of greenhouse gas emissions data, climate-related financials risks and details around emissions-related claims and carbon offsets. If we elect not to or are unable to satisfy such new criteria, investors may conclude that our policies and/or actions with respect to corporate social responsibility are inadequate and we may be subject to fines from regulatory authorities. We may face reputational damage in the event that we do not meet the ESG standards set by various constituencies.
> [0001262039-24-000014#1A#0084]
> We may face reputational damage in the event that we do not meet the ESG standards set by various constituencies.
> Furthermore, in the event that we communicate certain initiatives and goals regarding ESG matters, such as our commitment to target Net-Zero on Scope 1 and Scope 2 emissions resulting from our owned facilities worldwide by 2030 or our commitment to the Paris Agreement via the Science Based Targets Initiative, we could fail, or be perceived to fail, in our achievement of such initiatives or goals, or we could be criticized for the scope, target and timelines of such initiatives or goals. If we fail to satisfy the expectations of investors, customers, employees, and other stakeholders or our initiatives are not executed as planned, our reputation and business, operating results and financial condition could be adversely impacted. In addition, the SEC has also proposed a draft rule that requires climate disclosures in financial filings. To the extent the SEC proposal becomes effective for our company, we will be required to establish additional internal controls, engage additional consultants and incur additional costs related to evaluating, managing and reporting on our environmental impact and climate-related risks and opportunities. If we fail to implement sufficient oversight or accurately capture and disclose on environmental matters, our reputation, business, operating results and financial condition may be materially adversely affected.
> Risks Related to Finance, Accounting and Tax Matters
> If our estimates or judgments relating to our critical accounting policies are based on assumptions that change or prove to be incorrect, our operating results could fall below expectations of securities analysts and investors, resulting in a decline in our stock price.
> The preparation of financial statements in conformity with generally accepted accounting principles requires management to make estimates and assumptions that affect the amounts reported in the consolidated financial statements and accompanying notes.
Gold points:
- Investors may avoid investing if corporate responsibility policies are seen as inadequate
- Evolving ESG rating criteria could force costly initiatives; California passed climate disclosure bills in 2023
- Failing or appearing to fail Net-Zero 2030 or Paris Agreement goals could harm reputation
- Proposed SEC climate rule would require added internal controls, consultants and costs
Draft note: usable=True; Both chunks cover the ESG risk factor; the second adds the Net-Zero goals and SEC proposal.
Decision: accept checked by Claude: right company and fiscal year; every point is stated in the passage and answers the question

### 47. av2-E2-012 (E2)
Question: How did Cummins describe its approach to managing commodity price risk in its fiscal 2021 10-K, and what instruments does it use to do so?
Passage:
> [0000026172-22-000008#7A#0002]
> The objective of the swaps is to more effectively balance our borrowing costs and interest rate risk. See "Interest Rate Risk" section in Note 12, "DEBT," to our Consolidated Financial Statements for additional information.
> At any time, a change in interest rates could have an adverse impact on the fair value of our portfolios. Assuming a hypothetical adverse movement in interest rates of one percentage point, the combined value of our interest rate derivatives portfolios would be reduced by $64 million, as calculated as of December 31, 2021. However, this does not take into consideration an offset in the underlying hedged items. While these are our best estimates of the impact of the specified interest rate scenario, actual results could differ from those projected. The sensitivity analysis presented assumes interest rate changes are instantaneous, parallel shifts in the yield curve.
> Commodity Price Risk
> We are exposed to fluctuations in commodity prices due to contractual agreements with component suppliers. In order to protect ourselves against future price volatility and, consequently, fluctuations in gross margins, we periodically enter into commodity swap and forward contracts with designated banks and other counterparties to fix the cost of certain raw material purchases with the objective of minimizing changes in inventory cost due to market price fluctuations. These commodity swaps are designated and qualify as cash flow hedges. At December 31, 2021, realized and unrealized gains and losses related to these hedges were not material to our financial statements. We also enter into physical forward contracts, which qualify for the normal purchases scope exceptions and are treated as purchase commitments.
> We also limit our exposure to commodity price risk by entering into purchasing arrangements to fix the price of certain volumes of platinum and palladium expected to be used in our products. We enter into physical forward contracts with suppliers of platinum and palladium to purchase some volumes of the commodities at contractually stated prices for various periods, generally less than two years.
> [0000026172-22-000008#7A#0003]
> We enter into physical forward contracts with suppliers of platinum and palladium to purchase some volumes of the commodities at contractually stated prices for various periods, generally less than two years. These arrangements enable us to fix the prices of a portion of our purchases of these commodities, which otherwise are subject to market volatility.
Gold points:
- Uses commodity swap and forward contracts to fix raw material costs
- Commodity swaps are designated as cash flow hedges, with immaterial gains/losses at December 31, 2021
- Physical forward contracts for platinum and palladium, generally under two years
- Aim is to limit gross margin and inventory cost volatility from market price swings
Draft note: usable=True; Chunk 0002 fully covers the commodity price risk discussion; chunk 0003 only repeats the platinum/palladium sentence.
Decision: accept checked by Claude: right company and fiscal year; every point is stated in the passage and answers the question

### 48. av2-E2-013 (E2)
Question: In Gartner's fiscal 2020 10-K, how does the company describe its critical accounting policies for lease accounting and for recognizing revenue from its research, conferences, and consulting segments?
Passage:
> [0000749251-21-000010#7#0012]
> We develop our estimates using both current and historical experience, as well as other factors, including the general economic environment and actions we may take in the future. We adjust such estimates when facts and circumstances dictate. However, our estimates may involve significant uncertainties and judgments and cannot be determined with precision. In addition, these estimates are based on our best judgment at a point in time and, as such, they may ultimately differ materially from actual results. Ongoing changes in our estimates could be material and would be reflected in the Company’s consolidated financial statements in future periods.
> Our critical accounting policies are described below.
> Accounting for leases — On January 1, 2019, we adopted Financial Accounting Standards Board (“FASB”) Accounting Standards Codification (“ASC”) Topic 842, Leases (“ASC 842”). We determine if an arrangement contains a lease at the inception of a contract. We consider an arrangement a lease if the arrangement transfers the right to control the use of an identified asset for a period of time in exchange for consideration. We have operating leases, but do not have material financing leases. Lease right-of-use assets represent the right to use an underlying asset for the lease term, and lease liabilities represent the obligation to make payments arising from the lease agreement. These assets and liabilities are recognized at the commencement of the lease based upon the present value of the future minimum lease payments over the lease term. The lease term reflects the non-cancelable period of the lease together with periods covered by an option to extend or terminate the lease when it is reasonably certain that we will exercise such option. Changes in the lease term assumption could impact the right-of-use assets and lease liabilities recognized on the balance sheet. As our leases typically do not contain a readily determinable implicit rate, we determine the present value of the lease liability using our incremental borrowing rate at the lease commencement date based on the lease term.
> [0000749251-21-000010#7#0013]
> As our leases typically do not contain a readily determinable implicit rate, we determine the present value of the lease liability using our incremental borrowing rate at the lease commencement date based on the lease term.
> Note 1 — Business and Significant Accounting Policies and Note 7 — Leases in the Notes to Consolidated Financial Statements provide additional information regarding the Company’s leases and the adoption of ASC 842.
> Revenue recognition — On January 1, 2018, we adopted ASC Topic 606, Revenue from Contracts with Customers.
> Our revenue by significant source is accounted for as follows:
> •Research revenues are mainly derived from subscription contracts for research products. The related revenues are deferred and recognized ratably over the applicable contract term. Fees derived from assisting organizations in selecting the right business software for their needs are recognized when the leads are provided to vendors.
> •Conferences revenues are deferred and recognized upon the completion of the related conference or meeting.
> •Consulting revenues are principally generated from fixed fee and time and materials engagements. Revenues from fixed fee contracts are recognized as we work to satisfy our performance obligations. Revenues from time and materials engagements are recognized as work is delivered and/or services are provided. Revenues related to contract optimization engagements are contingent in nature and are only recognized upon satisfaction of all conditions related to their payment.
> The majority of our Research contracts are billable upon signing, absent special terms granted on a limited basis from time to time. Research contracts are generally non-cancelable and non-refundable, except for government contracts that may have cancellation or fiscal funding clauses. It is our policy to record the amount of a subscription contract that is billable as a fee receivable at the time the contract is signed with a corresponding amount as deferred revenue because the contract represents a legally enforceable claim.
> Note 1 — Business and Significant Accounting Policies and Note 9 — Revenue and Related Matters in the Notes to Consolidated Financial Statements provide additional information regarding our revenues.
Gold points:
- Lease liabilities are discounted using incremental borrowing rate at lease commencement, based on lease term
- Lease term includes extension or termination options when reasonably certain to be exercised
- Research subscription revenues are deferred and recognized ratably over the contract term
- Conferences revenue is recognized upon completion of the conference; consulting fixed fee recognized as obligations are satisfied
Draft note: usable=True; Question spans lease policy (chunk 0012, continuing into 0013) and revenue recognition policy (chunk 0013), so both chunks are needed.
Decision: accept checked by Claude: right company and fiscal year; every point is stated in the passage and answers the question

### 49. av2-E2-014 (E2)
Question: In PG&E Corp's fiscal 2020 10-K, why did the Utility record a deferred tax asset charge when it issued shares to the Fire Victim Trust, and how did the tax treatment of that trust factor into the company's conclusions?
Passage:
> [0001004980-21-000007#7#0002]
> In general, an ownership change occurs if the aggregate stock ownership of certain shareholders (generally five percent shareholders, applying certain look-through and aggregation rules) increases by more than 50% over such shareholders’ lowest percentage ownership during the testing period (generally three years). PG&E Corporation’s and the Utility’s Amended Articles limit Transfers (as defined in the Amended Articles) that increase a person’s or entity’s (including certain groups of persons) ownership of PG&E Corporation’s equity securities to more than 4.75% prior to the Restriction Release Date without approval by the Board of Directors. As discussed below under “Update on Ownership Restrictions in PG&E Corporation’s Amended Articles,” the calculation of the percentage ownership may differ depending on whether the Fire Victim Trust is treated as a qualified settlement trust or grantor trust.
> As of the date of this report, it is more likely than not that PG&E Corporation has not undergone an ownership change, and consequently, its net operating loss carryforwards and other tax attributes are not limited by Section 382 of the Internal Revenue Code.
> In 2019, $6.75 billion of the liability to be paid to the Fire Victim Trust in PG&E Corporation’s common stock was accrued by the Utility. Because the corresponding tax deduction generally occurs no earlier than payment, the Utility established a deferred tax asset for the accrual in 2019. On July 1, 2020, the Utility issued to the Fire Victim Trust 477.0 million shares of PG&E Corporation’s common stock. On the date of transfer, the shares transferred to the Fire Victim Trust were valued at $4.53 billion, $2.2 billion less than the $6.75 billion that had been accrued as a liability in the Condensed Consolidated Financial Statements.
> [0001004980-21-000007#7#0003]
> On the date of transfer, the shares transferred to the Fire Victim Trust were valued at $4.53 billion, $2.2 billion less than the $6.75 billion that had been accrued as a liability in the Condensed Consolidated Financial Statements. Therefore, in the quarter ended June 30, 2020, the Utility recorded a charge of $619 million to adjust the measurement of the deferred tax asset to reflect the tax-effected difference between the accrual of $6.75 billion and the tax deduction of $4.53 billion for the transfer of PG&E Corporation’s shares to the Fire Victim Trust.
> In addition, the tax deduction recorded reflects PG&E Corporation’s conclusion as of December 31, 2020 that it is more likely than not that the Fire Victim Trust will be treated as a “qualified settlement fund” for U.S. federal income tax purposes, in which case the corresponding tax deduction will have occurred at the time the PG&E Corporation common stock was transferred to the Fire Victim Trust. In January 2021, PG&E Corporation received an IRS ruling that states the Utility is eligible to make a grantor trust election for U.S. federal income tax purposes with respect to the Fire Victim Trust and addressed certain, but not all, related issues. As discussed further below under “Update on Ownership Restrictions in PG&E Corporation’s Amended Articles,” PG&E Corporation believes benefits associated with “grantor trust” treatment could be realized, but only if PG&E Corporation and the Fire Victim Trust can meet certain requirements of the Internal Revenue Code and Treasury Regulations thereunder, relating to sales of PG&E Corporation common stock. PG&E Corporation expects to elect grantor trust treatment, subject to entering into a definitive agreement with the Fire Victim Trust.
Gold points:
- Shares issued July 1, 2020 were valued at $4.53 billion versus $6.75 billion accrued
- Utility recorded a $619 million charge to adjust the deferred tax asset
- Company concluded the trust is more likely than not a qualified settlement fund
- January 2021 IRS ruling allows grantor trust election, which PG&E expects to make
Draft note: usable=True; Chunk 0002 supplies the $6.75B accrual and the share valuation; chunk 0003 supplies the $619M charge and the trust tax treatment.
Decision: accept checked by Claude: right company and fiscal year; every point is stated in the passage and answers the question

### 50. av2-E2-015 (E2)
Question: How did Regions Financial's loan portfolio change in 2020, and what factors drove the growth in commercial and industrial loans and the decline in consumer loans?
Passage:
> [0001281761-21-000012#7A#0084]
> _________
> (1)Excludes consumer portfolio segment.
> (2)Excludes $193 million of small business credit card accounts.
> Loans, net of unearned income, totaled $85.3 billion at December 31, 2020, an increase of $2.3 billion from year-end 2019 levels. Regions manages loan growth with a focus on risk management and risk-adjusted return on capital. Loan balances increased year over year in the commercial and investor real estate portfolio segments but decreased in the consumer portfolio segment. Within the consumer portfolio segment, the year over year balance decline is attributable to declines across all
> categories except for residential first mortgage. Regions' decision in 2019 to discontinue its indirect auto lending and indirect other businesses contributed to declines in indirect portfolios.
> PORTFOLIO CHARACTERISTICS
> The following sections describe the composition of the portfolio segments and classes disclosed in Table 9, explain changes in balances from the 2019 year-end, and highlight the related risk characteristics. Regions believes that its loan portfolio is well diversified by product, client, and geography throughout its footprint. However, the loan portfolio may be exposed to certain concentrations of credit risk which exist in relation to individual borrowers or groups of borrowers, certain types of collateral, certain types of industries, certain loan products, or certain regions of the country. See Note 5 "Loans" and Note 6 "Allowance for Credit Losses" to the consolidated financial statements for additional discussion.
> Many classes within Regions' portfolio segments continue to experience the impact of the COVID-19 pandemic. The extent to which Regions' borrowers are ultimately impacted will be influenced by the duration and severity of the economic impact, the timely distribution and efficacy of a vaccine, as well as the effectiveness of the various government stimulus programs in place to support individuals and businesses. See Tables 11 through 16 below for more detail.
> Commercial
> [0001281761-21-000012#7A#0085]
> See Tables 11 through 16 below for more detail.
> Commercial
> The commercial portfolio segment includes commercial and industrial loans to commercial customers for use in normal business operations to finance working capital needs, equipment purchases and other expansion projects. Commercial and industrial loans increased $2.9 billion or 7 percent since year-end 2019. This balance includes $3.6 billion of PPP loans and the addition of $1.9 billion in loans related to the Ascentium acquisition that occurred at the beginning of the second quarter of 2020 (see the "Ascentium Acquisition" section for more information). In the first half of 2020, the commercial portfolio experienced elevated draws on commercial lines of credit; however line utilization levels normalized and declined to historic lows in the second half of 2020 driven by excess liquidity and customer deleveraging.
> Commercial also includes owner-occupied commercial real estate mortgage loans to operating businesses, which are loans for long-term financing on land and buildings, and are repaid by cash generated by business operations. Owner-occupied commercial real estate construction loans are made to commercial businesses for the development of land or construction of a building where the repayment is derived from revenues generated from the business of the borrower.
> Over half of the Company’s total loans are included in the commercial portfolio segment. These balances are spread across numerous industries, as noted in the table below. The Company manages the related risks to this portfolio by setting certain lending limits for each significant industry.
> The following table provides detail of Regions' commercial portfolio balances in selected industries as of December 31:
> Table 11—Commercial Industry Exposure
Gold points:
- Loans, net of unearned income, were $85.3 billion at year-end 2020, up $2.3 billion; commercial and investor real estate grew while consumer declined
- Commercial and industrial loans rose $2.9 billion (7%); the balance includes $3.6 billion of PPP loans and $1.9 billion from the Ascentium acquisition
- Consumer balances fell in every category except residential first mortgage; the 2019 decision to exit indirect auto and indirect other lending contributed to declines in the indirect portfolios
- Commercial line draws were elevated in the first half, then utilization fell to historic lows in the second half on excess liquidity and customer deleveraging
Draft note: usable=True; Both chunks are needed: the first covers total loan change and the consumer decline, the second covers commercial growth drivers.
Decision: edit checked by Claude: points reworded to match the passage: the indirect-lending exit 'contributed to' the consumer decline (draft said 'stemmed from'), and PPP/Ascentium are part of the C&I balance

### 51. av2-E2-016 (E2)
Question: In Microchip Technology's fiscal 2025 10-K, what risks does the company say its technology licensing business faces, and what factors does the success of that business depend on?
Passage:
> [0000827054-25-000077#1A#0024]
> Some customers requested order cancellations within our firm order window and claimed applicability of force majeure clauses due to the impact of COVID-19. Likewise, if our licensees are unable to manufacture and ship products incorporating our technology, or if there is a decrease in product demand due to a business disruption, our royalty revenue may decline.
> Also, Thailand has experienced periods of severe flooding in recent years. While our facilities in Thailand have continued to operate normally, there can be no assurance that future flooding in Thailand would not have a material adverse impact on our operations. If operations at any of our facilities, or our subcontractors' facilities are interrupted, we may not be able to timely shift production to other facilities, and we may need to spend significant amounts to repair or replace our facilities and equipment. Business interruptions would likely cause delays in shipments of products to our customers, and alternate sources for production may be unavailable on acceptable terms. This could result in reduced revenues, cancellation of orders, or loss of customers. Although we maintain business interruption insurance, such insurance will likely not compensate us for any losses or damages, and business interruptions could significantly harm our business. For more information on adverse climate change see our risk "Sustained adverse climate change poses risks that could harm our results of operations" on page 36.
> Our technology licensing business exposes us to various risks.
> Our technology licensing business is based on our SuperFlash and other technologies. The success of our licensing business depends on the continued market acceptance of these technologies and on our ability to further develop such technologies, to introduce new technologies, and to enforce our license terms. To be successful, any such technology must be able to be repeatably implemented by licensees, provide satisfactory yield rates, address licensee and customer requirements, and perform competitively. The success of our technology licensing business depends on various other factors, including, but not limited to:
> •proper identification of licensee requirements;
> [0000827054-25-000077#1A#0025]
> The success of our technology licensing business depends on various other factors, including, but not limited to:
> •proper identification of licensee requirements;
> •timely development and introduction of new or enhanced technology;
> •our ability to protect and enforce our intellectual property rights for our licensed technology, and enforce the terms of our licenses;
> •our ability to limit our liability and indemnification obligations to licensees;
> •availability of development and support services to assist licensees in their design and manufacture of products;
> •availability of foundry licensees with sufficient capacity to support OEM production; and
> •market acceptance of our customers' end products.
> Because our licensed technologies are complex, there may be delays from time to time in developing and enhancing such technologies. There can be no assurance that our existing or any enhanced or new technology will achieve or maintain substantial market acceptance. Our licensees may experience disruptions in production or reduced production levels which would adversely affect the revenue that we receive. Our technology license agreements generally include a clause that indemnifies the licensee against liability and damages (including legal defense costs) arising from certain intellectual property matters. We could be exposed to substantial liability for claims or damages related to intellectual property matters or indemnification claims. We have a program to audit the royalty payments made by our licensees to help ensure that the payments are in accordance with the terms of the applicable license agreements. From time to time, we or our licensees have
> contested the amount of royalty payments and related claims have resulted and could result in significant legal fees and require significant attention from our management. These issues may adversely impact the success of our licensing business and adversely affect our future operating results.
> Sales into governmental projects, and compliance with associated regulations, could have a material adverse effect on our results of operations.
> A significant portion of our sales are from or are derived from government agencies or customers who sell to U.S. government agencies.
Gold points:
- Licensing business is based on SuperFlash and other technologies
- Success depends on market acceptance and developing and introducing new technologies
- Depends on protecting and enforcing IP rights and license terms
- Licensee production disruptions and royalty disputes or indemnification claims could hurt revenue
Draft note: usable=True; Question needs both chunks: the first introduces the licensing risk and the second lists dependencies and royalty/indemnification risks.
Decision: edit checked by Claude: year label corrected per fy_affected_text.md (10-K for the year ended March 31, 2025 = Microchip's fiscal 2025); points unchanged

### 52. av2-E2-017 (E2)
Question: In Best Buy's fiscal 2022 10-K critical accounting estimates, what judgments does the company describe in estimating how much vendor allowance funding to recognize in earnings versus defer, and how sensitive is net earnings to that deferral?
Passage:
> [0000764478-22-000008#7#0040]
> Critical Accounting Estimates
> The preparation of our financial statements requires us to make assumptions and estimates about future events and apply judgments that affect the reported amounts of assets, liabilities, revenue, expenses and the related disclosures. We base our assumptions, estimates and judgments on historical experience, current trends and other factors believed to be relevant at the time our consolidated financial statements are prepared. Because future events and their effects cannot be determined with certainty, actual results could differ from our assumptions and estimates, and such differences could be material.
> Our significant accounting policies are discussed in Note 1, Summary of Significant Accounting Policies, of the Notes to Consolidated Financial Statements, included in Item 8, Financial Statements and Supplementary Data, of this Annual Report on Form 10-K. Other than our adoption of Accounting Standards Update (“ASU”) 2016-02, Leases, in the first quarter of fiscal 2020, we have not made any material changes to our accounting policies or methodologies during the past three fiscal years. We believe that the following accounting estimates are the most critical to aid in fully understanding and evaluating our reported financial results. These estimates require our most difficult, subjective or complex judgments and generally incorporate significant uncertainty.
> Vendor Allowances
> Description
> We receive funds from our merchandise vendors through a variety of programs and arrangements, primarily in the form of purchases-based or sales-based volumes and for product advertising and placement. We recognize allowances based on purchases and sales as a reduction of cost of sales when the associated inventory is sold. Allowances for advertising and placement are recognized as a reduction of cost of sales ratably over the corresponding performance period. Funds that are determined to be a reimbursement of specific, incremental and identifiable costs incurred to sell a vendor's products are recorded as an offset to the related expense within SG&A when incurred.
> Judgments and uncertainties involved in the estimate
> [0000764478-22-000008#7#0041]
> Funds that are determined to be a reimbursement of specific, incremental and identifiable costs incurred to sell a vendor's products are recorded as an offset to the related expense within SG&A when incurred.
> Judgments and uncertainties involved in the estimate
> Due to the quantity and diverse nature of our vendor agreements, estimates are made to determine the amount of funding to be recognized in earnings or deferred as an offset to inventory. These estimates require a detailed analysis of complex factors, including (1) proper classification of the type of funding received; and (2) the methodology to estimate the portion of purchases-based funding that should be recognized in cost of sales in each period, which considers factors such as inventory turn by product category and actual sell-through of inventory.
> Effect if actual results differ from assumptions
> A 10% change in our vendor funding deferral as of January 29, 2022, would have affected net earnings by approximately $35 million in fiscal 2022. The overall level of vendor funding deferral has remained relatively stable over the last three fiscal years.
> Goodwill
> Description
> Goodwill is evaluated for impairment annually in the fiscal fourth quarter or whenever events or circumstances indicate the carrying value may not be recoverable. The impairment test involves a comparison of the fair value of each reporting unit with its carrying value. Fair value reflects the price a potential market participant would be willing to pay for the reporting unit in an arms-length transaction.
> Judgments and uncertainties involved in the estimate
> Determining fair value of a reporting unit is complex and typically requires analysis of discounted cash flows and market information, such as trading multiples and other observable metrics. Cash flow analysis requires judgment regarding many factors, such as revenue growth rates, expenses and capital expenditures. Market information requires judgmental selection of relevant market comparables.
Gold points:
- Estimates must decide how much funding is recognized in earnings versus deferred as an offset to inventory
- Requires proper classification of the type of vendor funding received
- Estimating the purchases-based portion recognized in cost of sales considers inventory turn and sell-through
- A 10% change in the deferral would affect net earnings by about $35 million
Draft note: usable=True; Chunk 0041 alone covers the judgments and sensitivity; the first chunk only supplies the description of vendor allowances. Fiscal-year labeling is ambiguous (the filing covers the year ended Jan 29, 2022) but the question follows the given fiscal year.
Decision: edit checked by Claude: year label corrected per fy_affected_text.md (year ended January 29, 2022 = Best Buy's fiscal 2022); points unchanged

### 53. av2-E2-018 (E2)
Question: How did loans as a share of interest-earning assets change at Regions Financial Corp between 2020 and 2021, and what portfolio segments is its lending organized around in fiscal year 2021?
Passage:
> [0001281761-22-000016#7#0055]
> Loans
> GENERAL
> Loans, net of unearned income, represented 60 percent of interest-earning assets as of December 31, 2021, compared to 64 percent as of December 31, 2020. Lending at Regions is generally organized along three portfolio segments: commercial loans (including commercial and industrial, and owner-occupied commercial real estate mortgage and construction loans), investor real estate loans (commercial real estate mortgage and construction loans) and consumer loans (residential first mortgage, home equity lines and loans, consumer credit card, other consumer—exit portfolios, and other consumer loans).
> Table 8 illustrates a year-over-year comparison of loans, net of unearned income, by portfolio segment and class as of December 31, 2021 and 2020 and Table 9 provides information on selected loan maturities as of December 31, 2021:
> Table 8—Loan Portfolio
> [0001281761-22-000016#7#0056]
> 2021 | 2020
> (In millions, net of unearned income)
> Commercial and industrial | $43,758 | $42,870
> Commercial real estate mortgage—owner-occupied | 5,287 | 5,405
> Commercial real estate construction—owner-occupied | 264 | 300
> Total commercial | 49,309 | 48,575
> Commercial investor real estate mortgage | 5,441 | 5,394
> Commercial investor real estate construction | 1,586 | 1,869
> Total investor real estate | 7,027 | 7,263
> Residential first mortgage | 17,512 | 16,575
> Home equity lines | 3,744 | 4,539
> Home equity loans | 2,510 | 2,713
> Consumer credit card | 1,184 | 1,213
> Other consumer—exit portfolios | 1,071 | 2,035
> Other consumer | 5,427 | 2,353
> Total consumer | 31,448 | 29,428
> $87,784 | $85,266
Gold points:
- Loans were 60 percent of interest-earning assets at December 31, 2021
- This compared to 64 percent at December 31, 2020
- Lending is organized into commercial, investor real estate, and consumer segments
Draft note: usable=True; First chunk is sufficient; second chunk is only a numeric table.
Decision: accept checked by Claude: right company and fiscal year; every point is stated in the passage and answers the question

### 54. av2-E2-019 (E2)
Question: How did Jacobs Solutions describe its exposure to floating interest rate changes and its approach to foreign currency risk in its fiscal 2020 market risk disclosures?
Passage:
> [0000052988-20-000070#7A#0001]
> For the year ended October 2, 2020, our weighted average floating rate borrowings were approximately $1.2 billion. If floating interest rates had increased by 1.00%, our interest expense for the year ended October 2, 2020 would have increased by approximately $12.2 million.
> Foreign Currency Risk
> In situations where our operations incur contract costs in currencies other than their functional currency, we sometimes enter into foreign exchange contracts to limit our exposure to fluctuating foreign currencies. We follow the provisions of ASC No. 815, Derivatives and Hedging in accounting for our derivative contracts. The Company has $521.5 million in notional value of exchange rate sensitive instruments at October 2, 2020. See Note 17- Commitments and Contingencies and Derivative Financial Instruments for discussion.
Gold points:
- A 1.00% rise in floating rates would raise interest expense by about $12.2 million
- Weighted average floating rate borrowings were approximately $1.2 billion
- Uses foreign exchange contracts when contract costs are in non-functional currencies
- Exchange rate sensitive instruments had $521.5 million notional value at October 2, 2020
Draft note: usable=True; Short passage but covers two market risk topics with a qualitative explanation; usable.
Decision: accept checked by Claude: right company and fiscal year; every point is stated in the passage and answers the question

### 55. av2-E2-020 (E2)
Question: In General Mills' fiscal 2020 10-K, how does the company describe the risks to its liquidity and borrowing costs from capital and credit market disruption, including the effects of COVID-19 and the possible discontinuation of IBORs?
Passage:
> [0001193125-20-186469#1A#0013]
> Global capital and credit market issues could negatively affect our liquidity, increase our costs of borrowing, and disrupt the operations of our suppliers and customers.
> We depend on stable, liquid, and well-functioning capital and credit markets to fund our operations. Although we believe that our operating cash flows, financial assets, access to capital and credit markets, and revolving credit agreements will permit us to meet our financing needs for the foreseeable future, there can be no assurance that future volatility or disruption in the capital and credit markets will not impair our liquidity or increase our costs of borrowing. We also utilize interest rate derivatives to reduce the volatility of our financing costs. If we are not effective in hedging this volatility, we may experience an increase in our costs of borrowing. Our business could also be negatively impacted if our suppliers or customers experience disruptions resulting from tighter capital and credit markets or a slowdown in the general economy.
> The COVID-19 pandemic has increased volatility and pricing in the capital markets. We may not have access to preferred sources of liquidity when needed or on terms we find acceptable, and our borrowing costs could increase. An economic or credit crisis could occur and impair credit availability and our ability to raise capital when needed. A disruption in the financial markets may have a negative effect on our derivative counterparties and could impair our banking or other business partners, on whom we rely for access to capital and as counterparties to our derivative contracts.
> From time to time, we issue variable rate securities based on interbank offered rates (IBORs) and enter into interest rate swaps that contain a variable element based on an IBOR. There is currently uncertainty whether certain IBORs will continue to be available after 2021. If certain IBORs cease to be available, we may need to amend affected agreements, and we cannot predict what alternative index would be negotiated with our counterparties and security holders.
> [0001193125-20-186469#1A#0014]
> There is currently uncertainty whether certain IBORs will continue to be available after 2021. If certain IBORs cease to be available, we may need to amend affected agreements, and we cannot predict what alternative index would be negotiated with our counterparties and security holders. As a result, our interest expense could increase and our available cash flow for general corporate requirements may be adversely affected.
> Volatility in the securities markets, interest rates, and other factors could substantially increase our defined benefit pension, other postretirement benefit, and postemployment benefit costs.
> We sponsor a number of defined benefit plans for employees in the United States, Canada, and various foreign locations, including defined benefit pension, retiree health and welfare, severance, and other postemployment plans. Our major defined benefit pension plans are funded with trust assets invested in a globally diversified portfolio of securities and other investments. Changes in interest rates, mortality rates, health care costs, early retirement rates, investment returns, and the market value of plan assets can affect the funded status of our defined benefit plans and cause volatility in the net periodic benefit cost and future funding requirements of the plans. A significant increase in our obligations or future funding requirements could have a negative impact on our results of operations and cash flows from operations.
> Our business operations could be disrupted if our information technology systems fail to perform adequately or are breached.
> Information technology serves an important role in the efficient and effective operation of our business. We rely on information technology networks and systems, including the internet, to process, transmit, and store electronic information to manage a variety of business processes and to comply with regulatory, legal, and tax requirements. Our information technology systems and infrastructure are critical to effectively manage our key business processes including digital marketing, order entry and fulfillment, supply chain management, finance, administration, and other business processes.
Gold points:
- Depends on stable, liquid capital and credit markets; volatility could impair liquidity or raise borrowing costs
- COVID-19 increased capital market volatility; preferred liquidity sources may be unavailable on acceptable terms
- Derivative counterparties and banking partners could be impaired by financial market disruption
- IBORs may cease after 2021, requiring amended agreements and possibly raising interest expense
Draft note: usable=True; Second chunk is needed for the final consequence of IBOR discontinuation (higher interest expense, reduced cash flow); first chunk covers the rest.
Decision: accept checked by Claude: right company and fiscal year; every point is stated in the passage and answers the question

### 56. av2-E2-021 (E2)
Question: In Diamondback Energy's fiscal 2021 10-K, how does the company describe its capital spending needs and the risks if it cannot obtain sufficient funding for exploration, development and acquisitions?
Passage:
> [0001539838-22-000008#1A#0005]
> Our future oil and natural gas reserves and production and, therefore, our future cash flow and income are highly dependent on successfully developing our undeveloped leasehold acreage.
> Our development and exploration operations and our ability to complete acquisitions require substantial capital and we may be unable to obtain needed capital or financing on satisfactory terms or at all, which could lead to a loss of properties and a decline in our oil and natural gas reserves.
> The oil and natural gas industry is capital intensive. We make and expect to continue to make substantial capital expenditures in our business and operations for the exploration for and development, production and acquisition of oil and natural gas reserves. In 2021, our total capital expenditures, including expenditures for drilling, completion, infrastructure and additions to midstream assets, were approximately $1.5 billion. Our 2022 capital budget for drilling, completion and infrastructure, including investments in water disposal infrastructure and gathering line projects, is currently estimated to be approximately $1.75 billion to $1.90 billion, representing an increase of 23% from our 2021 capital expenditures. Since completing our initial public offering in October 2012, we have financed capital expenditures primarily with borrowings under our revolving credit facility, cash generated by operations and the net proceeds from public offerings of our common stock and the senior notes.
> We intend to finance our future capital expenditures with cash flow from operations, while future acquisitions may also be funded from operations as well as proceeds from offerings of our debt and equity securities and borrowings under our revolving credit facility. Our cash flow from operations and access to capital are subject to a number of variables, including our proved reserves; the volume of oil and natural gas we are able to produce from existing wells; the prices at which our oil and natural gas are sold; our ability to acquire, locate and produce economically new reserves; and our ability to borrow under our credit facility.
> We cannot assure you that our operations and other capital resources will provide cash in sufficient amounts to maintain planned or future levels of capital expenditures.
> [0001539838-22-000008#1A#0006]
> We cannot assure you that our operations and other capital resources will provide cash in sufficient amounts to maintain planned or future levels of capital expenditures. Further, our actual capital expenditures in 2022 could exceed our capital expenditure budget. In the event our capital expenditure requirements at any time are greater than the amount of capital we have available, we could be required to seek additional sources of capital, which may include traditional reserve base borrowings, debt financing, joint venture partnerships, production payment financings, sales of assets, offerings of debt or equity securities or other means. We cannot assure you that we will be able to obtain debt or equity financing on terms favorable to us, or at all.
> If we are unable to fund our capital requirements or our costs of capital increase, we may be required to curtail our operations relating to the exploration and development of our prospects, which in turn could lead to a possible loss of properties and a decline in our oil and natural gas reserves, or we may be otherwise unable to implement our development plan, complete acquisitions or take advantage of business opportunities or respond to competitive pressures, any of which could have a material adverse effect on our production, revenues and results of operations. In addition, a delay in or the failure to complete proposed or future infrastructure projects could delay or eliminate potential efficiencies and related cost savings.
> Our success depends on finding, developing or acquiring additional reserves.
> Our future success depends upon our ability to find, develop or acquire additional oil and natural gas reserves that are economically recoverable. Our proved reserves will generally decline as reserves are depleted, except to the extent that we conduct successful exploration or development activities or acquire properties containing proved reserves, or both. To increase reserves and production, we undertake development, exploration and other replacement activities or use third parties to accomplish these activities. If we are unable to replace our current production, the value of our reserves will decrease, and our business, financial condition and results of operations would be adversely affected.
Gold points:
- 2022 capital budget of $1.75-$1.90 billion, about 23% above 2021 spending
- Funding from operating cash flow, revolver borrowings, and debt and equity offerings
- Inability to fund could force curtailed operations, loss of properties and reserve decline
- Financing may not be available on favorable terms, or at all
Draft note: usable=True; Risk factor spans both chunks; the consequences of failing to fund capital needs are in the second chunk.
Decision: accept checked by Claude: right company and fiscal year; every point is stated in the passage and answers the question

### 57. av2-E2-022 (E2)
Question: In Expedia Group's fiscal 2021 10-K, what is the stockholder litigation tied to the Liberty Expedia Holdings acquisition about, and how did the Special Litigation Committee respond procedurally?
Passage:
> [0001324424-22-000009#3#0006]
> The plaintiff
> generally alleges that the defendants violated Israeli consumer laws by limiting hotel price competition. The plaintiff has filed a motion for class certification which defendants have opposed.
> Other Legal Proceedings
> Helms-Burton Litigation. A number of complaints have been filed by parties alleging violations of Title III of the Cuban Liberty and Democratic Solidarity Act, also known as the Helms-Burton Act. Plaintiffs are currently appealing dismissals of their claims in the Third and Eleventh Circuit Courts of Appeal. Other cases remain pending in the U.S. District Court for the Southern District of Florida.
> Stockholder Litigation
> In re Expedia Group, Inc. Stockholders Litigation. On August 12, 2019, the Delaware Court of Chancery granted a stipulated motion consolidating three lawsuits that had been filed by Expedia Group shareholders in the Delaware Court of Chancery in connection with the Company’s acquisition of Liberty Expedia Holdings, Inc. (“LEXE”): (1) Teamsters Union Local No. 142 Pension Fund v. Barry Diller, et. al.; (2) Plaut v. Diller, et al.; and (3) Steamfitters local 449 Pension Plan v. Diller et al. These actions purported to assert, among other things, direct and derivative claims against current and former members of the Company’s board of directors, the Diller-von Furstenberg Family Foundation, and against the Company as a nominal defendant. Plaintiffs allege that the individual defendants violated their fiduciary duties by, among other things, wrongfully causing the Company to enter into certain agreements with the Company’s Executive Chairman, in connection with the Company’s acquisition of LEXE on July 26, 2019. On September 20, 2019, the court appointed a lead plaintiff and its counsel, and ordered the filing of a consolidated amended complaint.
> [0001324424-22-000009#3#0007]
> On September 20, 2019, the court appointed a lead plaintiff and its counsel, and ordered the filing of a consolidated amended complaint. On December 11, 2019, a Special Litigation Committee of the Board of Directors of Expedia Group, Inc. (“SLC”) filed a motion to stay the litigation pending completion of the SLC’s investigation into the allegations in the consolidated amended complaint. Plaintiffs opposed the motion to stay and filed a motion for leave to file an amended consolidated complaint. On January 9, 2020, the court granted the SLC’s motion for a stay, ordered the action stayed for six months from the filing date of the motion, and granted Plaintiffs’ motion for leave to file an amended consolidated complaint. On April 13, 2020, the court granted the SLC’s motion for an extension and extended the stay until September 11, 2020. By letter dated September 10, 2020, the SLC informed the court that it had completed its investigation and sought a further extension of time until October 13, 2020, to finalize its investigative report and to file a motion to dismiss the action. That same day, the court granted the SLC’s motion and extended the stay until October 13, 2020. On October 16, 2020, the court granted the SLC’s motion for a further extension of the stay until October 23, 2020. On October 23, 2020, the SLC filed a motion to dismiss the action along with a report of the SLC’s investigation. A public version of the SLC’s report was filed on October 30, 2020. On December 11, 2020, pursuant to a scheduling order of the court, the SLC filed its opening brief in support of the motion to dismiss. A public version of the SLC’s opening brief was filed on December 18, 2020.
Gold points:
- Shareholders consolidated suits in Delaware Court of Chancery over the 2019 Liberty Expedia Holdings acquisition
- Plaintiffs allege directors breached fiduciary duties through agreements with the Executive Chairman
- Special Litigation Committee obtained a stay to investigate the allegations
- SLC filed a motion to dismiss with its investigation report in October 2020
Draft note: usable=True; Question needs the first chunk for the allegations and the second for the SLC's stay and motion to dismiss.
Decision: accept checked by Claude: right company and fiscal year; every point is stated in the passage and answers the question

### 58. av2-E2-023 (E2)
Question: How did McKesson describe its workplace response to COVID-19 and its role in distributing COVID-19 vaccines in its fiscal 2022 10-K (year ended March 31, 2022)?
Passage:
> [0000927653-22-000051#7#0010]
> Although, it is difficult to predict the impact that these factors may have on our business in the future, they did not have a material effect on our results of operations, financial condition, or liquidity for the year ended March 31, 2022.
> COVID-19
> The SARS-CoV-2 novel strain of coronavirus, which causes the infectious disease known as COVID-19, continues to evolve since it was declared a global pandemic on March 11, 2020 by the World Health Organization. We continue to evaluate the nature and extent of the ongoing impacts COVID-19 has on our business, operations, and financial results. The full extent to which COVID-19 will impact us depends on many factors and future developments, which are described in our “Risks and Forward-Looking Information” section below.
> Our Response to COVID-19 in the Workplace
> We are committed to continuing to supply our customers and protect the safety of our employees. The various responses we put in place to mitigate the impact of COVID-19 on our business operations include telecommuting and work-from-home policies, restricted travel, employee support programs, and enhanced safety measures. During the first quarter of 2022, we approved changes to our real estate strategy to increase efficiencies and support flexibility for our employees, including a partial remote work model for certain employees as further discussed in this Financial Review and in Financial Note 3, “Restructuring, Impairment, and Related Charges, Net,” to the consolidated financial statements included in this Annual Report. During the third quarter of 2022, we continued to refine our policies and apply safety measures in the workplace as recommended by the Centers for Disease Control and Prevention (“CDC”) as COVID-19 cases increased across North America and Europe driven by the highly contagious Omicron variant.
> [0000927653-22-000051#7#0011]
> During 2022, we continued COVID-19 vaccination protocols for our U.S. and Canada employees, which are designed to be consistent with federal, state, and local laws and with customer requirements and to protect the safety of our employees, customers, patients, and communities while also safeguarding the healthcare supply chain. In Europe, we followed applicable government guidelines. We continue to monitor all of these changing laws, requirements and guidelines. We have not observed a material increase in employee turnover as a result of COVID-19 vaccination protocols; however, we are unable to predict whether such protocols will have a material impact on our workforce in the future.
> Table of Contents MD&A Index
> McKESSON CORPORATION
> FINANCIAL REVIEW (Continued)
> Our Role in the Distribution of COVID-19 Vaccines and Ancillary Supply Kits
> As a diversified healthcare services leader, we remain well positioned to respond to the COVID-19 pandemic in the U.S., Canada, and Europe. We have worked and continue to work closely with national and local governments, agencies, and industry partners to ensure that available supplies, including PPE, and medicine reach our customers and patients.
> Through a contract with the CDC, we continue to support the U.S. government as a centralized distributor of COVID-19 vaccines and ancillary supplies needed to administer vaccines. We began distributing certain COVID-19 vaccines in December 2020. In the first quarter of 2022, McKesson began supporting the U.S. government’s commitment to donate COVID-19 vaccines worldwide. For this initiative, we are responsible for picking and packing the COVID-19 vaccines into temperature-controlled coolers and preparing them for pickup by an international partner. We do not manage the actual shipments of the vaccines to other countries. The results of operations related to our vaccine distribution are reflected in our U.S. Pharmaceutical segment.
Gold points:
- Workplace measures included telecommuting, restricted travel, employee support programs, and enhanced safety measures
- Approved partial remote work model for certain employees as part of real estate strategy
- Acts as centralized distributor of COVID-19 vaccines and ancillary supplies under a CDC contract
- Picks and packs vaccines for U.S. government worldwide donation; results reported in U.S. Pharmaceutical segment
Draft note: usable=True; Fiscal year label is 2021 but the text covers the year ended March 31, 2022 (McKesson's fiscal 2022); question references both.
Decision: edit checked by Claude: year label corrected per fy_affected_text.md (year ended March 31, 2022 = McKesson's fiscal 2022); points unchanged

### 59. av2-E2-024 (E2)
Question: How did Corpay (CORPAY, INC.) describe its foreign currency exposure in its fiscal 2021 10-K, including how it sizes the earnings sensitivity and manages the risk from its cross-border payments business?
Passage:
> [0001628280-22-004531#7A#0000]
> Foreign currency risk
> Foreign Earnings
> Our international businesses expose us to foreign currency exchange rate changes that can impact translations of foreign-denominated assets and liabilities into U.S. dollars and future earnings and cash flows from transactions denominated in different currencies. Revenues from our international businesses were 37.0%, 38.6% and 39.8% of total revenues for the years ended December 31, 2021, 2020, and 2019, respectively. We measure foreign currency exchange risk based on changes in foreign currency exchange rates using a sensitivity analysis. The sensitivity analysis measures the potential change in earnings based on a hypothetical 10% change in currency exchange rates. Exchange rates and currency positions as of December 31, 2021 were used to perform the sensitivity analysis. Such analysis indicated that a hypothetical 10% change in foreign currency exchange rates would have increased or decreased consolidated operating income during the year ended December 31, 2021 by approximately $48.0 million had the U.S. dollar exchange rate increased or decreased relative to the currencies to which we had exposure. When exchange rates and currency positions as of December 31, 2020 and 2019 were used to perform this sensitivity analysis, the analysis indicated that a hypothetical 10% change in currency exchange rates would have increased or decreased consolidated operating income for the years ended December 31, 2020 and 2019 by approximately $42.4 million and $47.7 million, respectively. We have utilized International and Brazil segment operating income as a proxy for foreign earnings.
> Unhedged Cross-Currency Risk
> With our cross-border payment solutions, we have additional foreign exchange risk and associated foreign exchange risk management requirements due to the nature of our cross-border payments provider business. The majority of cross-border payments revenue is from exchanges of currency at spot rates, which enable customers to make cross-currency payments. In our cross-border payment solutions, we also write foreign currency forward and option contracts for customers to facilitate future payments.
> [0001628280-22-004531#7A#0001]
> The majority of cross-border payments revenue is from exchanges of currency at spot rates, which enable customers to make cross-currency payments. In our cross-border payment solutions, we also write foreign currency forward and option contracts for customers to facilitate future payments. The duration of these derivative contracts at inception is generally less than one year. We aggregate foreign exchange exposures arising from customer contracts, including the derivative contracts described above, and hedge (economic hedge) the resulting net currency risks by entering into offsetting contracts with established financial institution counterparties.
> Interest rate risk
> We are exposed to the risk of changing interest rates on our cash investments and on the unhedged portion of our variable rate debt. As of December 31, 2021, we had $4.9 billion of variable rate debt outstanding under our Credit Agreement. See Note 11 of the accompanying consolidated financial statements for information about the Credit Agreement. We use derivative financial instruments to reduce our exposure related to changes in interest rates. In January 2019, we entered into three interest rate swap cash flow contracts with U.S. dollar notional amounts of $1 billion with a fixed rate of 2.56%, $500 million with a fixed rate of 2.56%, and $500 million with a fixed rate of 2.55% maturing on January 31, 2022, January 31, 2023 and December 19, 2023, respectively. For each of these swap contracts, we will receive one month LIBOR. While these agreements are intended to lessen the impact of rising interest rates on us, they also expose us to the risk that the other parties to the agreements will not perform, we could incur significant costs associated with the settlement of the agreements, the agreements will be unenforceable and the underlying transactions will fail to qualify as highly-effective cash flow hedges under U.S. GAAP. See Note 17 of the accompanying consolidated financial statements for information about the swap contracts.
Gold points:
- Hypothetical 10% FX change would move 2021 operating income by about $48.0 million
- International and Brazil segment operating income used as proxy for foreign earnings
- Cross-border revenue mostly from spot exchanges; forwards and options written for customers
- Net exposures economically hedged with offsetting contracts with established financial institutions
Draft note: usable=True; Answer spans both chunks: sensitivity analysis in the first, hedging of customer contracts in the second.
Decision: accept checked by Claude: right company and fiscal year; every point is stated in the passage and answers the question

### 60. av2-E2-025 (E2)
Question: In Dow Inc.'s fiscal 2025 10-K, how does the company describe the cybersecurity risks it faces from evolving threats and AI, and what consequences could result from cyberattacks or security breaches?
Passage:
> [0001751788-26-000018#1A#0013]
> If the manufacturing operations, supply chains, sales and marketing activities, investments in emerging companies and joint venture operations are not reliable and/or the implementation of the Company's projects is not successful, it could adversely affect the Company’s financial condition, cash flows and results of operations.
> Cybersecurity Threat: Disruption of the Company's information technology, data security, and other operating or third-party systems, including disruption of the ability to safely and reliably operate the Company's facilities; the risk of loss of the Company’s proprietary information including trade secrets, know-how or other sensitive business information; and the risk of loss or security of the private data of the Company, its customers and its employees could negatively impact the Company’s business strategy, results of operations, financial condition and reputation.
> The Company relies on various information systems, including information systems operated by third-parties and which may also include embedded artificial intelligence ("AI"), to support safe, efficient and reliable business and operating processes and activities and to safeguard its proprietary information assets, including trade secrets, know-how and other sensitive, business critical information. These systems are critical to the Company's process to accurately report financial results for management and external reporting purposes and to ensure compliance with financial reporting, legal and tax requirements in the United States and around the world. These systems may also be used to collect and process sensitive customer and personal employee data the Company may be legally required to store, process and protect in accordance with complex country- and territory-specific laws that continue to evolve, violations of which could result in significant criminal or civil sanctions, investigations, or enforcement actions.
> [0001751788-26-000018#1A#0014]
> Increased global cybersecurity vulnerabilities, threats and targeted cyberattacks, which are becoming more sophisticated as attackers increase their utilization of developing techniques and tools, including AI, continue to pose risks to the Company’s products, systems and networks, and the confidentiality, availability and integrity of the Company’s data, and may surpass the Company's current safeguards. These vulnerabilities also expose the Company’s customers, suppliers and third-party service providers to loss. In addition, the Company is exposed to similar risks resulting from cyberattacks that are experienced by its suppliers and other vendors. As a result, cyberattacks, internal and external security breaches, and attacks and security breaches of third-party systems could disrupt the Company's operations, compromise Dow’s proprietary and confidential, business critical information, jeopardize the Company's ability to safeguard and maintain accurate data, including personal data, and harm the Company's reputation which could result in litigation, enforcement actions, including fines, penalties and disruption of the Company's right to operate in certain jurisdictions, and significant remediation costs. Additionally, the Company’s use of AI software may create additional risks related to the unintentional disclosure of proprietary, confidential, personal or otherwise sensitive information.
> While the Company has been the target of cyberattacks, including phishing, social engineering, industrial espionage and other malicious attacks, and has determined that certain of these attacks have resulted in and could continue to result in unauthorized third parties gaining access to the Company's information systems and certain confidential business information, the Company has a comprehensive cybersecurity program that is continuously reviewed, maintained and upgraded and, to date, these attacks have not materially impacted the Company.
Gold points:
- Attacks are growing more sophisticated, with attackers using AI and developing tools that may surpass safeguards
- Supplier, vendor and third-party system breaches also expose the company to risk
- Consequences include operational disruption, compromised proprietary data, reputational harm, litigation, fines, and remediation costs
- Company's own AI use may cause unintentional disclosure of sensitive information
Draft note: usable=True; The second chunk alone covers the threat landscape and consequences; the first chunk only introduces reliance on systems.
Decision: accept checked by Claude: right company and fiscal year; every point is stated in the passage and answers the question

