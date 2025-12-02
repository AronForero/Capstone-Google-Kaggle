import unittest
from unittest.mock import MagicMock, patch
from agents.classification_agent import ClassificationAgent
from agents.expense_flow import DataExtractionAgent, FinancialLogicAgent
from agents.balance_flow import BalanceLogicAgent
from models import User, Expense

class TestAgents(unittest.TestCase):
    
    def setUp(self):
        self.classification_agent = ClassificationAgent()
        self.extraction_agent = DataExtractionAgent()
        self.financial_agent = FinancialLogicAgent()
        self.balance_agent = BalanceLogicAgent()

    @patch('agents.classification_agent.genai.GenerativeModel')
    def test_classification_expense(self, mock_model_cls):
        # Mock LLM response
        mock_model = mock_model_cls.return_value
        mock_model.generate_content.return_value.text = '{"classification": "Expense", "month": null}'
        
        result = self.classification_agent.execute("carnes: 84000")
        self.assertEqual(result["transaction_type"]["classification"], "Expense")

    @patch('agents.classification_agent.genai.GenerativeModel')
    def test_classification_balance(self, mock_model_cls):
        mock_model = mock_model_cls.return_value
        mock_model.generate_content.return_value.text = '{"classification": "Balance", "month": "2023-04"}'
        
        result = self.classification_agent.execute("Balance Abril")
        self.assertEqual(result["transaction_type"]["classification"], "Balance")
        self.assertEqual(result["transaction_type"]["month"], "2023-04")

    @patch('agents.expense_flow.genai.GenerativeModel')
    def test_data_extraction(self, mock_model_cls):
        mock_model = mock_model_cls.return_value
        mock_model.generate_content.return_value.text = '''
        {
            "amount": 84000,
            "concept": "carnes",
            "category": "Alimentacion",
            "subcategory": null,
            "payer_name": "Aru"
        }
        '''
        
        input_data = {"text": "carnes: 84000", "sender": "Aru"}
        result = self.extraction_agent.execute(input_data)
        extracted = result["extracted_data"]
        self.assertEqual(extracted["amount"], 84000)
        self.assertEqual(extracted["payer_name"], "Aru")

    @patch('agents.expense_flow.Session')
    def test_financial_logic(self, mock_session_cls):
        # Mock DB session and users
        mock_session = mock_session_cls.return_value
        
        user1 = User(id=1, name="Aru", split_percentage=0.6, couple_id="123")
        user2 = User(id=2, name="Mon", split_percentage=0.4, couple_id="123")
        
        # Mock query return values
        # First query finds payer (Aru)
        # Second query finds partner (Mon)
        mock_session.query.return_value.filter.return_value.first.side_effect = [user1, user2]
        
        input_data = {
            "extracted_data": {
                "amount": 100.0,
                "concept": "Test",
                "category": "Test",
                "subcategory": None,
                "payer_name": "Aru"
            }
        }
        
        result = self.financial_agent.execute(input_data)
        split_data = result["split_expense_data"]
        
        self.assertEqual(split_data["total_amount"], 100.0)
        self.assertEqual(split_data["payer_name"], "Aru")
        self.assertEqual(split_data["payer_share"], 60.0) # 100 * 0.6
        self.assertEqual(split_data["partner_share"], 40.0) # 100 * 0.4

    def test_balance_logic(self):
        # Test pure logic without DB mocking needed if we pass objects
        user1 = User(id=1, name="Aru", split_percentage=0.6, couple_id="123")
        user2 = User(id=2, name="Mon", split_percentage=0.4, couple_id="123")
        users = [user1, user2]
        
        # Expense 1: Aru paid 100. Split: Aru 60, Mon 40.
        # Expense 2: Mon paid 50. Split: Aru 30, Mon 20.
        
        e1 = Expense(amount=100.0, payer_id=1, category="Food")
        e2 = Expense(amount=50.0, payer_id=2, category="Fun")
        
        expenses = [e1, e2]
        
        input_data = {
            "monthly_expenses_raw": expenses,
            "users": users,
            "report_month": "2023-05"
        }
        
        result = self.balance_agent.execute(input_data)
        balance = result["final_balance_json"]
        
        self.assertEqual(balance["total_spend"], 150.0)
        self.assertEqual(balance["spend_by_user"]["Aru"], 100.0)
        self.assertEqual(balance["spend_by_user"]["Mon"], 50.0)
        
        # Net Position Calculation:
        # Aru: Paid 100. Share: (100*0.6) + (50*0.6) = 60 + 30 = 90.
        # Aru Balance: 100 - 90 = +10. (Owed 10)
        
        # Mon: Paid 50. Share: (100*0.4) + (50*0.4) = 40 + 20 = 60.
        # Mon Balance: 50 - 60 = -10. (Owes 10)
        
        # So Mon owes Aru 10.
        
        self.assertEqual(balance["amount_owed"], 10.0)
        self.assertEqual(balance["debtor"], "Mon")
        self.assertEqual(balance["creditor"], "Aru")

if __name__ == '__main__':
    unittest.main()
