# Risk Sharing Tests and Covariate Shocks

[Published results](https://github.com/ligon/CovariateRiskSharing/tree/results) · [Replication source](https://github.com/ligon/CovariateRiskSharing/tree/master) · [Current libraries](https://github.com/ligon/CovariateRiskSharing/tree/current)

**Drought, Floods, and Pests in Uganda** by Ethan Ligon

How well do households share the risks of drought, floods and pests?
The paper compares tests based on total expenditures with tests that account for the way households change what they buy as prices and income change.

The `results` branch contains the published outputs.
You can read them without installing software or obtaining survey data.

- [Read the paper (PDF)](Text/risk-sharing.pdf)
- [Read the tables and figures (PDF)](risk-sharing-results.pdf)
- [Browse nine tables (Org)](build/results/) or [fourteen figures (PNG)](build/results/figures/), including the [maps and spatial autocorrelation plot](build/results/figures/LSMS-ISA/).

## Reproduce the published analysis

The [replication guide on `master`](https://github.com/ligon/CovariateRiskSharing/blob/master/README.org) covers software, data access and build instructions.
GitHub selects `results` by default.
To get the Makefile and source, select `master` when cloning.

```sh
git clone --branch master https://github.com/ligon/CovariateRiskSharing.git
cd CovariateRiskSharing
```

For a fixed reference, `published-v1` identifies the source and `published-v1-results` identifies the published outputs.

## Compare newer libraries

The [27 December 2026 comparison](https://github.com/ligon/CovariateRiskSharing/blob/current/docs/comparisons/2026-12-27-uganda-panel.org) uses LSMS Library 0.21.0 and CFEDemands 0.11.1.
Revised panel links change which interviews belong to the same household.
The annual results persist, though the monthly estimates are sensitive to the choice of controls.
Use the [tagged source](https://github.com/ligon/CovariateRiskSharing/tree/libs/lsms-0.21.0-cfedemands-0.11.1) to reproduce this comparison.

The [comparison history](https://github.com/ligon/CovariateRiskSharing/tree/current/docs/comparisons) records how the estimates change with releases of LSMS Library and CFEDemands.
Each comparison identifies the versions, the changes needed to run the analysis, and the differences in the tables and figures.
The [first comparison](https://github.com/ligon/CovariateRiskSharing/blob/current/docs/comparisons/2026-12-14-lsms-0.19.0-cfedemands-0.11.1.org) also compares the joint and legacy welfare estimators on the same observations.

[License](LICENSE.txt)
