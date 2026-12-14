import pytest
import lsms_library
from dvc.exceptions import PathMissingError
from pathlib import Path

from src.lsms_inputs import legacy_lsms


def test_uganda_food_expenditures_handles_dvc_layouts():
    """
    The historical release needs an editable checkout for its DVC metadata.
    The newer wheel also supports reading Uganda inputs from site-packages.
    """

    uga = lsms_library.Country("Uganda")
    package_location = Path(lsms_library.__file__).resolve()
    running_from_site_packages = "site-packages" in package_location.parts

    if legacy_lsms() and running_from_site_packages:
        missing_path = "../Data/GSEC15B.dta"
        with pytest.raises(PathMissingError) as excinfo:
            _ = uga.food_expenditures()
        assert missing_path in str(excinfo.value)
    else:
        df = uga.food_expenditures()
        assert not df.empty
