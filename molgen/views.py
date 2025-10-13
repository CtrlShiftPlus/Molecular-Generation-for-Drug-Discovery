from django.shortcuts import render
from django.http import JsonResponse
from rdkit import Chem
from rdkit.Chem import AllChem
from difflib import get_close_matches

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
}

def home(request):
    return render(request,"molgen/home.html")

def index(request):
    return render(request, "molgen/index.html")

def generate(request):
    if request.method == "POST":
        raw_input = request.POST.get("input_text", "").strip()
        exact_match = True
        suggestions = []

        # 1️⃣ Try input as SMILES (case-sensitive)
        mol = Chem.MolFromSmiles(raw_input)

        # 2️⃣ If SMILES fails, try molecule name (lowercase)
        if mol is None:
            exact_match = False
            name = raw_input.lower()
            if name in MOLECULE_DICT:
                mol = Chem.MolFromSmiles(MOLECULE_DICT[name])
                exact_match = True
            else:
                # Suggest closest names
                suggestions = get_close_matches(name, MOLECULE_DICT.keys(), n=3, cutoff=0.6)
                if suggestions:
                    mol = Chem.MolFromSmiles(MOLECULE_DICT[suggestions[0]])

        if mol is None:
            return JsonResponse({"success": False, "message": "Invalid SMILES or unknown molecule!"})

        # 3️⃣ Generate 3D molecule
        mol_h = Chem.AddHs(mol)
        AllChem.EmbedMolecule(mol_h, randomSeed=0xf00d)
        AllChem.UFFOptimizeMolecule(mol_h)
        molblock = Chem.MolToMolBlock(mol_h)

        # 4️⃣ Properties
        props = {
            "NumAtoms": mol_h.GetNumAtoms(),
            "Formula": Chem.rdMolDescriptors.CalcMolFormula(mol_h)
        }

        # 5️⃣ Atom labels & adjacency
        atoms = []
        adjacency = {}
        for i, atom in enumerate(mol_h.GetAtoms(), start=1):
            label = f"{atom.GetSymbol()}{i}"
            atoms.append(label)
            adjacency[label] = []
            for neighbor in atom.GetNeighbors():
                neighbor_label = f"{neighbor.GetSymbol()}{neighbor.GetIdx()+1}"
                adjacency[label].append(neighbor_label)

        return JsonResponse({
            "success": True,
            "molblock": molblock,
            "properties": props,
            "atoms": atoms,
            "adjacency": adjacency,
            "used_name": raw_input if exact_match else suggestions[0] if suggestions else raw_input,
            "exact_match": exact_match,
            "suggestions": suggestions
        })


# from django.shortcuts import render
# from django.http import JsonResponse
# from rdkit import Chem
# from rdkit.Chem import AllChem
# from difflib import get_close_matches

# # Small dictionary of common molecules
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
#     # Add more molecules here
# }

# def index(request):
#     return render(request, "molgen/index.html")

# def generate(request):
#     if request.method == "POST":
#         input_text = request.POST.get("input_text", "").strip().lower()
#         exact_match = True
#         suggestions = []

#         # 1️⃣ Try SMILES first
#         mol = Chem.MolFromSmiles(input_text)

#         # 2️⃣ If SMILES failed, try exact name match
#         if mol is None:
#             exact_match = False
#             if input_text in MOLECULE_DICT:
#                 mol = Chem.MolFromSmiles(MOLECULE_DICT[input_text])
#                 exact_match = True
#             else:
#                 # 3️⃣ If no exact match, find fuzzy suggestions
#                 suggestions = get_close_matches(input_text, MOLECULE_DICT.keys(), n=3, cutoff=0.6)
#                 if suggestions:
#                     # Use first suggestion only if no SMILES provided
#                     mol = Chem.MolFromSmiles(MOLECULE_DICT[suggestions[0]])

#         # 4️⃣ If still None, return error
#         if mol is None:
#             return JsonResponse({"success": False, "message": "Invalid SMILES or unknown molecule!"})

#         # 5️⃣ Generate 3D molecule
#         mol_h = Chem.AddHs(mol)
#         AllChem.EmbedMolecule(mol_h, randomSeed=0xf00d)
#         AllChem.UFFOptimizeMolecule(mol_h)
#         molblock = Chem.MolToMolBlock(mol_h)

#         # 6️⃣ Properties
#         props = {
#             "NumAtoms": mol_h.GetNumAtoms(),
#             "Formula": Chem.rdMolDescriptors.CalcMolFormula(mol_h)
#         }

#         # 7️⃣ Atom labels & adjacency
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
#             "used_name": input_text if exact_match else suggestions[0] if suggestions else input_text,
#             "exact_match": exact_match,
#             "suggestions": suggestions
#         })
