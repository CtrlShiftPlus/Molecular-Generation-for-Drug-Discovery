// ---------------------------
// CSRF helper
// ---------------------------
function getCookie(name) {
    let cookieValue = null;
    if (document.cookie && document.cookie !== '') {
        const cookies = document.cookie.split(';');
        for (let cookie of cookies) {
            cookie = cookie.trim();
            if (cookie.startsWith(name + '=')) {
                cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                break;
            }
        }
    }
    return cookieValue;
}

// ---------------------------
// DOM elements
// ---------------------------
const input = document.getElementById('input_text');
const btn = document.getElementById('generate-btn');
const status = document.getElementById('status');
const propsDiv = document.getElementById('props');
const labelsDiv = document.getElementById('labels');
const adjacencyDiv = document.getElementById('adjacency-output');
const viewerDiv = document.getElementById('viewer');

const csrftoken = getCookie('csrftoken');

// ---------------------------
// Initialize 3D viewer
// ---------------------------
let viewer = $3Dmol.createViewer(viewerDiv, {backgroundColor: 'white'});

// ---------------------------
// Generate molecule function
// ---------------------------
async function generateMolecule(value = null) {
    const val = (value || input.value).trim();
    if (!val) {
        status.textContent = "Please enter a molecule name or SMILES.";
        return;
    }

    status.textContent = "Generating molecule...";
    propsDiv.innerHTML = "";
    labelsDiv.innerHTML = "";
    adjacencyDiv.textContent = "Loading...";

    const fd = new FormData();
    fd.append("input_text", val);

    try {
        const res = await fetch("/generate/", {
            method: "POST",
            body: fd,
            headers: {'X-CSRFToken': csrftoken}
        });

        const data = await res.json();

        if (!data.success) {
            status.textContent = "❌ " + data.message;
            propsDiv.textContent = "";
            labelsDiv.innerHTML = "";
            adjacencyDiv.textContent = "";
            viewer.clear();
            viewer.render();
            viewer.resize();
            return;
        }

        // ---------------------------
        // Status and suggestions
        // ---------------------------
        let statusHTML = `Using molecule: <b>${data.used_name}</b>`;
        if (!data.exact_match && data.suggestions.length) {
            statusHTML += " — Did you mean: ";
            data.suggestions.forEach((s, idx) => {
                const span = `<span class="suggestion" onclick="generateMolecule('${s}')">${s}</span>`;
                statusHTML += span;
                if (idx < data.suggestions.length - 1) statusHTML += ", ";
            });
            statusHTML += "?";
        }
        status.innerHTML = statusHTML;

        // ---------------------------
        // Properties
        // ---------------------------
        propsDiv.innerHTML = `Formula: ${data.properties.Formula} | Number of atoms: ${data.properties.NumAtoms}`;

        // ---------------------------
        // Load molecule in 3D viewer
        // ---------------------------
        viewer.clear();
        viewer.addModel(data.molblock, "mol");
        viewer.setStyle({}, {stick:{}});
        viewer.resize();
        viewer.zoomTo();
        viewer.render();

        // ---------------------------
        // Atom labels and adjacency
        // ---------------------------
        labelsDiv.innerHTML = '';
        const atomModels = viewer.getModel().selectedAtoms({});

        data.atoms.forEach((atom, idx) => {
            const el = document.createElement('span');
            el.className = 'atom-label';
            el.textContent = atom;
            el.dataset.index = idx;

            el.addEventListener('click', () => {
                // Highlight label
                document.querySelectorAll('.atom-label').forEach(x => x.classList.remove('highlight'));
                el.classList.add('highlight');

                // Highlight atom in viewer
                const atomObj = atomModels[idx];
                if (atomObj) {
                    viewer.setStyle({}, {stick:{}});
                    viewer.setStyle({serial: atomObj.serial}, {stick:{color:'yellow', radius:0.3}});
                    viewer.render();
                    viewer.resize();
                }

                // Show adjacency for selected atom
                const lines = Object.keys(data.adjacency).map(k => `${k} -> ${data.adjacency[k].join(", ")}`);
                adjacencyDiv.textContent = lines.join("\n");
            });

            labelsDiv.appendChild(el);
        });

        // Show adjacency immediately
        const lines = Object.keys(data.adjacency).map(k => `${k} -> ${data.adjacency[k].join(", ")}`);
        adjacencyDiv.textContent = lines.join("\n");

        // Add labels in 3D
        data.atoms.forEach((label, idx) => {
            const atom = atomModels[idx];
            if (atom) {
                viewer.addLabel(label, {
                    position: {x: atom.x, y: atom.y, z: atom.z},
                    backgroundColor: 'white',
                    fontColor: 'black',
                    fontSize: 12,
                    showBackground: true
                });
            }
        });

    } catch (err) {
        console.error(err);
        status.textContent = "Error generating molecule.";
        adjacencyDiv.textContent = "";
        viewer.clear();
        viewer.render();
        viewer.resize();
    }
}

// ---------------------------
// Event listeners
// ---------------------------
btn.addEventListener('click', () => generateMolecule());
input.addEventListener('keypress', (e) => { if(e.key === "Enter") generateMolecule(); });
