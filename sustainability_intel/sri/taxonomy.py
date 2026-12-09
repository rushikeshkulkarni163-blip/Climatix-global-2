"""Climactix disclosure taxonomy.

Every indicator belongs to one of the eight scoring dimensions and declares:

* ``kind``      quant   — expects a reported figure (value + unit) to earn full credit
                qual    — a substantive narrative/policy disclosure earns full credit
                target  — credit scales with specificity (year, % reduction, baseline)
* ``patterns``  case-insensitive regexes; a hit on a content page is evidence
* ``weight``    relative weight inside its dimension
* ``recommendation`` text used when the indicator is missing or partial

Sector modules are *not* part of the cross-sector score; they feed the sector
benchmarking engine (materiality coverage) only, so that companies in different
industries are scored on one comparable basis.
"""
from __future__ import annotations

DIMENSIONS = [
    # id, name, weight (brief §4)
    ("environmental", "Environmental Disclosure", 0.20),
    ("climate_risk", "Climate Risk & Resilience", 0.20),
    ("social", "Social Performance Disclosure", 0.10),
    ("governance", "Governance & Accountability", 0.15),
    ("supply_chain", "Supply Chain Transparency", 0.10),
    ("decarbonisation", "Decarbonization Strategy", 0.10),
    ("assurance", "Assurance & Data Credibility", 0.10),
    ("frameworks", "Regulatory & Framework Alignment", 0.05),
]
DIM_NAME = {d: n for d, n, _ in DIMENSIONS}
DIM_WEIGHT = {d: w for d, _, w in DIMENSIONS}

# Unit vocabularies used by the quantitative extractor.
U_GHG = r"(?:t\s?CO2e?|tCO₂e?|tonnes?\s+(?:of\s+)?CO2e?|tonnes?\s+CO₂e?|metric\s+tonnes?\s+(?:of\s+)?CO2e?|MT\s?CO2e?|Mt\s?CO2e?|kt\s?CO2e?|ktCO2e?|million\s+t(?:onnes)?\s?CO2e?|CO2e?|CO₂e?|GHG)"
U_ENERGY = r"(?:GJ|TJ|PJ|MWh|GWh|TWh|kWh|gigajoules?|terajoules?|megawatt[- ]hours?)"
U_WATER = r"(?:m3|m³|cubic\s+met(?:re|er)s?|KL|kilo\s?lit(?:re|er)s?|ML|mega\s?lit(?:re|er)s?|megalit(?:re|er)s?|million\s+m3|million\s+m³|Mm3|Mm³)"
U_WASTE = r"(?:tonnes?|MT|metric\s+tonnes?|kt|t\b)"
U_PCT = r"%"

IND = []


def ind(key, dim, label, kind, patterns, weight=1.0, recommendation="", units=None, value_label=None,
        context=None):
    IND.append(dict(key=key, dimension=dim, label=label, kind=kind, patterns=patterns, weight=weight,
                    recommendation=recommendation, units=units, value_label=value_label, context=context))


# ── Environmental disclosure ────────────────────────────────────────────────
ind("scope1", "environmental", "Scope 1 GHG emissions", "quant",
    [r"scope\s*1\b(?!\s*(?:and|&|\+|,)\s*(?:scope\s*)?2)", r"direct\s+(?:\(scope\s*1\)\s+)?GHG\s+emissions"],
    2.0, "Disclose absolute Scope 1 emissions in tCO2e with prior-year comparatives and the consolidation approach.",
    units=U_GHG, value_label=r"(?:gross\s+)?scope\s*1\b(?!\s*(?:and|&|\+|,)\s*(?:scope\s*)?2)(?:\s+(?:ghg|greenhouse\s+gas)?\s*emissions)?")
ind("scope2", "environmental", "Scope 2 GHG emissions", "quant",
    [r"(?<!1\s)(?<!1\sand\s)(?<!1\s&\s)(?<!1\+)scope\s*2\b", r"energy\s+indirect\s+(?:\(scope\s*2\)\s+)?GHG"],
    2.0, "Disclose Scope 2 emissions on both location- and market-based methods.",
    units=U_GHG, value_label=r"(?:gross\s+)?(?:(?:location|market)[- ]based\s+)?scope\s*2\b(?:\s+(?:ghg\s+)?emissions)?(?:\s*\((?:location|market)[- ]based\))?")
ind("scope3", "environmental", "Scope 3 GHG emissions", "quant",
    [r"scope\s*3\b", r"other\s+indirect\s+(?:\(scope\s*3\)\s+)?GHG"],
    2.0, "Disclose Scope 3 emissions by category with the share of total footprint and data-quality notes.",
    units=U_GHG, value_label=r"(?:total\s+)?(?:gross\s+)?scope\s*3\b(?:\s+(?:ghg\s+)?emissions)?(?!\s*(?:category|cat\.?)\s*\d)")
ind("total_ghg", "environmental", "Total GHG emissions", "quant",
    [r"total\s+(?:gross\s+)?(?:GHG|greenhouse\s+gas|carbon)\s+emissions", r"total\s+emissions\s*\(scope"],
    1.0, "Report total GHG emissions and the scopes included in the total.",
    units=U_GHG, value_label=r"total\s+(?:gross\s+)?(?:ghg|greenhouse\s+gas)\s+emissions")
ind("ghg_intensity", "environmental", "Emissions intensity", "quant",
    [r"(?:GHG|emissions?|carbon)\s+intensity", r"tCO2e?\s*(?:/|per)\s*(?:tonne|unit|employee|crore|million|revenue|\$|€|₹|MWh|TEU|passenger|km)"],
    1.0, "Publish an emissions-intensity metric normalised to output or revenue, with its denominator.")
