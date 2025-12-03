"""
Response Formatter for Minimalist Chat Interface.

Formats invoice information in concise, action-focused format with emoji indicators
to support minimalist chat UX while maintaining clarity.
"""
from typing import List, Dict, Any
from app.services.workflow.invoice_analyzer import QualityCheck, ContractMatch, IssueSeverity


def get_status_emoji(severity: str, has_issues: bool = False) -> str:
    """
    Map severity levels to appropriate emoji indicators.
    
    Args:
        severity: Severity level ('clean', 'warning', 'critical')
        has_issues: Boolean indicating if there are any issues
        
    Returns:
        Single emoji character
    """
    if severity == "critical" or severity == IssueSeverity.CRITICAL:
        return "🔴"
    elif severity == "warning" or severity == IssueSeverity.WARNING:
        return "⚠️"
    elif has_issues:
        return "⚠️"
    else:
        return "✅"


def format_minimalist_response(
    invoice: Dict[str, Any], 
    analysis: QualityCheck, 
    stage: str
) -> str:
    """
    Format invoice information in minimalist 2-3 line format.
    
    Args:
        invoice: Invoice data dict with id, invoice_number, vendor_name, total, currency
        analysis: QualityCheck result from analyzer
        stage: Review stage ('accuracy' or 'compliance')
        
    Returns:
        Formatted string for chat display (max 3 lines)
    """
    # Determine status emoji - use less alarming indicators for minor issues
    has_critical = analysis["severity"] == "critical" or analysis["severity"] == IssueSeverity.CRITICAL
    has_issues = analysis["issue_count"] > 0
    
    if has_critical:
        status_emoji = "🔴"
    elif has_issues and stage == "compliance":
        status_emoji = "⚠️"
    elif has_issues and stage == "accuracy":
        # For accuracy stage, use yellow dot for minor extraction issues
        status_emoji = "🟡"
    else:
        status_emoji = "✅"
    
    # Line 1: Invoice number + vendor
    line1 = f"{status_emoji} **Invoice #{invoice.get('invoice_number', 'N/A')}** - {invoice.get('vendor_name', 'Unknown Vendor')}"
    
    # Line 2: Amount + context-aware issue summary
    amount = invoice.get('total', 0)
    currency = invoice.get('currency', 'INR')
    line2 = f"**₹{float(amount):,.2f}**"
    
    if analysis["issue_count"] > 0:
        if stage == "accuracy":
            # For accuracy stage, clarify it's about extraction
            line2 += f" • {analysis['issue_count']} field{'s' if analysis['issue_count'] > 1 else ''} need{'s' if analysis['issue_count'] == 1 else ''} review"
        else:
            # For compliance stage, it's about contract
            line2 += f" • {analysis['issue_count']} issue{'s' if analysis['issue_count'] > 1 else ''} found"
    
    # Line 3: Action suggestion with clearer context
    if stage == "accuracy":
        if has_issues:
            line3 = "🔍 Click 'Review Details' to verify extraction"
        else:
            line3 = "✅ Extraction looks good - click 'Review Details' to confirm"
    else:  # compliance
        if has_issues:
            line3 = "📋 Click 'Review Contract' to see discrepancies"
        else:
            line3 = "✅ Contract compliant - ready for approval"
    
    return f"{line1}\n\n{line2}\n\n{line3}"


