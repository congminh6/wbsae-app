# Lao report versus app report

The comparison below uses the Table of Contents, tables and figures in
`old/Poverty Map_Report_Eng.pdf` (kept locally; the `old/` folder is not in git).

| Lao report section | App report section | Status |
|---|---|---|
| Foreword / Abstract | Summary | Different: app has a concise findings summary; it does not have institutional foreword text |
| I. Introduction | Introduction | Different: app now has a short purpose and SAE introduction |
| II. Overview of poverty | Data / summary findings | Similar: poverty trend data is outside the run, while run headline findings are shown |
| III. SAE methodology and data sources | Method / Data | Similar |
| IV. Modeling: variable selection, model selection and diagnostics | Model / Model checks | Similar |
| V. Poverty mapping results | Results | Similar: province/district plus every configured level |
| VI. Conclusions and recommendations | Conclusions and recommendations | Added |
| VII. References | References | Added |
| Appendix 1: survey/census mean comparison | Comparability / appendix covariate comparison | Similar |
| Appendix 2: model estimates | Appendix: coefficients by model | Similar |
| Appendix 3: district poverty and poor population | Appendix: full estimates and poor population | Similar |

## Agreed outline

1. **Summary:** headline poverty rate, poor population, main map and key findings.
2. **Introduction:** purpose, survey/census sources and why SAE is needed.
3. **Data:** survey, census, years, coverage, area levels and comparability.
4. **Method:** SAE method, groups, variable selection, transformation and alpha model.
5. **Model checks:** normality, x'b fit, twentile check, stability and transformation comparison.
6. **Results:** poverty rate, gap, severity, number of poor, maps and precision.
7. **Conclusions and recommendations:** plain-language implications and caveats.
8. **Limitations:** missing or not applicable analysis.
9. **Appendices:** covariate comparison, coefficients, full tables and generated code.
10. **References:** package and methodology references.