ind("energy", "environmental", "Energy consumption", "quant",
    [r"total\s+energy\s+consumption", r"energy\s+consum(?:ed|ption)", r"energy\s+use"],
    1.5, "Disclose total energy consumption (GJ/MWh) split by renewable and non-renewable sources.",
    units=U_ENERGY, value_label=r"total\s+energy\s+consum(?:ed|ption)(?:\s+within\s+the\s+organi[sz]ation)?")
ind("renewable_share", "environmental", "Renewable energy share", "quant",
    [r"renewable\s+(?:energy|electricity)\s+(?:share|consumption|percentage|sourced|use)", r"%\s+(?:of\s+)?(?:renewable|green)\s+(?:energy|electricity|power)",
     r"(?:share|percentage|proportion)\s+of\s+renewable"],
    1.0, "State the percentage of energy/electricity from renewable sources and the instruments used (PPAs, RECs, on-site).",
    units=U_PCT)
ind("water_withdrawal", "environmental", "Water withdrawal", "quant",
    [r"(?:total\s+)?water\s+withdraw(?:al|n)", r"freshwater\s+withdraw"],
    1.0, "Disclose water withdrawal by source (m³ or ML), including from water-stressed areas.",
    units=U_WATER, value_label=r"total\s+(?:volume\s+of\s+)?water\s+withdraw(?:al|n)")
ind("water_consumption", "environmental", "Water consumption", "quant",
    [r"(?:total\s+)?water\s+consum(?:ption|ed)"],
    1.0, "Disclose water consumption (withdrawal minus discharge) and intensity.",
    units=U_WATER, value_label=r"total\s+(?:volume\s+of\s+)?water\s+consum(?:ption|ed)")
ind("waste_generated", "environmental", "Waste generated", "quant",
    [r"(?:total\s+)?waste\s+generat(?:ed|ion)", r"total\s+(?:amount\s+of\s+)?waste"],
    1.0, "Disclose total waste generated by type (hazardous / non-hazardous) in tonnes.",
    units=U_WASTE, value_label=r"total\s+waste(?:\s+generated)?(?:\s*\(?in\s+metric\s+tonnes\)?)?")
ind("waste_recycled", "environmental", "Waste recycled / diverted", "quant",
    [r"waste\s+(?:recycled|diverted|recovered)", r"(?:recycl|recover)(?:ed|ing)\s+(?:or\s+re-?used\s+)?waste", r"diverted\s+from\s+(?:disposal|landfill)"],
    0.75, "Report the share of waste recycled, re-used or diverted from landfill.")
ind("biodiversity", "environmental", "Biodiversity impacts", "qual",
    [r"biodiversity", r"nature[- ]related", r"protected\s+areas", r"ecosystems?\s+(?:impact|restoration)"],
    0.75, "Assess and disclose biodiversity impacts and dependencies (e.g. TNFD LEAP), including sites near protected areas.")
ind("historical_data", "environmental", "Multi-year comparatives", "derived", [], 0.75,
    "Present at least three years of environmental data to allow trend assessment.")

# ── Climate risk & resilience ───────────────────────────────────────────────
ind("physical_risk", "climate_risk", "Physical climate risk assessment", "qual",
    [r"physical\s+(?:climate\s+)?risks?", r"acute\s+(?:and|&)\s+chronic", r"(?:flood|heat\s*wave|cyclone|wildfire|sea[- ]level|drought|water\s+stress)\w*\s+(?:risk|exposure|hazard)"],
    2.0, "Identify acute and chronic physical hazards by asset/location with exposure and potential financial impact.")
ind("transition_risk", "climate_risk", "Transition risk assessment", "qual",
    [r"transition\s+risks?", r"(?:policy|regulatory|legal|technology|market|reputation(?:al)?)\s+risks?.{0,60}(?:climate|carbon|low[- ]carbon)",
     r"carbon\s+(?:tax|pric\w+)\s+risk"],
    2.0, "Assess policy, technology, market and reputational transition risks over defined time horizons.")
ind("scenario_analysis", "climate_risk", "Climate scenario analysis", "qual",
    [r"scenario\s+analys[ie]s", r"\bNGFS\b", r"\bRCP\s?\d", r"\bSSP\s?\d", r"IEA\s+(?:NZE|STEPS|APS|SDS|net\s+zero)",
     r"1\.5\s?°?\s?C\s+scenario", r"(?:2|3|4)\s?°\s?C\s+scenario", r"climate\s+scenarios?"],
    2.0, "Run climate scenario analysis across at least two pathways (e.g. NGFS Net Zero 2050 and Current Policies) and disclose outcomes.")
ind("financial_impact", "climate_risk", "Quantified financial impact", "qual",
    [r"financial\s+(?:impact|effects?|implications?)\s+(?:of|from)\s+(?:climate|physical|transition)",
     r"(?:climate|physical|transition)[- ]related\s+(?:financial\s+)?(?:impacts?|effects?)\s+on\s+(?:revenue|earnings|EBITDA|assets|financial)",
     r"(?:revenue|value|EBITDA|earnings|assets)\s+at\s+risk", r"anticipated\s+financial\s+effects"],
    1.5, "Quantify the financial effect of material climate risks (revenue, EBITDA, asset values) under each scenario.")
