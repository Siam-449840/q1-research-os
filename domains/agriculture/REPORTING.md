# Reporting standards (choose in protocol, complete in manuscript)

| Study type | Guideline | Where to get it |
|---|---|---|
| Prediction / ML models (yield, disease, risk) | **TRIPOD+AI** (2024) and/or **REFORMS** (ML-based science) | https://www.tripod-statement.org/ ; https://reforms.cs.princeton.edu/ |
| Observational studies (surveys, panels, census data) | **STROBE** (+ **RECORD** for routinely collected data) | https://www.strobe-statement.org/ ; https://www.record-statement.org/ |
| Systematic reviews / meta-analyses | **PRISMA 2020** (+ PRISMA-S for searches) | https://www.prisma-statement.org/ |
| Plant phenotyping data | **MIAPPE** | https://www.miappe.org/ |
| Agent-based / individual-based models | **ODD protocol** (Grimm et al. 2020, 2nd update, *JASSS*, DOI `10.18564/jasss.4259`) | https://www.jasss.org/23/2/7.html |
| Livestock / animal experiments | **ARRIVE 2.0** and **REFLECT** (livestock trials) | https://arriveguidelines.org/ ; https://www.reflect-statement.org/ |
| Species distribution models (SDMs) | **ODMAP** (Zurell et al. 2020) | https://odmap.wsl.ch/ |
| Agri-environmental evidence syntheses | **ROSES** (and **PRISMA 2020**) | https://www.roses-reporting.com/ |
| Agricultural / policy economics | **AEA Data and Code Availability Policy** (note: **CHEERS 2022** applies only to *health* economic evaluations) | https://www.aeaweb.org/journals/data |
| Life-cycle assessment | **ISO 14040/14044** reporting elements | ISO |
| Geospatial data / maps | ISO 19115 metadata; area-adjusted accuracy assessment good practice | ISO; remote sensing literature |
| Any study | **FAIR** data principles; journal data & code policies | https://www.go-fair.org/fair-principles/ |

The EQUATOR Network (https://www.equator-network.org/) indexes most health-adjacent guidelines; use it
to find the current version of each checklist.

## Minimum reporting items for any computational agriculture paper

- Data: sources, versions, access dates, licenses, spatial/temporal coverage, units, preprocessing.
- Study area map with coordinates/projection.
- Unit of analysis and sample size at each stage (flow diagram if records are excluded).
- Model specification, hyperparameter search space and budget, seeds, software versions, hardware.
- Validation design with justification for the split strategy.
- Metrics with uncertainty; baseline results under identical conditions.
- Robustness, sensitivity and ablation results (supplement is fine).
- Deviations from the protocol.
- Code and data availability with archive DOI.
