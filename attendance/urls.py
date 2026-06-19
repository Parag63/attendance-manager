"""
URL configuration for the attendance app.
"""
from django.urls import path
from . import views

app_name = 'attendance'

urlpatterns = [
    # Pages
    path('', views.dashboard, name='dashboard'),
    path('students/', views.students_view, name='students'),
    path('subjects/', views.subjects_view, name='subjects'),
    path('enrollment/', views.enrollment_view, name='enrollment'),
    path('attendance/', views.attendance_view, name='attendance'),
    path('reports/', views.reports_view, name='reports'),
    path('reports/export/', views.export_report, name='export_report'),

    # AJAX API endpoints
    path('api/subjects/', views.api_subjects, name='api_subjects'),
    path('api/students/', views.api_students, name='api_students'),
    path('api/enrolled/', views.api_enrolled, name='api_enrolled'),
    path('api/report/', views.api_report, name='api_report'),
    path('api/report-dates/', views.api_report_dates, name='api_report_dates'),
    path('api/students/<int:pk>/', views.api_student_detail, name='api_student_detail'),
    path('api/subjects/<int:pk>/', views.api_subject_detail, name='api_subject_detail'),
    path('api/attendance/', views.api_attendance_records, name='api_attendance_records'),

    # Edit / Delete
    path('students/<int:pk>/edit/', views.edit_student, name='edit_student'),
    path('students/<int:pk>/delete/', views.delete_student, name='delete_student'),
    path('subjects/<int:pk>/edit/', views.edit_subject, name='edit_subject'),
    path('subjects/<int:pk>/delete/', views.delete_subject, name='delete_subject'),
    path('enrollment/<int:pk>/delete/', views.delete_enrollment, name='delete_enrollment'),
    path('attendance/<int:pk>/delete/', views.delete_attendance, name='delete_attendance'),
    path('attendance/<int:pk>/edit/', views.edit_attendance, name='edit_attendance'),
]
