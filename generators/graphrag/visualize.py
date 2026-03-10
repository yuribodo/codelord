"""Generate an interactive HTML visualization of the GraphRAG knowledge graph."""

import json
import sqlite3
import sys
from pathlib import Path


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>GraphRAG — Knowledge Graph</title>
<style>
  * { margin: 0; padding: 0; box-sizing: border-box; }
  body { font-family: 'Segoe UI', system-ui, sans-serif; background: #0a0a0a; color: #e0e0e0; overflow: hidden; }

  #graph { width: 100vw; height: 100vh; }

  #sidebar {
    position: fixed; top: 0; right: 0; width: 360px; height: 100vh;
    background: #141414; border-left: 1px solid #2a2a2a;
    padding: 24px; overflow-y: auto; transform: translateX(100%);
    transition: transform 0.2s ease; z-index: 10;
  }
  #sidebar.open { transform: translateX(0); }
  #sidebar h2 { font-size: 18px; margin-bottom: 4px; color: #fff; }
  #sidebar .type { font-size: 12px; color: #888; text-transform: uppercase; letter-spacing: 1px; margin-bottom: 16px; }
  #sidebar .desc { font-size: 14px; line-height: 1.6; color: #ccc; margin-bottom: 16px; }
  #sidebar .section-title { font-size: 11px; color: #666; text-transform: uppercase; letter-spacing: 1px; margin: 16px 0 8px; }
  #sidebar .connection { font-size: 13px; color: #aaa; padding: 4px 0; border-bottom: 1px solid #1a1a1a; }
  #sidebar .community { font-size: 13px; color: #aaa; margin-top: 4px; }
  #sidebar .community-summary { font-size: 13px; color: #999; line-height: 1.5; margin-top: 8px; font-style: italic; }
  #sidebar .close-btn {
    position: absolute; top: 16px; right: 16px; background: none; border: none;
    color: #666; font-size: 20px; cursor: pointer;
  }
  #sidebar .close-btn:hover { color: #fff; }

  #stats {
    position: fixed; top: 16px; left: 16px; background: #141414;
    border: 1px solid #2a2a2a; border-radius: 8px; padding: 12px 16px;
    font-size: 12px; color: #888; z-index: 10;
  }
  #stats span { color: #fff; }

  #legend {
    position: fixed; bottom: 16px; left: 16px; background: #141414;
    border: 1px solid #2a2a2a; border-radius: 8px; padding: 12px 16px;
    font-size: 12px; z-index: 10;
  }
  #legend .item { display: flex; align-items: center; gap: 8px; margin: 4px 0; color: #aaa; }
  #legend .dot { width: 10px; height: 10px; border-radius: 50%; }

  #search-box {
    position: fixed; top: 16px; left: 50%; transform: translateX(-50%);
    z-index: 10;
  }
  #search-box input {
    background: #141414; border: 1px solid #2a2a2a; border-radius: 6px;
    padding: 8px 16px; color: #e0e0e0; font-size: 14px; width: 300px;
    outline: none;
  }
  #search-box input:focus { border-color: #555; }
  #search-box input::placeholder { color: #555; }
</style>
<script src="https://unpkg.com/vis-network@9.1.9/standalone/umd/vis-network.min.js"></script>
</head>
<body>

<div id="stats">
  <span id="node-count">0</span> entities &nbsp;&middot;&nbsp;
  <span id="edge-count">0</span> connections &nbsp;&middot;&nbsp;
  <span id="community-count">0</span> communities
</div>

<div id="search-box">
  <input type="text" id="search" placeholder="Search entities..." />
</div>

<div id="legend">
  <div class="item"><div class="dot" style="background:#6366f1"></div> pattern</div>
  <div class="item"><div class="dot" style="background:#22d3ee"></div> technology</div>
  <div class="item"><div class="dot" style="background:#f59e0b"></div> decision</div>
  <div class="item"><div class="dot" style="background:#10b981"></div> concept</div>
  <div class="item"><div class="dot" style="background:#f43f5e"></div> project</div>
  <div class="item"><div class="dot" style="background:#a78bfa"></div> person</div>
