# from django.shortcuts import render
# from django.http import JsonResponse
# from rdkit import Chem
# from rdkit.Chem import AllChem
# from difflib import get_close_matches

# MOLECULE_DICT = {
#     'benzene': 'C1=CC=CC=C1',
#     'ethanol': 'CCO',
#     'water': 'O',
#     'acetone': 'CC(=O)C',
#     'methane': 'C',
#     'ammonia': 'N',
#     'formaldehyde': 'C=O',
#     'phenol': 'C1=CC=C(C=C1)O',
#     'toluene': 'CC1=CC=CC=C1',
#     # Common drugs and bioactive compounds
#     'paracetamol': 'CC(=O)NC1=CC=C(C=C1)O',               # acetaminophen
#     'aspirin': 'CC(=O)OC1=CC=CC=C1C(=O)O',                 # acetylsalicylic acid
#     'ibuprofen': 'CC(C)CC1=CC=C(C=C1)C(C)C(=O)O',          # pain reliever
#     'caffeine': 'CN1C=NC2=C1C(=O)N(C(=O)N2C)C',             # stimulant
#     'penicillin g': 'CC1(C)SCC(N1C(=O)C2=CC=CC=C2C(=O)O)C(=O)O', # antibiotic
#     'morphine': 'CN1CCC23C4C1CC(O)(C2C=CC3O)C4=O',          # opioid analgesic
#     'dopamine': 'C1=CC(=CC=C1CCN)O',                        # neurotransmitter
# }

# def index(request):
#     return render(request, "molgen/index.html")

# def generate(request):
#     if request.method == "POST":
#         raw_input = request.POST.get("input_text", "").strip()
#         exact_match = True
#         suggestions = []

#         # 1️⃣ Try input as SMILES (case-sensitive)
#         mol = Chem.MolFromSmiles(raw_input)

#         # 2️⃣ If SMILES fails, try molecule name (lowercase)
#         if mol is None:
#             exact_match = False
#             name = raw_input.lower()
#             if name in MOLECULE_DICT:
#                 mol = Chem.MolFromSmiles(MOLECULE_DICT[name])
#                 exact_match = True
#             else:
#                 # Suggest closest names
#                 suggestions = get_close_matches(name, MOLECULE_DICT.keys(), n=3, cutoff=0.6)
#                 if suggestions:
#                     mol = Chem.MolFromSmiles(MOLECULE_DICT[suggestions[0]])

#         if mol is None:
#             return JsonResponse({"success": False, "message": "Invalid SMILES or unknown molecule!"})

#         # 3️⃣ Generate 3D molecule
#         mol_h = Chem.AddHs(mol)
#         AllChem.EmbedMolecule(mol_h, randomSeed=0xf00d)
#         AllChem.UFFOptimizeMolecule(mol_h)
#         molblock = Chem.MolToMolBlock(mol_h)

#         # 4️⃣ Properties
#         props = {
#             "NumAtoms": mol_h.GetNumAtoms(),
#             "Formula": Chem.rdMolDescriptors.CalcMolFormula(mol_h)
#         }

#         # 5️⃣ Atom labels & adjacency
#         atoms = []
#         adjacency = {}
#         for i, atom in enumerate(mol_h.GetAtoms(), start=1):
#             label = f"{atom.GetSymbol()}{i}"
#             atoms.append(label)
#             adjacency[label] = []
#             for neighbor in atom.GetNeighbors():
#                 neighbor_label = f"{neighbor.GetSymbol()}{neighbor.GetIdx()+1}"
#                 adjacency[label].append(neighbor_label)

#         return JsonResponse({
#             "success": True,
#             "molblock": molblock,
#             "properties": props,
#             "atoms": atoms,
#             "adjacency": adjacency,
#             "used_name": raw_input if exact_match else suggestions[0] if suggestions else raw_input,
#             "exact_match": exact_match,
#             "suggestions": suggestions
#         })


# molgen/views.py
from django.shortcuts import render
from django.http import JsonResponse
from django.core.cache import cache
from rdkit import Chem
from rdkit.Chem import AllChem
from difflib import get_close_matches
import pubchempy as pcp
import logging

logger = logging.getLogger(__name__)

# Local dictionary of known molecules (expand as needed)
MOLECULE_DICT = {
    'benzene': 'C1=CC=CC=C1',
    'ethanol': 'CCO',
    'water': 'O',
    'acetone': 'CC(=O)C',
    'methane': 'C',
    'ammonia': 'N',
    'formaldehyde': 'C=O',
    'phenol': 'C1=CC=C(C=C1)O',
    'toluene': 'CC1=CC=CC=C1',
    # Common drugs and bioactive compounds
    'paracetamol': 'CC(=O)NC1=CC=C(C=C1)O',
    'aspirin': 'CC(=O)OC1=CC=CC=C1C(=O)O',
    'ibuprofen': 'CC(C)CC1=CC=C(C=C1)C(C)C(=O)O',
    'caffeine': 'CN1C=NC2=C1C(=O)N(C(=O)N2C)C',
    'penicillin g': 'CC1(C)SCC(N1C(=O)C2=CC=CC=C2C(=O)O)C(=O)O',
    'morphine': 'CN1CCC23C4C1CC(O)(C2C=CC3O)C4=O',
    'dopamine': 'C1=CC(=CC=C1CCN)O',
}

