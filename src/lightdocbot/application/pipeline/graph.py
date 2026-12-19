"""Assemble the LangGraph documentation pipeline."""

from __future__ import annotations

from typing import Any

from langgraph.graph import END, StateGraph

from lightdocbot.application.pipeline.nodes import PipelineNodes, route_after_validate
from lightdocbot.application.pipeline.state import PipelineState


def build_documentation_graph(nodes: PipelineNodes) -> Any:
    """Create and compile the documentation StateGraph."""
    graph: StateGraph = StateGraph(PipelineState)

    graph.add_node("scan_tree", nodes.scan_tree)
    graph.add_node("parse_symbols", nodes.parse_symbols)
    graph.add_node("build_api_model", nodes.build_api_model)
    graph.add_node("plan_pages", nodes.plan_pages)
    graph.add_node("write_markdown", nodes.write_markdown)
    graph.add_node("validate_markdown", nodes.validate_markdown)
    graph.add_node("render_html", nodes.render_html)
    graph.add_node("finalize", nodes.finalize)

    graph.set_entry_point("scan_tree")
    graph.add_edge("scan_tree", "parse_symbols")
    graph.add_edge("parse_symbols", "build_api_model")
    graph.add_edge("build_api_model", "plan_pages")
    graph.add_edge("plan_pages", "write_markdown")
    graph.add_edge("write_markdown", "validate_markdown")
    graph.add_conditional_edges(
        "validate_markdown",
        route_after_validate,
        {
            "write_markdown": "write_markdown",
            "render_html": "render_html",
        },
    )
    graph.add_edge("render_html", "finalize")
    graph.add_edge("finalize", END)

    return graph.compile()