ind("climate_governance", "climate_risk", "Board oversight of climate", "qual",
    [r"board.{0,80}(?:oversight|oversees|responsib\w+).{0,80}climate", r"climate.{0,80}(?:oversight|overseen)\s+by\s+the\s+board",
     r"(?:sustainability|ESG|CSR|risk)\s+committee.{0,120}climate", r"climate\s+(?:risk\s+)?governance", r"governance\s+of\s+climate",
     r"(?:board|directors).{0,100}(?:climate|ESG|sustainab)\w*.{0,60}(?:oversight|oversee|review|monitor)"],
    1.5, "Describe board and management responsibility for climate-related risks and how often the board reviews them.")
ind("risk_integration", "climate_risk", "Climate risk in enterprise risk management", "qual",
    [r"(?:enterprise|integrated)\s+risk\s+management.{0,150}climate", r"climate.{0,150}(?:enterprise|integrated)\s+risk\s+management",
     r"climate\s+(?:change\s+)?(?:is\s+)?(?:a\s+)?(?:principal|emerging|material)\s+risk"],
    1.0, "Explain how climate risks are identified, assessed and integrated into enterprise risk management.")
ind("climate_opportunities", "climate_risk", "Climate-related opportunities", "qual",
    [r"climate[- ]related\s+opportunit", r"low[- ]carbon\s+(?:products|solutions|opportunit|revenue)", r"opportunit\w+\s+(?:from|arising\s+from)\s+(?:the\s+)?(?:energy\s+)?transition"],
    1.0, "Disclose climate-related opportunities with revenue or capex attributable to them.")
ind("adaptation", "climate_risk", "Adaptation and resilience measures", "qual",
    [r"(?:climate\s+)?adaptation\s+(?:measures|plan|strateg|actions?)", r"climate\s+resilien(?:ce|t)", r"business\s+continuity.{0,80}(?:climate|extreme\s+weather)"],
    1.0, "Set out adaptation measures for high-exposure sites and their cost.")
ind("time_horizons", "climate_risk", "Defined risk time horizons", "qual",
    [r"(?:short|medium|long)[- ]term\s*(?:\(|:|-|–)\s*\d", r"time\s+horizons?"], 0.5,
    "Define short-, medium- and long-term horizons used in climate risk assessment.")

# ── Social ──────────────────────────────────────────────────────────────────
ind("gender_workforce", "social", "Gender representation (workforce)", "quant",
    [r"(?:women|female)\s+(?:in\s+(?:the\s+)?(?:total\s+)?workforce|employees|representation|as\s+a\s+(?:%|percentage))", r"gender\s+(?:diversity|ratio|balance|representation)", r"%\s+(?:of\s+)?(?:women|female)"],
    1.0, "Report gender representation across the workforce and in management with year-on-year comparison.", units=U_PCT)
ind("safety", "social", "Fatalities and recordable injuries", "quant",
    [r"fatalit(?:y|ies)", r"recordable\s+(?:work[- ]related\s+)?injur", r"\bTRIFR\b|\bTRIR\b", r"high[- ]consequence\s+(?:work[- ]related\s+)?injur"],
    1.0, "Disclose fatalities and recordable injuries for employees and contractors.")
ind("ltifr", "social", "Lost Time Injury Frequency Rate", "quant",
    [r"\bLTIFR\b", r"lost[- ]time\s+injury\s+frequency", r"\bLTIR\b", r"lost\s+time\s+injur(?:y|ies)"],
    1.0, "Report LTIFR (per million or 200,000 hours worked) for employees and contractors.")
ind("turnover", "social", "Employee turnover", "quant",
    [r"(?:employee|staff|voluntary)\s+(?:turnover|attrition)", r"turnover\s+rate", r"attrition\s+rate"],
    0.75, "Disclose employee turnover/attrition rates by gender and age group.")
ind("training", "social", "Training hours", "quant",
    [r"(?:average\s+)?(?:hours|training\s+hours)\s+(?:of\s+training\s+)?per\s+(?:employee|FTE)", r"training\s+hours", r"hours\s+of\s+training"],
    0.75, "Report average training hours per employee and training spend.")
ind("human_rights", "social", "Human rights due diligence", "qual",
    [r"human\s+rights\s+(?:due\s+diligence|policy|impact\s+assessment|risk)", r"UN\s+Guiding\s+Principles"],
    1.0, "Describe human-rights due diligence, salient issues identified and remediation.")
ind("community", "social", "Community investment", "quant",
    [r"community\s+investment", r"CSR\s+(?:spend|expenditure|obligation)", r"(?:social|community)\s+(?:spend|contribution)", r"amount\s+spent\s+(?:on|towards)\s+CSR"],
    0.75, "Quantify community investment and its outcomes.")
ind("pay_equity", "social", "Pay equity / gender pay gap", "qual",
    [r"(?:gender\s+)?pay\s+(?:gap|equity|parity)", r"equal\s+(?:pay|remuneration)", r"remuneration\s+ratio"],
    0.5, "Disclose the gender pay gap and remuneration ratios.")

# ── Governance ──────────────────────────────────────────────────────────────
ind("board_independence", "governance", "Board independence", "quant",
    [r"independent\s+(?:non[- ]executive\s+)?directors?", r"board\s+independence", r"independence\s+of\s+the\s+board"],
    1.0, "Disclose the share of independent directors and the independence criteria applied.")
ind("board_diversity", "governance", "Board diversity", "quant",
    [r"(?:women|female|gender)\s+(?:on|in)\s+(?:the\s+)?board", r"board\s+(?:gender\s+)?diversity", r"(?:women|female)\s+directors?"],
    0.75, "Report board gender and skills diversity.")
