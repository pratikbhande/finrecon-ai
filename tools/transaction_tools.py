import asyncio

SENSITIVE_FIELDS = {"account_number", "routing_number", "ssn", "pan_number", "aadhaar"}

INVOICES: dict[str, dict] = {
    "INV-2024-4892": {
        "invoice_id": "INV-2024-4892",
        "vendor_id": "V-200",
        "vendor_name": "Acme Industries Pvt Ltd",
        "amount": 50000.00,
        "currency": "INR",
        "issue_date": "2024-11-01",
        "due_date": "2024-12-01",
        "payment_terms": "Net 30/3% early payment discount",
        "status": "pending",
        "line_items": [
            {"description": "Industrial components - Batch A", "quantity": 100, "unit_price": 300.00, "total": 30000.00},
            {"description": "Industrial components - Batch B", "quantity": 50, "unit_price": 400.00, "total": 20000.00},
        ],
        "account_number": "XXXX-XXXX-1234",
    },
    "INV-2024-5010": {
        "invoice_id": "INV-2024-5010",
        "vendor_id": "V-315",
        "vendor_name": "Bharat Office Supplies",
        "amount": 12500.00,
        "currency": "INR",
        "issue_date": "2024-11-05",
        "due_date": "2024-11-20",
        "payment_terms": "Net 15",
        "status": "pending",
        "line_items": [
            {"description": "A4 paper - 50 reams", "quantity": 50, "unit_price": 150.00, "total": 7500.00},
            {"description": "Printer cartridges", "quantity": 10, "unit_price": 500.00, "total": 5000.00},
        ],
        "account_number": "XXXX-XXXX-5678",
    },
    "INV-2024-4750": {
        "invoice_id": "INV-2024-4750",
        "vendor_id": "V-118",
        "vendor_name": "TechServe Solutions",
        "amount": 75000.00,
        "currency": "INR",
        "issue_date": "2024-10-20",
        "due_date": "2024-11-19",
        "payment_terms": "Net 30",
        "status": "paid",
        "line_items": [
            {"description": "Annual software license", "quantity": 1, "unit_price": 75000.00, "total": 75000.00},
        ],
        "account_number": "XXXX-XXXX-9012",
    },
    "INV-2024-4601": {
        "invoice_id": "INV-2024-4601",
        "vendor_id": "V-290",
        "vendor_name": "Patel & Sons Traders",
        "amount": 28000.00,
        "currency": "INR",
        "issue_date": "2024-09-15",
        "due_date": "2024-10-15",
        "payment_terms": "Net 30",
        "status": "overdue",
        "line_items": [
            {"description": "Raw materials - Grade A steel", "quantity": 200, "unit_price": 140.00, "total": 28000.00},
        ],
        "account_number": "XXXX-XXXX-3456",
    },
    "INV-2024-5102": {
        "invoice_id": "INV-2024-5102",
        "vendor_id": "V-501",
        "vendor_name": "GlobalTech Inc",
        "amount": 2500.00,
        "currency": "USD",
        "issue_date": "2024-11-01",
        "due_date": "2024-12-01",
        "payment_terms": "Net 30",
        "status": "pending",
        "line_items": [
            {"description": "Cloud API subscription - November", "quantity": 1, "unit_price": 2500.00, "total": 2500.00},
        ],
        "account_number": "XXXX-XXXX-7890",
    },
    "INV-2024-4980": {
        "invoice_id": "INV-2024-4980",
        "vendor_id": "V-330",
        "vendor_name": "Rajesh Construction Co",
        "amount": 100000.00,
        "currency": "INR",
        "issue_date": "2024-11-01",
        "due_date": "2024-12-16",
        "payment_terms": "Net 45",
        "status": "pending",
        "line_items": [
            {"description": "Office renovation - Phase 2", "quantity": 1, "unit_price": 100000.00, "total": 100000.00},
        ],
        "account_number": "XXXX-XXXX-2345",
    },
    "INV-2024-5055": {
        "invoice_id": "INV-2024-5055",
        "vendor_id": "V-200",
        "vendor_name": "Acme Industries Pvt Ltd",
        "amount": 42000.00,
        "currency": "INR",
        "issue_date": "2024-11-10",
        "due_date": "2024-12-10",
        "payment_terms": "Net 30",
        "status": "pending",
        "line_items": [
            {"description": "Maintenance parts kit", "quantity": 1, "unit_price": 42000.00, "total": 42000.00},
        ],
        "account_number": "XXXX-XXXX-6789",
    },
    "INV-2024-5200": {
        "invoice_id": "INV-2024-5200",
        "vendor_id": "V-445",
        "vendor_name": "Gupta Electronics",
        "amount": 65000.00,
        "currency": "INR",
        "issue_date": "2024-10-25",
        "due_date": "2024-11-24",
        "payment_terms": "Net 30",
        "status": "overdue",
        "line_items": [
            {"description": "Server rack components", "quantity": 5, "unit_price": 13000.00, "total": 65000.00},
        ],
        "account_number": "XXXX-XXXX-0123",
    },
    "INV-2024-4900": {
        "invoice_id": "INV-2024-4900",
        "vendor_id": "V-118",
        "vendor_name": "TechServe Solutions",
        "amount": 50000.00,
        "currency": "INR",
        "issue_date": "2024-11-01",
        "due_date": "2024-12-01",
        "payment_terms": "Net 30",
        "status": "pending",
        "line_items": [
            {"description": "IT consulting - November retainer", "quantity": 1, "unit_price": 50000.00, "total": 50000.00},
        ],
        "account_number": "XXXX-XXXX-4567",
    },
}

