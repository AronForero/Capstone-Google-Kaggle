from sqlalchemy import Column, Integer, String, Float, ForeignKey, DateTime, JSON, Boolean
from sqlalchemy.orm import relationship, declarative_base
from pydantic import BaseModel
from typing import Optional, Dict, Any
from datetime import datetime
import uuid

Base = declarative_base()

# SQLAlchemy Models

class User(Base):
    __tablename__ = 'users'
    
    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    split_percentage = Column(Float, nullable=False) # 0.0 to 1.0
    couple_id = Column(String, nullable=False) # Links two users together
    
    expenses = relationship("Expense", back_populates="payer", foreign_keys="[Expense.payer_id]")

class Expense(Base):
    __tablename__ = 'expenses'
    
    id = Column(Integer, primary_key=True)
    date = Column(DateTime, default=datetime.utcnow)
    amount = Column(Float, nullable=False)
    concept = Column(String, nullable=False)
    category = Column(String, nullable=False)
    subcategory = Column(String, nullable=True)
    payer_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    shared_expense = Column(Boolean, default=True)
    partner_id = Column(Integer, ForeignKey('users.id'), nullable=True)
    partner_share = Column(Float, nullable=True)
    description = Column(String, nullable=True)
    
    payer = relationship("User", back_populates="expenses", foreign_keys=[payer_id])
    partner = relationship("User", foreign_keys=[partner_id])

# Pydantic Models

class TransactionType(BaseModel):
    classification: str # "Balance" or "Expense"
    month: Optional[str] = None # "YYYY-MM"

class ExpenseData(BaseModel):
    amount: float
    concept: str
    category: str
    subcategory: Optional[str] = None
    payer_name: Optional[str] = None # Inferred from sender or text

class SplitExpenseData(BaseModel):
    total_amount: float
    payer_id: int
    payer_amount: float
    partner_id: int
    partner_amount: float
    description: str

class MonthlySummary(BaseModel):
    month: str
    total_spend: float
    category_breakdown: Dict[str, float]
    balance_owed: float
    debtor_name: str
    creditor_name: str