# Cache prefix
CACHE_PREFIX = "molgen_smiles_"
CACHE_TIMEOUT_SECONDS = 60 * 60 * 24 * 30  # 30 days

def home(request):
    return render(request,"molgen/home.html")

def index(request):
    return render(request, "molgen/index.html")


def _lookup_local(name: str):
    """Return SMILES if present in local dict (case-insensitive key)."""
    if not name:
        return None
    key = name.lower()
    return MOLECULE_DICT.get(key)


def _lookup_pubchem(name: str):
    """
    Query PubChem for a compound by name and return canonical SMILES and a preferred name.
    Returns (smiles, preferred_name) or (None, None) on failure.
    """
    try:
        compounds = pcp.get_compounds(name, 'name')
        if compounds:
            cmpd = compounds[0]
            smiles = cmpd.canonical_smiles
            preferred = cmpd.iupac_name or cmpd.synonyms[0] if cmpd.synonyms else name
            return smiles, preferred
    except Exception as e:
        logger.debug("PubChem lookup failed for %s: %s", name, str(e))
    return None, None


def generate(request):
    """
    POST endpoint expecting 'input_text' (SMILES or molecule name).
    Returns JSON:
      success: bool
      molblock, properties, atoms, adjacency, used_name, exact_match, suggestions
    """
    if request.method != "POST":
        return JsonResponse({"success": False, "message": "POST required."})

    raw_input = request.POST.get("input_text", "").strip()
    if not raw_input:
        return JsonResponse({"success": False, "message": "No input provided."})

    exact_match = True
    suggestions = []
    used_name = raw_input  # default

    # 1) Try raw input as SMILES (case-sensitive)
    mol = Chem.MolFromSmiles(raw_input)

    # 2) If SMILES failed -> try local dictionary lookup (case-insensitive)
    if mol is None:
        exact_match = False
        name = raw_input.lower()

        # Check cache first (so PubChem requests are minimized)
        cache_key = CACHE_PREFIX + name
        cached_smiles = cache.get(cache_key)
        if cached_smiles:
            try:
                mol = Chem.MolFromSmiles(cached_smiles)
                used_name = name
                exact_match = True
            except Exception:
                # if cached value somehow invalid, remove it
                cache.delete(cache_key)
                cached_smiles = None

        # If not cached, check local dictionary
        if mol is None:
            local_smiles = _lookup_local(name)
            if local_smiles:
                mol = Chem.MolFromSmiles(local_smiles)
                used_name = name
                exact_match = True

    # 3) If still None, try suggestions from local dictionary (fuzzy)
    if mol is None:
        name = raw_input.lower()
        suggestions = get_close_matches(name, MOLECULE_DICT.keys(), n=3, cutoff=0.6)
        if suggestions:
            # use first suggestion from local dict
            smi = MOLECULE_DICT[suggestions[0]]
            mol = Chem.MolFromSmiles(smi)
            used_name = suggestions[0]
            # suggestions list already contains candidates

    # 4) If still None, query PubChem (and cache result)
    if mol is None:
        # Try PubChem lookup for name (not lowercased, but pubchem is tolerant)
        smiles, preferred = _lookup_pubchem(raw_input)
        if smiles:
            try:
                mol = Chem.MolFromSmiles(smiles)
                if mol:
                    used_name = preferred or raw_input
                    exact_match = False
                    # Cache under lowercase key for future name lookups
                    cache_key = CACHE_PREFIX + raw_input.lower()
                    cache.set(cache_key, smiles, CACHE_TIMEOUT_SECONDS)
            except Exception:
                mol = None

    # 5) If still None -> error
    if mol is None:
        return JsonResponse({"success": False, "message": "Invalid SMILES or unknown molecule!", "suggestions": suggestions})

    # 6) Generate 3D molecule (keep previous RDKit steps)
    try:
        mol_h = Chem.AddHs(mol)
        AllChem.EmbedMolecule(mol_h, randomSeed=0xf00d)
        AllChem.UFFOptimizeMolecule(mol_h)
        molblock = Chem.MolToMolBlock(mol_h)
    except Exception as e:
        logger.exception("RDKit 3D generation failed: %s", e)
        return JsonResponse({"success": False, "message": f"Failed to generate 3D coordinates: {e}"})

    # 7) Properties
    props = {
        "NumAtoms": mol_h.GetNumAtoms(),
        "Formula": Chem.rdMolDescriptors.CalcMolFormula(mol_h)
    }

    # 8) Atom labels & adjacency (labels like C1, O2, ...)
    atoms = []
    adjacency = {}
    for i, atom in enumerate(mol_h.GetAtoms(), start=1):
        label = f"{atom.GetSymbol()}{i}"
        atoms.append(label)
        adjacency[label] = []
        for neighbor in atom.GetNeighbors():
            neighbor_label = f"{neighbor.GetSymbol()}{neighbor.GetIdx()+1}"
            adjacency[label].append(neighbor_label)

    response = {
        "success": True,
        "molblock": molblock,
        "properties": props,
        "atoms": atoms,
        "adjacency": adjacency,
        "used_name": used_name,
        "exact_match": exact_match,
        "suggestions": suggestions
    }
    return JsonResponse(response)
