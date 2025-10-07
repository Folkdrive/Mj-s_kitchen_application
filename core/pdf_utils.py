# core/pdf_utils.py
"""
Simple PDF utilities - Fallback if weasyprint doesn't work
"""
import os
from django.http import HttpResponse
from django.template.loader import render_to_string
from django.contrib import messages

def generate_pdf_fallback(request, template_name, context, filename):
    """
    Fallback PDF generation that returns HTML that users can print
    """
    html_content = render_to_string(template_name, context)
    
    # Return HTML with print styles that users can "Print as PDF"
    response = HttpResponse(html_content, content_type='text/html')
    response['Content-Disposition'] = f'attachment; filename="{filename}.html"'
    
    messages.info(request, "PDF generation unavailable. Downloading HTML version that you can 'Print as PDF' from your browser.")
    return response

def is_pdf_available():
    """
    Check if proper PDF generation is available
    """
    try:
        from weasyprint import HTML
        return True, "PDF generation available"
    except ImportError:
        return False, "Install weasyprint: pip install weasyprint"
    except OSError as e:
        return False, f"PDF dependency error: {str(e)}"