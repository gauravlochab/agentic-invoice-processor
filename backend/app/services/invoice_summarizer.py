"""
Invoice Purpose Summarizer Service

Uses OpenAI GPT-4o-mini to generate concise, meaningful summaries
of invoice purposes. Cost-effective and fast (~$0.01/1000 invoices).
"""
import os
import openai


def generate_purpose_summary(purpose: str) -> str:
    """
    Generate a concise 3-4 word summary of invoice purpose using GPT-4o-mini.
    
    This provides much better categorization than keyword matching:
    - Understands context and nuance
    - Generates meaningful headings
    - Consistent format
    - Very low cost (~$0.000009 per invoice)
    
    Args:
        purpose: Raw purpose text from line item description
        
    Returns:
        Concise summary (e.g., "Software Subscription", "Office Supplies")
        Falls back to first 3 words if API fails
        
    Examples:
        "Monthly subscription for Adobe Creative Cloud" 
        → "Software Subscription"
        
        "Office printer paper and ink cartridges Q4 2024"
        → "Office Supplies"
        
        "Professional consulting services for tax advisory"
        → "Tax Consulting"
    """
    # Handle empty or very short purposes
    if not purpose or len(purpose.strip()) < 3:
        return "General"
    
    try:
        response = openai.chat.completions.create(
            model="gpt-4o-mini",  # Cheap ($0.15/1M tokens) and fast
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are an invoice categorization assistant. "
                        "Generate a concise 3-4 word heading for invoice purposes. "
                        "Be specific but brief. Examples: 'Software Subscription', "
                        "'Office Supplies', 'Legal Consulting', 'Cloud Services'."
                    )
                },
                {
                    "role": "user",
                    "content": f"Generate a 3-4 word heading for this invoice purpose: {purpose}"
                }
            ],
            max_tokens=10,  # We only need 3-4 words, keep cost minimal
            temperature=0.3,  # Low temperature for consistency
        )
        
        summary = response.choices[0].message.content.strip()
        
        # Ensure it's not too long (safety check)
        words = summary.split()
        if len(words) > 4:
            summary = ' '.join(words[:4])
        
        return summary
        
    except Exception as e:
        # Log error for monitoring
        print(f"Error generating AI summary for purpose '{purpose[:50]}...': {e}")
        
        # Fallback: Use first 3 words of original purpose
        words = purpose.split()
        if len(words) <= 3:
            return purpose
        return ' '.join(words[:3])


def generate_purpose_category(purpose: str) -> dict:
    """
    Generate both summary and category with icon using GPT-4o-mini.
    
    This is an enhanced version that returns structured data:
    - category: Short category name
    - icon: Emoji representing the category
    - label: 3-4 word summary
    
    Args:
        purpose: Raw purpose text
        
    Returns:
        Dict with category, icon, and label
        
    Example:
        {
            "category": "software",
            "icon": "💻",
            "label": "Software Subscription"
        }
    """
    if not purpose or len(purpose.strip()) < 3:
        return {
            "category": "general",
            "icon": "📄",
            "label": "General"
        }
    
    try:
        response = openai.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are an invoice categorization assistant. "
                        "Analyze the invoice purpose and return JSON with: "
                        "category (software/supplies/services/equipment/marketing/utilities/travel/other), "
                        "icon (appropriate emoji), and label (3-4 word summary). "
                        "Example: {\"category\": \"software\", \"icon\": \"💻\", \"label\": \"Software Subscription\"}"
                    )
                },
                {
                    "role": "user",
                    "content": f"Categorize this invoice purpose: {purpose}"
                }
            ],
            max_tokens=50,
            temperature=0.3,
            response_format={"type": "json_object"}
        )
        
        import json
        result = json.loads(response.choices[0].message.content)
        
        # Validate and return
        return {
            "category": result.get("category", "other"),
            "icon": result.get("icon", "📄"),
            "label": result.get("label", "General")
        }
        
    except Exception as e:
        print(f"Error generating category for purpose '{purpose[:50]}...': {e}")
        
        # Fallback
        return {
            "category": "general",
            "icon": "📄",
            "label": ' '.join(purpose.split()[:3])
        }
