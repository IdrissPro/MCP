"""
simulate_data.py
-----------------

Ce module génère plusieurs types de données réalistes utilisées dans le secteur bancaire :
- Données clients (revenus, âge, score de crédit)
- Transactions financières simulées (fraude, montants, timestamps)
- Données réglementaires textuelles (MiFID II, Bâle III, PRIIPS — versions synthétiques)
- Données de risques (probabilité de défaut, LGD, EAD)
- Rapports financiers semi-réalistes

Ces données seront utilisées dans :
- tools_finance.py
- outils RAG pour agents IA
- évaluations risques automatisées
- extractions d'informations réglementaires

Aucune donnée réelle n’est utilisée.
"""

import os
import numpy as np
import pandas as pd
import random
from datetime import datetime, timedelta
import lorem  # génération de texte pseudo-réglementaire


# CLIENTS SIMULATION
def simulate_clients(n=2000, seed=42):
    np.random.seed(seed)

    clients = pd.DataFrame({
        "client_id": [f"C{100000+i}" for i in range(n)],
        "age": np.random.randint(18, 75, size=n),
        "annual_income": np.random.normal(42000, 15000, size=n).clip(15000, 150000),
        "credit_score": np.random.normal(650, 80, size=n).clip(300, 850),
    })

    # ajout d’un indicateur risque simple
    clients["risk_bucket"] = pd.cut(
        clients["credit_score"],
        bins=[0, 580, 670, 740, 900],
        labels=["High Risk", "Medium Risk", "Low Risk", "Very Low Risk"]
    )

    return clients


# TRANSACTIONS SIMULATION
def simulate_transactions(n=15000, seed=42):
    np.random.seed(seed)

    client_ids = [f"C{100000+i}" for i in range(2000)]
    base_date = datetime.now() - timedelta(days=365)

    transactions = []

    for _ in range(n):
        client = random.choice(client_ids)

        amount = np.random.exponential(120)  # distribution réaliste des montants
        amount = round(amount + np.random.normal(0, 30), 2)
        amount = abs(amount)

        # petites probas de fraude
        is_fraud = np.random.rand() < 0.015

        if is_fraud:
            amount *= np.random.uniform(5, 25)  # fraude => montants anormaux

        timestamp = base_date + timedelta(minutes=np.random.randint(0, 365*24*60))

        transactions.append([client, timestamp, amount, is_fraud])

    return pd.DataFrame(transactions, columns=["client_id", "timestamp", "amount", "fraudulent"])



# RISK DATA SIMULATION (Credit Risk, Bâle)

def simulate_risk_metrics(n=2000, seed=42):
    np.random.seed(seed)

    clients = [f"C{100000+i}" for i in range(n)]

    pd_default = np.random.beta(2, 20, size=n)  # probabilité de défaut réaliste
    lgd = np.random.uniform(0.1, 0.6, size=n)   # perte en cas de défaut
    ead = np.random.uniform(1000, 200000, size=n)  # exposition au défaut

    return pd.DataFrame({
        "client_id": clients,
        "PD": pd_default,
        "LGD": lgd,
        "EAD": ead,
        "Expected_Loss": pd_default * lgd * ead
    })


# REGULATORY DATA SIM (MiFID II, Bâle III, etc.)

def generate_regulation_text(n_sections=20):
    """
    Génère un faux corpus réglementaire pour tests RAG.
    Chaque section ressemble à un extrait MiFID/Bâle/PRIIPS réaliste.
    """

    sections = []

    headers = [
        "Article 4 - Classification des clients",
        "Article 7 - Transparence des coûts",
        "Section III - Exigences de fonds propres (Bâle III)",
        "Annexe II - Reporting FINREP",
        "Chapitre IV - Risques opérationnels",
        "Directive PRIIPS - Exigences d'information"
    ]

    for _ in range(n_sections):
        header = random.choice(headers)
        body = lorem.paragraph()
        body2 = lorem.paragraph()

        sections.append(header + "\n\n" + body + "\n\n" + body2)

    return sections


# FINANCIAL REPORTS GENERATION
def simulate_financial_reports(n=50):
    """
    Génère des rapports mensuels pseudo-réalistes.
    Utilisé pour RAG + extraction de KPIs.
    """
    reports = []
    base_date = datetime.now() - timedelta(days=800)

    for i in range(n):
        date = base_date + timedelta(days=30 * i)
        text = (
            f"Rapport financier - {date.strftime('%B %Y')}\n"
            f"- Bénéfice net : {round(np.random.normal(4_000_000, 700_000), 2)} EUR\n"
            f"- Ratio CET1 : {round(np.random.normal(12.5, 1.2), 2)}%\n"
            f"- Coût du risque : {round(np.random.normal(800_000, 200_000), 2)} EUR\n\n"
            + lorem.paragraph()
        )
        reports.append(text)

    return reports


def main(output_dir="data_generation/data"):
    """
        Generates all the data
    """

    os.makedirs(output_dir, exist_ok=True)

    clients = simulate_clients()
    transactions = simulate_transactions()
    risks = simulate_risk_metrics()
    regulations = generate_regulation_text()
    reports = simulate_financial_reports()

    clients.to_csv(f"{output_dir}/clients.csv", index=False)
    transactions.to_csv(f"{output_dir}/transactions.csv", index=False)
    risks.to_csv(f"{output_dir}/risk_metrics.csv", index=False)

    with open(f"{output_dir}/regulations.txt", "w") as f:
        for sec in regulations:
            f.write(sec + "\n\n---\n\n")

    with open(f"{output_dir}/reports.txt", "w") as f:
        for rep in reports:
            f.write(rep + "\n\n=====\n\n")

    print("Données simulées générées dans :", output_dir)


if __name__ == "__main__":
    main()
