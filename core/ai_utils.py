# core/ai_utils.py - SIMPLIFIED VERSION

from django.conf import settings
from django.db.models import Sum, Count, Q
from django.utils import timezone
from .models import Invoice, Customer, Item, InvoiceItem
import json
import random
from datetime import timedelta

class BillingAI:
    """
    Simplified AI assistant - removes dependency on external APIs
    """
    
    def __init__(self):
        self.ai_available = False
        # For now, we'll use rule-based insights instead of AI
        # This avoids the google.generativeai import issues
        
    def get_customer_insights(self, customer_id):
        """Get customer insights using rule-based analysis"""
        try:
            customer = Customer.objects.get(id=customer_id)
            invoices = Invoice.objects.filter(customer=customer)
        except Customer.DoesNotExist:
            return {'status': 'error', 'message': 'Customer not found.'}
            
        if not invoices.exists():
            return {'status': 'no_data', 'message': 'Not enough data for insights'}

        # Calculate metrics
        total_invoices = invoices.count()
        total_spent = float(invoices.aggregate(total=Sum('total'))['total'] or 0)
        paid_count = invoices.filter(status='paid').count()
        overdue_balance = float(invoices.filter(status__in=['unpaid', 'partially_paid']).aggregate(total=Sum('balance_due'))['total'] or 0)
        
        # Rule-based insights
        if total_spent > 10000:
            health = "High Value Customer"
        elif total_spent > 5000:
            health = "Medium Value Customer" 
        else:
            health = "Developing Customer"
            
        if overdue_balance > 0:
            risk = f"Has ₹{overdue_balance:.2f} in overdue payments"
        else:
            risk = "Good payment history"
            
        # Generate suggestions
        suggestions = []
        if paid_count / total_invoices > 0.8:
            suggestions.append("Consider offering premium services")
            suggestions.append("Good candidate for loyalty program")
        else:
            suggestions.append("Follow up on pending payments")
            suggestions.append("Offer payment plan options")
            
        report = f"""
## Customer Analysis: {customer.name}

**Financial Health:** {health}
**Risk Assessment:** {risk}

**Key Metrics:**
- Total Invoices: {total_invoices}
- Total Spent: ₹{total_spent:.2f}
- Payment Completion Rate: {(paid_count/total_invoices)*100:.1f}%

**Actionable Suggestions:**
1. {suggestions[0]}
2. {suggestions[1]}
"""
        
        return {
            'status': 'success',
            'customer_name': customer.name,
            'report': report,
            'raw_data': {
                'total_invoices': total_invoices,
                'total_spent': total_spent,
                'paid_count': paid_count,
                'overdue_balance': overdue_balance
            }
        }

    def predict_payment_delay(self, invoice_id):
        """Predict payment risk using simple rules"""
        try:
            invoice = Invoice.objects.get(id=invoice_id)
            customer = invoice.customer
        except Invoice.DoesNotExist:
            return {'risk_level': 'low', 'reason': 'Invoice not found'}

        # Simple rule-based prediction
        customer_paid_ratio = customer.invoice_set.filter(status='paid').count() / max(1, customer.invoice_set.count())
        days_overdue = (timezone.now().date() - invoice.invoice_date).days
        
        if days_overdue > 60:
            risk_level = 'high'
            reason = 'Invoice significantly overdue'
        elif days_overdue > 30:
            risk_level = 'medium'
            reason = 'Invoice overdue by more than 30 days'
        elif customer_paid_ratio < 0.5:
            risk_level = 'medium'
            reason = 'Customer has low payment completion rate'
        else:
            risk_level = 'low'
            reason = 'Normal payment risk'
            
        return {'risk_level': risk_level, 'reason': reason}

    def generate_ai_report(self, report_type='weekly'):
        """Generate business report using rule-based analysis"""
        end_date = timezone.now().date()
        if report_type == 'daily':
            start_date = end_date - timedelta(days=1)
        elif report_type == 'monthly':
            start_date = end_date - timedelta(days=30)
        else: # weekly default
            start_date = end_date - timedelta(days=7)
            
        invoices = Invoice.objects.filter(invoice_date__range=[start_date, end_date])
        
        # Calculate metrics
        total_revenue = invoices.filter(status='paid').aggregate(total=Sum('total'))['total'] or 0
        new_customers = Customer.objects.filter(created_at__date__range=[start_date, end_date]).count()
        overdue_invoices = invoices.filter(status__in=['unpaid', 'partially_paid']).count()
        total_invoices = invoices.count()
        
        # Get top item
        top_item_obj = Item.objects.annotate(sales=Sum('invoiceitem__quantity')).order_by('-sales').first()
        top_item = top_item_obj.name if top_item_obj else 'N/A'
        
        # Generate insights
        if total_revenue > 0:
            growth_insight = "Revenue growth observed"
        else:
            growth_insight = "No revenue in this period"
            
        if overdue_invoices > 0:
            risk_insight = f"Attention needed: {overdue_invoices} overdue invoices"
        else:
            risk_insight = "All invoices are up to date"
            
        report_content = f"""
# {report_type.capitalize()} Business Report
**Period:** {start_date} to {end_date}

## Performance Summary
- **Invoices Sent:** {total_invoices}
- **Revenue Collected:** ₹{float(total_revenue):.2f}
- **New Customers:** {new_customers}
- **Overdue Invoices:** {overdue_invoices}
- **Top Item:** {top_item}

## Key Insights
1. {growth_insight}
2. {risk_insight}

## Recommended Actions
1. Focus on collecting overdue payments
2. Promote top-performing items
3. Engage with new customers for repeat business
"""
        
        return {
            'period': report_type.capitalize(),
            'report_content': report_content,
            'raw_data': {
                'total_invoices': total_invoices,
                'revenue_collected': float(total_revenue),
                'new_customers': new_customers,
                'overdue_invoices': overdue_invoices,
                'top_item': top_item
            }
        }

    def get_item_recommendations(self, item_id=None):
        """Get item recommendations using sales patterns"""
        if item_id:
            try:
                base_item = Item.objects.get(id=item_id)
                # Find items frequently bought together
                co_items = Item.objects.filter(
                    invoiceitem__invoice__in=InvoiceItem.objects.filter(item=base_item).values('invoice_id')
                ).exclude(id=base_item.id).distinct()[:3]
                
                if co_items.exists():
                    recommendations = [f"Bundle with {item.name}" for item in co_items]
                    reason = f"Based on purchases with {base_item.name}"
                else:
                    recommendations = ["Add complementary accessories", "Create service package", "Offer bulk discount"]
                    reason = "General recommendations for this item type"
            except Item.DoesNotExist:
                return {'recommendations': [], 'reason': 'Base item not found.'}
        else:
            # General recommendations
            slow_moving = Item.objects.annotate(
                sales_count=Count('invoiceitem')
            ).filter(sales_count=0)[:3]
            
            if slow_moving.exists():
                recommendations = [f"Promote {item.name} with discount" for item in slow_moving]
                reason = "Recommendations for slow-moving items"
            else:
                recommendations = ["Introduce seasonal products", "Create premium service tier", "Add complementary products"]
                reason = "General business growth suggestions"

        return {
            'recommendations': recommendations[:3],  # Limit to 3 recommendations
            'reason': reason
        }

    def handle_chat_message(self, message):
        """Handle chat messages with rule-based responses"""
        message_lower = message.lower()
        
        # Simple rule-based responses
        if 'revenue' in message_lower:
            total_revenue = Invoice.objects.filter(status='paid').aggregate(total=Sum('total'))['total'] or 0
            response = f"Total revenue collected: ₹{float(total_revenue):.2f}"
        elif 'customer' in message_lower:
            total_customers = Customer.objects.count()
            response = f"You have {total_customers} customers in your database"
        elif 'overdue' in message_lower or 'pending' in message_lower:
            overdue = Invoice.objects.filter(status__in=['unpaid', 'partially_paid']).aggregate(total=Sum('balance_due'))['total'] or 0
            response = f"Total overdue amount: ₹{float(overdue):.2f}"
        elif 'help' in message_lower:
            response = "I can help you with revenue, customer, and payment information. Ask me about your business metrics!"
        else:
            response = "I understand you're asking about your business. For detailed insights, try asking about revenue, customers, or overdue payments."
        
        suggestions = [
            "What is my current revenue?",
            "How many customers do I have?",
            "What payments are overdue?"
        ]
        
        return {
            'response': response,
            'suggestions': random.sample(suggestions, k=2)
        }

    def get_weekly_item_suggestions(self):
        """Get weekly item suggestions based on sales patterns"""
        # Items not sold in last 2 weeks
        two_weeks_ago = timezone.now().date() - timedelta(days=14)
        not_recently_sold = Item.objects.exclude(
            invoiceitem__invoice__invoice_date__gte=two_weeks_ago
        )[:5]
        
        if not_recently_sold.exists():
            suggestions = [f"Promote {item.name} with special offer" for item in not_recently_sold]
            reason = "Items not sold recently that need promotion"
        else:
            suggestions = [
                "Create seasonal product bundles",
                "Introduce limited-time offers",
                "Focus on high-margin items"
            ]
            reason = "General sales strategy suggestions"
        
        return {
            'suggestions': suggestions[:3],
            'reason': reason
        }

# Global instance
billing_ai = BillingAI()