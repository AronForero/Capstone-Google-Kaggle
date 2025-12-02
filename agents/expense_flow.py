from agents.base import LlmAgent, Agent, SequentialAgent
from models import Expense, User, ExpenseData, SplitExpenseData
from config import Config
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from datetime import datetime
import json

# Database Setup
engine = create_engine(Config.DATABASE_URL)
Session = sessionmaker(bind=engine)

class DataExtractionAgent(LlmAgent):
    def __init__(self, plugins=None):
        super().__init__(
            name="DataExtractionAgent",
            instruction="""
Extract the value, concept, category, subcategory, and payer from the user's expense message.
You MUST use the following categories and their corresponding subcategories:
Extract the following fields from the expense text:
- amount (float)
- concept (string)
- category (string, infer from concept if not present. Categories: ALIMENTACION, TRANSPORTE, HOGAR, ENTRETENIMIENTO, SALUD, OTROS)
- subcategory (string, optional)
- payer_name (string, optional)

Input will be a JSON object with "text" and "sender".
Use "sender" to infer the payer if not explicitly stated in the text.

Output Structure: JSON {
    "amount": float,
    "concept": str,
    "category": str,
    "subcategory": str | null,
    "payer_name": str (inferred from sender or text)
}
""",
            output_key="extracted_data"
        )

class FinancialLogicAgent(Agent):
    def __init__(self):
        super().__init__(name="FinancialLogicAgent")

    def execute(self, input_data: dict) -> dict:
        extracted = input_data.get("extracted_data")
        if not extracted:
            return {"error": "No extracted data found"}

        session = Session()
        try:
            # Find payer
            payer_name = extracted.get("payer_name")
            payer = session.query(User).filter(User.name == payer_name).first()
            
            if not payer:
                # Fallback: try to find by sender if payer_name is ambiguous
                sender = input_data.get("sender")
                payer = session.query(User).filter(User.name == sender).first()
            
            if not payer:
                return {"error": f"Payer '{payer_name}' not found in database."}

            # Find partner (same couple_id)
            partner = session.query(User).filter(User.couple_id == payer.couple_id, User.id != payer.id).first()
            
            if not partner:
                return {"error": "Partner not found for this user."}

            # Calculate split
            amount = float(extracted["amount"])
            
            # Logic: Payer paid full amount. 
            # Payer's share = amount * payer.split_percentage
            # Partner's share = amount * partner.split_percentage
            # Debt: Partner owes Payer their share.

            # Como se quien le debe a quien y como se calcularia? 
            # desglozar el split en otra tabla?
            
            payer_share = amount * payer.split_percentage
            partner_share = amount * partner.split_percentage
            
            # Prepare data for new columns
            expense_details = {
                "total_amount": amount,
                "payer_id": payer.id,
                "shared_expense": True, # Default to True for now, can be inferred later
                "partner_id": partner.id,
                "partner_share": partner_share,
                "description": f"{partner.name} owes {payer.name} {partner_share:.2f}"
            }
            
            return {"expense_details": expense_details, "payer_obj": payer} # Pass payer object for DB agent
        except Exception as e:
            return {"error": str(e)}
        finally:
            session.close()

class ExpenseDBAgent(Agent):
    def __init__(self):
        super().__init__(name="ExpenseDBAgent")

    def execute(self, input_data: dict) -> dict:
        expense_details = input_data.get("expense_details")
        extracted = input_data.get("extracted_data")
        
        if not expense_details or not extracted:
            return {"db_status": "Skipped (Missing data)"}

        session = Session()
        try:
            new_expense = Expense(
                amount=expense_details["total_amount"],
                concept=extracted["concept"],
                category=extracted["category"],
                subcategory=extracted.get("subcategory"),
                payer_id=expense_details["payer_id"],
                shared_expense=expense_details["shared_expense"],
                partner_id=expense_details["partner_id"],
                partner_share=expense_details["partner_share"],
                description=expense_details["description"]
            )
            session.add(new_expense)
            session.commit()
            return {"db_status": "Success", "expense_id": new_expense.id}
        except Exception as e:
            session.rollback()
            return {"db_status": f"Failed: {str(e)}"}
        finally:
            session.close()

class SummaryAgent(LlmAgent):
    def __init__(self):
        super().__init__(
            name="SummaryAgent",
            instruction="""
Generate a friendly confirmation message for the user about the registered expense.
Include the concept, total amount, and the calculated amount each person is responsible for.
Use the current chat context and the expense_details.
""",
            output_key="confirmation_summary"
        )

class ExpenseFlow(SequentialAgent):
    def __init__(self):
        super().__init__(
            name="ExpenseFlow",
            steps=[
                DataExtractionAgent(),
                FinancialLogicAgent(),
                ExpenseDBAgent(),
                SummaryAgent()
            ]
        )
