/* Interactive DS Laboratory client controller wired to Flask Python DS APIs */
window.DSLab = (function () {
    let highlightKey = null;

    async function postJson(url, body) {
        const res = await fetch(url, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(body || {}),
        });
        return res.json();
    }

    function renderTrace(elId, result) {
        const box = document.getElementById(elId);
        if (!box || !result) return;
        const steps = result.steps || [];
        let html = steps.length ? steps.map(s => `<div>&bull; ${s}</div>`).join('') : 'Operation completed.';
        if (result.reason) {
            html += `<div class="text-danger fw-bold mt-1">${result.reason}</div>`;
        }
        box.innerHTML = html;
    }

    function renderLinkedList(state) {
        const stage = document.getElementById('llStage');
        if (!state.nodes || !state.nodes.length) {
            stage.innerHTML = '<div class="text-muted small">HEAD &rarr; NULL (Empty List)</div>';
            return;
        }
        const nodesHtml = state.nodes.map(n => {
            const hl = highlightKey && n.data.tx_ref.toUpperCase() === highlightKey.toUpperCase() ? 'highlight' : '';
            return `
                <div class="ds-node-box ${hl}">
                    <div class="d-flex justify-content-between small text-muted">
                        <span>[${n.index}]</span>
                        <span>${n.index === 0 ? 'HEAD' : ''}</span>
                    </div>
                    <div class="mono fw-bold small">${n.data.tx_ref}</div>
                    <div class="fw-bold">${n.data.amount_formatted}</div>
                    <div class="small text-muted">next &rarr; ${n.next_ref}</div>
                </div>
                ${n.has_next ? '<div class="ds-arrow">&rarr;</div>' : ''}
            `;
        }).join('');
        stage.innerHTML = `<div class="ds-node-chain">${nodesHtml}<div class="badge-pastel bg-peach">NULL</div></div>`;
    }

    function renderStack(state) {
        const stage = document.getElementById('stackStage');
        if (!state.frames || !state.frames.length) {
            stage.innerHTML = '<div class="text-muted small text-center">TOP &rarr; NULL (Empty Stack)</div>';
            return;
        }
        const framesHtml = state.frames.map(f => `
            <div class="ds-stack-frame ${f.is_top ? 'is-top' : ''}">
                <div>
                    <span class="mono fw-bold small">${f.data.tx_ref || 'OP'}</span>
                    <span class="small text-muted ms-2">${f.data.label || ''}</span>
                </div>
                <div>
                    ${f.is_top ? '<span class="badge bg-dark me-2">TOP</span>' : ''}
                    <span class="fw-bold small">${f.data.amount_formatted || ''}</span>
                </div>
            </div>
        `).join('');
        stage.innerHTML = `<div class="ds-stack-col">${framesHtml}</div>`;
    }

    function renderQueue(state) {
        const stage = document.getElementById('queueStage');
        if (!state.items || !state.items.length) {
            stage.innerHTML = '<div class="text-muted small">FRONT &rarr; NULL (Empty Queue)</div>';
            return;
        }
        const itemsHtml = state.items.map(it => `
            <div class="ds-node-box ${it.is_front ? 'highlight' : ''}">
                <div class="small text-muted">${it.is_front ? 'FRONT' : (it.is_rear ? 'REAR' : '#' + it.position)}</div>
                <div class="mono fw-bold small">${it.data.tx_ref}</div>
                <div class="fw-bold">${it.data.amount_formatted}</div>
            </div>
        `).join('<div class="ds-arrow">&larr;</div>');
        stage.innerHTML = `<div class="ds-node-chain">${itemsHtml}</div>`;
    }

    function renderHashTable(state) {
        const stage = document.getElementById('htStage');
        const meta = `<div class="small text-muted mb-2">Capacity: <strong>${state.capacity}</strong> | Entries: <strong>${state.size}</strong> | Load Factor: <strong>${state.load_factor}</strong> | Collisions: <strong>${state.collisions}</strong></div>`;
        const rows = state.buckets.map(b => {
            const chainHtml = b.chain.length
                ? b.chain.map(c => `<span class="ds-chain-pill mono">${c.key} <small class="text-muted">(${c.value.full_name || ''})</small></span>`).join('<span class="mx-1">&rarr;</span>')
                : '<span class="small text-muted">empty</span>';
            return `
                <div class="ds-bucket-row">
                    <span class="ds-bucket-idx">#${b.index}</span>
                    <div class="d-flex flex-wrap align-items-center gap-1">${chainHtml}</div>
                    ${b.has_collision ? '<span class="badge-pastel badge-failed-soft ms-auto">Collision Chain</span>' : ''}
                </div>
            `;
        }).join('');
        stage.innerHTML = meta + rows;
    }

    function renderBST(state) {
        const stage = document.getElementById('bstStage');
        const inorderText = (state.inorder_amounts || []).map(p => '₹' + (p / 100).toFixed(2)).join(' , ');
        const minTxt = state.min_amount_paise != null ? '₹' + (state.min_amount_paise / 100).toFixed(2) : '—';
        const maxTxt = state.max_amount_paise != null ? '₹' + (state.max_amount_paise / 100).toFixed(2) : '—';
        const header = `<div class="small mb-2">
            <strong>Min:</strong> ${minTxt} &bull; <strong>Max:</strong> ${maxTxt} &bull;
            <strong>Inorder (Sorted):</strong> <span class="mono">${inorderText || 'Empty'}</span>
        </div>`;

        if (!state.tree) {
            stage.innerHTML = header + '<div class="text-muted small">Tree is empty (root = NULL).</div>';
            return;
        }

        // Compute clean SVG node coordinates
        const nodes = [];
        const edges = [];
        function layout(node, depth, xMin, xMax) {
            if (!node) return null;
            const x = (xMin + xMax) / 2;
            const y = 34 + depth * 64;
            const id = nodes.length;
            nodes.push({ id, x, y, node });
            if (node.left) {
                const lid = layout(node.left, depth + 1, xMin, x);
                edges.push({ x1: x, y1: y, x2: nodes[lid].x, y2: nodes[lid].y });
            }
            if (node.right) {
                const rid = layout(node.right, depth + 1, x, xMax);
                edges.push({ x1: x, y1: y, x2: nodes[rid].x, y2: nodes[rid].y });
            }
            return id;
        }
        layout(state.tree, 0, 20, 780);
        const maxY = Math.max(...nodes.map(n => n.y)) + 44;

        const edgeSvg = edges.map(e => `<line x1="${e.x1}" y1="${e.y1}" x2="${e.x2}" y2="${e.y2}" stroke="#B59CEB" stroke-width="2"/>`).join('');
        const nodeSvg = nodes.map(n => `
            <g>
                <rect x="${n.x - 42}" y="${n.y - 18}" width="84" height="36" rx="12" fill="#FFFFFF" stroke="#6CA9D6" stroke-width="2"></rect>
                <text x="${n.x}" y="${n.y + 4}" text-anchor="middle" font-size="11" font-weight="700" fill="#443B50">₹${n.node.amount_inr}</text>
            </g>
        `).join('');

        stage.innerHTML = header + `<svg viewBox="0 0 800 ${maxY}" style="width:100%;max-height:320px;">${edgeSvg}${nodeSvg}</svg>`;
    }

    function renderPriorityQueue(state) {
        const stage = document.getElementById('pqStage');
        if (!state.heap || !state.heap.length) {
            stage.innerHTML = '<div class="text-muted small">Max-Heap is empty.</div>';
            return;
        }
        const cards = state.heap.map(item => `
            <div class="ds-node-box ${item.heap_index === 0 ? 'highlight' : ''}">
                <div class="d-flex justify-content-between small">
                    <span class="text-muted">Heap[${item.heap_index}]</span>
                    <span class="badge-pastel badge-purple-soft">P=${item.priority}</span>
                </div>
                <div class="mono fw-bold small mt-1">${item.data.tx_ref}</div>
                <div class="fw-bold">${item.data.amount_formatted}</div>
            </div>
        `).join('');
        stage.innerHTML = `<div class="ds-node-chain">${cards}</div>`;
    }

    function renderAll(state) {
        if (!state) return;
        renderLinkedList(state.linked_list);
        renderStack(state.stack);
        renderQueue(state.queue);
        renderHashTable(state.hash_table);
        renderBST(state.bst);
        renderPriorityQueue(state.priority_queue);
    }

    async function llAction(action) {
        const tx_ref = document.getElementById('llTxRef').value.trim();
        const amount_inr = document.getElementById('llAmount').value;
        const position = document.getElementById('llPosition').value;
        const data = await postJson('/api/ds-lab/linked-list/' + action, { tx_ref, amount_inr, position });
        highlightKey = action === 'search' && data.result && data.result.found ? tx_ref : null;
        renderLinkedList(data.state);
        renderTrace('llTrace', data.result);
    }

    async function stackAction(action) {
        const tx_ref = document.getElementById('stackRef').value.trim();
        const amount_inr = document.getElementById('stackAmt').value;
        const data = await postJson('/api/ds-lab/stack/' + action, { tx_ref, amount_inr });
        renderStack(data.state);
        renderTrace('stackTrace', data.result);
    }

    async function queueAction(action) {
        const tx_ref = document.getElementById('queueRef').value.trim();
        const amount_inr = document.getElementById('queueAmt').value;
        const data = await postJson('/api/ds-lab/queue/' + action, { tx_ref, amount_inr });
        renderQueue(data.state);
        renderTrace('queueTrace', data.result);
    }

    async function htAction(action) {
        const key = document.getElementById('htKey').value.trim();
        const name = document.getElementById('htName').value.trim();
        const data = await postJson('/api/ds-lab/hash-table/' + action, { key, name });
        renderHashTable(data.state);
        renderTrace('htTrace', data.result);
    }

    async function bstAction(action) {
        const amount_inr = document.getElementById('bstAmount').value;
        const tx_ref = document.getElementById('bstRef').value.trim();
        const data = await postJson('/api/ds-lab/bst/' + action, { amount_inr, tx_ref });
        renderBST(data.state);
        renderTrace('bstTrace', data.result);
    }

    async function pqAction(action) {
        const tx_ref = document.getElementById('pqRef').value.trim();
        const priority = document.getElementById('pqPriority').value;
        const amount_inr = document.getElementById('pqAmt').value;
        const data = await postJson('/api/ds-lab/priority-queue/' + action, { tx_ref, priority, amount_inr });
        renderPriorityQueue(data.state);
        renderTrace('pqTrace', data.result);
    }

    async function runSort() {
        const algorithm = document.getElementById('sortAlgo').value;
        const key = document.getElementById('sortKey').value;
        const reverse = document.getElementById('sortOrder').value === 'desc';
        const custom_amounts = document.getElementById('sortCustom').value.trim();

        const data = await postJson('/api/ds-lab/sort', { algorithm, key, reverse, custom_amounts });
        const stage = document.getElementById('sortStage');
        const itemsHtml = (data.sorted_items || []).map((it, idx) => `
            <div class="ds-node-box">
                <div class="small text-muted">#${idx + 1}</div>
                <div class="mono fw-bold small">${it.tx_ref}</div>
                <div class="fw-bold">${it.amount_formatted}</div>
            </div>
        `).join('');
        stage.innerHTML = `<div class="ds-node-chain">${itemsHtml}</div>`;

        const s = data.stats;
        const passes = (s.trace || []).map(p => {
            const vals = p.snapshot.map(v => typeof v === 'number' ? '₹' + (v / 100).toFixed(0) : v).join(', ');
            return `<div>Pass ${p.pass}: [${vals}]</div>`;
        }).join('');
        document.getElementById('sortTrace').innerHTML = `
            <div><strong>${s.algorithm}</strong> &mdash; Comparisons: <strong>${s.comparisons}</strong> | Swaps/Merges: <strong>${s.swaps}</strong> | Time: <strong>${s.elapsed_ms} ms</strong> | Complexity: <strong>${s.complexity.average}</strong></div>
            <div class="mt-1 small text-muted">${passes}</div>
        `;
    }

    document.addEventListener('DOMContentLoaded', function () {
        if (window.DS_LAB_INITIAL_STATE) {
            renderAll(window.DS_LAB_INITIAL_STATE);
        }
        const resetAllBtn = document.getElementById('dsResetAllBtn');
        if (resetAllBtn) {
            resetAllBtn.addEventListener('click', async () => {
                const res = await postJson('/api/ds-lab/reset-all', {});
                renderAll(res.state);
            });
        }
    });

    return { llAction, stackAction, queueAction, htAction, bstAction, pqAction, runSort };
})();
