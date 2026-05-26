<task>Review this resolution's confidence score and provide an independent calibration assessment.</task>

<exception>
<exception_id>{exception_id}</exception_id>
<invoice id="{invoice_id}">{currency} {invoice_amount}</invoice>
<payment ref="{transaction_ref}">{currency} {payment_amount}</payment>
<vendor name="{vendor_name}" id="{vendor_id}" />
<payment_terms>{payment_terms}</payment_terms>
</exception>

<proposed_resolution>
<action>{resolution_action}</action>
<confidence>{original_confidence}</confidence>
<reasoning>{reasoning}</reasoning>
<evidence>{evidence}</evidence>
<tools_consulted>{tools_consulted}</tools_consulted>
</proposed_resolution>
