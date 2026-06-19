"""
Context processors for the attendance app.
Automatically adds common context to all templates.
"""
from datetime import date
from django.urls import resolve


def common_context(request):
    """Add active_page and today to all template contexts."""
    # Determine active page from URL name
    try:
        url_name = resolve(request.path_info).url_name
    except Exception:
        url_name = ''

    page_map = {
        'dashboard': 'dashboard',
        'students': 'students',
        'subjects': 'subjects',
        'enrollment': 'enrollment',
        'attendance': 'attendance',
        'reports': 'reports',
        'export_report': 'reports',
    }

    return {
        'active_page': page_map.get(url_name, ''),
        'today': date.today(),
    }


def auth_context(request):
    """Add user authentication and role info to all template contexts."""
    if request.user.is_authenticated:
        profile = getattr(request.user, 'profile', None)
        if profile:
            return {
                'user_role': profile.role,
                'is_admin': profile.is_admin(),
                'user_subjects': profile.subjects.all(),
            }
        else:
            return {
                'user_role': 'admin' if request.user.is_superuser else 'teacher',
                'is_admin': request.user.is_superuser,
                'user_subjects': [],
            }
    return {
        'user_role': None,
        'is_admin': False,
        'user_subjects': [],
    }