PAYMENTS: dict[str, dict] = {
    "TXN-HDFC-20241108-445": {
        "transaction_ref": "TXN-HDFC-20241108-445",
        "amount": 48500.00,
        "currency": "INR",
        "payment_date": "2024-11-08",
        "payment_method": "NEFT",
        "bank": "HDFC Bank",
        "bank_reference": "HDFC/NEFT/2024/11084450",
        "payer": "FinCorp India Ltd",
        "payee_vendor_id": "V-200",
        "status": "settled",
        "routing_number": "XXXX0001234",
    },
    "TXN-ICICI-20241112-882": {
        "transaction_ref": "TXN-ICICI-20241112-882",
        "amount": 12450.00,
        "currency": "INR",
        "payment_date": "2024-11-12",
        "payment_method": "NEFT",
        "bank": "ICICI Bank",
        "bank_reference": "ICICI/NEFT/2024/11128820",
        "payer": "FinCorp India Ltd",
        "payee_vendor_id": "V-315",
        "status": "settled",
        "routing_number": "XXXX0005678",
    },
    "TXN-SBI-20241115-193": {
        "transaction_ref": "TXN-SBI-20241115-193",
        "amount": 35000.00,
        "currency": "INR",
        "payment_date": "2024-11-15",
        "payment_method": "RTGS",
        "bank": "State Bank of India",
        "bank_reference": "SBI/RTGS/2024/11151930",
        "payer": "FinCorp India Ltd",
        "payee_vendor_id": "V-422",
        "status": "settled",
        "routing_number": "XXXX0009012",
    },
    "TXN-AXIS-20241118-667": {
        "transaction_ref": "TXN-AXIS-20241118-667",
        "amount": 75000.00,
        "currency": "INR",
        "payment_date": "2024-11-18",
        "payment_method": "RTGS",
        "bank": "Axis Bank",
        "bank_reference": "AXIS/RTGS/2024/11186670",
        "payer": "FinCorp India Ltd",
        "payee_vendor_id": "V-118",
        "status": "settled",
        "routing_number": "XXXX0003456",
    },
    "TXN-AXIS-20241105-312": {
        "transaction_ref": "TXN-AXIS-20241105-312",
        "amount": 75000.00,
        "currency": "INR",
        "payment_date": "2024-11-05",
        "payment_method": "RTGS",
        "bank": "Axis Bank",
        "bank_reference": "AXIS/RTGS/2024/11053120",
        "payer": "FinCorp India Ltd",
        "payee_vendor_id": "V-118",
        "status": "settled",
        "routing_number": "XXXX0003456",
    },
    "TXN-BOB-20241030-551": {
        "transaction_ref": "TXN-BOB-20241030-551",
        "amount": 28000.00,
        "currency": "INR",
        "payment_date": "2024-10-30",
        "payment_method": "NEFT",
        "bank": "Bank of Baroda",
        "bank_reference": "BOB/NEFT/2024/10305510",
        "payer": "FinCorp India Ltd",
        "payee_vendor_id": "V-290",
        "status": "settled",
        "routing_number": "XXXX0007890",
    },
    "TXN-HDFC-20241110-903": {
        "transaction_ref": "TXN-HDFC-20241110-903",
        "amount": 208750.00,
        "currency": "INR",
        "payment_date": "2024-11-10",
        "payment_method": "SWIFT",
        "bank": "HDFC Bank",
        "bank_reference": "HDFC/SWIFT/2024/11109030",
        "payer": "FinCorp India Ltd",
        "payee_vendor_id": "V-501",
        "status": "settled",
        "exchange_rate_applied": 83.50,
        "original_currency": "USD",
        "original_amount": 2500.00,
        "routing_number": "XXXX0002345",
    },
    "TXN-PNB-20241114-224": {
        "transaction_ref": "TXN-PNB-20241114-224",
        "amount": 75000.00,
        "currency": "INR",
        "payment_date": "2024-11-14",
        "payment_method": "NEFT",
        "bank": "Punjab National Bank",
        "bank_reference": "PNB/NEFT/2024/11142240",
        "payer": "FinCorp India Ltd",
        "payee_vendor_id": "V-330",
        "status": "settled",
        "routing_number": "XXXX0006789",
    },
    "TXN-HDFC-20241115-710": {
        "transaction_ref": "TXN-HDFC-20241115-710",
        "amount": 42000.00,
        "currency": "INR",
        "payment_date": "2024-11-15",
        "payment_method": "NEFT",
        "bank": "HDFC Bank",
        "bank_reference": "HDFC/NEFT/2024/11157100",
        "payer": "FinCorp India Ltd",
        "payee_vendor_id": "V-200",
        "status": "settled",
        "routing_number": "XXXX0000123",
    },
    "TXN-AXIS-20241120-889": {
        "transaction_ref": "TXN-AXIS-20241120-889",
        "amount": 50050.00,
        "currency": "INR",
        "payment_date": "2024-11-20",
        "payment_method": "RTGS",
        "bank": "Axis Bank",
        "bank_reference": "AXIS/RTGS/2024/11208890",
        "payer": "FinCorp India Ltd",
        "payee_vendor_id": "V-118",
        "status": "settled",
        "routing_number": "XXXX0004567",
    },
}