def format_list_response(invoices: List[Dict[str, Any]], status_filter: str = "all") -> str:
    """
    Format invoice list with proper markdown for better readability.
    
    Args:
        invoices: List of invoice dicts
        status_filter: Status filter applied
        
    Returns:
        Formatted markdown string with proper line breaks and hierarchy
    """
    if not invoices:
        return f"No invoices found{' with status ' + status_filter.upper() if status_filter != 'all' else ''}."
    
    # Calculate total amount
    total_amount = sum(float(inv.get('total', 0)) for inv in invoices)
    
    # Header: Count and total with bold
    header = f"**Found {len(invoices)} invoice{'s' if len(invoices) != 1 else ''}** • Total: ₹{total_amount:,.2f}"
    
    # Top 3 invoices with proper formatting
    top_3 = sorted(invoices, key=lambda x: float(x.get('total', 0)), reverse=True)[:3]
    
    # Check if we have mixed statuses
    statuses = set(inv.get('status', '') for inv in invoices)
    show_status = len(statuses) > 1 and status_filter.lower() in ["all", "review", "pending"]
    
    # Format each invoice on its own line with bullet points
    invoice_lines = []
    for inv in top_3:
        vendor = inv.get('vendor_name', 'Unknown')
        amount = f"₹{float(inv.get('total', 0)):,.0f}"
        
        if show_status:
            status = inv.get('status', '').replace('PENDING_', '')
            invoice_lines.append(f"• **{vendor}** - {amount} `[{status}]`")
        else:
            invoice_lines.append(f"• **{vendor}** - {amount}")
    
    # Join with line breaks for better readability
    invoice_list = "\n".join(invoice_lines)
    
    # Contextual call-to-action based on invoice status
    if status_filter.lower() in ["review", "pending", "PENDING_ACCURACY"]:
        action = "\n\n💡 Ready to review? Say 'start review' or click an invoice above"
    elif status_filter.lower() == "PENDING_COMPLIANCE":
        action = "\n\n💡 Ready for compliance check? Say 'review compliance'"
    elif status_filter.lower() == "all":
        action = "\n\n💡 Want to take action? Click an invoice to see details"
    else:
        action = "\n\n💡 Click an invoice above to see details"
    
    # Combine with proper spacing
    return f"{header}\n\n{invoice_list}{action}"


def format_info_response(invoice: Dict[str, Any], has_discrepancies: bool = False) -> str:
    """
    Format basic invoice info in 2-3 line format.
    
    Args:
        invoice: Invoice data dict
        has_discrepancies: Whether invoice has contract discrepancies
        
    Returns:
        Formatted string for chat display
    """
    status_emoji = "⚠️" if has_discrepancies else "📄"
    
    # Line 1: Invoice number + vendor
    line1 = f"{status_emoji} **Invoice #{invoice.get('invoice_number', 'N/A')}** - {invoice.get('vendor_name', 'Unknown')}"
    
    # Line 2: Amount + status
    amount = invoice.get('total', 0)
    status = invoice.get('status', 'UNKNOWN')
    line2 = f"**₹{float(amount):,.2f}** • {status.replace('_', ' ').title()}"
    
    # Line 3: Action or info
    if has_discrepancies:
        line3 = "⚠️ Has contract discrepancies - review before approval"
    else:
        line3 = "💡 Ready for review"
    
    return f"{line1}\n\n{line2}\n\n{line3}"


def generate_quick_actions(
    invoice: Dict[str, Any], 
    stage: str, 
    analysis: QualityCheck
) -> List[Dict[str, Any]]:
    """
    Generate contextual quick action buttons based on invoice state.
    
    Args:
        invoice: Invoice data dict
        stage: Review stage ('accuracy' or 'compliance')
        analysis: QualityCheck result
        
    Returns:
        List of action dicts with id, label, icon, prompt, and type
    """
    actions = []
    invoice_id = invoice.get('id', '')
    invoice_number = invoice.get('invoice_number', 'this invoice')
    
    if stage == "accuracy":
        # Accuracy review quick actions
        if analysis["severity"] == IssueSeverity.CLEAN:
            actions.extend([
                {
                    "id": "approve_accuracy",
                    "label": "✅ Approve & Continue",
                    "icon": "✅",
                    "prompt": f"Approve invoice {invoice_number} at accuracy stage",
                    "type": "primary"
                },
                {
                    "id": "view_details",
                    "label": "🔍 View Full Details",
                    "icon": "🔍",
                    "prompt": f"Show me full details for invoice {invoice_number}",
                    "type": "secondary"
                }
            ])
        else:
            # Has issues - offer review action
            actions.extend([
                {
                    "id": "review_details",
                    "label": "🔍 Review Details",
                    "icon": "🔍",
                    "prompt": f"Open accuracy review for invoice {invoice_number}",
                    "type": "primary"
                },
                {
                    "id": "reject",
                    "label": "❌ Reject Invoice",
                    "icon": "❌",
                    "prompt": f"Reject invoice {invoice_number} due to accuracy issues",
                    "type": "danger"
                }
            ])
    
    elif stage == "compliance":
        # Compliance review quick actions
        if analysis["issue_count"] == 0:
            actions.extend([
                {
                    "id": "approve_final",
                    "label": "✅ Approve for Payment",
                    "icon": "✅",
                    "prompt": f"Approve invoice {invoice_number} for final payment",
                    "type": "primary"
                },
                {
                    "id": "view_contract",
                    "label": "📋 View Contract",
                    "icon": "📋",
                    "prompt": f"Show contract details for invoice {invoice_number}",
                    "type": "secondary"
                }
            ])
        else:
            # Has discrepancies
            actions.extend([
                {
                    "id": "review_contract",
                    "label": "📋 Review Contract",
                    "icon": "📋",
                    "prompt": f"Open compliance review for invoice {invoice_number}",
                    "type": "primary"
                },
                {
                    "id": "escalate",
                    "label": "⚠️ Escalate",
                    "icon": "⚠️",
                    "prompt": f"Escalate invoice {invoice_number} due to contract issues",
                    "type": "danger"
                }
            ])
    
    else:
        # Generic actions for other stages
        actions.extend([
            {
                "id": "view_invoice",
                "label": "🔍 View Invoice",
                "icon": "🔍",
                "prompt": f"Show details for invoice {invoice_number}",
                "type": "primary"
            }
        ])
    
    # Always add "Next Invoice" action
    actions.append({
        "id": "next_invoice",
        "label": "➡️ Next Invoice",
        "icon": "➡️",
        "prompt": "Show me the next pending invoice",
        "type": "secondary"
    })
    
    return actions[:4]  # Max 4 actions to avoid clutter


