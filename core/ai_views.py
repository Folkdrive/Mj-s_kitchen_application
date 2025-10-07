# core/ai_views.py (COMPLETE REPLACEMENT)

import os
import json
from django.shortcuts import render, get_object_or_404
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from django.conf import settings
from django.contrib import messages
from django.db.models import Sum, Count
from django.utils import timezone
from datetime import timedelta

from .models import Invoice, Customer, Item
from .ai_utils import billing_ai

@login_required
def ai_dashboard(request):
    """AI Features Dashboard with enhanced data"""
    # Get business overview for the dashboard
    total_customers = Customer.objects.count()
    total_invoices = Invoice.objects.count()
    total_revenue_result = Invoice.objects.filter(status='paid').aggregate(total=Sum('total'))
    total_revenue = total_revenue_result['total'] or 0
    
    # Get AI-powered insights if available
    ai_insights = None
    if billing_ai.client:
        try:
            report = billing_ai.generate_ai_report('weekly')
            ai_insights = report['report_content'][:200] + "..." if len(report['report_content']) > 200 else report['report_content']
        except Exception as e:
            ai_insights = f"AI insights temporarily unavailable: {str(e)}"
    
    # Get weekly item suggestions
    weekly_suggestions = billing_ai.get_weekly_item_suggestions()
    
    return render(request, "core/ai_dashboard.html", {
        "title": "AI Business Intelligence",
        "ai_available": billing_ai.client is not None,
        "total_customers": total_customers,
        "total_invoices": total_invoices,
        "total_revenue": total_revenue,
        "ai_insights": ai_insights,
        "weekly_suggestions": weekly_suggestions
    })

@login_required
def ai_chat_assistant(request):
    """AI Chat Assistant Interface"""
    return render(request, "core/ai_chat.html", {
        "title": "AI Chat Assistant",
        "ai_available": billing_ai.client is not None
    })

@login_required
def ai_chat_api(request):
    """API endpoint for AI chat"""
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            user_message = data.get('message', '')
            
            response_data = billing_ai.handle_chat_message(user_message)
            
            return JsonResponse({
                'success': True,
                'response': response_data['response'],
                'suggestions': response_data['suggestions']
            })
            
        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': str(e)
            })
    
    return JsonResponse({'error': 'Invalid request method'})

@login_required
def ai_item_recommendations(request):
    """AI-powered item recommendations with enhanced data"""
    item_id = request.GET.get('item_id')
    
    if item_id:
        recommendations = billing_ai.get_item_recommendations(item_id)
    else:
        recommendations = billing_ai.get_item_recommendations()
    
    # Get additional context data
    top_items = Item.objects.annotate(
        total_sold=Sum('invoiceitem__quantity')
    ).order_by('-total_sold')[:5]
    
    recent_items = Item.objects.order_by('-created_at')[:5]
    
    return render(request, "core/ai_item_recommendations.html", {
        "title": "AI Item Recommendations",
        "recommendations": recommendations,
        "top_items": top_items,
        "recent_items": recent_items,
        "selected_item_id": item_id,
        "success": True,
        "ai_available": billing_ai.client is not None
    })

@login_required
def ai_payment_predictions(request):
    """AI-powered payment predictions with enhanced data"""
    # Get overdue invoices for analysis
    overdue_invoices = Invoice.objects.filter(
        status__in=['unpaid', 'partially_paid'],
        invoice_date__lt=timezone.now().date() - timedelta(days=30)
    )[:10]
    
    # Analyze payment patterns
    payment_predictions = []
    for invoice in overdue_invoices:
        prediction = billing_ai.predict_payment_delay(invoice.id)
        payment_predictions.append({
            'invoice': invoice,
            'prediction': prediction
        })
    
    # Get payment statistics
    total_overdue_result = Invoice.objects.filter(
        status__in=['unpaid', 'partially_paid']
    ).aggregate(total=Sum('balance_due'))
    total_overdue = total_overdue_result['total'] or 0
    
    return render(request, "core/ai_predictions.html", {
        "title": "AI Payment Predictions",
        "payment_predictions": payment_predictions,
        "total_overdue": total_overdue,
        "success": True,
        "ai_available": billing_ai.client is not None
    })

@login_required
def ai_business_report(request, report_type):
    """Generate AI-powered business reports with enhanced data"""
    valid_report_types = ['sales', 'customers', 'items', 'overview']
    if report_type not in valid_report_types:
        report_type = 'overview'
    
    # Get relevant data based on report type
    context_data = {}
    if report_type == 'sales':
        invoices = Invoice.objects.all()
        title = "Sales Performance Report"
        total_revenue_result = invoices.aggregate(total=Sum('total'))
        context_data = {
            'total_sales': invoices.count(),
            'total_revenue': total_revenue_result['total'] or 0,
            'paid_invoices': invoices.filter(status='paid').count(),
        }
    elif report_type == 'customers':
        customers = Customer.objects.all()
        title = "Customer Insights Report"
        context_data = {
            'total_customers': customers.count(),
            'top_customers': customers.annotate(
                invoice_count=Count('invoice'),
                total_spent=Sum('invoice__total')
            ).order_by('-total_spent')[:5]
        }
    elif report_type == 'items':
        items = Item.objects.all()
        title = "Product Performance Report"
        context_data = {
            'total_items': items.count(),
            'top_items': items.annotate(
                total_sold=Sum('invoiceitem__quantity')
            ).order_by('-total_sold')[:5]
        }
    else:
        title = "Business Overview Report"
        total_revenue_result = Invoice.objects.filter(status='paid').aggregate(total=Sum('total'))
        context_data = {
            'total_customers': Customer.objects.count(),
            'total_invoices': Invoice.objects.count(),
            'total_revenue': total_revenue_result['total'] or 0,
        }
    
    # Generate AI report
    report = billing_ai.generate_ai_report('weekly')
    
    return render(request, "core/ai_report.html", {
        "title": title,
        "report_content": report['report_content'],
        "report_type": report_type,
        "context_data": context_data,
        "success": True,
        "ai_available": billing_ai.client is not None
    })

@login_required
def customer_ai_insights(request, customer_id):
    """AI-powered customer insights with enhanced data"""
    customer = get_object_or_404(Customer, id=customer_id)
    
    # Get customer-specific data
    customer_invoices = Invoice.objects.filter(customer=customer)
    total_spent = sum(float(inv.total or 0) for inv in customer_invoices)
    payment_history = [{
        'date': inv.payment_date,
        'amount': float(inv.amount_paid or 0),
        'status': inv.status
    } for inv in customer_invoices if inv.payment_date]
    
    # Generate AI insights
    insights = billing_ai.get_customer_insights(customer_id)
    
    return render(request, "core/customer_ai_insights.html", {
        "title": f"AI Insights - {customer.name}",
        "customer": customer,
        "insights": insights,
        "total_spent": total_spent,
        "invoice_count": customer_invoices.count(),
        "payment_history": payment_history,
        "success": insights.get('status') == 'success',
        "ai_available": billing_ai.client is not None
    })

# Additional utility view for weekly suggestions
@login_required
def ai_weekly_suggestions(request):
    """Get AI-powered weekly item suggestions"""
    suggestions = billing_ai.get_weekly_item_suggestions()
    
    return JsonResponse({
        'success': True,
        'suggestions': suggestions['suggestions'],
        'reason': suggestions['reason']
    })