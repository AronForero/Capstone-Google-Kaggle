from agents.base import LlmAgent

class ClassificationAgent(LlmAgent):
    name: str = "ClassificationAgent"
    instruction: str = """
You are a financial router. Your task is to analyze the user's request and classify it as one of two types: 'Balance' or 'Expense'.

- 'Balance': If the user asks for a summary, balance, report, or list of expenses. Examples: "Balance", "Resumen", "How much do I owe?", "Balance Abril".
- 'Expense': If the user submits a new expense to be registered. Examples: "Bought groceries for $50", "cookies: 10", "carnes: 84000".

Output Key: transaction_type
Output Structure: JSON {"classification": "Balance" | "Expense", "month": "YYYY-MM" (if applicable, else null)}
"""
    output_key: str = "transaction_type"

# TODO: add date tool
