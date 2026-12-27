

# Risk Sharing Tests and Covariate Shocks

[Published results](https://github.com/ligon/CovariateRiskSharing/tree/results) · [Replication source](https://github.com/ligon/CovariateRiskSharing/tree/master) · [Current libraries](https://github.com/ligon/CovariateRiskSharing/tree/current)

**Drought, Floods, and Pests in Uganda** by Ethan Ligon

The `current` branch reruns the paper's analysis with LSMS Library 0.21.0 and CFEDemands 0.11.1.
The [paper](https://github.com/ligon/CovariateRiskSharing/blob/results/Text/risk-sharing.pdf) and [published tables and figures](https://github.com/ligon/CovariateRiskSharing/blob/results/risk-sharing-results.pdf) are on `results`.
For the original software and data instructions, follow the [replication guide on master](https://github.com/ligon/CovariateRiskSharing/blob/master/README.org).


## Latest comparison

[27 December 2026 | LSMS Library 0.21.0 and CFEDemands 0.11.1](https://github.com/ligon/CovariateRiskSharing/blob/current/docs/comparisons/2026-12-27-uganda-panel.org)

To reproduce this comparison, use the tag `libs/lsms-0.21.0-cfedemands-0.11.1`.
The [comparison history](docs/comparisons/) records the estimates, checks on the panel links and replication commands.

The revised links change the partners of 1,887 of the 22,738 household-period observations in the previous demand fit.
All eight waves remain, and five observations enter the fit.
Relinking accounts for most of the change in the annual drought coefficient on welfare.
The annual welfare coefficients for drought, floods, pests and prices remain statistically indistinguishable from zero.
The corresponding expenditure estimates are positive and significant.

For the combined shocks, the thirteen monthly welfare intervals all cover zero when we control for household and market-year effects.
With household effects alone, the intervals exclude zero at ten through twelve months.
In the [previous joint fit](https://github.com/ligon/CovariateRiskSharing/blob/current/docs/comparisons/2026-12-14-lsms-0.19.0-cfedemands-0.11.1.org) only the twelve-month interval excluded zero.


## Comparing released libraries on `current`

Clone `current` explicitly.
A plain clone opens the published results.
The panel comparison uses both the new tag and the previous tag `libs/lsms-0.19.0-cfedemands-0.11.1`.
It shows how to change just the links, compare values on common interviews and then add the five observations.
For a single fit use `LIBS=current` for the [release pins](requirements-current.txt).
Plain `make` still selects the archived submodule and Poetry environment.

    GIT_LFS_SKIP_SMUDGE=1 git clone --branch current https://github.com/ligon/CovariateRiskSharing.git
    cd CovariateRiskSharing
    git switch --detach libs/lsms-0.21.0-cfedemands-0.11.1

Use Linux with Git, GNU Make, Emacs and Python 3.12 with `venv` and `pip`.
The [Makefile](Makefile) extracts the Python scripts from [the manuscript](https://github.com/ligon/CovariateRiskSharing/blob/current/Text/risk-sharing.org) and installs the wheels in `.venv-current`.
The analysis requires authorized access to the Uganda National Panel Surveys through [LSMS Library](https://pypi.org/project/LSMS-Library/).
See the [World Bank survey catalog](https://microdata.worldbank.org/index.php/catalog/lsms/) for access conditions.
For help with replication access, contact [Ethan Ligon](mailto:ligon@berkeley.edu).


### Compare just the welfare estimates

    make LIBS=current compare-welfare

This fits the two estimators to the same prepared inputs and checks that household-period indices and item loadings agree.
It reports the correlation, root mean square difference and largest absolute difference in standardized welfare.
It skips the bootstrap, leaves saved fits alone and requires no map key.


### Build the tables and figures

For the incidence maps install `curl` and `unzip` and request a [CARTO Basemaps key](https://carto.com/basemaps/apikey/) compatible with local files opened in Chromium.
These files send no website referrer.
Store just the key on one line in `~/.config/CovariateRiskSharing/carto-basemaps.key` on the build host.
Keep the directory private (0700) and the file readable only by its owner (0600).
Keep the key out of the repository, job arguments and logs.
The PNG renderer supplies it to CARTO at request time.
The saved HTML contains no key.
Set `CHROMIUM_EXECUTABLE` to a local Chromium executable if needed.

Each estimator and release needs a separate directory because the saved fit includes the welfare estimates.
From the repository root, run the following in Bash.
This uses the committed source at `HEAD`.
For PDFs, install LaTeX with `pdflatex` and add `risk-sharing-results.pdf` after `results figures` in the make command.

    runs=$(mktemp -d) || exit 1
    GIT_LFS_SKIP_SMUDGE=1 git archive -o "$runs/source.tar" HEAD || exit 1
    estimators=(default legacy)
    for estimator in "${estimators[@]}"
    do
        mkdir "$runs/$estimator" || exit 1
        tar -xf "$runs/source.tar" -C "$runs/$estimator" || exit 1
        make -C "$runs/$estimator" LIBS=current W_ESTIMATOR="$estimator" results figures || exit 1
    done

The two sets of tables and figures are in `$runs/default/build/results/` and `$runs/legacy/build/results/`.
The PDF identifies the versions and estimator used and refers to the household characteristics table for the demand sample.
The default fit in CFEDemands 0.11.1 estimates welfare jointly with item effects.
The legacy fit uses a common intercept.
Both sum expenditures across acquisition sources, use the four regions as markets and exclude households with unknown region from the demand fit.
The default survey cache is `build/var/lsms-current` in each directory.
To share prepared survey inputs across sequential runs with the same LSMS Library version, set `LSMS_DATA_DIR` to an absolute path before building.

Inspect the three incidence maps for geography and credits.
Chromium can save a PNG even when the tiles say "API KEY REQUIRED".
After correcting access, regenerate those maps in the affected build directory with the matching estimator.
The spatial autocorrelation figure ships with the source and an ordinary build leaves it in place.

    estimator=default  # or legacy
    make -C "$runs/$estimator" LIBS=current W_ESTIMATOR="$estimator" \
        -W var/lsms_isa_plots.parquet \
        build/results/figures/LSMS-ISA/{drought,flood,pests}_incidence.png


## Refreshing the comparison

Give each new library replication its own development branch.
Change one pin at a time in `requirements-current.txt` and commit each step on that branch.
Repeat the builds in fresh directories after each change.
For versions predating the estimator option, set `estimators=(default)` in the build commands.
Keep the seed at 20250118 and the bootstrap tolerance at 0.001 for comparison with the December 2026 runs.

Run the tests for each fit from the repository root in the same Bash session.
The survey integration test runs separately because the unit tests substitute modules.

    for estimator in "${estimators[@]}"
    do
        (
            cd "$runs/$estimator" || exit 1
            .venv-current/bin/python -m pytest -q tests --ignore=tests/test_lsms_library_dvc_paths.py || exit 1
            .venv-current/bin/python -m pytest -q tests/test_lsms_library_dvc_paths.py
        ) || exit 1
    done

The tags `published-v1` and `published-v1-results` identify the published source and outputs, respectively.
Use the latter as the fixed baseline.
The [comparison script](docs/comparisons/compare_results.py) matches table entries by label, counts changes in significance marks and compares figure dimensions.
For equally sized images it reports the fraction of RGB pixels that differ.
Add `--details` to list individual table entries.

    git archive -o "$runs/published.tar" published-v1-results build/results || exit 1
    tar -xf "$runs/published.tar" -C "$runs" || exit 1
    python="$runs/default/.venv-current/bin/python"
    for estimator in "${estimators[@]}"
    do
        "$python" docs/comparisons/compare_results.py "$runs/build/results" "$runs/$estimator/build/results" || exit 1
    done
    if [[ -d "$runs/legacy" ]]; then
        "$python" docs/comparisons/compare_results.py "$runs/legacy/build/results" "$runs/default/build/results"
    fi

Record versions, code adaptations, changes in the estimates and their interpretation in a dated Org note under `docs/comparisons/`.
Update the latest comparison above and run `make README.md` to export this guide.
Commit the note and both README files.
Give the tested commit an annotated local tag of the form `libs/lsms-VERSION-cfedemands-VERSION`.


## Publishing a refresh from `current`

On GitHub each tested version has a tag on `current`.
Keep the development branches and their histories private.
Run `make release-current` from a clean maintainer checkout of `current` with a local `results` branch, both certification tags and the new library tag.
The target reads the version pins, checks the tagged source and previews the release.
With a `public` remote it checks the proposed updates against that repository.
You can also specify the destination URL with `PUBLIC_REMOTE`.
Without a destination the preview assumes the certified baselines and prints an offline notice.

The first public refresh starts at `published-v1`.
Later refreshes extend the public `current` branch.
The public library tag names a snapshot with the same tree as the tested commit.
The two commits have different parents, so keep the public and development tags in separate repositories.
The branch may include a later commit for documentation and release tooling.
On `results` only `README.md` can change.

    make release-current

After reviewing the preview, the operator can run `make release-current PUBLISH=1`.
This sends `current`, `results`, both certification tags and the library tag in one atomic push.
It leaves `master` in place and refuses to replace existing tags.
The target neither rebuilds the analysis nor uploads release attachments.

See the [license](LICENSE.txt) for terms covering the text and code.

