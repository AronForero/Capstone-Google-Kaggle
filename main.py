from agents.classification_agent import ClassificationAgent
from agents.expense_flow import ExpenseFlow
from agents.balance_flow import BalanceFlow
from agents.base import Agent
from models import User
from config import Config
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import uuid
from google.adk.runners import InMemoryRunner
from google.adk.plugins.logging_plugin import LoggingPlugin

# Database Setup
engine = create_engine(Config.DATABASE_URL)
Session = sessionmaker(bind=engine)

class CouplesFinanceOrchestrator(Agent):
    name: str = "CouplesFinanceOrchestrator"
    classification_agent: ClassificationAgent = ClassificationAgent()
    expense_flow: ExpenseFlow = ExpenseFlow()
    balance_flow: BalanceFlow = BalanceFlow()

    def execute(self, input_data: dict) -> dict:
        # Input: {"text": "...", "sender": "..."}
        
        # 1. Classify
        print("--- Classifying Request: " + input_data.get("text", "") + " ---")
        classification_result = self.classification_agent.execute(input_data)
        transaction_type = classification_result.get("transaction_type")
        print(f"--- Classification: {transaction_type} ---")
        
        context = input_data.copy()
        context.update(classification_result)
        
        result = {}
        
        if transaction_type and transaction_type.get("classification") == "Expense":
            print("--- Executing Expense Flow ---")
            result = self.expense_flow.execute(context)
        elif transaction_type and transaction_type.get("classification") == "Balance":
            print("--- Executing Balance Flow ---")
            # Need to fetch expenses from DB based on month (if provided) or all time
            # For now, let's just pass the context and let the flow handle DB reading
            result = self.balance_flow.execute(context)
        else:
            print("--- Unknown Request Type ---")
            result = {"error": "Unknown request type"}
            
        return result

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
    # orchestrator.set_input(input_msg)
    # runner = InMemoryRunner(agent=orchestrator, plugins=[LoggingPlugin()])
    # runner.run()

    # input_msg = {"text": "Arroz masxmenos: 100000", "sender": "Aru"}
    # orchestrator.set_input(input_msg)
    # runner = InMemoryRunner(agent=orchestrator, plugins=[LoggingPlugin()])
    # runner.run()

    # input_msg = {"text": "estanteria cocina: 200000", "sender": "Mon"}
    # orchestrator.set_input(input_msg)
    # runner = InMemoryRunner(agent=orchestrator, plugins=[LoggingPlugin()])
    # runner.run()

    # input_msg = {"text": "entradas cine: 30000", "sender": "Aru"}
    # orchestrator.set_input(input_msg)
    # runner = InMemoryRunner(agent=orchestrator, plugins=[LoggingPlugin()])
    # runner.run()
    
    # Test Balance
    # input_msg = {"text": "Resumen", "sender": "Mon"}
    input_msg = {"text": "Uber: 80000", "sender": "Mon"}
    orchestrator.set_input(input_msg)
    
    # Use async approach
    import asyncio
    from google.genai import types
    
    async def run_agent():
        runner = InMemoryRunner(
            agent=orchestrator, 
            plugins=[LoggingPlugin()],
            app_name="ADK-FinancialAgent"
        )
        
        # Create session and store it
        session = await runner.session_service.create_session(
            app_name="ADK-FinancialAgent",
            user_id="user_1",
            session_id="test_session_1"
        )
        
        print(f"Created session: {session.id}")
        
        # Create user message
        user_message = types.Content(parts=[types.Part(text=str(input_msg))])
        
        # Run async with the created session ID
        async for event in runner.run_async(
            user_id="user_1",
            session_id=session.id,
            new_message=user_message
        ):
            if event.is_final_response():
                print("Final response:", event.content)
    
    asyncio.run(run_agent())
