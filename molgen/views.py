# molgen/views.py
from django.shortcuts import render
from django.http import JsonResponse
from rdkit import Chem
from rdkit.Chem import AllChem
from difflib import get_close_matches

# A short list of known molecule names for typo correction (add more as needed)
KNOWN_MOLECULES = [
    "aspirin",
    "benzene",
    "caffeine",
    "acetaminophen",
    "nicotine",
    "ethanol",
    "glucose",
    "adenine",
    "guanine",
    "cytosine",
    "thymine",
]

def index(request):
    return render(request, "molgen/index.html")


def _normalize_input(s: str) -> str:
    """Normalize user input: strip, lowercase."""
    return (s or "").strip().lower()


def _suggest_name(user_normalized: str, known_list=KNOWN_MOLECULES):
    """Return (best_match, is_exact_match, suggestions_list)."""
    lower_known = [k.lower() for k in known_list]
    if user_normalized in lower_known:
        return user_normalized, True, []
    matches = get_close_matches(user_normalized, lower_known, n=3, cutoff=0.6)
    if matches:
        return matches[0], False, matches
    return None, False, []


def generate(request):
    """
    AJAX endpoint that accepts POST with 'input_text' (name or SMILES).
    Returns JSON with:
      - success: True/False
      - used_name: corrected name if typo
      - exact_match: whether it matched exactly
      - suggestions: list of possible names
      - molblock: 3D MolBlock (if SMILES valid)
      - properties: formula, number of atoms
      - atoms: list of atom labels
      - bonds: list of bonds (pairs of atom indices)
      - adjacency: dict mapping atom labels to connected atom labels
      - message: user-friendly message
    """
    if request.method != "POST":
        return JsonResponse({"success": False, "message": "POST required."})

    raw_input = request.POST.get("input_text", "")
    normalized = _normalize_input(raw_input)

    # Try typo-tolerant name matching first
    best_name, exact, suggestions = _suggest_name(normalized)
    used_name = best_name if best_name else normalized

    # Try to parse as SMILES using RDKit
    mol = Chem.MolFromSmiles(raw_input)
    if mol is None:
        # If name matches a known molecule, use placeholder small molecule
        if best_name:
            # Example placeholder; you can expand this with your own logic
            if used_name == "benzene":
                mol = Chem.MolFromSmiles("c1ccccc1")
            elif used_name == "ethanol":
                mol = Chem.MolFromSmiles("CCO")
            else:
                return JsonResponse({
                    "success": False,
                    "message": f"Invalid SMILES and no known molecule match for '{raw_input}'"
                })
        else:
            return JsonResponse({"success": False, "message": "Invalid SMILES!"})

    # Add hydrogens and generate 3D coordinates
    mol_h = Chem.AddHs(mol)
    AllChem.EmbedMolecule(mol_h, randomSeed=0xf00d)
    AllChem.UFFOptimizeMolecule(mol_h)
    molblock = Chem.MolToMolBlock(mol_h)

    # Simple properties
    props = {
        "NumAtoms": mol_h.GetNumAtoms(),
        "Formula": Chem.rdMolDescriptors.CalcMolFormula(mol_h)
    }

    # Prepare atom labels
    atoms = [f"{atom.GetSymbol()}{i+1}" for i, atom in enumerate(mol_h.GetAtoms())]

    # Prepare bonds as pairs of atom indices
    bonds = [(b.GetBeginAtomIdx(), b.GetEndAtomIdx()) for b in mol_h.GetBonds()]

    # Build adjacency dict
    adjacency = {i: [] for i in range(len(atoms))}
    for a, b in bonds:
        adjacency[a].append(b)
        adjacency[b].append(a)

    # Convert adjacency to readable labels
    adjacency_readable = {atoms[i]: [atoms[n] for n in neighbors] for i, neighbors in adjacency.items()}

    return JsonResponse({
        "success": True,
        "used_name": used_name,
        "exact_match": exact,
        "suggestions": suggestions,
        "molblock": molblock,
        "properties": props,
        "atoms": atoms,
        "bonds": bonds,
        "adjacency": adjacency_readable,
        "message": f"Using molecule: {used_name}" + ("" if exact else " (approx match)")
    })
