<task>Analyze this reconciliation exception and determine the appropriate resolution using the available tools.</task>

<exception>
<exception_id>{exception_id}</exception_id>
<classification>{exception_type}</classification>
<invoice id="{invoice_id}">{currency} {invoice_amount}</invoice>
<payment ref="{transaction_ref}">{currency} {payment_amount}</payment>
<vendor name="{vendor_name}" id="{vendor_id}" />
<invoice_date>{invoice_date}</invoice_date>
<payment_date>{payment_date}</payment_date>
<payment_terms>{payment_terms}</payment_terms>
</exception>

<additional_context>
{metadata}
</additional_context>

<instructions>
1. Call get_invoice with invoice_id="{invoice_id}"
2. Call get_payment with transaction_ref="{transaction_ref}"
3. If amounts differ, call lookup_discount_rules with vendor_id="{vendor_id}"
4. Call get_vendor_history with vendor_id="{vendor_id}"
5. Search past resolutions if needed for precedent
6. Call submit_resolution with your final determination
</instructions>
