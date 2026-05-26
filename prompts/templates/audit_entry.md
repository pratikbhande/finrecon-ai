<task>Generate a compliance-ready audit trail entry for this resolved exception.</task>

<exception>
<exception_id>{exception_id}</exception_id>
<type>{exception_type}</type>
<invoice id="{invoice_id}">{currency} {invoice_amount}</invoice>
<payment ref="{transaction_ref}">{currency} {payment_amount}</payment>
<vendor name="{vendor_name}" id="{vendor_id}" />
</exception>

<ai_resolution>
<action>{resolution_action}</action>
<confidence>{confidence_score}</confidence>
<reasoning>{reasoning}</reasoning>
<evidence>{evidence}</evidence>
<tools_consulted>{tools_consulted}</tools_consulted>
</ai_resolution>

<final_decision>
<reviewer>{reviewer}</reviewer>
<final_action>{final_action}</final_action>
<human_notes>{human_notes}</human_notes>
</final_decision>
