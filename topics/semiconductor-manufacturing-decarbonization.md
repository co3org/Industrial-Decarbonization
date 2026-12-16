# Semiconductor Manufacturing Decarbonization: Process F-Gases, Abatement and Fab Electricity (2026)

Chip fabs are a small but fast-growing industrial emitter with an unusual profile. Their direct emissions come mostly from fluorinated process gases used to etch wafers and clean deposition chambers, some of them thousands of times stronger than CO2, while their indirect emissions come from very large and growing electricity demand. [European Commission, Impact Assessment accompanying the Chips Act 2.0 proposal, SWD(2026) 504 final, Annex 4, pp. 142-144](https://www.parlament.gv.at/dokument/XXVIII/EU/75360/imfname_11625706.pdf) Semiconductor devices made in 2021 had a footprint of about 175 Mt CO2-eq, according to imec. [imec press release (27 Feb 2024)](https://www.imec-int.com/en/press/imec-presents-levers-reduce-co2-equivalent-footprint-lithography-and-etch-advanced-technology)

This page covers where fab emissions come from, the main levers (abatement, gas substitution, process design, clean electricity), industry goals, and what the EU and US rules require. Company figures are labelled as the company's. Calculations made on this page are labelled as such.

## Where the Emissions Come From

- **Scope 1 (direct)**: mainly fluorinated gases. The gases used include trifluoromethane (HFC-23), perfluorocarbons (PFCs), nitrogen trifluoride (NF3) and sulphur hexafluoride (SF6). [European Commission, SWD(2026) 504 final, Annex 4, pp. 142-143](https://www.parlament.gv.at/dokument/XXVIII/EU/75360/imfname_11625706.pdf) In the US reporting rules the sources are plasma etching, chamber cleaning and wafer cleaning that use fluorine-containing gases, chemical vapour deposition and other processes that use N2O, and fluorinated heat transfer fluids. [US EPA, GHGRP Electronics Manufacturing](https://www.epa.gov/ghgreporting/ghgrp-electronics-manufacturing)
- **Scope 2 (purchased electricity)**: electricity is the largest share of energy use in chip-making and the main source of its GHG emissions. More advanced processes use much more: 5 nm logic needs roughly three times as much electricity as 32 nm. Large advanced fabs can draw more than 100 MW continuously, and total energy use in semiconductor manufacturing rose by about 125% between 2015 and 2023, partly because of more abatement equipment. [European Commission, SWD(2026) 504 final, Annex 4, p. 144](https://www.parlament.gv.at/dokument/XXVIII/EU/75360/imfname_11625706.pdf)
- **Where in the process**: imec's virtual-fab model finds that lithography and etch together cause over 40% of the Scope 1 and 2 emissions of an advanced logic node (45% for 3 nm logic wafers in its 2023 analysis). [imec press release (27 Feb 2024)](https://www.imec-int.com/en/press/imec-presents-levers-reduce-co2-equivalent-footprint-lithography-and-etch-advanced-technology); [imec press release (28 Feb 2023)](https://www.imec-int.com/en/press/imecs-virtual-fab-underpins-strategies-reduce-carbon-footprint-lithography-and-etch-process)
- **Value chain**: the SEMI Semiconductor Climate Consortium's second white paper (October 2026, about 250 companies, disclosures through 2023) finds that 75% of value-chain emissions are Scope 3, driven by the electricity used by chips in devices. [SEMI Semiconductor Climate Consortium, Transparency, Ambition, and Collaboration: A 2026 Update (Oct 2026)](https://discover.semi.org/transparency-ambition-and-collaboration-white-paper-oct2026-download-form.html)

### A reported example: US fabs

The US EPA Greenhouse Gas Reporting Program (GHGRP) covers electronics facilities above a reporting threshold, including semiconductors, LEDs, MEMS, LCDs and PV cells. [US EPA, GHGRP Electronics Manufacturing](https://www.epa.gov/ghgreporting/ghgrp-electronics-manufacturing)

| Reported to GHGRP (million t CO2e) | 2011 | 2023 |
|---|---|---|
| Facilities reporting | 56 | 46 |
| Total | 7.0 | 5.5 |
| PFCs | 3.2 | 2.5 |
| SF6 | 0.3 | 0.7 |
| NF3 | 0.6 | 0.5 |
| HFCs | 0.2 | 0.3 |
| N2O | 0.2 | 0.3 |
| CO2 | 1.6 | 0.8 |

Source: [US EPA, GHGRP Electronics Manufacturing (data as of 16 Aug 2024)](https://www.epa.gov/ghgreporting/ghgrp-electronics-manufacturing) On these figures, fluorinated gases (PFCs, SF6, NF3 and HFCs) made up about 4.0 of the 5.5 Mt reported in 2023, or roughly 73%, and PFCs alone about 45% (calculation on this page). These are direct emissions only; fab electricity is not included.

### A European estimate

The Commission's Chips Act 2.0 impact assessment estimates current EU fab emissions at about 0.82-1.03 Mt CO2e in Scope 1 and 4.2-5.4 Mt CO2e in Scope 2 (location-based), from about 12.84 million wafers a year. It puts total emissions from EU chip production in 2021, including Scope 3, at 10.67-13.67 Mt CO2e. [European Commission, SWD(2026) 504 final, Annex 4, pp. 144-145](https://www.parlament.gv.at/dokument/XXVIII/EU/75360/imfname_11625706.pdf) The lower Scope 1 figure is scaled from GlobalFoundries' Dresden fab, which reported 60,831 t Scope 1 and 308,337 t Scope 2 (location-based) for 2023 at a capacity of 950,000 wafers a year: about 0.064 t and 0.325 t CO2e per wafer. [European Commission, SWD(2026) 504 final, Annex 4, p. 145](https://www.parlament.gv.at/dokument/XXVIII/EU/75360/imfname_11625706.pdf) In its business-as-usual scenario to 2035, EU front-end capacity grows from 1.07 million wafer starts a month in 2023 to about 1.69 million, and emissions keep rising with capacity to about 1.3-1.6 Mt CO2e Scope 1 and 7.2-8.5 Mt CO2e Scope 2 (location-based), even as emissions intensity falls by 20-25%. [European Commission, SWD(2026) 504 final, Part 1, pp. 56-57](https://www.parlament.gv.at/dokument/XXVIII/EU/75360/imfname_11625706.pdf)

## Levers

### 1. Abatement of process gases

Point-of-use abatement destroys unreacted fluorinated gases and by-products before they leave the fab. It is the main lever for Scope 1.

- **Industry goal**: the World Semiconductor Council (WSC), the associations of China, Chinese Taipei, Europe, Japan, Korea and the US, has a voluntary goal to reach a "PFC reduction rate" of 85% by 2030, from 82.6% in 2022. Data are collected under the IPCC 2019 guidelines, with the aim of Tier 2c data and AR6 global warming potentials. [WSC, Joint Statement of the 30th meeting (11 June 2026), pp. 1, 5](https://semicon.jeita.or.jp/news/docs/20260611_WSC_Joint_Statement.pdf)
- **Company example**: Samsung says its Regenerative Catalytic System (RCS) was the industry's first large-scale integrated process-gas treatment facility, and that its third-generation catalyst, with PFC treatment efficiency of 97%, was on 25% of applicable systems, with 100% planned by 2026 (company figures). [Samsung Semiconductor, Climate Change](https://semiconductor.samsung.com/sustainability/planet/climate-change/)
- **Trade-off**: abatement uses energy; the Commission notes that more abatement equipment is one reason for rising fab energy use. [European Commission, SWD(2026) 504 final, Annex 4, p. 144](https://www.parlament.gv.at/dokument/XXVIII/EU/75360/imfname_11625706.pdf)

### 2. Substitute gases

Switching to lower-GWP gases is harder than it sounds. Alternatives involve trade-offs between global warming potential and how long a gas stays in the atmosphere: CHF3 has a higher GWP than CF4, for example, but CF4 lasts longer. The Commission expects solutions for cleaning processes in 5-10 years, more than 15 years for dry etching, and 15 to more than 20 years for non-PFAS alternatives in general. [European Commission, SWD(2026) 504 final, Annex 4, pp. 143-144](https://www.parlament.gv.at/dokument/XXVIII/EU/75360/imfname_11625706.pdf)

Samsung reports using a C4F8 alternative ("G1") since 2018, field-testing "G3" from 2025 to replace CF4, and planning a CHF3 alternative ("G2") for 2026 (company statements). [Samsung Semiconductor, Climate Change](https://semiconductor.samsung.com/sustainability/planet/climate-change/)

### 3. Process and design choices

imec's work shows that process engineering can cut emissions before any abatement:

- A High-NA-compatible metal-line etch step with about 6% of the process-gas emissions of the reference process, before abatement. [imec press release (27 Feb 2024)](https://www.imec-int.com/en/press/imec-presents-levers-reduce-co2-equivalent-footprint-lithography-and-etch-advanced-technology)
- Etch process and material-stack optimization improved emissions by over 60% in initial results. [imec, The road to net-zero emissions in IC manufacturing](https://www.imec-int.com/en/articles/road-net-zero-emissions-ic-manufacturing)
- Replacing one low-NA EUV litho-etch-litho-etch via module with a single High-NA EUV exposure cuts emissions by about 30%, despite the scanner's higher power use. [imec press release (27 Feb 2024)](https://www.imec-int.com/en/press/imec-presents-levers-reduce-co2-equivalent-footprint-lithography-and-etch-advanced-technology)
- Cutting EUV dose by 10% saves about 0.4 kg CO2-eq per wafer, about 40 t a month in a large fab. [imec press release (28 Feb 2023)](https://www.imec-int.com/en/press/imecs-virtual-fab-underpins-strategies-reduce-carbon-footprint-lithography-and-etch-process)
- A hydrogen recovery system for EUV lithography at imec's 300 mm cleanroom recovers about 70% of the hydrogen. [imec, The road to net-zero emissions in IC manufacturing](https://www.imec-int.com/en/articles/road-net-zero-emissions-ic-manufacturing)

### 4. Clean electricity

SEMI's consortium puts electricity at about 84% of the industry's decarbonization lever; the remaining 16% is in upstream materials and process gases. Its modelling says a 1.5°C-aligned path would need gross emissions to fall from 2030 and a two-stage carbon-removal ramp to reach net-zero Scope 1 and 2 by 2040, and that faster demand growth, limited clean-power access and slower gas innovation could push emissions above that path. [SEMI Semiconductor Climate Consortium, Transparency, Ambition, and Collaboration: A 2026 Update (Oct 2026)](https://discover.semi.org/transparency-ambition-and-collaboration-white-paper-oct2026-download-form.html)

Company example: TSMC's 2030 goals are to cut Scope 1 and 2 emissions by 31% from 2025 and to source 60% of electricity at all operating sites from renewables, with 100% by 2040 and net zero by 2050. Renewables were 20.1% of its total electricity use in 2025, and it had signed renewable purchase agreements for 7.3 GW (company figures). [TSMC, 2025 Sustainability Report, A Practitioner of Green Power](https://esg.tsmc.com/file/public/e-APractitionerofGreenPower_1.pdf)

## Rules and Reporting

- **EU**: under the F-gas Regulation (EU) 2024/573 the semiconductor sector is prohibited from intentionally emitting F-gases and must take technically and economically feasible measures to minimise leaks. The Commission says the sector's F-gas quantities are about a few percent of EU F-gas emissions, and cites the European Semiconductor Industry Association's 2021 estimate of a 42% absolute cut in PFC emissions between 2010 and 2020 (an industry claim). [European Commission, SWD(2026) 504 final, Annex 4, p. 143](https://www.parlament.gv.at/dokument/XXVIII/EU/75360/imfname_11625706.pdf) Some PFAS used in chip-making fall under the proposed REACH PFAS restriction. [European Commission, SWD(2026) 504 final, Annex 4, p. 144](https://www.parlament.gv.at/dokument/XXVIII/EU/75360/imfname_11625706.pdf)
- **US**: GHGRP Subpart I requires electronics facilities to report fluorinated GHG emissions from production processes and heat transfer fluids, N2O from CVD and other processes, and controlled emissions from abatement systems. Facilities may use default gas utilization and by-product formation rates or stack testing. [US EPA, Subpart I Information Sheet](https://www.epa.gov/ghgreporting/subpart-i-information-sheet)
- **HFCs**: the WSC supports the Kigali Amendment phase-down of non-essential HFC uses but says some HFCs are essential to chip-making with no known alternative, and asks governments to keep exemptions. It is also working toward a broader Scope 1 and 2 goal, with a mid-term review planned for later in 2026. [WSC, Joint Statement of the 30th meeting (11 June 2026), p. 5](https://semicon.jeita.or.jp/news/docs/20260611_WSC_Joint_Statement.pdf)

## Takeaways

- Fab Scope 1 is dominated by fluorinated gases, so abatement coverage and efficiency matter more than fuel switching.
- Gas substitution is a decade-plus effort for etch; process and design choices (fewer patterning steps, leaner etch recipes) can cut emissions sooner.
- Electricity is the largest lever overall, and demand is rising with advanced nodes and more abatement.
- Reported figures depend on method (default factors vs. stack tests, GWP set, location vs. market-based Scope 2), so compare like with like.
