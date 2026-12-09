"""Dataset adapters. An adapter existing does not mean its source may be fetched:
the collector still requires a person to have verified the source."""
from .bts_ntad import BtsAviationAdapter
from .census_cbp import CensusCbpAdapter
from .cisa_kev import CisaKevAdapter
from .cms_hospitals import CmsHospitalAdapter
from .eia import EiaAdapter
from .epa_echo import EpaEchoAdapter
from .epa_frs import EpaFrsAdapter
from .epa_sdwis import EpaSdwisAdapter
from .fcc_area import FccAreaTableAdapter
from .fdic import FdicAdapter
from .gsa_iolp import GsaInventoryCountsAdapter
from .nrc_reactors import NrcReactorListAdapter
from .nvd import NvdAdapter
from .openfema import OpenFemaDeclarationsAdapter
from .openfda import OpenFdaEnforcementAdapter
from .usace_nid import NidSummaryCountsAdapter
from .usaspending_agency import UsaspendingAgencyTotalsAdapter

ADAPTERS = {a.source_id: a for a in (CisaKevAdapter(), OpenFdaEnforcementAdapter(), EiaAdapter(), EpaFrsAdapter(),
                                     NvdAdapter(), EpaEchoAdapter(), EpaSdwisAdapter(), FdicAdapter(), CmsHospitalAdapter(),
                                     BtsAviationAdapter(), CensusCbpAdapter(),
                                     OpenFemaDeclarationsAdapter(), NrcReactorListAdapter(),
                                     UsaspendingAgencyTotalsAdapter(), GsaInventoryCountsAdapter(), NidSummaryCountsAdapter(),
                                     FccAreaTableAdapter())}
