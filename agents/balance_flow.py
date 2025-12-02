from agents.base import LlmAgent, Agent, SequentialAgent
from models import Expense, User
from config import Config
from sqlalchemy import create_engine, extract
from sqlalchemy.orm import sessionmaker
from datetime import datetime
import json

# Database Setup
engine = create_engine(Config.DATABASE_URL)
Session = sessionmaker(bind=engine)

class ExpenseDBReaderAgent(Agent):
    def __init__(self):
        super().__init__(name="ExpenseDBReaderAgent")

    def execute(self, input_data: dict) -> dict:
        transaction_type = input_data.get("transaction_type")
        month_str = transaction_type.get("month") if transaction_type else None
        
        # Default to current month if not specified
        if not month_str:
            now = datetime.now()
            month_str = now.strftime("%Y-%m")
            year = now.year
            month = now.month
        else:
            try:
                dt = datetime.strptime(month_str, "%Y-%m")
                year = dt.year
                month = dt.month
            except ValueError:
                now = datetime.now()
                year = now.year
                month = now.month

        session = Session()
        try:
            # Get expenses for the month
            expenses = session.query(Expense).filter(
                extract('year', Expense.date) == year,
                extract('month', Expense.date) == month
            ).all()
            
            # Get users (we need them for names and percentages)
            # Assuming we are dealing with a single couple for now or filtering by sender's couple_id
            # For simplicity, we'll fetch all users or filter by the sender if provided
            sender = input_data.get("sender")
            if sender:
                user = session.query(User).filter(User.name == sender).first()
                if user:
                    couple_id = user.couple_id
                    users = session.query(User).filter(User.couple_id == couple_id).all()
                    # Filter expenses by these users
                    user_ids = [u.id for u in users]
                    expenses = [e for e in expenses if e.payer_id in user_ids]
                else:
                    users = session.query(User).all() # Fallback
            else:
                users = session.query(User).all() # Fallback

            return {
                "monthly_expenses_raw": expenses, 
                "users": users,
                "report_month": f"{year}-{month:02d}"
            }
        except Exception as e:
            return {"error": str(e)}
        finally:
            session.close()

class BalanceLogicAgent(Agent):
    def __init__(self):
        super().__init__(name="BalanceLogicAgent")

    def execute(self, input_data: dict) -> dict:
        expenses = input_data.get("monthly_expenses_raw", [])
        users = input_data.get("users", [])
        
        if not users:
            return {"error": "No users found for balance calculation."}
            
        # Map users by ID
        user_map = {u.id: u for u in users}
        
        # Initialize counters
        total_spend = 0.0
        spend_by_user = {u.name: 0.0 for u in users}
        debt_by_user = {u.name: 0.0 for u in users} # How much they SHOULD pay (their share)
        category_breakdown = {}
        
        for expense in expenses:
            amount = expense.amount
            total_spend += amount
            
            # Who paid?
            payer = user_map.get(expense.payer_id)
            if payer:
                spend_by_user[payer.name] += amount
            
            # Category
            cat = expense.category or "Otros"
            category_breakdown[cat] = category_breakdown.get(cat, 0.0) + amount
            
            # Debt calculation is handled in the next loop for net position accuracy
 

        # Re-implementing the user's specific logic structure for clarity
        # "aru_debe" in their code seemed to mean "Amount Aru Ought To Pay" or "Amount Aru Owes to Mon"?
        # "deuda_total = abs(aru_debe - mon_debe)" -> This suggests they track "Debt to the other"
        
        # Let's do a standard "Net Position" calculation which is robust.
        # Net Position = Total Paid - Total Share of Expenses
        
        user_positions = {u.name: 0.0 for u in users}
        
        for expense in expenses:
            amount = expense.amount
            payer = user_map.get(expense.payer_id)
            
            # Credit the payer
            if payer:
                user_positions[payer.name] += amount
            
            # Debit each user their share
            
            if expense.shared_expense:
                # It's a shared expense
                partner_id = expense.partner_id
                partner_share = expense.partner_share or 0.0
                
                partner = user_map.get(partner_id)
                if partner:
                    # Debit Partner
                    user_positions[partner.name] -= partner_share
                    
                    # Debit Payer (the rest)
                    payer_share = amount - partner_share
                    if payer:
                        user_positions[payer.name] -= payer_share
                else:
                    # Fallback if partner not found (shouldn't happen with FK)
                    # Treat as personal expense.
                    if payer:
                        user_positions[payer.name] -= amount
            else:
                # Personal expense (not shared)
                # Debit payer full amount
                if payer:
                    user_positions[payer.name] -= amount
                
        # Determine who owes whom
        # In a 2-person system, one will be positive, one negative (sum is 0)
        debtor = None
        creditor = None
        amount_owed = 0.0
        
        sorted_users = sorted(user_positions.items(), key=lambda x: x[1])
        if len(sorted_users) >= 2:
            debtor_name, debtor_balance = sorted_users[0] # Negative
            creditor_name, creditor_balance = sorted_users[-1] # Positive
            
            amount_owed = abs(debtor_balance)
            debtor = debtor_name
            creditor = creditor_name
        
        final_balance = {
            "month": input_data.get("report_month"),
            "total_spend": total_spend,
            "spend_by_user": spend_by_user,
            "category_breakdown": category_breakdown,
            "balance_summary": f"{debtor} owes {creditor} {amount_owed:.2f}" if debtor else "Settled",
            "debtor": debtor,
            "creditor": creditor,
            "amount_owed": amount_owed,
            "sorted_users": sorted_users
        }
        
        return {"final_balance_json": final_balance}

class ReportAgent(LlmAgent):
    def __init__(self):
        super().__init__(
            name="ReportAgent",
            instruction="""
Using the final_balance_json, generate a clear and easy-to-read report for the user.
Detail the total spend, category breakdown, and the exact current balance owed between the couple.
Make it friendly and structured.
""",
            output_key="report_summary"
        )

class BalanceFlow(SequentialAgent):
    def __init__(self):
        super().__init__(
            name="BalanceFlow",
            steps=[
                ExpenseDBReaderAgent(),
                BalanceLogicAgent(),
                # ReportAgent()
            ]
        )