</div>

<div id="sidebar">
  <button class="close-btn" onclick="document.getElementById('sidebar').classList.remove('open')">&times;</button>
  <h2 id="sb-name"></h2>
  <div class="type" id="sb-type"></div>
  <div class="desc" id="sb-desc"></div>
  <div class="section-title">CONNECTIONS</div>
  <div id="sb-connections"></div>
  <div class="section-title">COMMUNITY</div>
  <div class="community" id="sb-community"></div>
  <div class="community-summary" id="sb-community-summary"></div>
</div>

<div id="graph"></div>

<script>
const TYPE_COLORS = {
  pattern: '#6366f1',
  technology: '#22d3ee',
  decision: '#f59e0b',
  concept: '#10b981',
  project: '#f43f5e',
  person: '#a78bfa',
};

const COMMUNITY_COLORS = [
  '#6366f1','#22d3ee','#f59e0b','#10b981','#f43f5e','#a78bfa',
  '#fb923c','#38bdf8','#4ade80','#e879f9','#fbbf24','#34d399',
  '#f472b6','#60a5fa','#a3e635','#c084fc','#fb7185','#2dd4bf',
];

const graphData = GRAPH_DATA_PLACEHOLDER;

// Build vis.js datasets
const nodes = new vis.DataSet(graphData.nodes.map(n => ({
  id: n.id,
  label: n.name,
  title: n.description,
  color: {
    background: TYPE_COLORS[n.type] || '#555',
    border: TYPE_COLORS[n.type] || '#555',
    highlight: { background: '#fff', border: TYPE_COLORS[n.type] || '#555' },
  },
  font: { color: '#ccc', size: Math.max(12, Math.min(10 + (n.degree || 0) * 2, 28)) },
  size: Math.max(8, Math.min(6 + (n.degree || 0) * 3, 40)),
  _data: n,
})));

const edges = new vis.DataSet(graphData.edges.map(e => ({
  from: e.source_id,
  to: e.target_id,
  title: e.description,
  width: e.is_wiki_link ? 2.5 : 1,
  color: { color: e.is_wiki_link ? '#444' : '#2a2a2a', highlight: '#888' },
  dashes: !e.is_wiki_link,
  smooth: { type: 'continuous' },
})));

document.getElementById('node-count').textContent = graphData.nodes.length;
document.getElementById('edge-count').textContent = graphData.edges.length;
document.getElementById('community-count').textContent = graphData.community_count;

const container = document.getElementById('graph');
const network = new vis.Network(container, { nodes, edges }, {
  physics: {
    solver: 'forceAtlas2Based',
    forceAtlas2Based: { gravitationalConstant: -80, centralGravity: 0.008, springLength: 160, damping: 0.5 },
    stabilization: { iterations: 200 },
  },
  interaction: { hover: true, tooltipDelay: 100, zoomView: true },
  nodes: { shape: 'dot', borderWidth: 2 },
  edges: { selectionWidth: 2 },
});

