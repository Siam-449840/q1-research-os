# Open data for empirical software engineering

> Record version/access date and license for each source in data. Respect API terms and rate limits;
> never collect personal data beyond what the study needs (developer emails are personal data).

| Source | What | URL |
|---|---|---|
| GitHub REST/GraphQL API | Repositories, issues, PRs, commits, CI runs | https://docs.github.com/en/rest |
| GH Archive | Public GitHub event timeline (hourly archives, BigQuery) | https://www.gharchive.org/ |
| Software Heritage | Universal archive of source code with provenance | https://www.softwareheritage.org/ |
| PyPI / npm / Maven Central metadata | Package ecosystems, dependencies | https://pypi.org/ ; https://www.npmjs.com/ ; https://central.sonatype.com/ |
| deps.dev | Dependency graphs and advisories across ecosystems | https://deps.dev/ |
| NVD / OSV | Vulnerability databases | https://nvd.nist.gov/ ; https://osv.dev/ |
| Stack Exchange data dump | Q&A posts *(Archive.org uploads halted Jul 2024; newer dumps require Stack Exchange account & terms)* | https://archive.org/details/stackexchange |
| Defects4J / BugsInPy | Reproducible real bugs (Java / Python) | https://github.com/rjust/defects4j ; https://github.com/soarsmu/BugsInPy |
| Research software repos | Scientific models with multiple implementations (e.g. AquaCrop, WOFOST/PCSE) | project repositories |
| World of Code | Cross-ecosystem map of commits, authors and projects for large-scale MSR | https://worldofcode.org/ |
| Libraries.io | Package and dependency metadata across many ecosystems | https://libraries.io/ |
| SWE-bench / SWE-bench Verified | Real GitHub issues with tests for LLM agents *(verify contamination & test-suite quality; consider SWE-rebench)* | https://www.swebench.com/ |
| HumanEval / EvalPlus (HumanEval+) | Hand-written coding problems *(original HumanEval is heavily saturated/memorized; prefer EvalPlus or LiveCodeBench)* | https://github.com/openai/human-eval |
| CodeXGLUE | Benchmark suite for code understanding and generation tasks | https://github.com/microsoft/CodeXGLUE |
| CodeSearchNet | Functions paired with documentation across six languages | https://github.com/github/CodeSearchNet |
| BigCloneBench | Code-clone pairs *(CAUTION: Krinke & Ragkhitwetsagul showed severe label/identifier invalidity in WT3/T4; avoid as sole ML benchmark)* | https://github.com/clonebench/BigCloneBench |

> Public code benchmarks may be in a model's training data. Before using one for an LLM study, compare its
> release date with the model's training cutoff and plan a contamination analysis (PITFALLS 7, 11).