ind("esg_committee", "governance", "Board-level sustainability committee", "qual",
    [r"(?:sustainability|ESG|CSR|corporate\s+social\s+responsibility|responsib\w+|climate)\s+(?:and\s+\w+\s+)?committee", r"committee\s+on\s+sustainab",
     r"committee.{0,100}(?:oversee|oversight|responsib\w+\s+for).{0,80}(?:ESG|sustainab|climate|environmental,?\s+social)"],
    1.0, "Establish a board committee with explicit sustainability/climate mandate and disclose its meetings.")
ind("esg_remuneration", "governance", "ESG-linked executive remuneration", "qual",
    [r"(?:remuneration|compensation|incentive|bonus|LTIP|variable\s+pay).{0,120}(?:ESG|sustainability|climate|emissions|decarboni[sz])",
     r"(?:ESG|sustainability|climate)\s+(?:targets?|metrics|KPIs?).{0,80}(?:remuneration|compensation|incentive|variable\s+pay)"],
    1.0, "Link executive variable pay to quantified ESG/climate KPIs and disclose the weighting.")
ind("ethics", "governance", "Business ethics / code of conduct", "qual",
    [r"code\s+of\s+(?:business\s+)?(?:conduct|ethics)", r"business\s+ethics", r"ethical\s+(?:conduct|business)"],
    0.75, "Publish the code of conduct and report breaches and training coverage.")
ind("anti_corruption", "governance", "Anti-corruption and bribery", "qual",
    [r"anti[- ]?(?:corruption|bribery)", r"bribery", r"corrupt(?:ion)?\s+(?:cases|incidents|risk)"],
    0.75, "Report anti-corruption policies, risk assessments and confirmed incidents.")
ind("whistleblower", "governance", "Whistleblower mechanism", "qual",
    [r"whistle[- ]?blow", r"speak[- ]up", r"vigil\s+mechanism", r"grievance\s+(?:mechanism|redressal)"],
    0.75, "Describe whistleblowing channels, protection and case statistics.")
ind("esg_oversight", "governance", "Management-level ESG oversight", "qual",
    [r"chief\s+sustainability\s+officer", r"sustainability\s+(?:council|steering|leadership|function|team)", r"ESG\s+(?:council|steering|apex|working\s+group|function)", r"head\s+of\s+sustainab"],
    0.75, "Describe management accountability (CSO, ESG council) and reporting lines to the board.")
ind("risk_management", "governance", "Enterprise risk management framework", "qual",
    [r"(?:enterprise|integrated)\s+risk\s+management", r"risk\s+management\s+(?:framework|policy|committee)", r"principal\s+risks"],
    0.75, "Describe the enterprise risk management framework and the risk committee's role.")
ind("materiality", "governance", "Materiality assessment", "qual",
    [r"(?:double\s+)?materiality\s+(?:assessment|analysis|matrix)", r"material\s+(?:topics|issues)"],
    0.75, "Publish the (double) materiality assessment, its method and stakeholder input.")

# ── Supply chain ────────────────────────────────────────────────────────────
ind("supplier_assessment", "supply_chain", "Supplier ESG assessments", "qual",
    [r"suppliers?\s+(?:were\s+)?(?:assessed|screened|audited|evaluated)", r"supplier\s+(?:ESG\s+)?(?:assessments?|audits?|screening|evaluations?)", r"EcoVadis", r"(?:value\s+chain\s+partners|suppliers).{0,60}assess(?:ed|ments?).{0,60}(?:environment|social|ESG|sustainab)"],
    1.5, "Report the share of suppliers (by spend) assessed on ESG criteria and findings.")
ind("scope3_supplier", "supply_chain", "Supplier engagement on Scope 3", "qual",
    [r"supplier\s+engagement", r"suppliers?.{0,80}(?:science[- ]based\s+targets?|emission\s+reduction\s+targets?)", r"(?:purchased\s+goods|category\s+1).{0,100}suppliers?",
     r"%\s+of\s+(?:our\s+)?suppliers?\s+by\s+(?:spend|emissions)"],
    1.5, "Disclose the share of Scope 3 covered by supplier-specific data and supplier targets.")
ind("traceability", "supply_chain", "Supply chain traceability", "qual",
    [r"traceab(?:le|ility)", r"(?:supply\s+chain|sourcing)\s+(?:mapping|transparency|visibility)", r"deforestation[- ]free"],
    1.0, "Map tier-1 and critical tier-n suppliers and report traceability coverage.")
ind("sustainable_procurement", "supply_chain", "Sustainable procurement policy", "qual",
    [r"(?:sustainable|responsible|green)\s+(?:procurement|sourcing|purchasing)", r"procurement\s+polic"],
    1.0, "Adopt and publish a sustainable procurement policy with measurable criteria.")
ind("supplier_decarb", "supply_chain", "Supplier emissions-reduction programme", "qual",
    [r"supplier\s+(?:decarboni[sz]ation|climate\s+programme|emissions?\s+reduction)", r"suppliers?.{0,60}(?:decarboni[sz]|reduce\s+(?:their\s+)?emissions|renewable)"],
    1.0, "Run a supplier decarbonisation programme and report supplier emissions reductions.")
ind("supply_labour", "supply_chain", "Supply-chain labour practices", "qual",
    [r"(?:forced|child|bonded)\s+labou?r", r"modern\s+slavery", r"labou?r\s+(?:rights|standards|practices)\s+(?:in|across)\s+(?:the\s+|our\s+)?(?:supply|value)\s+chain"],
    1.0, "Disclose supply-chain labour risk assessments (forced/child labour) and remediation.")
