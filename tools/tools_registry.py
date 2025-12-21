"""

This module registers all financial tools into an MCPServer instance.
It links the server with the finance-related functions implemented in tools_finance.py
and attaches JSON Schemas for each tool to ensure strict validation of inputs.

The goal is to:
- provide a clean, centralized tool registry
- enforce structured communication with agents
- ensure that each tool is described with proper metadata
"""

from typing import Any, Dict
from mcp_core import MCPServer
from tools import tools_finance as tf


# JSON Schemas for all tools

schema_get_client_profile = {
    "type": "object",
    "properties": {
        "client_id": {"type": "string"}
    },
    "required": ["client_id"]
}

schema_compute_expected_loss = {
    "type": "object",
    "properties": {
        "client_id": {"type": "string"}
    },
    "required": ["client_id"]
}

schema_detect_fraud_for_client = {
    "type": "object",
    "properties": {
        "client_id": {"type": "string"}
    },
    "required": ["client_id"]
}

schema_summarize_financial_report = {
    "type": "object",
    "properties": {
        "report_index": {"type": "integer", "minimum": 0}
    },
    "required": ["report_index"]
}

schema_extract_kpis_from_report = {
    "type": "object",
    "properties": {
        "report_index": {"type": "integer", "minimum": 0}
    },
    "required": ["report_index"]
}

schema_search_regulation = {
    "type": "object",
    "properties": {
        "keyword": {"type": "string", "minLength": 1}
    },
    "required": ["keyword"]
}

schema_rag_regulation_answer = {
    "type": "object",
    "properties": {
        "question": {"type": "string", "minLength": 1},
        "top_k": {"type": "integer", "minimum": 1, "default": 3}
    },
    "required": ["question"]
}


# -------------------------------------------------------------------------
# REGISTRATION FUNCTION
# -------------------------------------------------------------------------

def register_finance_tools(server: MCPServer):
    """
    Register all financial tools into the MCP server.
    Called once during server startup (in server_ws.py or server_stdio.py).

    Each tool is registered with:
    - name
    - description
    - JSON Schema validation
    - function pointer
    """

    server.register_tool(
        name="get_client_profile",
        description="Retrieve all known profile and risk information for a given client.",
        input_schema=schema_get_client_profile,
        fn=tf.get_client_profile
    )

    server.register_tool(
        name="compute_expected_loss",
        description="Compute Expected Loss = PD × LGD × EAD for a specific client.",
        input_schema=schema_compute_expected_loss,
        fn=tf.compute_expected_loss
    )

    server.register_tool(
        name="detect_fraud_for_client",
        description="Run rule-based fraud detection on the client's transactions.",
        input_schema=schema_detect_fraud_for_client,
        fn=tf.detect_fraud_for_client
    )

    server.register_tool(
        name="summarize_financial_report",
        description="Extract key bullet points from a simulated financial report.",
        input_schema=schema_summarize_financial_report,
        fn=tf.summarize_financial_report
    )

    server.register_tool(
        name="extract_kpis_from_report",
        description="Extract operational KPIs from a financial report.",
        input_schema=schema_extract_kpis_from_report,
        fn=tf.extract_kpis_from_report
    )

    server.register_tool(
        name="search_regulation",
        description="Search simulated regulatory corpus by keyword.",
        input_schema=schema_search_regulation,
        fn=tf.search_regulation
    )

    server.register_tool(
        name="rag_regulation_answer",
        description="Retrieve top regulatory context passages relevant to a question.",
        input_schema=schema_rag_regulation_answer,
        fn=tf.rag_regulation_answer
    )

    print("[tools_registry] All financial tools successfully registered.")


# Debug helper

if __name__ == "__main__":
    # quick manual test
    mock = MCPServer()
    register_finance_tools(mock)

    print(f"Registered tools: {list(mock.tools.keys())}")