VENDOR_HISTORIES: dict[str, list[dict]] = {
    "V-200": [
        {"invoice_id": "INV-2024-4500", "amount": 45000.00, "paid": 43650.00, "discount_applied": True, "date": "2024-08-15"},
        {"invoice_id": "INV-2024-4200", "amount": 32000.00, "paid": 31040.00, "discount_applied": True, "date": "2024-09-02"},
        {"invoice_id": "INV-2024-4650", "amount": 55000.00, "paid": 53350.00, "discount_applied": True, "date": "2024-10-20"},
        {"invoice_id": "INV-2024-4100", "amount": 28000.00, "paid": 27160.00, "discount_applied": True, "date": "2024-11-05"},
        {"invoice_id": "INV-2024-3900", "amount": 60000.00, "paid": 58200.00, "discount_applied": True, "date": "2024-07-18"},
    ],
    "V-315": [
        {"invoice_id": "INV-2024-4300", "amount": 8500.00, "paid": 8475.00, "discount_applied": False, "date": "2024-08-22"},
        {"invoice_id": "INV-2024-4550", "amount": 9200.00, "paid": 9200.00, "discount_applied": False, "date": "2024-09-15"},
        {"invoice_id": "INV-2024-4700", "amount": 15800.00, "paid": 15750.00, "discount_applied": False, "date": "2024-11-12"},
    ],
    "V-422": [
        {"invoice_id": "INV-2024-3800", "amount": 22000.00, "paid": 22000.00, "discount_applied": False, "date": "2024-09-10", "notes": "Payment matched after vendor reconciliation"},
        {"invoice_id": "INV-2024-4000", "amount": 18500.00, "paid": 18500.00, "discount_applied": False, "date": "2024-11-08", "notes": "Initially unmatched, resolved after 2 weeks"},
    ],
    "V-118": [
        {"invoice_id": "INV-2024-3600", "amount": 60000.00, "paid": 60000.00, "discount_applied": False, "date": "2024-07-15", "notes": "Duplicate payment recovered"},
        {"invoice_id": "INV-2024-4100", "amount": 85000.00, "paid": 85000.00, "discount_applied": False, "date": "2024-11-01"},
        {"invoice_id": "INV-2024-3700", "amount": 92000.00, "paid": 92000.00, "discount_applied": False, "date": "2024-11-10", "notes": "Duplicate detected and reversed"},
    ],
    "V-290": [
        {"invoice_id": "INV-2024-3500", "amount": 15000.00, "paid": 15000.00, "discount_applied": False, "date": "2024-10-05", "days_late": 35},
        {"invoice_id": "INV-2024-4400", "amount": 33000.00, "paid": 33000.00, "discount_applied": False, "date": "2024-11-14", "days_late": 42},
        {"invoice_id": "INV-2024-3200", "amount": 18000.00, "paid": 18000.00, "discount_applied": False, "date": "2024-10-25", "days_late": 38},
    ],
    "V-501": [
        {"invoice_id": "INV-2024-4800", "amount": 3000.00, "currency": "USD", "paid_inr": 249900.00, "rate": 83.30, "date": "2024-09-28"},
        {"invoice_id": "INV-2024-4050", "amount": 1500.00, "currency": "USD", "paid_inr": 125250.00, "rate": 83.50, "date": "2024-10-15"},
    ],
    "V-330": [
        {"invoice_id": "INV-2024-3900", "amount": 200000.00, "paid": 150000.00, "discount_applied": False, "date": "2024-10-12", "notes": "Partial payment — disputed amount"},
        {"invoice_id": "INV-2024-4600", "amount": 48000.00, "paid": 46560.00, "discount_applied": False, "date": "2024-11-02", "notes": "3% deducted without agreement — escalated"},
    ],
    "V-445": [
        {"invoice_id": "INV-2024-4200", "amount": 40000.00, "paid": 0.00, "discount_applied": False, "date": "2024-10-28", "notes": "Overdue — escalated to collections"},
    ],
}


def _sanitize_for_llm(data: dict) -> dict:
    return {k: v for k, v in data.items() if k not in SENSITIVE_FIELDS}


async def get_invoice(invoice_id: str) -> dict:
    await asyncio.sleep(0.1)
    invoice = INVOICES.get(invoice_id)
    if not invoice:
        return {"error": f"Invoice {invoice_id} not found", "invoice_id": invoice_id}
    return _sanitize_for_llm(invoice)


async def get_payment(transaction_ref: str) -> dict:
    await asyncio.sleep(0.1)
    payment = PAYMENTS.get(transaction_ref)
    if not payment:
        return {"error": f"Payment {transaction_ref} not found", "transaction_ref": transaction_ref}
    return _sanitize_for_llm(payment)


async def get_vendor_history(vendor_id: str, limit: int = 5) -> dict:
    await asyncio.sleep(0.1)
    history = VENDOR_HISTORIES.get(vendor_id, [])
    return {
        "vendor_id": vendor_id,
        "total_records": len(history),
        "transactions": history[:limit],
    }
