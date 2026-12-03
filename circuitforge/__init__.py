"""CircuitForge: circuits as code, a verifiable reward, patent search, and a design agent."""
from .netlist import Circuit, parse_value
from .sim import ac_sweep
from .reward import Spec, score
from .provenance import Source, Hit
from .cache import Cache, USER_AGENT
from .newsprint import NewsprintIndex, Article, extract_circuits
from .microfiche import FicheIndex, Page
from .toys import Kit, parse_dialect, BUILTIN_KITS
from .reimagined_spoon import ReimaginedSpoon, Scoop, Seed
from .mask import Mask, Limit, DX21_MASK, check_mask, monte_carlo
from .filters import min_order, sallen_key_butterworth, best_e24
from .kicad import to_kicad_net, to_bom_csv
from .dossier import build_dossier