// Click: show sidebar
network.on('click', function(params) {
  if (params.nodes.length === 0) {
    document.getElementById('sidebar').classList.remove('open');
    return;
  }
  const nodeId = params.nodes[0];
  const node = nodes.get(nodeId);
  const data = node._data;

  document.getElementById('sb-name').textContent = data.name;
  document.getElementById('sb-type').textContent = data.type + (data.degree ? ' · degree ' + data.degree : '');
  document.getElementById('sb-desc').textContent = data.description || 'No description';

  // Connections
  const connected = network.getConnectedNodes(nodeId);
  const connHtml = connected.map(cid => {
    const cn = nodes.get(cid);
    const edgesBetween = graphData.edges.filter(e =>
      (e.source_id === nodeId && e.target_id === cid) ||
      (e.source_id === cid && e.target_id === nodeId)
    );
    const desc = edgesBetween.map(e => e.description).join('; ') || '';
    return '<div class="connection">' + cn.label + (desc ? ' — ' + desc : '') + '</div>';
  }).join('');
  document.getElementById('sb-connections').innerHTML = connHtml || '<div class="connection">No connections</div>';

  // Community
  const commL1 = data.community_l1 || 'None';
  document.getElementById('sb-community').textContent = 'L0: ' + (data.community_l0 || '?') + ' · L1: ' + commL1 + ' · L2: ' + (data.community_l2 || '?');

  const comm = graphData.communities.find(c => c.id === commL1);
  document.getElementById('sb-community-summary').textContent = comm ? comm.summary : '';

  document.getElementById('sidebar').classList.add('open');
});

// Search
document.getElementById('search').addEventListener('input', function(e) {
  const term = e.target.value.toLowerCase();
  if (!term) {
    nodes.forEach(n => nodes.update({ id: n.id, opacity: 1, font: { color: '#ccc' } }));
    return;
  }
  nodes.forEach(n => {
    const match = n.label.toLowerCase().includes(term) || (n._data.description || '').toLowerCase().includes(term);
    nodes.update({ id: n.id, opacity: match ? 1 : 0.15, font: { color: match ? '#fff' : '#333' } });
  });
});
</script>
</body>
</html>"""


def generate_visualization(db_path: str, output_path: str = None) -> str:
    """Generate an interactive HTML visualization of the knowledge graph."""
    conn = sqlite3.connect(db_path)

    # Load nodes
    nodes = []
    for row in conn.execute(
        "SELECT id, name, type, description, degree, community_l0, community_l1, community_l2 FROM nodes"
    ).fetchall():
        nodes.append({
            "id": row[0], "name": row[1], "type": row[2] or "concept",
            "description": row[3] or "", "degree": row[4] or 0,
            "community_l0": row[5], "community_l1": row[6], "community_l2": row[7],
        })

    # Load edges
    edges = []
    for row in conn.execute(
        "SELECT id, source_id, target_id, description, weight, is_wiki_link FROM edges"
    ).fetchall():
        edges.append({
            "id": row[0], "source_id": row[1], "target_id": row[2],
            "description": row[3] or "", "weight": row[4] or 1.0,
            "is_wiki_link": bool(row[5]),
        })

    # Load communities
    communities = []
    for row in conn.execute(
        "SELECT id, level, summary, node_count FROM communities WHERE summary IS NOT NULL"
    ).fetchall():
        communities.append({
            "id": row[0], "level": row[1], "summary": row[2], "node_count": row[3],
        })

    community_count = conn.execute("SELECT COUNT(DISTINCT community_l1) FROM nodes WHERE community_l1 IS NOT NULL").fetchone()[0]

    conn.close()

    graph_data = json.dumps({
        "nodes": nodes,
        "edges": edges,
        "communities": communities,
        "community_count": community_count,
    }, ensure_ascii=False)

    html = HTML_TEMPLATE.replace("GRAPH_DATA_PLACEHOLDER", graph_data)

    if output_path is None:
        output_path = str(Path(db_path).parent / "graph.html")

    Path(output_path).write_text(html, encoding="utf-8")
    return output_path


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python visualize.py <path-to-index.db> [output.html]")
        print("Example: python visualize.py ~/.vault/.graphrag/index.db")
        sys.exit(1)

    db_path = sys.argv[1]
    output = sys.argv[2] if len(sys.argv) > 2 else None

    if not Path(db_path).exists():
        print(f"Error: {db_path} not found. Run /codelord:index first.")
        sys.exit(1)

    result = generate_visualization(db_path, output)
    print(f"Graph visualization saved to: {result}")
    print("Open it in your browser.")