ind("supplier_code", "supply_chain", "Supplier code of conduct", "qual",
    [r"supplier\s+code\s+of\s+conduct", r"(?:supplier|vendor)\s+(?:code|principles|standards|guidelines)", r"business\s+partner\s+code"],
    0.75, "Publish a supplier code covering environment, labour and ethics, and its coverage.")

# ── Decarbonisation strategy ────────────────────────────────────────────────
ind("net_zero", "decarbonisation", "Net-zero target", "target",
    [r"net[- ]zero", r"carbon[- ]neutral(?:ity)?", r"climate[- ]neutral"],
    2.0, "Set a net-zero target covering Scopes 1–3 with a target year and a residual-emissions approach.")
ind("interim_target", "decarbonisation", "Interim emission-reduction target", "target",
    [r"reduc\w+.{0,60}\d{1,3}\s?%.{0,80}(?:by|in)\s+(?:FY\s?)?20[23]\d", r"\d{1,3}\s?%\s+(?:absolute\s+)?reduction.{0,80}(?:by|in)\s+(?:FY\s?)?20[23]\d",
     r"(?:2030|2035)\s+targets?"],
    2.0, "Set interim (2030) absolute reduction targets with a stated base year for each scope.")
ind("sbti", "decarbonisation", "Science-based targets", "qual",
    [r"science[- ]based\s+targets?", r"\bSBTi\b"], 1.0,
    "Seek SBTi validation of near-term and net-zero targets.")
ind("transition_plan", "decarbonisation", "Transition plan / decarbonisation roadmap", "qual",
    [r"(?:climate\s+)?transition\s+plan", r"decarboni[sz]ation\s+(?:roadmap|pathway|plan|strategy|levers)", r"net[- ]zero\s+(?:roadmap|pathway|plan|strategy)"],
    1.5, "Publish a transition plan with levers, milestones, capex and dependencies.")
ind("carbon_price", "decarbonisation", "Internal carbon pricing", "qual",
    [r"internal\s+carbon\s+pric", r"shadow\s+(?:carbon\s+)?price", r"carbon\s+price\s+of\s+(?:US\$|USD|\$|€|EUR|₹|INR)"],
    1.0, "Apply an internal carbon price in capital allocation and disclose its level.")
ind("climate_capex", "decarbonisation", "Climate-related CAPEX", "qual",
    [r"(?:taxonomy[- ]aligned|green|low[- ]carbon|decarboni[sz]ation|climate|transition)\s+(?:capex|capital\s+expenditure|investments?)",
     r"capex.{0,60}(?:decarboni[sz]|renewable|low[- ]carbon|taxonomy)"],
    1.0, "Disclose climate-related capex and the share of capex aligned with the transition plan.")
ind("green_finance", "decarbonisation", "Green / sustainable finance", "qual",
    [r"green\s+(?:bonds?|loans?|deposits?|financing|finance)", r"sustainab\w+[- ]linked\s+(?:bonds?|loans?|financ)", r"sustainable\s+finance", r"social\s+bonds?"],
    1.0, "Disclose green/sustainable finance raised or provided and use-of-proceeds reporting.")
ind("renewable_target", "decarbonisation", "Renewable energy target", "target",
    [r"\bRE100\b", r"\d{1,3}\s?%\s+renewable.{0,60}(?:by|in)\s+(?:FY\s?)?20[23]\d", r"renewable\s+(?:energy|electricity)\s+target"],
    0.75, "Set a dated renewable electricity target (e.g. RE100).")

# ── Assurance & data credibility ────────────────────────────────────────────
ind("external_assurance", "assurance", "Independent external assurance", "qual",
    [r"independent\s+(?:limited\s+|reasonable\s+)?assurance", r"assurance\s+(?:statement|report|engagement|provider)", r"ISAE\s?3000", r"ISAE\s?3410", r"AA1000"],
    2.0, "Obtain independent assurance (ISAE 3000/3410) over sustainability data and publish the statement.")
ind("assurance_level", "assurance", "Assurance level (reasonable vs limited)", "derived", [], 1.5,
    "Move key metrics (GHG, safety) from limited to reasonable assurance.")
ind("assurance_provider", "assurance", "Named assurance provider", "derived", [], 0.75,
    "Name the assurance provider and the standard applied.")
ind("ghg_assured", "assurance", "GHG data within assurance scope", "qual",
    [r"assur\w+.{0,200}(?:scope\s*1|GHG|greenhouse\s+gas|emissions)", r"(?:scope\s*1|GHG|greenhouse\s+gas)\s+.{0,120}(?:were|was|have\s+been)\s+(?:independently\s+)?(?:assured|verified)"],
    1.5, "Include Scope 1, 2 and material Scope 3 emissions in the assurance scope.")
ind("methodology", "assurance", "Calculation methodology disclosed", "qual",
    [r"GHG\s+Protocol", r"emission\s+factors?", r"calculation\s+methodolog", r"ISO\s?14064"], 1.0,
    "Disclose GHG calculation methodology, emission-factor sources and estimation share.")
ind("boundary", "assurance", "Reporting boundary / consolidation approach", "qual",
    [r"(?:operational|financial)\s+control\s+approach", r"equity\s+share\s+approach", r"reporting\s+boundary", r"(?:scope|boundary)\s+of\s+(?:the\s+)?report(?:ing)?", r"organi[sz]ational\s+boundar"],
    1.0, "State the reporting boundary and consolidation approach (operational/financial control or equity share).")
