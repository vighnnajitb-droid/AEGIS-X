"""Phase 4 Neural Threat Graph builder and analytics (SQLite/PostgreSQL primary, Neo4j optional)."""

from collections import defaultdict, deque
from typing import Any
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.investigation import (
    Complaint,
    ComplaintIndicator,
    Indicator,
    Investigation,
)
from app.models.phase2 import EvidenceRecord


async def build_threat_graph(
    db: AsyncSession,
    investigation_id: uuid.UUID | None = None,
    complaint_id: uuid.UUID | None = None,
    node_types: set[str] | None = None,
    search: str | None = None,
) -> dict[str, Any]:
    """Construct an interactive Cytoscape-ready relationship graph from real DB entities."""
    nodes: dict[str, dict[str, Any]] = {}
    edges: dict[str, dict[str, Any]] = {}

    def _add_node(node_id: str, label: str, category: str, meta: dict[str, Any]) -> None:
        if node_types and category not in node_types:
            return
        nodes[node_id] = {
            "data": {"id": node_id, "label": label, "category": category, **meta}
        }

    def _add_edge(
        edge_id: str,
        source: str,
        target: str,
        rel_type: str,
        source_ref: str,
        timestamp: str,
    ) -> None:
        if source not in nodes or target not in nodes:
            return
        edges[edge_id] = {
            "data": {
                "id": edge_id,
                "source": source,
                "target": target,
                "relationship": rel_type,
                "source_reference": source_ref,
                "timestamp": timestamp,
            }
        }

    comp_stmt = select(Complaint)
    inv_stmt = select(Investigation)
    if investigation_id:
        inv_stmt = inv_stmt.where(Investigation.id == investigation_id)
    if complaint_id:
        comp_stmt = comp_stmt.where(Complaint.id == complaint_id)

    investigations = (await db.execute(inv_stmt)).scalars().all()
    inv_complaint_ids = {i.complaint_id for i in investigations if i.complaint_id}
    if investigation_id and inv_complaint_ids:
        comp_stmt = select(Complaint).where(Complaint.id.in_(inv_complaint_ids))
    complaints = (await db.execute(comp_stmt)).scalars().all()
    comp_ids = [c.id for c in complaints]

    for c in complaints:
        _add_node(
            f"complaint:{c.id}",
            c.reference_number,
            "complaint",
            {"category_detail": c.category, "status": c.status},
        )

    for inv in investigations:
        _add_node(
            f"investigation:{inv.id}",
            inv.case_number,
            "investigation",
            {"title": inv.title, "status": inv.status, "priority": inv.priority},
        )
        if inv.complaint_id:
            _add_edge(
                f"edge:inv:{inv.id}:comp:{inv.complaint_id}",
                f"complaint:{inv.complaint_id}",
                f"investigation:{inv.id}",
                "BELONGS_TO_INVESTIGATION",
                f"investigation:{inv.case_number}",
                inv.created_at.isoformat(),
            )

    links_rows = []
    if comp_ids:
        links_rows = (
            await db.execute(
                select(ComplaintIndicator, Indicator)
                .join(Indicator, ComplaintIndicator.indicator_id == Indicator.id)
                .where(ComplaintIndicator.complaint_id.in_(comp_ids))
            )
        ).all()

    ind_to_complaints: dict[uuid.UUID, list[uuid.UUID]] = defaultdict(list)
    for link, ind in links_rows:
        norm_val = ind.normalized_value or ind.value
        _add_node(
            f"indicator:{ind.id}",
            norm_val[:42],
            ind.indicator_type,
            {
                "normalized_value": norm_val,
                "verification_status": ind.verification_status,
            },
        )
        _add_edge(
            f"edge:comp:{link.complaint_id}:ind:{ind.id}:{link.source_field}",
            f"complaint:{link.complaint_id}",
            f"indicator:{ind.id}",
            "CONTAINS_INDICATOR",
            f"field:{link.source_field}",
            link.extracted_at.isoformat(),
        )
        if link.complaint_id not in ind_to_complaints[ind.id]:
            ind_to_complaints[ind.id].append(link.complaint_id)

    # SHARES_INDICATOR edges between complaints sharing an indicator
    shared_count = 0
    adjacency: dict[str, set[str]] = defaultdict(set)
    for ind_id, c_list in ind_to_complaints.items():
        if len(c_list) > 1:
            shared_count += 1
            for i in range(len(c_list)):
                for j in range(i + 1, len(c_list)):
                    a, b = f"complaint:{c_list[i]}", f"complaint:{c_list[j]}"
                    adjacency[a].add(b)
                    adjacency[b].add(a)
                    _add_edge(
                        f"edge:share:{c_list[i]}:{c_list[j]}:{ind_id}",
                        a,
                        b,
                        "SHARES_INDICATOR",
                        f"indicator:{ind_id}",
                        "",
                    )

    # Connected complaint groups (BFS)
    visited: set[str] = set()
    connected_groups = 0
    for c_node in [f"complaint:{c.id}" for c in complaints]:
        if c_node in visited or not adjacency[c_node]:
            continue
        connected_groups += 1
        q = deque([c_node])
        while q:
            curr = q.popleft()
            if curr in visited:
                continue
            visited.add(curr)
            for nxt in adjacency[curr]:
                if nxt not in visited:
                    q.append(nxt)

    # Evidence nodes
    ev_stmt = select(EvidenceRecord)
    if investigation_id:
        ev_stmt = ev_stmt.where(EvidenceRecord.investigation_id == investigation_id)
    ev_rows = (await db.execute(ev_stmt)).scalars().all()
    for ev in ev_rows:
        _add_node(
            f"evidence:{ev.id}",
            ev.title[:36],
            "evidence",
            {"sha256_prefix": ev.sha256_hash[:12], "evidence_type": ev.evidence_type},
        )
        if ev.investigation_id:
            _add_edge(
                f"edge:ev:{ev.id}:inv:{ev.investigation_id}",
                f"investigation:{ev.investigation_id}",
                f"evidence:{ev.id}",
                "SUPPORTED_BY_EVIDENCE",
                ev.source_reference,
                ev.collected_at.isoformat(),
            )
        elif ev.complaint_id:
            _add_edge(
                f"edge:ev:{ev.id}:comp:{ev.complaint_id}",
                f"complaint:{ev.complaint_id}",
                f"evidence:{ev.id}",
                "SUPPORTED_BY_EVIDENCE",
                ev.source_reference,
                ev.collected_at.isoformat(),
            )

    node_list = list(nodes.values())
    if search and search.strip():
        needle = search.strip().lower()
        matching_ids = {
            n["data"]["id"]
            for n in node_list
            if needle in str(n["data"].get("label", "")).lower()
            or needle in str(n["data"].get("normalized_value", "")).lower()
        }
        node_list = [n for n in node_list if n["data"]["id"] in matching_ids]
        valid_ids = {n["data"]["id"] for n in node_list}
        edge_list = [
            e
            for e in edges.values()
            if e["data"]["source"] in valid_ids and e["data"]["target"] in valid_ids
        ]
    else:
        edge_list = list(edges.values())

    frequent_indicators = sorted(
        [
            {"indicator_id": str(iid), "complaint_count": len(clist)}
            for iid, clist in ind_to_complaints.items()
        ],
        key=lambda x: x["complaint_count"],
        reverse=True,
    )[:10]

    return {
        "nodes": node_list,
        "edges": edge_list,
        "analytics": {
            "total_nodes": len(node_list),
            "total_edges": len(edge_list),
            "shared_indicator_count": shared_count,
            "connected_complaint_groups": connected_groups,
            "top_indicators": frequent_indicators,
        },
        "disclaimer": (
            "Graph connectivity reflects shared extracted strings and documented links only. "
            "It does not prove common ownership, attribution, or criminal activity."
        ),
    }
