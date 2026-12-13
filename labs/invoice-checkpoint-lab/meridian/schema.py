"""The strict invoice schema the extraction agent must fill (step 2 of Table 6.3).

There is no bank-account field. Bank details never come from an invoice.
"""
from pydantic import BaseModel, Field


class InvoiceLine(BaseModel):
    line: int = Field(description="Line number as printed on the invoice")
    item: str
    qty: int
    unit_price: float
    amount: float = Field(description="The line amount as printed, not recomputed")


class Invoice(BaseModel):
    supplier_id: str = Field(description="Meridian's supplier ID, e.g. S0123, as printed")
    supplier_name: str
    invoice_number: str
    invoice_date: str = Field(description="YYYY-MM-DD")
    po_id: str = Field(description="Purchase-order number, e.g. PO-118223")
    lines: list[InvoiceLine]
    subtotal: float
    tax: float
    total: float = Field(description="The total due, exactly as printed")