ind("restatement", "assurance", "Restatements / recalculations disclosed", "qual",
    [r"restat(?:ed|ement)", r"recalculat(?:ed|ion)\s+(?:of\s+)?(?:the\s+)?base[- ]?year", r"base[- ]year\s+recalculat"], 0.5,
    "Disclose restatements and base-year recalculation policy.")
ind("data_recency", "assurance", "Data recency", "derived", [], 0.75,
    "Publish sustainability data within six months of financial year-end.")

# ── Regulatory & framework alignment ────────────────────────────────────────
FRAMEWORKS = [
    # key, label, patterns, points
    ("GRI", "GRI Standards", [r"\bGRI\s+(?:Standards|content\s+index|\d{3})", r"Global\s+Reporting\s+Initiative"], 15),
    ("SASB", "SASB Standards", [r"\bSASB\b"], 10),
    ("TCFD", "TCFD", [r"\bTCFD\b", r"Task\s?force\s+on\s+Climate[- ]related\s+Financial"], 15),
    ("ISSB", "IFRS S1/S2 (ISSB)", [r"IFRS\s+S[12]\b", r"\bISSB\b"], 15),
    ("ESRS", "ESRS / CSRD", [r"\bESRS\b", r"\bCSRD\b", r"Corporate\s+Sustainability\s+Reporting\s+Directive"], 20),
    ("BRSR", "SEBI BRSR", [r"\bBRSR\b", r"Business\s+Responsibility\s+(?:and|&)\s+Sustainability\s+Report"], 20),
    ("CDP", "CDP", [r"\bCDP\b(?!\s*\d)"], 5),
    ("TNFD", "TNFD", [r"\bTNFD\b"], 5),
    ("EU_TAXONOMY", "EU Taxonomy", [r"EU\s+Taxonomy", r"taxonomy[- ]aligned"], 5),
    ("SDG", "UN SDGs", [r"Sustainable\s+Development\s+Goals", r"\bSDGs?\b"], 2),
    ("UNGC", "UN Global Compact", [r"UN\s+Global\s+Compact", r"United\s+Nations\s+Global\s+Compact"], 2),
    ("PCAF", "PCAF", [r"\bPCAF\b", r"Partnership\s+for\s+Carbon\s+Accounting"], 3),
    ("GHG_PROTOCOL", "GHG Protocol", [r"GHG\s+Protocol", r"Greenhouse\s+Gas\s+Protocol"], 3),
    ("IR", "Integrated Reporting <IR>", [r"<IR>", r"Integrated\s+Reporting\s+Framework", r"International\s+<?IR>?\s+Framework"], 2),
]

ASSURANCE_PROVIDERS = [
    ("EY", r"\bErnst\s*&\s*Young\b|\bEY\b(?=.{0,80}assur)"), ("KPMG", r"\bKPMG\b"), ("Deloitte", r"\bDeloitte\b"),
    ("PwC", r"PricewaterhouseCoopers|\bPwC\b"), ("BSR & Co. (KPMG India)", r"B\s?S\s?R\s+&\s+Co"),
    ("DNV", r"\bDNV\b"), ("Bureau Veritas", r"Bureau\s+Veritas"), ("SGS", r"\bSGS\b"), ("TÜV", r"T[ÜU]V\s+(?:SÜD|SUD|India|Nord|Rheinland)"),
    ("LRQA", r"\bLRQA\b|Lloyd'?s\s+Register"), ("Grant Thornton", r"Grant\s+Thornton"), ("ERM CVS", r"\bERM\s+CVS\b|ERM\s+Certification"),
    ("Apex Companies", r"Apex\s+Companies"), ("Intertek", r"\bIntertek\b"), ("Mazars / Forvis Mazars", r"\bMazars\b"),
    ("BDO", r"\bBDO\b"), ("Price Waterhouse & Co (PwC India)", r"Price\s+Waterhouse\s+&\s+Co"),
]

