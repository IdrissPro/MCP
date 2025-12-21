

import pandas as pd
import numpy as np
import os
from typing import Dict, Any, List
from functools import cache
import re


DATA_DIR = "data_generation/data"


# LAZY LOADERS
@cache
def load_clients():
    return pd.read_csv(os.path.join(DATA_DIR, "clients.csv"))

@cache
def load_transactions():
    return pd.read_csv(os.path.join(DATA_DIR, "transactions.csv"), parse_dates=["timestamp"])

@cache
def load_risks():
    return pd.read_csv(os.path.join(DATA_DIR, "risk_metrics.csv"))

@cache
def load_regulations():
    with open(os.path.join(DATA_DIR, "regulations.txt"), "r") as f:
        return f.read().split("\n\n---\n\n")

@cache
def load_reports():
    with open(os.path.join(DATA_DIR, "reports.txt"), "r") as f:
        return f.read().split("\n\n=====\n\n")


# CLIENT PROFILE TOOL
def get_client_profile(params: Dict[str, Any]) -> Dict[str, Any]:
    """Return all known information about a given client."""
    client_id = params.get("client_id")

    clients = load_clients()
    risks = load_risks()

    c = clients[clients["client_id"] == client_id]
    r = risks[risks["client_id"] == client_id]

    if c.empty:
        return {"error": f"Client {client_id} not found."}

    profile = c.iloc[0].to_dict()

    if not r.empty:
        profile.update(r.iloc[0].to_dict())

    return {"client_id": client_id, "profile": profile}


# EXPECTED LOSS TOOL (PD × LGD × EAD)

def compute_expected_loss(params: Dict[str, Any]) -> Dict[str, Any]:
    """Compute expected credit loss for a given client."""
    client_id = params.get("client_id")

    risks = load_risks()
    row = risks[risks["client_id"] == client_id]

    if row.empty:
        return {"error": f"Client {client_id} not found."}

    row = row.iloc[0]
    el = float(row["PD"] * row["LGD"] * row["EAD"])

    return {
        "client_id": client_id,
        "PD": float(row["PD"]),
        "LGD": float(row["LGD"]),
        "EAD": float(row["EAD"]),
        "expected_loss": el
    }


# 3. FRAUD DETECTION TOOL (RULE-BASED I will make it more complex using a model afterwards)

def detect_fraud_for_client(params: Dict[str, Any]) -> Dict[str, Any]:
    """
    Simple fraud detection rules:
    - unusually large transactions (z-score > 3)
    - too many transactions in a short time window
    - transactions flagged as fraudulent in simulated dataset
    """
    client_id = params.get("client_id")

    tx = load_transactions()
    df = tx[tx["client_id"] == client_id]

    if df.empty:
        return {"error": f"No transactions for client {client_id}"}

    # rule 1: statistical anomaly in transaction amount
    mean, std = df["amount"].mean(), df["amount"].std()
    df["zscore"] = (df["amount"] - mean) / (std + 1e-6)
    anomalies = df[df["zscore"] > 3]

    # rule 2: brute-force time density check
    df_sorted = df.sort_values("timestamp")
    df_sorted["delta_min"] = df_sorted["timestamp"].diff().dt.total_seconds().div(60)
    bursts = df_sorted[df_sorted["delta_min"] < 2]

    # rule 3: already flagged as fraudulent
    flagged = df[df["fraudulent"] == True]

    return {
        "client_id": client_id,
        "flagged_transactions": flagged.to_dict(orient="records"),
        "amount_anomalies": anomalies.to_dict(orient="records"),
        "burst_activity": bursts.to_dict(orient="records"),
        "summary": {
            "flagged_count": len(flagged),
            "anomaly_count": len(anomalies),
            "burst_count": len(bursts)
        }
    }


# FINANCIAL REPORT SUMMARIZATION (RULE-BASED)

def summarize_financial_report(params: Dict[str, Any]) -> Dict[str, Any]:
    """
    Extract the main bullet points from a financial report using simple
    regex-based heuristics plus structure in the dataset.
    """
    idx = params.get("report_index", 0)
    reports = load_reports()

    if idx < 0 or idx >= len(reports):
        return {"error": f"Report index {idx} out of range."}

    text = reports[idx]

    # extract KPIs
    net_profit = re.findall(r"Bénéfice net\s*:\s*([\d.,]+)", text)
    cet1 = re.findall(r"CET1\s*:\s*([\d.,]+)%", text)
    risk_cost = re.findall(r"Coût du risque\s*:\s*([\d.,]+)", text)

    summary = {
        "net_profit": net_profit[0] if net_profit else None,
        "CET1_ratio": cet1[0] if cet1 else None,
        "risk_cost": risk_cost[0] if risk_cost else None
    }

    return {"report_index": idx, "summary": summary}


# 5. KPI EXTRACTION FROM REPORT (more general)

def extract_kpis_from_report(params: Dict[str, Any]) -> Dict[str, Any]:
    """General extraction of financial KPIs using regex patterns."""
    idx = params.get("report_index", 0)
    reports = load_reports()

    if idx < 0 or idx >= len(reports):
        return {"error": f"Report index {idx} out of range."}

    text = reports[idx]

    patterns = {
        "net_profit": r"Bénéfice net\s*:\s*([\d.,]+)",
        "operational_costs": r"Coûts opérationnels\s*:\s*([\d.,]+)",
        "cet1_ratio": r"CET1\s*:\s*([\d.,]+)%",
        "risk_cost": r"Coût du risque\s*:\s*([\d.,]+)",
    }

    kpis = {}
    for name, pat in patterns.items():
        res = re.findall(pat, text)
        kpis[name] = res[0] if res else None

    return {"report_index": idx, "kpis": kpis}


# 6. REGULATION SEARCH TOOL (keyword-based)

def search_regulation(params: Dict[str, Any]) -> Dict[str, Any]:
    """Search simulated regulatory corpus by keyword."""
    keyword = params.get("keyword", "").lower()
    if not keyword:
        return {"error": "Keyword is required."}

    regs = load_regulations()

    matches = [
        {"section_id": i, "content": sec}
        for i, sec in enumerate(regs)
        if keyword in sec.lower()
    ]

    return {"keyword": keyword, "matches": matches}


# REGULATORY RAG TOOL (mini-vector search + heuristic)
def rag_regulation_answer(params: Dict[str, Any]) -> Dict[str, Any]:
    """
    A naive RAG pipeline:
    - compute term-frequency scores on each regulatory section
    - select the top-N relevant pieces
    - return them for the agent to generate a final answer

    This tool does NOT perform LLM generation: it's meant to be called
    by an agent that combines retrieval + LLM reasoning.
    """
    question = params.get("question", "")
    if not question:
        return {"error": "Question is required."}

    regs = load_regulations()

    tokens = question.lower().split()
    scores = []

    for i, sec in enumerate(regs):
        sec_tokens = sec.lower()
        score = sum(sec_tokens.count(tok) for tok in tokens)
        scores.append((score, i, sec))

    scores.sort(reverse=True)

    top_k = params.get("top_k", 3)
    retrieved = [
        {"section_id": idx, "score": float(sc), "content": sec}
        for sc, idx, sec in scores[:top_k]
        if sc > 0
    ]

    return {"question": question, "retrieved_context": retrieved}
