"""Dataset adapters. An adapter existing does not mean its source may be fetched:
the collector still requires a person to have verified the source."""
from .cisa_kev import CisaKevAdapter

ADAPTERS = {a.source_id: a for a in (CisaKevAdapter(),)}
