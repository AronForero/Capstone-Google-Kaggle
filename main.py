from agents.classification_agent import ClassificationAgent
from agents.expense_flow import ExpenseFlow
from agents.balance_flow import BalanceFlow
from agents.base import Agent
from models import User
from config import Config
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import uuid

# Database Setup
engine = create_engine(Config.DATABASE_URL)
Session = sessionmaker(bind=engine)

class CouplesFinanceOrchestrator(Agent):
    def __init__(self):
        super().__init__(name="CouplesFinanceOrchestrator")
        self.classification_agent = ClassificationAgent()
        self.expense_flow = ExpenseFlow()
        self.balance_flow = BalanceFlow()

    def execute(self, input_data: dict) -> dict:
        # Input: {"text": "...", "sender": "..."}
        
        # 1. Classify
        print(f"--- Classifying Request: {input_data.get('text')} ---")
        classification_result = self.classification_agent.execute(input_data["text"])
        transaction_type = classification_result.get("transaction_type")
        
        if not transaction_type:
            return {"error": "Could not classify request."}
            
        print(f"--- Classification: {transaction_type} ---")
        
        # Merge classification into context
        context = input_data.copy()
        context.update(classification_result)
        
        # 2. Route
        classification = transaction_type.get("classification")
        
        if classification == "Expense":
            print("--- Executing Expense Flow ---")
            result = self.expense_flow.execute(context)
            return result
        elif classification == "Balance":
            print("--- Executing Balance Flow ---")
            result = self.balance_flow.execute(context)
            return result
        else:
            return {"error": f"Unknown classification: {classification}"}

def seed_users():
    """Seeds the database with initial users if empty."""
    session = Session()
    try:
        if session.query(User).count() == 0:
            print("Seeding initial users...")
            couple_id = str(uuid.uuid4())
            
            # Default users based on user prompt context (Aru and Mon)
            # Percentages: Aru 63%, Mon 37% (Example, can be changed)
            user1 = User(name="Aru", split_percentage=0.5, couple_id=couple_id)
            user2 = User(name="Mon", split_percentage=0.5, couple_id=couple_id)
            
            session.add(user1)
            session.add(user2)
            session.commit()
            print(f"Seeded users: Aru (50%), Mon (50%) with couple_id {couple_id}")
        else:
            print("Users already exist.")
    except Exception as e:
        print(f"Error seeding users: {e}")
    finally:
        session.close()

if __name__ == "__main__":
    # Note: This requires the DB to be running and migrated.
    # If DB is not ready, this might fail, but the code is here.
    # try:
    #     seed_users()
    # except Exception as e:
    #     print(f"Warning: Could not seed users. DB might not be ready. {e}")

    # Example usage
    orchestrator = CouplesFinanceOrchestrator()
    
    # Test Expense
    # input_msg = {"text": "carnes: 84000", "sender": "Aru"}
    # print(orchestrator.execute(input_msg))

    # input_msg = {"text": "Arroz masxmenos: 100000", "sender": "Aru"}
    # print(orchestrator.execute(input_msg))

    # input_msg = {"text": "estanteria cocina: 200000", "sender": "Mon"}
    # print(orchestrator.execute(input_msg))

    # input_msg = {"text": "entradas cine: 30000", "sender": "Aru"}
    # print(orchestrator.execute(input_msg))
    
    # Test Balance
    input_msg = {"text": "Resumen", "sender": "Mon"}
    print(orchestrator.execute(input_msg))