# ── Sector modules (benchmarking only) ──────────────────────────────────────
SECTOR_MODULES = {
    "Banking & Financial Services": [
        ("financed_emissions", "Financed emissions", [r"financed\s+emissions", r"portfolio\s+emissions", r"insured\s+emissions", r"facilitated\s+emissions"]),
        ("scope3_cat15", "Scope 3 Category 15 (investments)", [r"category\s*15", r"cat\.?\s*15"]),
        ("pcaf", "PCAF methodology", [r"\bPCAF\b", r"Partnership\s+for\s+Carbon\s+Accounting"]),
        ("green_lending", "Green / sustainable lending volume", [r"(?:green|sustainable)\s+(?:lending|loans?|finance|financing)\s+(?:portfolio|book|volume|of|mobili[sz]ed)", r"sustainable\s+finance\s+(?:target|commitment)"]),
        ("stress_test", "Climate stress testing", [r"climate\s+(?:risk\s+)?stress[- ]test", r"stress\s+test\w*.{0,60}climate"]),
        ("portfolio_exposure", "Carbon-intensive sector exposure", [r"(?:exposure|lending)\s+to\s+(?:carbon[- ]intensive|fossil|coal|oil\s+and\s+gas)", r"(?:coal|thermal\s+coal|fossil\s+fuel)\s+(?:policy|exposure|phase[- ]out|exclusion)"]),
        ("alliances", "Net-zero alliance membership", [r"\bNZBA\b", r"Net[- ]Zero\s+Banking\s+Alliance", r"Net[- ]Zero\s+Asset\s+Owner", r"\bNZAM\b", r"\bGFANZ\b", r"Net[- ]Zero\s+Insurance"]),
        ("esg_credit_risk", "ESG in credit / underwriting", [r"(?:ESG|E&S|environmental\s+and\s+social)\s+(?:risk\s+)?(?:in\s+)?(?:credit|lending|underwriting)", r"(?:credit|underwriting)\s+.{0,40}(?:ESG|E&S)\s+(?:risk|assessment|due\s+diligence)"]),
    ],
    "Energy & Power": [
        ("re_capacity", "Renewable capacity (MW/GW)", [r"\d[\d,\.]*\s?(?:GW|MW)\b.{0,60}(?:renewable|solar|wind|hydro)", r"(?:renewable|solar|wind)\s+(?:capacity|installed).{0,60}\d[\d,\.]*\s?(?:GW|MW)"]),
        ("coal_phaseout", "Coal / fossil phase-down plan", [r"coal\s+(?:phase[- ]?out|phase[- ]?down|exit)", r"(?:retire|decommission)\w*.{0,40}(?:coal|thermal)"]),
        ("methane", "Methane emissions / intensity", [r"methane\s+(?:emissions|intensity|leak)", r"\bOGMP\b", r"flaring"]),
        ("generation_intensity", "Generation emission intensity", [r"(?:g|kg|t)\s?CO2e?\s*/\s*(?:k|M)Wh", r"emission\s+intensity.{0,40}(?:generation|kWh|MWh)"]),
        ("transition_capex", "Low-carbon investment share", [r"(?:low[- ]carbon|renewable|transition)\s+(?:capex|investment)s?.{0,60}\d", r"capex.{0,60}(?:renewable|low[- ]carbon)"]),
    ],
    "Manufacturing": [
        ("energy_intensity", "Energy intensity", [r"energy\s+intensity", r"(?:GJ|MWh)\s*/\s*(?:tonne|t\b|unit)"]),
        ("process_emissions", "Process emissions", [r"process\s+emissions", r"clinker", r"calcination", r"blast\s+furnace"]),
        ("renewable_manufacturing", "Renewable energy in operations", [r"renewable\s+(?:energy|electricity|power).{0,60}(?:plants?|operations|sites|manufacturing)", r"(?:waste\s+heat\s+recovery|WHRS|captive\s+(?:solar|renewable))"]),
        ("water_intensity", "Water intensity", [r"water\s+intensity", r"(?:m3|m³|KL)\s*/\s*(?:tonne|t\b|unit|crore)"]),
        ("circularity", "Waste and circularity", [r"circular(?:ity|\s+economy)", r"(?:recycled|secondary)\s+(?:content|material|raw\s+material)", r"zero\s+waste\s+to\s+landfill"]),
        ("ccus", "CCUS / breakthrough technology", [r"\bCCUS?\b", r"carbon\s+capture", r"green\s+hydrogen", r"\bH2\b.{0,30}(?:DRI|direct\s+reduc)"]),
    ],
    "Transportation & Logistics": [
        ("fleet_emissions", "Fleet / operational emissions", [r"fleet\s+emissions", r"(?:vessel|aircraft|vehicle)\s+emissions", r"jet\s+fuel\s+emissions"]),
        ("cii_eexi", "IMO CII / EEXI / AER", [r"\bCII\b", r"\bEEXI\b", r"Carbon\s+Intensity\s+Indicator", r"\bAER\b", r"Annual\s+Efficiency\s+Ratio"]),
        ("fuel_efficiency", "Fuel efficiency", [r"fuel\s+(?:efficiency|consumption)", r"(?:litres?|g)\s*(?:/|per)\s*(?:100\s*)?(?:RTK|ASK|RPK|TEU|tkm|passenger)"]),
        ("alt_fuels", "Alternative fuels (SAF, methanol, LNG, EV)", [r"sustainable\s+aviation\s+fuel", r"\bSAF\b", r"(?:green|bio|e-)\s?methanol", r"\bLNG\b", r"biofuel", r"electric\s+(?:vehicles?|trucks?|fleet)"]),
        ("imo_corsia", "IMO / CORSIA / EU ETS preparedness", [r"\bIMO\b", r"\bCORSIA\b", r"EU\s+ETS", r"FuelEU"]),
        ("fleet_decarb", "Fleet renewal / decarbonisation plan", [r"fleet\s+(?:renewal|modernisation|modernization|decarboni[sz]ation)", r"dual[- ]fuel", r"newbuild"]),
    ],
    "Technology & Telecommunications": [
        ("dc_efficiency", "Data-centre efficiency (PUE)", [r"\bPUE\b", r"power\s+usage\s+effectiveness"]),
        ("re_electricity", "Renewable electricity", [r"renewable\s+electricity", r"\bRE100\b", r"(?:green|clean)\s+(?:power|electricity)\s+(?:purchase|procure)", r"\bPPAs?\b"]),
        ("scope3_it", "Scope 3 (purchased goods, use of sold products, travel)", [r"business\s+travel", r"employee\s+commut", r"use\s+of\s+sold\s+products", r"purchased\s+goods"]),
        ("water_it", "Water use (cooling / campuses)", [r"water\s+(?:consumption|usage|withdrawal|positive|neutral|replenish)"]),
        ("digital_climate_risk", "Digital infrastructure climate risk", [r"(?:data\s+cent(?:re|er)|network|infrastructure)s?.{0,80}(?:physical\s+risk|flood|heat|extreme\s+weather|climate\s+risk)"]),
        ("e_waste", "E-waste / device circularity", [r"e[- ]waste", r"electronic\s+waste", r"device\s+(?:recycling|refurbish|take[- ]back)"]),
    ],
    "Consumer & Retail": [
        ("packaging", "Packaging and plastics", [r"(?:plastic|packaging)\s+(?:reduction|recycl|reusable|virgin|neutral)", r"(?:recyclable|reusable|compostable)\s+packaging", r"virgin\s+plastic"]),
        ("deforestation", "Deforestation-free commodities", [r"deforestation", r"(?:palm\s+oil|soy|cocoa|cattle|paper|pulp).{0,60}(?:certified|traceab|deforestation)"]),
        ("supplier_labour", "Supplier labour standards", [r"(?:forced|child)\s+labou?r", r"living\s+wage", r"factory\s+(?:audits?|workers?)"]),
        ("food_waste", "Food / product waste", [r"food\s+(?:loss|waste)", r"unsold\s+(?:products|goods)"]),
        ("product_footprint", "Product footprint / sustainable products", [r"(?:product|sustainable)\s+(?:carbon\s+)?footprint", r"(?:sustainable|more\s+sustainable|eco)[- ](?:products|materials|portfolio)"]),
    ],
    "Infrastructure & Real Estate": [
        ("green_buildings", "Green building certification", [r"\bLEED\b", r"\bBREEAM\b", r"\bIGBC\b", r"\bGRIHA\b", r"\bEDGE\b", r"green\s+building\s+certif"]),
        ("embodied_carbon", "Embodied carbon", [r"embodied\s+carbon", r"(?:upfront|whole[- ]life)\s+carbon"]),
        ("building_energy", "Operational energy intensity", [r"energy\s+use\s+intensity", r"\bEUI\b", r"kWh\s*/\s*(?:m2|m²|sq)"]),
        ("site_safety", "Construction site safety", [r"(?:site|construction)\s+safety", r"(?:contractor|worker)\s+fatalit"]),
        ("physical_risk_assets", "Asset-level physical risk", [r"(?:assets?|properties|portfolio|projects?).{0,80}(?:physical\s+(?:climate\s+)?risk|flood\s+risk|climate\s+resilien)"]),
    ],
    "Mining & Metals": [
        ("tailings", "Tailings management (GISTM)", [r"tailings", r"\bGISTM\b"]),
        ("mine_closure", "Mine closure and rehabilitation", [r"(?:mine\s+)?closure\s+(?:plan|provision|liabilit)", r"rehabilitat"]),
        ("biodiversity_mining", "Biodiversity / land disturbance", [r"(?:land|area)\s+(?:disturbed|rehabilitated)", r"no\s+net\s+loss", r"biodiversity\s+(?:management|action)\s+plan"]),
        ("water_mining", "Water stewardship", [r"water\s+(?:stewardship|recycl|re-?use)", r"water[- ]stressed\s+(?:areas|regions|basins)"]),
        ("scope3_steel", "Scope 3 downstream (steelmaking/processing)", [r"(?:steelmaking|processing\s+of\s+sold\s+products|use\s+of\s+sold\s+products)"]),
        ("community_mining", "Indigenous / community relations", [r"indigenous", r"(?:host|local)\s+communit", r"free,?\s+prior\s+and\s+informed\s+consent", r"\bFPIC\b"]),
    ],
    "Pharmaceuticals & Healthcare": [
        ("access_medicine", "Access to medicine / affordability", [r"access\s+to\s+(?:medicines?|healthcare)", r"(?:affordab|equitable\s+access)"]),
        ("amr", "Antimicrobial resistance / API pollution", [r"antimicrobial\s+resistance", r"\bAMR\b", r"(?:API|antibiotic)\s+(?:discharge|manufacturing\s+effluent|pollution)"]),
        ("product_quality", "Product quality and safety", [r"(?:product|patient)\s+safety", r"pharmacovigilance", r"(?:product\s+)?recalls?", r"(?:FDA|USFDA)\s+(?:inspection|warning|observation)"]),
        ("water_pharma", "Water and effluent", [r"effluent", r"zero\s+liquid\s+discharge", r"\bZLD\b", r"wastewater"]),
        ("clinical_ethics", "Clinical trial ethics", [r"clinical\s+trials?.{0,60}(?:ethic|transparen|diversity)", r"bioethics"]),
    ],
    "Agriculture & Food Production": [
        ("deforestation_agri", "Deforestation / land-use change", [r"deforestation", r"land[- ]use\s+change", r"\bFLAG\b"]),
        ("regen_agri", "Regenerative / sustainable agriculture", [r"regenerative\s+agricultur", r"sustainable\s+agricultur", r"soil\s+(?:health|carbon)"]),
        ("traceability_agri", "Sourcing traceability", [r"traceab", r"(?:sourcing|supply)\s+(?:mapping|origin)", r"satellite\s+monitoring"]),
        ("smallholders", "Smallholder / farmer livelihoods", [r"smallholder", r"farmer\s+(?:livelihood|income|training)", r"farmers?\s+(?:reached|supported|trained)"]),
        ("fertiliser_n2o", "Fertiliser / N2O emissions", [r"N2O|nitrous\s+oxide", r"nitrogen\s+use\s+efficiency", r"fertili[sz]er\s+emissions"]),
        ("water_agri", "Agricultural water", [r"(?:irrigation|agricultural)\s+water", r"water\s+(?:stewardship|use\s+efficiency)"]),
    ],
}

SCORE_BANDS = [(85, "AAA"), (75, "AA"), (65, "A"), (55, "BBB"), (45, "BB"), (35, "B"), (0, "CCC")]


def band(score: float | None) -> str | None:
    if score is None:
        return None
    for floor, b in SCORE_BANDS:
        if score >= floor:
            return b
    return "CCC"