def format_compliance_response(
    invoice: Dict[str, Any],
    compliance: ContractMatch
) -> str:
    """
    Format compliance review summary in minimalist format.
    
    Args:
        invoice: Invoice data dict
        compliance: ContractMatch result from analyzer
        
    Returns:
        Formatted string for chat display (max 3 lines)
    """
    # Determine status emoji
    if compliance["high_priority_count"] > 0:
        status_emoji = "🔴"
    elif compliance["discrepancy_count"] > 0:
        status_emoji = "⚠️"
    else:
        status_emoji = "✅"
    
    # Line 1: Invoice number + vendor + match score
    match_pct = compliance["match_score"] * 100
    line1 = f"{status_emoji} **Invoice #{invoice.get('invoice_number', 'N/A')}** - {invoice.get('vendor_name', 'Unknown')}"
    
    # Line 2: Amount + match score/discrepancies
    amount = invoice.get('total', 0)
    if compliance["discrepancy_count"] > 0:
        line2 = f"**₹{float(amount):,.2f}** • {compliance['discrepancy_count']} discrepanc{'ies' if compliance['discrepancy_count'] > 1 else 'y'}"
    else:
        line2 = f"**₹{float(amount):,.2f}** • {match_pct:.0f}% contract match"
    
    # Line 3: Action suggestion
    if compliance["high_priority_count"] > 0:
        line3 = "🔴 High-priority issues - review contract details"
    elif compliance["discrepancy_count"] > 0:
        line3 = "📋 Click 'Review Contract' to see discrepancies"
    else:
        line3 = "✅ Contract compliant - ready for approval"
    
    return f"{line1}\n\n{line2}\n\n{line3}"


def format_approval_response(invoice_number: str, stage: str) -> str:
    """
    Format approval confirmation in minimalist format.
    
    Args:
        invoice_number: Invoice number that was approved
        stage: Stage that was approved ('accuracy' or 'compliance')
        
    Returns:
        Formatted confirmation message
    """
    if stage == "accuracy":
        return f"✅ Invoice #{invoice_number} approved\n→ Moving to compliance review\n💡 Say 'start compliance review' to continue"
    else:
        return f"✅ Invoice #{invoice_number} fully approved\n✓ Ready for payment processing\n💡 Say 'next invoice' to continue"


def format_rejection_response(invoice_number: str, reason: str) -> str:
    """
    Format rejection confirmation in minimalist format.
    
    Args:
        invoice_number: Invoice number that was rejected
        reason: Rejection reason
        
    Returns:
        Formatted confirmation message
    """
    return f"❌ Invoice #{invoice_number} rejected\nReason: {reason}\n💡 Say 'next invoice' to continue"
